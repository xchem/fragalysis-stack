# Fragalysis release skills

A guide to the Claude Code skills that release the Fragalysis stack.
Plugin: fragalysis-skills 0.14.0.

## 1. Overview

A Fragalysis release has four stages. A **Release ticket** controls the release.
The ticket is an issue in `m2ms/fragalysis-frontend`. The ticket is in the
**Releases** swimlane of the m2ms Fragalysis project board (project 2).
The issues in the release are the GitHub **sub-issues** of the ticket.

| Stage                   | Skill                                              | Result                                                                                |
|-------------------------|----------------------------------------------------|---------------------------------------------------------------------------------------|
| 1. Prepare              | `check-release-coverage`, `check-release-ticket`   | All approved issues are in a Release ticket. The ticket is ready.                     |
| 2. Release b/e and f/e  | `release-staging` (run two times)                  | A `YYYY.MM.N` release and a production image for the backend and the frontend. The ticket contains the two versions. |
| 3. Build the stack      | `release-the-stack`                                | A stack release tag. CI builds the stack and deploys it to staging and production.    |
| 4. Clean up             | `finalise-release`                                 | The released issues move to **In production (Done)**. The ticket lists them and moves below the pending Release tickets. |
| Alternative             | `release-security`                                 | A backend security patch release and a stack release. No Release ticket is necessary. |

### Typical sequence

1. Run `/check-release-coverage`. Add each orphan issue to a Release ticket as a sub-issue.
2. Run `/check-release-ticket N`. Continue only when the verdict is READY.
3. Run `/release-staging` and select **Backend**.
4. Run `/release-staging` and select **Frontend**.
5. Make sure that the body of the Release ticket contains the two versions
   (for example, `## Backend 2026.12.1` and `## Frontend 2026.12.1`).
   `release-staging` writes them.
6. Run `/release-the-stack` from a clone of `xchem/fragalysis-stack`.
7. Monitor the stack build. Then run `/finalise-release N`.

## 2. Common requirements

All the skills use the GitHub CLI. Set up these items before you start a release:

- The `gh` CLI, authenticated. Run `gh auth status` to see the scopes of the token.
- The token scopes in the table below. Run `gh auth refresh -s <scope>` to add a scope.
- If you set a classic PAT in `GITHUB_TOKEN`, `gh auth refresh` has no effect.
  Add the scope to the PAT on GitHub. If you see *Bad credentials*, unset `GITHUB_TOKEN`.
- `bash`, `git`, `jq` and `python3` (standard library only).
- Permission to merge into the protected branches. The `claude-im` account is in the
  bypass list of the backend and frontend `production` and `staging` branches.

| Skill                    | Token scopes                    | Other permissions and tools                                                                          |
|--------------------------|---------------------------------|------------------------------------------------------------------------------------------------------|
| `check-release-coverage` | `repo`, `read:project`          | `python3`                                                                                            |
| `check-release-ticket`   | `repo`, `read:project`          | Read only.                                                                                           |
| `release-staging`        | `repo`                          | `python3`. Merge into `production` with `--admin`. Publish releases. Edit issues in `m2ms/fragalysis-frontend`. |
| `release-the-stack`      | `repo`, `workflow`              | A clean clone of `xchem/fragalysis-stack`. Merge into `master`. Edit issues in `m2ms/fragalysis-frontend`. |
| `finalise-release`       | `project` (write), `public_repo` | `jq`, `python3`. Edit issues in `m2ms/fragalysis-frontend`.                                          |
| `release-security`       | `repo`, `workflow`              | Merge into backend `production` and stack `master`. `git`, `python3`.                                |

## 3. Stage 1: prepare the release

### `check-release-coverage`

| Item                | Detail                                                                                                         |
|---------------------|----------------------------------------------------------------------------------------------------------------|
| Purpose             | Find the approved issues that are not in a Release ticket (**orphans**). The next release does not include an orphan. |
| Command             | `/check-release-coverage`                                                                                      |
| Input               | None.                                                                                                          |
| Confirmation points | None.                                                                                                          |

**What the skill does**

- Reads all issues in the **Approved in staging - push to production** swimlane.
- Finds the sub-issue parent of each issue.
- Puts each issue in one of three groups: orphan, wrong parent, or covered.
- Shows a `[b/e]` or `[f/e]` marker from the repository labels of each issue.
- Does not change the board. The skill is read only.

**Requirements**

- `gh` with the `repo` and `read:project` scopes.
- `python3` (runs `skills/check-release-coverage/scripts/release_coverage.py`).

### `check-release-ticket`

| Item                | Detail                                                       |
|---------------------|--------------------------------------------------------------|
| Purpose             | Find if a Release ticket is ready for release.               |
| Command             | `/check-release-ticket <ticket-number>`                      |
| Input               | The number of the Release ticket in `m2ms/fragalysis-frontend`. |
| Confirmation points | None.                                                        |

**What the skill does**

- Makes sure that the ticket title starts with *Release*.
- Makes sure that the ticket is in the **Releases** swimlane.
- Makes sure that the ticket has one or more sub-issues.
- Makes sure that each sub-issue is in **Approved in staging - push to production**
  or **In production (Done)**.
- Gives a READY or NOT READY verdict, with the blocking issues. The skill is read only.
- The `release-checker` agent does the same check on a low-cost model.

**Requirements**

- `gh` with the `repo` and `read:project` scopes.

## 4. Stage 2: release the backend and the frontend

### `release-staging`

| Item                | Detail                                                                                                         |
|---------------------|----------------------------------------------------------------------------------------------------------------|
| Purpose             | Merge `staging` into `production` and publish a `YYYY.MM.N` release. Run the skill one time for each repository. |
| Command             | `/release-staging`                                                                                             |
| Input               | The repository (**Backend** or **Frontend**) and the Release ticket number.                                    |
| Confirmation points | Before the merge, and before the release is published. Also before a back-merge that changes files.             |

**What the skill does**

- Reads the release title from the ticket. The ticket title must have the form
  `Release <version> (<title>)`.
- Makes sure that `staging` is ahead of `production` and that the latest
  **build staging** run passed.
- If `production` has commits that are not in `staging`, merges `production` back into
  `staging` through a pull request. This is usual after each release.
- Opens a `staging` to `production` pull request, or uses an open one.
- Waits for CI. Merges with `--merge --admin`. Keeps the `staging` branch.
- Calculates the next tag with `scripts/next-release-tag.sh`.
- Publishes the release with notes from the prior release. The tag starts **build production**.
- Waits for the production build and gives its result.
- If the build passed, records the version in the body of the Release ticket
  (for example, `## Backend 2026.12.1`). It keeps all the other text.

**Requirements**

- `gh` with the `repo` scope.
- Permission to merge into `production` and `staging` (bypass list) and publish releases.
- Permission to edit issues in `m2ms/fragalysis-frontend`.
- `python3` (runs `skills/release-staging/scripts/record_release_version.py`).
- The ticket must be in the **Releases** swimlane and have a title in parentheses.
- No local clone is necessary.

## 5. Stage 3: build the stack

### `release-the-stack`

| Item                | Detail                                                                                              |
|---------------------|-----------------------------------------------------------------------------------------------------|
| Purpose             | Point the stack build at the new backend and frontend images, and tag a stack release.              |
| Command             | `/release-the-stack`                                                                                |
| Input               | The Release ticket number. The ticket body must contain the backend and the frontend versions.      |
| Confirmation points | Before the push and the merge, and before the tag.                                                  |

**What the skill does**

- Reads the backend and frontend versions from the ticket body.
- Calculates the next `YYYY.MM.N` stack tag from the remote tags.
- Changes only `BE_IMAGE_TAG` and `FE_IMAGE_TAG` in `.github/workflows/build-main.yaml`.
- Commits on a new branch, opens a pull request into `master`, and merges it.
- Creates the stack release. The tag starts the build and the deployment (10 to 20 minutes).
- Adds a comment to the ticket and adds the `fragalysis-stack` label.

**Requirements**

- A clean clone of `xchem/fragalysis-stack` as the working directory.
- `gh` with the `repo` and `workflow` scopes. The push changes a workflow file,
  so GitHub refuses it without `workflow`.
- Permission to merge into `master`. If a review is necessary, use `--admin`
  (bypass list) or get a review.
- The backend and frontend production builds from stage 2 must be complete.

## 6. Stage 4: clean up

### `finalise-release`

| Item                | Detail                                                                                       |
|---------------------|----------------------------------------------------------------------------------------------|
| Purpose             | Move the released issues to **In production (Done)**, record them on the Release ticket, and put the ticket in order in the **Releases** swimlane. |
| Command             | `/finalise-release <ticket-number>`                                                          |
| Input               | The Release ticket number.                                                                   |
| Confirmation points | None.                                                                                        |

**What the skill does**

- Makes sure that the three swimlanes exist and that the ticket is a valid Release ticket.
- Finds the sub-issues of the ticket in **Approved in staging - push to production**.
- Moves each of these issues to **In production (Done)**.
- Adds a list of the moved issues to the ticket description.
- Moves the ticket below the last pending Release ticket (for example, `Release 2026.??.?`).
  The ticket is then above the released Release tickets (for example, `Release 2026.12.1`).
  If no ticket is pending, the ticket goes to the top of the swimlane.
- If there is nothing to move, makes no change. This often shows an error,
  for example the wrong ticket.
- You can run the skill again safely. It skips the issues that it moved before.

**Requirements**

- `gh`, `jq` and `python3` (standard library only).
- The `project` scope (write). The `read:project` scope is not sufficient.
- Permission to edit issues in `m2ms/fragalysis-frontend` (`public_repo`).
- Run the skill after the stack deployment to production.

## 7. Alternative: a security patch release

Use this skill to release backend security patches (for example, Dependabot updates)
without a normal staging release.

### `release-security`

| Item                | Detail                                                                                                  |
|---------------------|---------------------------------------------------------------------------------------------------------|
| Purpose             | Release the backend `security` branch to production, then release the stack with only the new backend image. |
| Command             | `/release-security`                                                                                     |
| Input               | None. The skill does not use a Release ticket.                                                          |
| Confirmation points | Before the backend merge, and before the stack tag.                                                     |

**What the skill does**

- Makes sure that `security` is ahead of `production`, not behind it,
  and that the latest **build dev** run passed.
- Merges `security` into `production` with a merge commit.
- Publishes the backend release `Security patches YYYY.MM.N` and waits for the production build.
- Clones the stack, changes only `BE_IMAGE_TAG`, and merges the change through a pull request.
- Tags the stack. The frontend image does not change.
- Opens the `production` to `staging` back-merge pull request. You must review and merge it.
- Fast-forwards `security` to `production`. Deletes the stack clone.

**Requirements**

- `gh` with the `repo` and `workflow` scopes.
- Permission to merge into backend `production` and stack `master`,
  and to publish releases in both repositories.
- `git`, `bash` and `python3` (standard library only).
