# Change impact: C7 docs upkeep executor

Target: [design revision 3](2026-12-10-c7-docs-upkeep-executor-design.md) against `origin/main` at `c6b84311`. State: proposed. Coverage: `PARTIAL`: validators were read, not run, at analysis time.

## Impacted surfaces

| Pull request | Files | Consumers and risk |
|---|---|---|
| C7a | New `skills/loop-task-implementer/scripts/classify_docs_paths.py` and its test | No caller yet. Packaged with the skill. Low risk. |
| C7b | `workflow/orchestrator.md` §6, `workflow/reviewer.md`, wiring tests, skill version and changelog | Every Reviewer dispatch reads these. Open pull request #411 edits `reviewer.md`, and may also fix the same package list. High-contention. |
| C7c | New `skills/docs-upkeep/`, registry fragment, `skills.yaml` handoffs and artifact owners, matrix, routing table, evals, `make/core.mk`, ADR 0008 amendment, tracker rows, generated files | Registry validators and generated documents. |

## Unchanged

`scripts/validate_loop_lifecycle.py`, `reference/state-schema.yaml`, `backlog-runner`, every other skill's permissions.

## Required checks

`make generate-check`, `make lint` (known local baselines: `test_sb_wheel_smoke`, and dangling links under the git-ignored `cli/sb/_registry_snapshot/`), the new tests against real git repositories, a Snyk code scan of the new Python.

## Unknowns

Whether the final text of the review package after #411 already carries the base commit for all origin keys.
