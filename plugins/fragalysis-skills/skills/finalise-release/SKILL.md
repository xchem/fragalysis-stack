---
name: finalise-release
description: Finalise a Release ticket on the m2ms Fragalysis project board — move every approved sub-issue of the ticket from the "Approved in staging - push to production" swimlane into "In production (Done)", list them on the Release ticket, and move the ticket below the pending Release tickets. Use after a staging→production release, when the user says e.g. "finalise release 2246", "mark release 2246 done", "move the approved issues to production for release 2246".
---

Finalise a **Release** ticket on the org-level Fragalysis project board
(`https://github.com/orgs/m2ms/projects/2`).

This is the board-bookkeeping step that normally follows the
[`release-staging`](../release-staging/SKILL.md) skill: once staging has been
pushed to production, the issues that were sitting in the
**"Approved in staging - push to production"** swimlane need to be marked
**"In production (Done)"**, and recorded on the Release ticket.

## When to use

The user supplies a **Release ticket's issue number** (a `m2ms/fragalysis-frontend`
issue number — that's where the board's planning/Release tickets live). Trigger
phrases such as:

- "Finalise release 2246"
- "Mark release 2246 as done / in production"
- "Move the approved issues to production for release 2246"

## What it does

Given the Release ticket's issue number, the skill:

1. Resolves the board's **Status** single-select field and **verifies the three
   required swimlanes exist before doing anything**:
   - `Releases`
   - `Approved in staging - push to production`
   - `In production (Done)`

   If any is missing it aborts without making changes.
2. **Validates the Release ticket**: the given issue must be on the board, sit in
   the `Releases` swimlane, and have a title starting with the word "Release".
   Otherwise it stops — this guards against finalising the wrong ticket.
3. Finds every issue in `Approved in staging - push to production` that is a
   GitHub **sub-issue** of the Release ticket (the same relationship
   `check-release-coverage` and `check-release-ticket` use — not a label, and
   not merely mentioned in the ticket's description).
4. **Moves** each of those issues to `In production (Done)`.
5. **Appends** a bullet list of the moved issues (issue IDs + titles, as links)
   to the Release ticket's description, under an
   "Issues released to production" heading.
6. **Moves the Release ticket** in the `Releases` swimlane. The ticket goes
   immediately below the last **pending** Release ticket, so it is above all the
   **released** Release tickets:
   - A pending ticket has a `?` in its version, for example `Release 2026.??.? (title)`.
   - A released ticket has a complete version, for example `Release 2026.12.1 (title)`.

   If no ticket is pending, the ticket goes to the top of the swimlane.
   `scripts/release_position.py` finds the position. If this move fails, the
   script gives a warning and tells you to move the ticket on the board.
   Relay that warning to the user.

If there is **nothing to move** it changes nothing and says so prominently —
relay that to the user, because it often means a mistake (wrong Release ticket,
the issues were never approved into the swimlane, or they were never linked as
sub-issues of this ticket).

## How to run it

```bash
"${CLAUDE_PLUGIN_ROOT}/skills/finalise-release/scripts/finalise-release.sh" <release-issue-number>
```

For example, for "Finalise release 2246":

```bash
"${CLAUDE_PLUGIN_ROOT}/skills/finalise-release/scripts/finalise-release.sh" 2246
```

The script prints progress to stderr and a summary to stdout: the Release
ticket URL and the issues moved (or the "nothing to move" notice). On any error
it exits non-zero with the reason — report that reason rather than retrying
blindly.

## Order of operations and safety

- The swimlane-existence check and the Release-ticket validation happen **before**
  any change, so a bad invocation aborts cleanly.
- All board moves happen **before** the Release ticket's description is edited.
  If a move fails (most likely a missing token scope), the run aborts *before*
  touching the ticket, leaving the board and the ticket consistent. Re-running
  after fixing the problem is safe: already-moved issues have left the
  `Approved...` swimlane and are simply skipped.
- The Release ticket is moved in the `Releases` swimlane **last**, after the
  ticket's description is edited. A re-run finds nothing to move and stops
  before this step, so if the move fails, move the ticket on the board.
- The script never deletes anything. It changes only the issues in the two
  swimlanes involved and the position of the Release ticket.

## Requirements

- `gh` CLI, `jq` and `python3` (standard library only).
- The active `gh` token needs:
  - **`project`** scope (write) to move items between swimlanes and to move
    the Release ticket —
    `read:project` alone is **not** enough. If a move fails on permissions, refresh
    with `gh auth refresh -s project`.
  - rights to edit issues in `m2ms/fragalysis-frontend` (the repo is public, so
    `public_repo` suffices) to append to the Release ticket's description.

## Notes and assumptions

- "Swimlanes" are options of the board's single-select **Status** field; they are
  resolved by **name** at runtime, so changing their option IDs on the board does
  not break the skill (renaming them would — update the `*_SWIMLANE` constants in
  `finalise-release.sh` if they are ever renamed).
- The version of a Release ticket is the first word after `Release` in its
  title. Items in other swimlanes, and the Release ticket itself, have no
  effect on its position.
- Run the tests of `release_position.py` with
  `pytest "${CLAUDE_PLUGIN_ROOT}/skills/finalise-release/tests"`.
- "Sub-issue" means GitHub's native sub-issue relationship (an issue's `parent`),
  matched on **owner, repo, and number** together — a sub-issue does not have to
  live in `m2ms/fragalysis-frontend`. An issue only *mentioned* in the Release
  ticket's description, without the sub-issue link, is not moved. Labels play no
  part in selection.
- The Release ticket lives in `m2ms/fragalysis-frontend`; a moved issue in that
  same repo is referenced as bare `#<number>` (renders as a link with the title
  alongside), and a moved issue in another repo (e.g. `fragalysis-backend`) is
  referenced as `owner/repo#<number>` so it still links correctly.
