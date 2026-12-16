[![build main](https://github.com/xchem/fragalysis-stack/actions/workflows/build-main.yaml/badge.svg)](https://github.com/xchem/fragalysis-stack/actions/workflows/build-main.yaml)

![GitHub tag (latest SemVer pre-release)](https://img.shields.io/github/v/tag/xchem/fragalysis-stack)
[![License](http://img.shields.io/badge/license-Apache%202.0-blue.svg?style=flat)](https://github.com/xchem/fragalysis-stack/blob/master/LICENSE.txt)

# Fragalysis stack

Docker setup for building a Django, RDKit and Postgres stack with neo4j.

>   There is no application code in this repository, it is a repository where the
    stack application is *assembled* using environment variables that define the
    origin of the [Backend] and [Frontend] container images.

The stack is built and orchestrated using GitHub Actions and is deployed
to *staging* and *production* installations (**Namespaces** in a designated
Kubernetes cluster).

The build variables `DOCKERHUB_USERNAME` and `TRIGGER_AWX` must be defined
for orchestration to take place. Staging deployments take place on every downstream
build (frontend and backend) and tag, and production deployments take place on every tag.

You **MUST** make sure the Action variables that select the backend and frontend
container images are updated prior to every production release so the stack
uses the appropriate backend and frontend code. You will find these variables
in the `.github/workflows/build-main.yaml` action file: -

- `BE_IMAGE_TAG`
- `FE_IMAGE_TAG`

[More information on pushing to production](README.md#pushing-a-release-to-production)

## Local development

A docker-compose file provides a convenient way of launching the stack locally.
The suitability of the various docker-compose files is the responsibility of
the developer.

Check the compose file, adjust accordingly, then: -

    docker-compose up -d

>   Containers in the docker-compose generally store persistent data in
    the `./data` directory of this repository. These directories
    are created automatically if they do not exist.

When you're done you can tear everything down with: -

    docker-compose down

## Pushing a release to production

1. Create new releases for the [Frontend] and [Backend].

    * [Create a new release for the frontend](https://github.com/xchem/fragalysis-frontend/releases/new)
        * Create a new tag with the format: `YYYY.MM.#` where:
            * `YYYY` is the current year
            * `MM` is the current month
            * `#` is the patch number (positive integer)
        * Choose a target: `staging` or `production`
        * Title the release
        * Describe the release
    * [Create a new release for the backend](https://github.com/xchem/fragalysis-backend/releases/new)
        * Same as the frontend

 2. Update [build-main.yaml](.github/workflows/build-main.yaml) with the new tags
    * Change `FE_IMAGE_TAG` to the desired Frontend tag
    * Change `BE_IMAGE_TAG` to the desired Backend tag
    * Commit the changes to a new branch and start a pull request
    * Wait for review and approval
    * Wait for the [GitHub action](https://github.com/xchem/fragalysis-stack/actions) to complete (~10-20mins)

> N.B. you can get the current Frontend, Backend, and Stack tags from the bottom of the Fragalysis menu

3. Create a new release for [fragalysis-stack](https://github.com/xchem/fragalysis-stack/releases/new)
   * Use the same tag convention as for the Frontend and Backend.
   * Tags do not need to agree across the three repositories!

## Security builds

The security build lets users test security patches before we release them
to production (issue #139).

### The pipeline

1. In the [Backend] and the [Frontend], Dependabot sends dependency updates
   to the `security` branch. The `security` branch is a patch branch of `production`.
2. An auto-merge workflow merges the updates that fix an alert
   at or above a minimum severity.
3. Each day, the Backend and the Frontend build their `security` branch.
   Each build pushes a `security` image to Docker Hub.
4. Each day at 07:30 (UTC), the [build security](.github/workflows/build-security.yaml)
   workflow in this repository builds a stack from the two `security` images.
5. The workflow pushes the stack image with two tags: `security-YYYYMMDD`
   (the UTC date of the build) and `security`.
6. The workflow runs the **Security Fragalysis Stack** AWX Job Template
   on the developer AWX server. The job deploys the dated image to the
   `security-stack` Namespace of the developer cluster.
7. If the build has new patches, the workflow sends a message to Slack.

The workflow never deploys to staging or production.

### New patches

The workflow finds the `security` branch commit of each source image.
This is the newest commit on the branch before the image was created.
The workflow records the two commits as labels of the stack image: -

- `fragalysis-stack.security.backend-sha`
- `fragalysis-stack.security.frontend-sha`

Each build compares its commits with the labels of the previous `security` stack image.
If a commit is different, the build has new patches.
The Slack message lists the new commits of each repository.
If the previous image has no labels, the message lists the commits that are not in `production`.

The workflow builds and deploys the image every day, also when there are no new patches.

You can also start the workflow manually from the
[Actions](https://github.com/xchem/fragalysis-stack/actions/workflows/build-security.yaml) tab.
A second build on the same day replaces the image for that date.

### Configuration

The workflow needs these repository (or organisation) secrets: -

- `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`, to push the images
- `TRIGGER_SECURITY_AWX`, set to `yes`, to deploy the images
- `SLACK_NOTIFY_SECURITY_WEBHOOK`, a Slack [incoming webhook] URL,
  to send a message when the build has new patches

It also needs the repository environment `awx/fragalysis-security`,
with the secrets `AWX_HOST`, `AWX_USER` and `AWX_USER_PASSWORD`
for the developer AWX server.

### Releasing a tested security build

When users approve the security build, release the patches to production: -

1. Release the `security` branch of the [Backend] to production.
   Follow the "Security patches" section of the Backend README.
2. Do the same for the [Frontend], if its `security` branch has patches.
3. Release this repository as described in
   [Pushing a release to production](#pushing-a-release-to-production).
   Change only the image tags of the repositories that you released.

Steps 1 and 2 also merge the patches back into `staging` and update `security`
(see [Limitations](#limitations)).

### Limitations

**The schedule times are not guaranteed.**
GitHub can start a scheduled workflow some hours late.
Thus the backend and frontend builds (05:30 UTC) can start after the stack build (07:30 UTC).
The stack then uses the `security` images of the previous day.

**A merge to `security` does not start a build.**
The auto-merge uses the `GITHUB_TOKEN`, and its pushes do not start workflows.
A merged patch gets into a `security` image at the next daily build.
Thus a patch can take one or two days to get to the security stack.

**Some alerts never get a pull request to `security`.**
GitHub always sends a Dependabot *security* update to `staging`, the default branch.
Only a Dependabot *version* update goes to `security`.
A version update usually changes only a direct dependency.
Thus an alert for an indirect (transitive) dependency does not get a fix on `security`.
You must copy that fix from `staging` to `security` manually.

**The auto-merge cannot merge changes to workflow files.**
The `GITHUB_TOKEN` cannot change files in `.github/workflows/`.
If a GitHub Actions update fixes an alert, you must merge it manually.

**Steps 1 and 2 of the release are partly manual.**
After a production release, a person must open the back-merge pull request
and update `security` (see fragalysis-backend issue #1098).
The `release-security` skill does these steps for a security release.

---

## Claude Code skills

This repository is also a [Claude Code] plugin marketplace.
It holds the `fragalysis-skills` plugin, with skills for the release
and project-board work (for example `release-the-stack` and `check-release-ticket`).
To install it, run these commands in Claude Code:

    /plugin marketplace add xchem/fragalysis-stack
    /plugin install fragalysis-skills@fragalysis

See [plugins/fragalysis-skills/README.md](plugins/fragalysis-skills/README.md) for the list of skills.

[backend]: https://github.com/xchem/fragalysis-backend
[claude code]: https://code.claude.com
[frontend]: https://github.com/xchem/fragalysis-frontend
[incoming webhook]: https://api.slack.com/messaging/webhooks
