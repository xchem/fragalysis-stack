---
name: check-release-coverage
description: >-
  Check every issue in the "Approved in staging - push to production"
  swimlane of the m2ms Fragalysis project board
  (https://github.com/orgs/m2ms/projects/2) against the "Release" tickets in
  the "Releases" swimlane, reporting which release ticket each issue is a
  sub-issue of and — the point of the exercise — which approved issues are a
  sub-issue of no release ticket. Use when the user says "what is approved
  but not in a release", "check release coverage", "which approved tickets
  have no release ticket", "/check-release-coverage", or asks what would be
  missed by the next Fragalysis release.
---

# Check Fragalysis Release Coverage

Every issue that reaches the **`Approved in staging - push to production`**
swimlane on the m2ms *Fragalysis* board
(`https://github.com/orgs/m2ms/projects/2`, project number **2**) is waiting to
go to production, and it gets there by being a **sub-issue of a Release
ticket** in the **`Releases`** swimlane.

An approved issue that is a sub-issue of no release ticket is an **orphan**:
nothing will carry it to production, and it will be quietly skipped by the
next release. Finding those orphans is the purpose of this skill.

This is the mirror image of [`check-release-ticket`](../check-release-ticket),
which starts from one release ticket and checks the issues below it. This
skill starts from the approved issues and looks for their release ticket.

## Background

- The board's "swimlanes" are the project's single-select **`Status`** field.
- Release tickets live in **`m2ms/fragalysis-frontend`**, sit in the
  **`Releases`** swimlane, and have a title beginning with `Release`. Anything
  else in that lane is not a release ticket and is ignored.
- Since **September 2026** the link between a release and its issues is
  GitHub's **sub-issue** relationship, not a list of `#N` references in the
  release ticket's description. Only the sub-issue relationship counts here;
  an issue merely *mentioned* in a release description is still an orphan.
- An issue has at most **one** parent, so each approved issue belongs to at
  most one release.
- Approved issues may belong to different m2ms repos, so an issue's parent is
  only matched to a release ticket when the **owner, repo, and number** all
  agree.

## Instructions

### 1. Run the bundled script

**Always query the board live on every invocation** — never reuse results from
an earlier run, even within the same session. Swimlanes and sub-issue links
change constantly, and a stale answer is worse than none.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/check-release-coverage/scripts/release_coverage.py"
```

The script paginates the whole board once, partitions it into approved issues
and release tickets, reads each approved issue's sub-issue **parent**, and
prints a report sorting the approved issues into three groups:

- **orphans** — no parent at all,
- **wrong parent** — a parent that is not a release ticket in the `Releases`
  lane (an epic, say, or a release ticket that has moved lane),
- **covered** — a parent that is a release ticket.

Add `--json` if you need to process the result rather than relay it. The
script is **read-only** — it changes nothing on the board.

### 2. Report

Relay the script's report, leading with the orphans, for example:

```
Approved in staging - push to production — 12 issues, 3 release tickets

NOT A SUB-ISSUE OF ANY RELEASE TICKET (2)
  x m2ms/fragalysis-frontend#2275  [f/e]  Fix the pose viewer legend
  x m2ms/fragalysis-backend#742    [b/e]  Bump RDKit

IN A RELEASE TICKET (10)
  v m2ms/fragalysis-frontend#1964  L/R unification  -> #2078
  ...
```

The `[b/e]`/`[f/e]` marker reflects an issue's **repo labels**
(`fragalysis-backend` / `fragalysis-frontend`), not the repo it's filed in —
an issue can carry either, both, or neither. It's shown next to every issue
in every group. Relay it when you relay the report.

Then say plainly what it means: **these N approved issues are not under any
release ticket, so the next release will not include them** — someone needs to
add each as a sub-issue of a release ticket (or move it out of the approved
swimlane). Name the issues; do not summarise them away.

Call out the **wrong parent** group separately when it is non-empty: those
issues *look* linked but their parent is not a release ticket, so they will be
missed just the same.

If every approved issue has a release parent, say so — and still give the
per-release breakdown so the user can see where they landed.

Do not edit issues, release tickets, or the board; this skill only reports.

## Notes

- The token `gh` uses needs the **`read:project`** scope on top of `repo`.
  If the script reports a missing scope, refresh it:
  ```bash
  gh auth refresh -s read:project
  ```
  If it reports `Bad credentials` while `GITHUB_TOKEN` is set in the
  environment, that variable is overriding `gh`'s stored login — unset it and
  run again.
- The swimlane names are matched **exactly**, and the script stops with the
  board's real options if either name is missing, which is what you will see
  if a lane is renamed. Fix the constants at the top of
  `scripts/release_coverage.py` (and in `check-release-ticket`) when that
  happens. The current options can be listed with:
  ```bash
  gh api graphql -f query='query{organization(login:"m2ms"){projectV2(number:2){field(name:"Status"){... on ProjectV2SingleSelectField{options{name}}}}}}'
  ```
- To see a release ticket's side of the relationship — every sub-issue below
  it, approved or not:
  ```bash
  gh api graphql -f query='
  query($num:Int!){
    repository(owner:"m2ms",name:"fragalysis-frontend"){
      issue(number:$num){
        title
        subIssues(first:100){ nodes{ number title state url } }
      }}}' -F num=<number>
  ```
- The parsing and matching logic has tests:
  ```bash
  python3 -m pytest "${CLAUDE_PLUGIN_ROOT}/skills/check-release-coverage/tests"
  ```
