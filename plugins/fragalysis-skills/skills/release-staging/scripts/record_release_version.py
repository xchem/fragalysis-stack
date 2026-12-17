#!/usr/bin/env python3
"""Record a backend or frontend version in the body of a Release ticket.

Usage: record_release_version.py <backend|frontend> <tag> < body > new-body
  e.g. record_release_version.py backend 2026.12.2 < body.md > new-body.md

The 'release-the-stack' skill reads the two versions from the ticket body.
This script writes one of them, for example "## Backend 2026.12.2":

- If the body has a version line for the repository, only the version changes.
- If not, the script adds a line. The backend goes above the frontend.
  With no version line in the body, the new line goes to the top.

All other text stays the same. The script only edits text: it does not read
or change the ticket on GitHub. It uses the Python standard library only.

On an error it prints no body, prints the reason to stderr and exits with 1.
"""
import re
import sys

_REPOSITORIES = ("backend", "frontend")

# A production tag is N.N.N (the stack deploys only these to production).
_PRODUCTION_TAG = re.compile(r"\d+\.\d+\.\d+")

# A line with only a name and a version, such as "## Backend 2026.12.1",
# "Backend 2026.12.1" or "- **Backend**: 2026.12.1".
_VERSION_LINE = (
    r"^[ \t]*(?:#{{1,6}}[ \t]+|[-*][ \t]+)?(?:\*\*)?{name}(?:\*\*)?"
    r"[ \t]*[:-]?[ \t]*v?(?P<tag>\d+(?:\.\d+)+)[ \t]*\r?$"
)


class TicketEditError(Exception):
    """The tag or the ticket body is not what the script expects."""


def version_read_by_stack_release(body, repository):
    """Return the version that 'release-the-stack' reads, or None.

    Keep this pattern the same as the one in step 2 of that skill.
    """
    match = re.search(
        rf"{repository}\b\D*?(\d+(?:\.\d+)+)", body, re.IGNORECASE
    )
    return match.group(1) if match else None


def _find_version_line(body, repository):
    """Return the match of the repository's version line, or None."""
    pattern = _VERSION_LINE.format(name=repository)
    matches = list(re.finditer(pattern, body, re.IGNORECASE | re.MULTILINE))
    if len(matches) > 1:
        raise TicketEditError(
            f"The ticket has {len(matches)} {repository.capitalize()} version"
            " lines. Keep only one"
        )
    return matches[0] if matches else None


def _add_version_line(body, repository, tag):
    """Return the body with a new version line."""
    new_line = f"## {repository.capitalize()} {tag}\n"
    if repository == "frontend":
        backend_line = _find_version_line(body, "backend")
        if backend_line:
            before = body[: backend_line.end()]
            after = body[backend_line.end():].removeprefix("\n")
            return f"{before}\n{new_line}{after}"
    else:
        frontend_line = _find_version_line(body, "frontend")
        if frontend_line:
            start = frontend_line.start()
            return body[:start] + new_line + body[start:]
    if not body.strip():
        return new_line
    return f"{new_line}\n{body}"


def record_version(body, repository, tag):
    """Return the ticket body with the version of the repository.

    Raises TicketEditError if the tag is not a production tag, if the body
    has more than one version line for the repository, or if
    'release-the-stack' would read a different version from the new body.
    """
    if not _PRODUCTION_TAG.fullmatch(tag):
        raise TicketEditError(f"'{tag}' is not a production tag (N.N.N)")
    line = _find_version_line(body, repository)
    if line:
        new_body = body[: line.start("tag")] + tag + body[line.end("tag"):]
    else:
        new_body = _add_version_line(body, repository, tag)
    version = version_read_by_stack_release(new_body, repository)
    if version != tag:
        raise TicketEditError(
            f"'release-the-stack' would read {repository} version {version},"
            f" not {tag}. Move the version line to the top of the ticket"
        )
    return new_body


def main(arguments):
    if len(arguments) != 2 or arguments[0] not in _REPOSITORIES:
        print(__doc__, file=sys.stderr)
        return 2
    # Use bytes, so that the encoding and the line ends do not depend on the computer.
    body = sys.stdin.buffer.read().decode("utf-8")
    try:
        new_body = record_version(body, *arguments)
    except TicketEditError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(new_body.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
