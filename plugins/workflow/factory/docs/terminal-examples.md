# Terminal examples: run everything with `wfactory`

The [README](../README.md) drives the factory through the `/workflow-factory` skill. This page lists the same runs as plain `wfactory` commands, for when you work without the skill or from a script. `F` is the feature folder. The commands run from the project root. Install `wfactory` first (see the README, "Quick start"). Every flag is in [Options](options.md).

## 1. Full lifecycle from PRD to pull request

When starting from `prd.md` (or `source.md`), the factory takes the feature through the readiness check of the PRD, the spec, planning, unit implementations, integration, and pull request creation:

```bash
F=.specs/features/2026-10-27-export-orders      # contains prd.md

wfactory init $F                 # default autonomy: gated
wfactory run $F                  # readiness check, then spec stage -> stops at gate spec
                                 # (from source.md: stops first at gate readiness, to review prd.md)
wfactory approve $F spec         # after reviewing spec.md (and architecture.md)
wfactory run $F                  # plan stage                      -> stops at gate plan
wfactory approve $F plan         # after reviewing plan.md
wfactory run $F                  # unit execution, then integration -> stops at gate pr
wfactory approve $F pr
wfactory run $F                  # publishes branch and opens pull request
```

Each `run` prints the status table and a concluding line, for example:

```
result: gate — gate plan: review plan.md and approve it with `wfactory approve <folder> plan`
```

## 2. From an approved plan

When the folder already has an approved `plan.md` (generated via `/workflow-plan` or manually created with an AI), the factory skips earlier stages and begins directly at the units:

```bash
wfactory init $F --parallel 2
wfactory run $F
wfactory approve $F pr && wfactory run $F
```

## 3. Unattended execution (`--autonomy full`)

Runs without stopping at any gates through to the pull request (or stops at the integration branch when combined with `--no-pr`):

```bash
wfactory init $F --autonomy full          # runs unattended to the pull request
wfactory init $F --autonomy full --no-pr  # stops at the integration branch
```

## 4. Supervised execution (`--autonomy supervised`)

Stops for human review after each unit (or each parallel batch of units) in addition to `spec`, `plan`, and `pr` gates:

```bash
wfactory init $F --autonomy supervised
wfactory run $F
# After inspecting the unit's commit/branch, run again to continue:
wfactory run $F
```

## 5. On the local branch, without worktrees (`--in-place`)

Check out the branch you want the work on (or stay on the default branch: `init` then creates `feature/<folder>`), commit or stash your changes, and leave the checkout alone while it runs:

```bash
git switch my-feature-branch
wfactory init $F --in-place
wfactory run $F                  # one commit per unit on my-feature-branch; the PR goes from it
```

A unit only starts on a clean checkout; otherwise `run` stops with `attention` and lists the files. See [Isolation](options.md#isolation-worktrees-in-place-or-none).
