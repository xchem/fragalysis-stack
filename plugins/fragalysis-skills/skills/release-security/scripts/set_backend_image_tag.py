#!/usr/bin/env python3
"""Set the backend image tag in the fragalysis-stack build workflow.

Usage: set_backend_image_tag.py <workflow-file> <backend-tag>
  e.g. set_backend_image_tag.py .github/workflows/build-main.yaml 2026.11.2

A security patch release changes only the backend. This script changes the
"BE_IMAGE_TAG: ..." line in the workflow's env block and keeps every other
line, including "FE_IMAGE_TAG: ...", the same. It edits the text (not a
parsed YAML document), so the comments and the layout of the file stay the
same.

On success it writes the file and prints two lines to stdout, e.g.:
  BE_IMAGE_TAG=2026.11.2
  FE_IMAGE_TAG=2026.10.2

On an error it writes nothing, prints the reason to stderr and exits with 1.
"""
import pathlib
import re
import sys

# A production tag is N.N.N (the stack deploys only these to production).
_PRODUCTION_TAG = re.compile(r"\d+\.\d+\.\d+")
# An env line such as "  BE_IMAGE_TAG: 2026.11.1" (comment lines start "#").
_TAG_LINE = r"^(?P<prefix>[ \t]+{name}:[ \t]*)(?P<tag>\S+)[ \t]*$"


class WorkflowEditError(Exception):
    """The workflow or the new tag is not what the script expects."""


def _find_tag_line(workflow_text, name):
    """Return the one match of the "<name>: <tag>" env line."""
    matches = list(
        re.finditer(_TAG_LINE.format(name=name), workflow_text, re.MULTILINE)
    )
    if len(matches) != 1:
        raise WorkflowEditError(
            f"Expected one '{name}:' line in the workflow, found"
            f" {len(matches)}"
        )
    return matches[0]


def set_backend_image_tag(workflow_text, backend_tag):
    """Return (new_workflow_text, frontend_tag).

    Only the BE_IMAGE_TAG value changes. Raises WorkflowEditError if the new
    tag is not a production tag, if it is the current tag, or if the workflow
    does not have exactly one BE_IMAGE_TAG and one FE_IMAGE_TAG line.
    """
    if not _PRODUCTION_TAG.fullmatch(backend_tag):
        raise WorkflowEditError(
            f"'{backend_tag}' is not a production tag (N.N.N)"
        )
    backend_line = _find_tag_line(workflow_text, "BE_IMAGE_TAG")
    frontend_line = _find_tag_line(workflow_text, "FE_IMAGE_TAG")
    if backend_line.group("tag") == backend_tag:
        raise WorkflowEditError(
            f"BE_IMAGE_TAG is already {backend_tag}"
        )
    new_text = (
        workflow_text[: backend_line.start("tag")]
        + backend_tag
        + workflow_text[backend_line.end("tag"):]
    )
    return new_text, frontend_line.group("tag")


def main(arguments):
    if len(arguments) != 2:
        print(__doc__, file=sys.stderr)
        return 1
    workflow_path = pathlib.Path(arguments[0])
    backend_tag = arguments[1]
    try:
        new_text, frontend_tag = set_backend_image_tag(
            workflow_path.read_text(), backend_tag
        )
    except (OSError, WorkflowEditError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    workflow_path.write_text(new_text)
    print(f"BE_IMAGE_TAG={backend_tag}")
    print(f"FE_IMAGE_TAG={frontend_tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
