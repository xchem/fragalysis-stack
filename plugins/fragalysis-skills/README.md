# fragalysis-skills

Claude Code skills for the release and project-board work of the Fragalysis
(XChem) fragment-screening platform.

## Install

Add this repository as a plugin marketplace one time, then install the
plugin:

```
/plugin marketplace add xchem/fragalysis-stack
/plugin install fragalysis-skills@fragalysis
```

To get a new version, run `/plugin marketplace update fragalysis`.

## Skills

The [release skills guide](docs/release-skills-guide.md) shows how the
skills work together to release the Fragalysis stack.


| Skill                    | What it does                                                                                     |
|--------------------------|--------------------------------------------------------------------------------------------------|
| `check-release-coverage` | Find the approved board issues that are not a sub-issue of a Release ticket.                     |
| `check-release-ticket`   | Check that all the sub-issues of a Release ticket are in a releasable swimlane.                  |
| `finalise-release`       | Move the approved sub-issues of a Release ticket to "In production (Done)".                      |
| `release-security`       | Release the backend `security` branch to production, then the stack with the new backend image. |
| `release-staging`        | Release the `staging` branch of the backend or the frontend, and record the version on the Release ticket. |
| `release-the-stack`      | Release `fragalysis-stack` with the backend and frontend tags from a Release ticket.             |

## Agents

| Agent             | What it does                                              |
|-------------------|-----------------------------------------------------------|
| `release-checker` | Run the `check-release-ticket` check on a low-cost model. |

## Shared scripts

| Script                        | What it does                                                                                                  |
|-------------------------------|---------------------------------------------------------------------------------------------------------------|
| `scripts/next-release-tag.sh` | Calculate the next `YYYY.MM.N` release tag of a repository. `release-staging` and `release-security` use it. |

## Changes

When you change the plugin, increase `version` in **both**
`.claude-plugin/plugin.json` and the plugin entry in the repository's
`.claude-plugin/marketplace.json`. The two values must be the same.

## Tests

Some skills have Python tests in a `tests/` folder. Run them with `pytest`
from the repository root:

    pytest plugins/fragalysis-skills
