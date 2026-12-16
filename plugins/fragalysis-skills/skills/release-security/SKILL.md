---
name: release-security
description: >-
  Release the fragalysis-backend security branch (a patch branch of
  production) to production, then release fragalysis-stack with only the new
  backend image. Merges security into production with a merge commit, tags
  and publishes a YYYY.MM.N backend release, waits for the production build,
  changes only BE_IMAGE_TAG in the stack build workflow, merges that change
  and tags the stack. It then opens the production→staging back-merge PR and
  fast-forwards security. Use when the user asks to "release security", "do
  a security release", "release the security patches", "release the
  dependabot patches", or "/release-security".
---

# Release the Fragalysis backend security branch

Release the patches on the `security` branch of `xchem/fragalysis-backend`
to production. Then release `xchem/fragalysis-stack` with the new backend
image and the **same** frontend image.

Background: [xchem/fragalysis-backend#1088][backend-1088] and the "Security
patches" section of the backend `README.md`.

This workflow is outward-facing and hard to reverse. It merges into a
protected branch, publishes public releases and deploys to production. Do
the steps in order. **Stop and report on each failure.** Never ignore an
error.

There are **two confirmation points**. Do not continue past them without a
clear "yes" from the user:

- **Confirmation 1** (step 2): before the merge into backend `production`.
- **Confirmation 2** (step 11): before the stack tag (the production deploy).

## Key facts

- Backend repository: `xchem/fragalysis-backend`. Stack repository:
  `xchem/fragalysis-stack`. All backend steps use the `gh` API. You do not
  need a clone of the backend.
- `security` is a patch branch of `production`. Dependabot updates collect
  on it. The **build dev** workflow runs on `security` each day.
- Backend release direction: a PR with **`--base production --head
  security`**. Merge it with a **merge commit** (`--merge`), never a squash.
  A squash breaks the fast-forward of `security` in step 13.
- **Never delete `security`, `staging` or `production`.** Never give
  `--delete-branch` to `gh pr merge` for a backend PR.
- `production` is protected and needs 1 approving review. The `claude-im`
  bot account is in the bypass list. Only `gh pr merge --admin` uses the
  bypass. A PR that shows `BLOCKED` / `REVIEW_REQUIRED` is normal. See the
  `release-staging` skill (step 5) for the full explanation.
- The **check back-merge** workflow fails a PR to `production` if
  `production` has a commit that is not on the PR branch. Thus `security`
  must not be behind `production` (step 1).
- Tags: backend and stack tags are `YYYY.MM.N`. Do **not** add a suffix.
  The workflows release to production only for `N.N.N` tags. Use the shared
  script `${CLAUDE_PLUGIN_ROOT}/scripts/next-release-tag.sh` for each tag.
  Do not calculate a tag by hand.
- This skill does **not** use a Release ticket. A patch release has no
  approved board issues. The backend PR and release title is
  `Security patches <BACKEND_TAG>`.

## Steps

### 1. Check that there is a patch to release

```bash
gh api repos/xchem/fragalysis-backend/compare/production...security \
  --jq '{ahead: .ahead_by, behind: .behind_by,
         commits: [.commits[] | {sha: .sha[0:7],
                                 message: (.commit.message
                                           | split("\n")[0])}]}'
```

- If `ahead` is 0, there is nothing to release. Stop and tell the user.
- If `behind` is not 0, `production` has commits that are not on
  `security`. The check back-merge workflow will fail the PR. Stop and tell
  the user to merge `production` into `security` first.

Record the tip of `security`:

```bash
gh api repos/xchem/fragalysis-backend/commits/security --jq '.sha'
```

Make sure that the latest **build dev** run on `security` passed:

```bash
gh run list --repo xchem/fragalysis-backend --workflow "build dev" \
  --branch security --limit 1 \
  --json status,conclusion,headSha,url
```

The run must have `status` = `completed` and `conclusion` = `success`, and
its `headSha` must be the `security` tip. If not, stop and report the
result. Do not start a new run yourself. Tell the user that they can start
one with
`gh workflow run "build dev" --repo xchem/fragalysis-backend --ref security`.

### 2. Confirmation 1: show the commits and ask

Show the user the commits from step 1 (short SHA and first line) and the
build dev run URL. Ask the user to confirm the release of these commits to
production. **Wait for the answer.** If the user does not confirm, stop.

### 3. Calculate the backend tag

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/next-release-tag.sh" xchem/fragalysis-backend
```

The script prints `NEXT_TAG=...` and `PRIOR_TAG=...`. In the steps below,
`<BACKEND_TAG>` is `NEXT_TAG` and `<BACKEND_PRIOR_TAG>` is `PRIOR_TAG`.

### 4. Create (or use) the backend PR

Look for an open PR from `security` to `production`:

```bash
gh pr list --repo xchem/fragalysis-backend \
  --base production --head security --state open --json number,url
```

If there is no PR, create one:

```bash
gh pr create --repo xchem/fragalysis-backend \
  --base production --head security \
  --title "Security patches <BACKEND_TAG>" \
  --body "Release of the security branch to production (see #1088)."
```

Record the PR number.

### 5. Wait for CI on the backend PR

```bash
gh pr checks <PR> --repo xchem/fragalysis-backend --watch --fail-fast
```

If a check fails, stop and report which one. Do not merge a red PR. If `gh`
reports no checks, tell the user, and use the build dev result from step 1.

### 6. Merge the backend PR (merge commit)

The user confirmed the merge in step 2.

```bash
gh pr merge <PR> --repo xchem/fragalysis-backend --merge --admin
```

Then make sure that `security` still exists:

```bash
gh api repos/xchem/fragalysis-backend/git/refs/heads/security --jq '.ref'
```

### 7. Publish the backend release

```bash
gh release create <BACKEND_TAG> --repo xchem/fragalysis-backend \
  --target production \
  --title "Security patches <BACKEND_TAG>" \
  --notes-start-tag <BACKEND_PRIOR_TAG> \
  --generate-notes
```

If `<BACKEND_PRIOR_TAG>` is empty, do not use `--notes-start-tag`.

### 8. Wait for the backend production build

The tag starts the **build production** workflow, which pushes the backend
image. The stack needs this image, so **do not continue until the build
passes**. The run can take a few seconds to show. Find the run whose
`headBranch` is `<BACKEND_TAG>`:

```bash
gh run list --repo xchem/fragalysis-backend --workflow "build production" \
  --limit 5 --json databaseId,headBranch,status,conclusion,url
gh run watch <databaseId> --repo xchem/fragalysis-backend --exit-status
```

If the build fails, stop. Tell the user that the backend release exists but
its image build failed. Do not change the stack.

### 9. Change the stack backend image tag

Clone the stack into a new, empty folder in the scratchpad directory:

```bash
gh repo clone xchem/fragalysis-stack <stack-folder> -- --depth 1
```

Calculate the stack tag:

```bash
"${CLAUDE_PLUGIN_ROOT}/scripts/next-release-tag.sh" xchem/fragalysis-stack
```

In the steps below, `<STACK_TAG>` is `NEXT_TAG`.

Change **only** `BE_IMAGE_TAG`. Use the helper script. It keeps
`FE_IMAGE_TAG` and every other line the same, and prints the two tags:

```bash
python3 \
  "${CLAUDE_PLUGIN_ROOT}/skills/release-security/scripts/set_backend_image_tag.py" \
  <stack-folder>/.github/workflows/build-main.yaml <BACKEND_TAG>
```

The script prints `BE_IMAGE_TAG=...` and `FE_IMAGE_TAG=...`. In the steps
below, `<FRONTEND_TAG>` is the `FE_IMAGE_TAG` value. If the script fails,
stop and report the error. Show the user `git -C <stack-folder> diff`. The
diff must have only one changed line.

### 10. Land the stack change on master (via a PR)

`master` is protected, so use a short branch and a PR:

```bash
git -C <stack-folder> switch -c <initials>-release-<STACK_TAG>
git -C <stack-folder> commit -am \
  "build: Use of b/e <BACKEND_TAG> f/e <FRONTEND_TAG>"
git -C <stack-folder> push -u origin <initials>-release-<STACK_TAG>
gh pr create --repo xchem/fragalysis-stack --base master \
  --head <initials>-release-<STACK_TAG> \
  --title "build: Use of b/e <BACKEND_TAG> f/e <FRONTEND_TAG>" \
  --body "Security patch release: backend <BACKEND_TAG>, frontend <FRONTEND_TAG> (no change)."
gh pr merge <STACK_PR> --repo xchem/fragalysis-stack --squash --delete-branch
```

> The push changes a file in `.github/workflows/`, so the token needs the
> `workflow` scope. If the push is refused, see the `release-the-stack` skill
> (step 5) for how to add the scope.

If the merge is blocked by a required review, add `--admin`. If that also
fails, stop and ask the user to get a review.

### 11. Confirmation 2: tag the stack

Show the user `<STACK_TAG>`, `<BACKEND_TAG>` and `<FRONTEND_TAG>`. Tell the
user that the tag deploys the stack to **production**. Ask the user to
confirm. **Wait for the answer.** If the user does not confirm, stop and
tell the user that the stack PR is merged but the stack is not tagged.

```bash
gh release create <STACK_TAG> --repo xchem/fragalysis-stack \
  --target master \
  --title "<STACK_TAG>" \
  --notes "Security patch stack release: backend <BACKEND_TAG>, frontend <FRONTEND_TAG>."
```

Find the stack run for the tag, so that the user can monitor the build and
deploy (approximately 10–20 minutes):

```bash
gh run list --repo xchem/fragalysis-stack --limit 3 \
  --json headBranch,status,url
```

### 12. Open the backend back-merge PR

Until [xchem/fragalysis-backend#1098][backend-1098] automates steps 12 and
13, do them here. Before you start, look at the state of that issue:

```bash
gh issue view 1098 --repo xchem/fragalysis-backend --json state
```

If the issue is closed, a workflow does these steps. Tell the user, and do
not do steps 12 and 13.

Open the back-merge PR from `production` to `staging`:

```bash
gh pr create --repo xchem/fragalysis-backend \
  --base staging --head production \
  --title "Back-merge of security patches <BACKEND_TAG>" \
  --body "Back-merge of production into staging after the security patch release <BACKEND_TAG>."
```

Do not merge this PR. The PR can have `poetry.lock` conflicts if `staging`
changed its dependencies. Tell the user to fix them with `poetry lock`.

### 13. Fast-forward security to production

```bash
production_sha="$(gh api repos/xchem/fragalysis-backend/git/refs/heads/production --jq '.object.sha')"
gh api --method PATCH \
  repos/xchem/fragalysis-backend/git/refs/heads/security \
  -f sha="${production_sha}" -F force=false
```

`force=false` makes GitHub refuse an update that is not a fast-forward. If
GitHub refuses the update (not a fast-forward, or branch protection), do
**not** force it. Tell the user to do it from a clone:

```bash
git fetch origin
git push origin origin/production:refs/heads/security
```

### 14. Report

Tell the user, with links:

- the backend PR, the backend release `<BACKEND_TAG>` and the result of its
  **build production** run,
- the stack PR, the stack release `<STACK_TAG>` and its workflow run,
- that `FE_IMAGE_TAG` stayed at `<FRONTEND_TAG>`,
- the back-merge PR, and that it needs a review and a merge,
- the result of the `security` fast-forward (done, or the command for the
  user to run).

Then delete the stack clone from the scratchpad directory.

## Requirements

- `gh` CLI, with the `repo` and `workflow` scopes. The account must be able
  to merge into backend `production` and stack `master`, and publish
  releases in both repositories.
- `git`, `bash` and `python3` (standard library only).

[backend-1088]: https://github.com/xchem/fragalysis-backend/issues/1088
[backend-1098]: https://github.com/xchem/fragalysis-backend/issues/1098
