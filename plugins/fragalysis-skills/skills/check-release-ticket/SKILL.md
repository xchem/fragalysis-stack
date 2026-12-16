---
name: check-release-ticket
description: >-
  Check whether a Fragalysis "Release" ticket is ready for release by
  verifying every sub-issue of the ticket has reached a releasable swimlane on
  the m2ms Fragalysis project board (https://github.com/orgs/m2ms/projects/2).
  Use when the user says "is release 2283 ready", "check release ticket 2078",
  "/check-release-ticket N", or asks whether a Fragalysis release can go out.
---

# Check a Fragalysis Release Ticket

Decide whether a **Release** ticket on the m2ms *Fragalysis* project board
(`https://github.com/orgs/m2ms/projects/2`, project number **2**) is ready to
ship. The release ticket number is given as the argument (e.g. `2078`).

A release is **ready** when **all** of these hold:

1. The release issue's title begins with `Release`.
2. The release issue itself is in the **`Releases`** swimlane on the board
   (its `Status` field is `Releases`).
3. The release issue has one or more GitHub **sub-issues**.
4. Every sub-issue is in a **releasable swimlane** — the board's `Status`
   field is one of:
   - `Approved in staging - push to production`
   - `In production (Done)`

Any sub-issue in another status, or not on the board at all, makes the
release **not ready**.

## Background

- The board's "swimlanes" are the project's single-select **`Status`** field.
- Release tickets live in the **`m2ms/fragalysis-frontend`** repo.
- The issues in a release are the ticket's GitHub **sub-issues** (the
  parent/child relationship shown in the ticket's "Sub-issues" panel).
  The ticket's **description is not used** — issue references in the body
  are ignored, even if they look like a list of the release contents.
- Sub-issues may belong to different m2ms repos. The query below returns
  each sub-issue's own repo and board status, so no extra lookups are needed.

## Instructions

### 1. Fetch the release ticket, its sub-issues and their swimlanes

**Always query the board live on every invocation** — never reuse results from
an earlier run, even within the same session. Swimlane status changes
frequently, and a stale READY/NOT READY verdict is worse than none.

One query returns everything:

```bash
gh api graphql -f query='
query($num:Int!){
  repository(owner:"m2ms",name:"fragalysis-frontend"){
    issue(number:$num){
      number title state
      projectItems(first:10){
        nodes{
          project{number}
          fieldValueByName(name:"Status"){
            ... on ProjectV2ItemFieldSingleSelectValue{name}
          }
        }
      }
      subIssuesSummary{total}
      subIssues(first:100){
        nodes{
          number title state
          repository{nameWithOwner}
          projectItems(first:10){
            nodes{
              project{number}
              fieldValueByName(name:"Status"){
                ... on ProjectV2ItemFieldSingleSelectValue{name}
              }
            }
          }
        }
      }
    }
  }
}' -F num=<number>
```

GitHub allows at most 100 sub-issues for each parent, so `first:100` returns
all of them. If the count of `subIssues.nodes` is not equal to
`subIssuesSummary.total`, tell the user.

### 2. Check the release ticket

Two preconditions, both of which must pass:

- The **title begins with `Release`**.
- The release issue's own `Status` on project **2** is exactly **`Releases`**.

If either fails, report that the ticket is not a releasable release ticket
(and why) and stop — there is no point checking the sub-issues.

If the ticket has **no** sub-issues, report that the ticket has nothing to
release and stop.

### 3. Check each sub-issue's swimlane

For each sub-issue, pick the `projectItems` node whose `project.number` is
**2** and read its `Status` name. Treat these as failures:

- no project item for project 2 → **not on the board**
- a `Status` outside the two releasable swimlanes → **not ready**

### 4. Report

Give the user a clear verdict and a per-issue breakdown, for example:

```
Release #2078 "Release 2026.07.2 (L/R unification)" — NOT READY

  ✗ #1964  Dev Done - Do review (DEV)
  ✓ #1749  In production (Done)
  ✗ #2275  not on the board
  ...

3 of 14 sub-issues are not in a releasable swimlane.
```

Show the repo with the number (`owner/repo#N`) for a sub-issue that is not in
`m2ms/fragalysis-frontend`.

State **READY** only when every sub-issue is in one of the two releasable
swimlanes; otherwise **NOT READY**, and list exactly which issues block it and
why. When there are blockers, tell the user which swimlanes would clear them by
**naming the two releasable swimlanes** rather than paraphrasing — e.g.
"These need to be in the `Approved in staging - push to production` or
`In production (Done)` swimlane before the release can go out." Do not change
anything — this skill is read-only.

## Notes

- The releasable swimlane names are matched **exactly**; if the board's
  `Status` options are renamed, update the two values in this skill. You can
  list the current options with:
  ```bash
  gh api graphql -f query='query{organization(login:"m2ms"){projectV2(number:2){field(name:"Status"){... on ProjectV2SingleSelectField{options{name}}}}}}'
  ```
