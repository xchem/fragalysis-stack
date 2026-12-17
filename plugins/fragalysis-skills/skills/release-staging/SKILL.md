---
name: release-staging
description: >-
  Release the staging branch to production for a Fragalysis repository
  (fragalysis-backend or fragalysis-frontend), reading the PR/release title
  off a Release ticket in the Releases swimlane of the m2ms Fragalysis project
  board. Back-merges production into staging if necessary. Opens a
  staging→production PR, waits for CI, merges it (keeping
  staging), then publishes a YYYY.MM.ITERATION GitHub release of production.
  Records the new version in the body of the Release ticket after the
  production build passes. Use when the user asks to "release staging", "do a
  release", "release the backend", "release the frontend", or "release the
  staging branch".
---

# Release the Fragalysis staging branch

Promote everything currently on **`staging`** to **`production`** and publish a
tagged GitHub release for the chosen Fragalysis repository.

This is an outward-facing, hard-to-reverse workflow: it merges to a protected
branch and publishes a public release that triggers the production image build.
Run the steps in order, **stop and report on any failure** (never swallow an
error), and pause for confirmation at the two checkpoints called out below.

## Which repository

This skill releases either of two repos, which follow the **same** release
process:

- `xchem/fragalysis-backend`
- `xchem/fragalysis-frontend`

**Step 1 asks the user which one.** Throughout the steps below, `<repo>` means
the chosen `owner/repo` slug — substitute it into every command. The workflow is
driven entirely through the `gh` API against `<repo>`, so you do **not** need a
local checkout of that repository (you can run this from anywhere).

## Key facts (true for both repos)

- Release direction: PR with **`--base production --head staging`**.
- `production` is normally only updated *from* `staging`, so the PR normally has
  no conflicts. Conflicts only appear if someone committed directly to
  `production` (e.g. a hotfix or a security patch). Handle them, don't assume
  they won't happen.
- Each release adds a merge commit to `production` that is not in `staging`. The
  **`check back-merge`** check fails the next release PR until `production` is
  merged back into `staging`. Step 3 does this **back-merge**.
- **`staging` is a protected branch and must never be deleted.** Never pass
  `--delete-branch` to `gh pr merge`; never delete `staging`.
- CI workflows (both repos name them the same):
  - **`build staging`** runs on every commit to `staging` — these are the checks
    that appear on the PR's head commit and are what you wait on.
  - **`build production`** runs on **pushing a `YYYY.MM.N` tag**. **Publishing
    the release (which creates the tag) is what starts the production build** —
    so the production build happens *after* the release, not before it.
    - On `fragalysis-backend` this is the *only* trigger — the merge to
      `production` does not build.
    - On `fragalysis-frontend` `build production` *also* triggers on the push to
      the `production` branch (the merge), so you may see a second, separate run.
      Either way, wait on the run whose `headBranch` is the **new tag** (step 11).
- Tag scheme (shared): `YYYY.MM.ITERATION`, ITERATION restarting at 1 each
  calendar month (latest example: `2026.06.1`). Use the helper script to compute
  it — don't do the arithmetic by hand.
- The PR title and release title are never a free-text string the user
  invents on the spot — they are read off a **Release** ticket in the
  `Releases` swimlane of the m2ms Fragalysis project board (step 1). If the
  ticket doesn't carry a usable title, fix the ticket, don't make one up.

## Steps

### 1. Choose the repo and identify the Release ticket

Ask the user **two** things (and wait for the answers):

1. **"Backend or Frontend?"** — sets `<repo>` to `xchem/fragalysis-backend` or
   `xchem/fragalysis-frontend` for every command below.
2. **"Which Release ticket is this for?"** — the issue **number** of a
   Release ticket in **`m2ms/fragalysis-frontend`**, tracked in the
   **`Releases`** swimlane of the m2ms Fragalysis project board
   (`https://github.com/orgs/m2ms/projects/2`, project number **2**). Do not
   accept a free-text title in place of a ticket number — the PR and release
   titles always come from the ticket itself, extracted below.

Fetch the ticket and its board status in one query:

```bash
gh api graphql -f query='
query($num:Int!){
  repository(owner:"m2ms",name:"fragalysis-frontend"){
    issue(number:$num){
      number title url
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
}' -F num=<TICKET_NUMBER>
```

Three preconditions must **all** pass before you touch anything else. If any
fails, **stop and tell the user exactly which one and why** — never guess or
invent a title:

- The issue's title **begins with `Release`** (case-insensitive).
- The `projectItems` node whose `project.number` is **2** has `Status` equal
  to exactly **`Releases`**. (No such node, or a different status, means the
  ticket isn't in the Releases swimlane.)
- The title carries a **parenthetical title directly after the version**,
  matching the shape `Release <version> (<title>)` — e.g.
  `Release 2026.09.1 (Unification flotsam)`. Extract `<title>` (the text
  inside the parentheses): that string, verbatim, is the **Release title**
  used as both the PR title and the release title for the rest of this
  skill. A title with no parenthetical (e.g. bare `Release 2026.09.1`) fails
  this check — ask the user to add one to the ticket rather than supplying
  your own.

### 2. Pre-flight

Confirm there is actually something to release:

```bash
gh api repos/<repo>/compare/production...staging \
  --jq '{ahead: .ahead_by, behind: .behind_by, files: (.files | length), commits: [.commits[].commit.message]}'
```

If `ahead` or `files` is 0, there is nothing to release — stop and tell the user.
(`files` is 0 when `staging` is ahead only by a back-merge commit.) Step 3 uses
`behind`.

Record the current tip of `staging` (used to sanity-check the CI run below):

```bash
gh api repos/<repo>/commits/staging --jq '.sha'
```

Then confirm the **latest `build staging` CI run on the `staging` branch was
successful** — we never release a branch whose own CI is red or still running:

```bash
gh run list --repo <repo> --workflow "build staging" \
  --branch staging --limit 1 \
  --json status,conclusion,headSha,url
```

The latest run must have `status` = `completed` **and** `conclusion` = `success`.
If it is anything else — `failure`, `cancelled`, still `in_progress`/`queued`, or
no run at all — **stop and report it; do not proceed**. (Also sanity-check that
`headSha` matches the `staging` tip you recorded above; if a newer commit has no
run yet, wait for it or stop.)

### 3. Back-merge production into staging (only if necessary)

If `behind` was 0 in step 2, `staging` has every `production` commit: go to
step 4. If not, see what the back-merge would bring into `staging`:

```bash
gh api repos/<repo>/compare/staging...production \
  --jq '{sha: .commits[-1].sha, files: [.files[].filename], commits: [.commits[] | (.sha[0:7] + " " + (.commit.message | split("\n")[0]))]}'
```

- **`files` is empty** (the usual case): the commits are only merge commits from
  earlier releases. Tell the user, and continue without a confirmation. The
  request to release `staging` covers this back-merge.
- **`files` is not empty**: `production` has a change that `staging` does not have
  (e.g. a hotfix or a security patch). Show the commits and the files, and
  **confirm before you merge**.

Reuse an open `production`→`staging` PR if there is one. If not, create it:

```bash
gh pr create --repo <repo> \
  --base staging --head production \
  --title "Back-merge production into staging" \
  --body "Back-merge of production into staging. The check back-merge check of the next release PR needs it."
```

If the PR is `CONFLICTING`, **stop and ask the user how they want the conflicts
resolved**. Wait for the checks, and stop if one fails. Then merge, where `<sha>`
is the `production` commit from the comparison above:

```bash
gh pr checks <back-merge-num> --repo <repo> --watch --fail-fast
gh pr merge <back-merge-num> --repo <repo> --merge --admin --match-head-commit <sha>
```

- Use `--merge` only. A squash or a rebase does not put the `production` commits
  in `staging`, so the check would fail again.
- **Never** add `--delete-branch`: the head branch is `production`.
- If GitHub refuses the merge ("At least 1 approving review is required"), the
  account is not in the bypass list of `staging`. **Stop** and ask the user to
  merge the PR with **Create a merge commit**. Do not use a different account.

Make sure that `behind` is now 0 (run the first command of step 2 again). The
merge starts a new `build staging` run. Create the release PR (step 4) while it
runs: step 7 waits for it, because it is a check on the PR's head commit.

### 4. Create (or reuse) the PR

If an open `staging`→`production` PR already exists, reuse it; otherwise create
one with the title from step 1:

```bash
gh pr create --repo <repo> \
  --base production --head staging \
  --title "<Release title>" \
  --body "Release of staging to production (release ticket m2ms/fragalysis-frontend#<TICKET_NUMBER>)."
```

Capture the PR number for the remaining steps. (To find an existing one:
`gh pr list --repo <repo> --base production --head staging --state open`.)

### 5. Resolve conflicts (only if any)

Check mergeability:

```bash
gh pr view <num> --repo <repo> --json mergeable,mergeStateStatus
```

Step 3 brought `production` into `staging`, so a conflict here is unusual: it
means that `production` changed after step 3. If `mergeable` is `CONFLICTING`,
**stop and ask the user how they want conflicts resolved** rather than forcing
anything. Re-check mergeability before continuing.

### 6. Approval — not needed; the bypass merge in step 8 handles it

`production` is protected and requires **1 approving review**. The `claude-im`
bot account is in the branch's *bypass pull request* allowlist. **That bypass is
only honoured by `gh pr merge --admin` (step 8)** — a plain `gh pr merge --merge`
is refused with *"the base branch policy prohibits the merge"* even for a
bypass-allowlisted account. Because of this, the PR will normally show:

- `mergeStateStatus`: **`BLOCKED`**, and
- `reviewDecision`: **`REVIEW_REQUIRED`**

**This is expected, not a failure.** Do **not** try to chase an approval:

- Don't ask a colleague to approve — the `--admin` merge needs no review.
- Don't try to approve as a second account — that may also be blocked by a
  local permission classifier. `--admin` is the reliable path.

(GitHub forbids approving your *own* PR anyway, so `claude-im` could not
self-approve even if it wanted to.)

Reading the raw protection requires repo admin (it returns 404 for a non-admin
account like `claude-im`), so just record mergeability for the report — a
`BLOCKED` / `REVIEW_REQUIRED` result here is normal and does **not** stop the
release:

```bash
gh pr view <num> --repo <repo> \
  --json reviewDecision,mergeable,mergeStateStatus
```

### 7. Wait for a successful CI build

Watch the checks on the PR head and block until they finish. After a back-merge,
make sure that the `build` check is in the list: its run can take some seconds to
appear.

```bash
gh pr checks <num> --repo <repo> --watch --fail-fast
```

If any check fails, **stop** and report which one — do not merge a red build.

### 8. Checkpoint, then merge (keep staging)

Once CI is green, summarise for the user (PR number/URL, that checks passed) and
**confirm before merging**. Then merge using the branch-protection **bypass**:

```bash
gh pr merge <num> --repo <repo> --merge --admin
```

`--admin` is **required**: it invokes the bypass-allowlist entry so the merge
proceeds without a review. A plain `--merge` (no `--admin`) is refused with *"the
base branch policy prohibits the merge"* even for the bypass-allowlisted
`claude-im` account, so the `BLOCKED` / `REVIEW_REQUIRED` state seen in step 6 is
expected and `--admin` is what clears it.

Use `--merge` (a real merge commit). **Never** add `--delete-branch` — `staging`
is protected and must survive. Afterwards verify it still exists:

```bash
gh api repos/<repo>/git/refs/heads/staging --jq '.ref'
```

### 9. Compute the release tag

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/next-release-tag.sh" <repo>
```

Pass `<repo>` as the argument. It prints `NEXT_TAG=YYYY.MM.N` (the tag to create)
and `PRIOR_TAG=...` (the previous full release, used as the start point for the
notes). It ignores pre-release (`-rc.N`) tags.

### 10. Checkpoint, then publish the release

Show the user the computed `NEXT_TAG`, the title, and `PRIOR_TAG`, and **confirm
before publishing** (this is public and triggers the production build). Say also
that step 12 records `NEXT_TAG` in the body of the Release ticket, so that this
one confirmation covers both actions. Then:

```bash
gh release create <NEXT_TAG> --repo <repo> \
  --target production \
  --title "<Release title>" \
  --notes-start-tag <PRIOR_TAG> \
  --generate-notes
```

- `--target production` tags the current tip of `production` (the merge from
  step 8).
- `--generate-notes` with `--notes-start-tag <PRIOR_TAG>` makes the release notes
  contain **all changes since the prior release** (the merged PRs / commits
  between `PRIOR_TAG` and this tag) — exactly what's wanted. If `PRIOR_TAG` is
  empty (no previous release), omit `--notes-start-tag`.

### 11. Wait for the production build

Publishing the release pushed the `YYYY.MM.N` tag, which triggers
`build production`. Wait for that build to finish before ending the skill.

The tag push may take a few seconds to register a run, so find the run for this
tag (retry briefly if it hasn't appeared yet):

```bash
gh run list --repo <repo> --workflow "build production" \
  --limit 5 --json databaseId,headBranch,status,conclusion,url
```

Identify the run whose `headBranch` is the new tag (`<NEXT_TAG>`) — on the
frontend there may also be a separate run for the `production` branch push;
**the tag run is the one that matters**. Then watch it to completion (this blocks
until it finishes and exits non-zero on failure):

```bash
gh run watch <databaseId> --repo <repo> --exit-status
```

### 12. Record the version on the Release ticket

`release-the-stack` reads the backend and frontend versions from the body of the
Release ticket. Do this step **only if the production build passed** in step 11:
a version on the ticket tells the stack release that the image exists.

Set `<name>` to `backend` or `frontend`, to match `<repo>`. The script changes
only the version line of that repository (for example, `## Backend 2026.12.2`)
and keeps all the other text:

```bash
set -euo pipefail
work="$(mktemp -d)"
gh issue view <TICKET_NUMBER> --repo m2ms/fragalysis-frontend \
  --json body --jq '.body' > "${work}/body.md"
python3 "${CLAUDE_PLUGIN_ROOT}/skills/release-staging/scripts/record_release_version.py" \
  <name> <NEXT_TAG> < "${work}/body.md" > "${work}/new-body.md"
diff "${work}/body.md" "${work}/new-body.md" || true
gh issue edit <TICKET_NUMBER> --repo m2ms/fragalysis-frontend \
  --body-file "${work}/new-body.md"
```

- If the script fails, it prints the reason and the ticket does not change.
  Report the reason. The release itself is still good, so do not undo it: ask the
  user to correct the ticket body, then do this step again.
- If the diff replaces a **different** version, tell the user the old and the new
  version in the report.

### 13. Report

Tell the user, with links:

- which repo was released, and the Release ticket (number and title) the
  PR/release title came from,
- the back-merge PR, if step 3 made one,
- the PR (and that it was merged, `staging` preserved),
- the new release URL and its tag,
- **the outcome of the production build** — clearly state whether
  `build production` **succeeded or failed**, with a link to the run
  (`url` from step 11). If it failed (or was cancelled), say so plainly and point
  at the failing run; do not present the release as fully done,
- the version line recorded on the Release ticket, or the reason that it was not
  recorded.

## Requirements

- `gh` CLI, authenticated with `repo` scope (and permission to merge to
  `production` and `staging` / publish releases on the chosen repo, and to edit issues in
  `m2ms/fragalysis-frontend`).
- `bash`, `python3` (standard library only) and the `gh`-bundled `jq` query
  engine (`--jq`). No local clone of the target repository is required —
  everything runs through the `gh` API.
