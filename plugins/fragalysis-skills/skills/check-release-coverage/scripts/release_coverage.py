#!/usr/bin/env python3
"""Match approved-in-staging issues to the Release tickets that parent them.

Reads the m2ms *Fragalysis* project board (project 2) through the GitHub
GraphQL API (via the ``gh`` CLI) and answers one question: which issues in
the ``Approved in staging - push to production`` swimlane are **not** a
sub-issue of a ticket in the ``Releases`` swimlane?

Those orphans are the ones that would silently miss the next release.

The script is read-only. It needs a ``gh`` login whose token carries the
``read:project`` scope as well as ``repo``.
"""
import argparse
import collections
import json
import os
import subprocess
import sys

ORG = "m2ms"
PROJECT_NUMBER = 2

# The board's "swimlanes" are the project's single-select Status field.
APPROVED_STATUS = "Approved in staging - push to production"
RELEASES_STATUS = "Releases"

# A ticket in the Releases lane only counts if its title starts with this.
RELEASE_TITLE_PREFIX = "release"

# Repo labels that earn an issue a short marker in the report, in the order
# the marker text is assembled.
LABEL_MARKERS = (
    ("fragalysis-backend", "b/e"),
    ("fragalysis-frontend", "f/e"),
)

Parent = collections.namedtuple("Parent", "owner repo number title url")
Issue = collections.namedtuple(
    "Issue", "owner repo number title url parent labels"
)
Issue.__new__.__defaults__ = ((),)
ReleaseTicket = collections.namedtuple(
    "ReleaseTicket", "owner repo number title url"
)
Coverage = collections.namedtuple(
    "Coverage", "covered orphans wrong_parent by_release"
)

_ITEMS_QUERY = """
query($org:String!,$number:Int!,$cursor:String){
  organization(login:$org){
    projectV2(number:$number){
      items(first:100, after:$cursor){
        pageInfo{ hasNextPage endCursor }
        nodes{
          fieldValueByName(name:"Status"){
            ... on ProjectV2ItemFieldSingleSelectValue{ name }
          }
          content{
            __typename
            ... on Issue{
              number title url
              repository{ name owner{ login } }
              labels(first:20){ nodes{ name } }
              parent{
                number title url
                repository{ name owner{ login } }
              }
            }
          }
        }
      }
    }
  }
}
"""

_OPTIONS_QUERY = """
query($org:String!,$number:Int!){
  organization(login:$org){
    projectV2(number:$number){
      field(name:"Status"){
        ... on ProjectV2SingleSelectField{ options{ name } }
      }
    }
  }
}
"""


def _key(thing):
    """The identity an issue and a parent are compared on."""
    return (thing.owner.lower(), thing.repo.lower(), thing.number)


def issue_from_content(content):
    """Build an :class:`Issue` from a board item's ``content`` block.

    The issue's sub-issue parent, if it has one, becomes a :class:`Parent`
    carrying its own repository — a release ticket and its sub-issues need
    not live in the same repo.
    """
    repository = content["repository"]
    parent_content = content.get("parent")
    parent = None
    if parent_content:
        parent_repository = parent_content["repository"]
        parent = Parent(
            owner=parent_repository["owner"]["login"],
            repo=parent_repository["name"],
            number=parent_content["number"],
            title=parent_content["title"],
            url=parent_content["url"],
        )
    labels = tuple(
        label["name"] for label in (content.get("labels") or {}).get("nodes", [])
    )
    return Issue(
        owner=repository["owner"]["login"],
        repo=repository["name"],
        number=content["number"],
        title=content["title"],
        url=content["url"],
        parent=parent,
        labels=labels,
    )


def build_coverage(approved, releases):
    """Work out which release ticket parents each of the *approved* issues.

    An issue is covered when its sub-issue parent is one of *releases*.
    Returns a :class:`Coverage` of

    - ``covered``      — ``(issue, release_or_None)`` for every approved
                         issue, in the order given,
    - ``orphans``      — approved issues with no parent at all,
    - ``wrong_parent`` — ``(issue, parent)`` for issues whose parent is not
                         a release ticket in the Releases lane,
    - ``by_release``   — ``{release: [issue, ...]}`` for every release
                         ticket.
    """
    by_key = {_key(release): release for release in releases}
    by_release = {release: [] for release in releases}
    covered = []
    orphans = []
    wrong_parent = []
    for issue in approved:
        release = by_key.get(_key(issue.parent)) if issue.parent else None
        covered.append((issue, release))
        if release is not None:
            by_release[release].append(issue)
        elif issue.parent is None:
            orphans.append(issue)
        else:
            wrong_parent.append((issue, issue.parent))
    return Coverage(
        covered=covered,
        orphans=orphans,
        wrong_parent=wrong_parent,
        by_release=by_release,
    )


def _issue_label(thing):
    return f"{thing.owner}/{thing.repo}#{thing.number}"


def label_marker(issue):
    """A short ``b/e``/``f/e`` marker for *issue*'s repo labels, or ``""``.

    Backend and frontend work often lands as sub-issues in the frontend
    repo regardless of where the change actually lives, so the repo labels
    (not the repo an issue happens to be filed in) are what say which side
    of the stack an issue touches.
    """
    return " ".join(
        marker for label, marker in LABEL_MARKERS if label in issue.labels
    )


def _issue_line(prefix, issue, suffix=""):
    marker = label_marker(issue)
    marker_part = f"  [{marker}]" if marker else ""
    return f"  {prefix} {_issue_label(issue)}{marker_part}  {issue.title}{suffix}"


def format_report(coverage):
    """Render *coverage* as the plain-text report the skill reports back."""
    lines = [
        f"{APPROVED_STATUS} — {len(coverage.covered)} issue(s), "
        f"{len(coverage.by_release)} ticket(s) in the {RELEASES_STATUS} lane",
        "",
        f"NOT A SUB-ISSUE OF ANY RELEASE TICKET ({len(coverage.orphans)})",
    ]
    if coverage.orphans:
        for issue in coverage.orphans:
            lines.append(_issue_line("x", issue))
    else:
        lines.append("  (none — every approved issue has a release parent)")
    lines.append("")

    if coverage.wrong_parent:
        lines.append(
            f"PARENTED BY SOMETHING THAT IS NOT A RELEASE TICKET "
            f"({len(coverage.wrong_parent)})"
        )
        for issue, parent in coverage.wrong_parent:
            lines.append(
                f"{_issue_line('?', issue)}\n"
                f"      parent {_issue_label(parent)}  {parent.title}"
            )
        lines.append("")

    claimed = [(i, r) for i, r in coverage.covered if r is not None]
    lines.append(f"IN A RELEASE TICKET ({len(claimed)})")
    for issue, release in claimed:
        lines.append(_issue_line("v", issue, suffix=f"  -> #{release.number}"))
    if not claimed:
        lines.append("  (none)")
    lines.append("")

    lines.append("RELEASE TICKETS")
    for release, issues in coverage.by_release.items():
        lines.append(
            f"  #{release.number}  {release.title}  "
            f"— {len(issues)} approved sub-issue(s)"
        )
    if not coverage.by_release:
        lines.append(f"  (none in the {RELEASES_STATUS} lane)")
    return "\n".join(lines)


def _as_json(coverage):
    return json.dumps(
        {
            "approved_status": APPROVED_STATUS,
            "orphans": [i._asdict() for i in coverage.orphans],
            "wrong_parent": [
                {"issue": i._asdict(), "parent": p._asdict()}
                for i, p in coverage.wrong_parent
            ],
            "covered": [
                {"issue": i._asdict(), "release": r.number}
                for i, r in coverage.covered
                if r is not None
            ],
            "releases": [
                {
                    "number": r.number,
                    "title": r.title,
                    "url": r.url,
                    "issues": [_issue_label(i) for i in issues],
                }
                for r, issues in coverage.by_release.items()
            ],
        },
        indent=2,
        default=lambda value: value._asdict(),
    )


def _gh_graphql(query, **variables):
    """Run *query* through ``gh api graphql`` and return the ``data`` block."""
    command = ["gh", "api", "graphql", "-f", f"query={query}"]
    for name, value in variables.items():
        if value is None:
            continue
        flag = "-F" if isinstance(value, int) else "-f"
        command += [flag, f"{name}={value}"]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        _explain_gh_failure(result.stderr)
    return json.loads(result.stdout)["data"]


def _explain_gh_failure(stderr):
    """Exit with a message that says how to fix a failed ``gh`` call."""
    hint = ""
    if "read:project" in stderr:
        hint = (
            "\nhint: the board needs the read:project scope — run\n"
            "      gh auth refresh -s read:project"
        )
    elif "Bad credentials" in stderr:
        overrides = [
            name
            for name in ("GITHUB_TOKEN", "GH_TOKEN")
            if os.environ.get(name)
        ]
        if overrides:
            hint = (
                f"\nhint: {' and '.join(overrides)} is set and rejected —\n"
                "      unset it so gh uses its own stored login."
            )
    elif "parent" in stderr.lower() and "field" in stderr.lower():
        hint = (
            "\nhint: the sub-issue 'parent' field was rejected — check\n"
            "      sub-issues are still available on this GitHub instance."
        )
    sys.exit(f"error: gh api graphql failed\n{stderr.strip()}{hint}")


def check_status_options():
    """Fail early if the board no longer has the swimlanes we expect."""
    data = _gh_graphql(_OPTIONS_QUERY, org=ORG, number=PROJECT_NUMBER)
    field = data["organization"]["projectV2"]["field"]
    options = [option["name"] for option in field["options"]]
    missing = [
        name
        for name in (APPROVED_STATUS, RELEASES_STATUS)
        if name not in options
    ]
    if missing:
        sys.exit(
            "error: the board has no Status option named "
            + " or ".join(f'"{name}"' for name in missing)
            + "\n       the board's options are:\n"
            + "\n".join(f"         {option}" for option in options)
        )


def _is_release_ticket(content):
    """Is this Releases-lane item actually a release ticket?"""
    return content["title"].lower().startswith(RELEASE_TITLE_PREFIX)


def fetch_board():
    """Return the ``(approved, releases)`` items read from the board."""
    approved = []
    releases = []
    cursor = None
    while True:
        data = _gh_graphql(
            _ITEMS_QUERY, org=ORG, number=PROJECT_NUMBER, cursor=cursor
        )
        items = data["organization"]["projectV2"]["items"]
        for node in items["nodes"]:
            content = node.get("content") or {}
            status = (node.get("fieldValueByName") or {}).get("name")
            if content.get("__typename") != "Issue":
                continue
            if status == APPROVED_STATUS:
                approved.append(issue_from_content(content))
            elif status == RELEASES_STATUS and _is_release_ticket(content):
                issue = issue_from_content(content)
                releases.append(
                    ReleaseTicket(
                        owner=issue.owner,
                        repo=issue.repo,
                        number=issue.number,
                        title=issue.title,
                        url=issue.url,
                    )
                )
        if not items["pageInfo"]["hasNextPage"]:
            break
        cursor = items["pageInfo"]["endCursor"]

    approved.sort(key=lambda i: (i.owner, i.repo, i.number))
    releases.sort(key=lambda r: r.number)
    return approved, releases


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--json", action="store_true", help="emit the result as JSON"
    )
    args = parser.parse_args()

    check_status_options()
    approved, releases = fetch_board()
    coverage = build_coverage(approved, releases)
    print(_as_json(coverage) if args.json else format_report(coverage))


if __name__ == "__main__":
    main()
