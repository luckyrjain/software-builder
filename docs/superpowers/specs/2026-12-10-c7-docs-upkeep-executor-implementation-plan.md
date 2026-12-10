# Implementation plan: C7 docs upkeep executor

Inputs: [design revision 3](2026-12-10-c7-docs-upkeep-executor-design.md), [architecture review](2026-12-10-c7-docs-upkeep-executor-architecture-review.md), [change impact](2026-12-10-c7-docs-upkeep-executor-change-impact.md). Executor `loop-task-implementer`. Waves: C7a, then C7b (after C6 is on `main`), then C7c.

## Task C7a: path classifier

**Target paths**

- `skills/loop-task-implementer/scripts/classify_docs_paths.py` (new)
- `skills/loop-task-implementer/tests/test_classify_docs_paths.py` (new)
- the four C7 documents in `docs/superpowers/specs/`

**Acceptance criteria**

1. Command line, git environment and flags, range checks, per-commit checks, exit codes and the pure function are exactly as in the design's `Path classifier` section.
2. Rules 1 to 8, and the per-commit `D` allowance, with no rule weakened, added or reordered.
3. Standard library only. It never writes to the repository and runs no repository hook or configured external diff program.
4. Any input or git result it does not understand is a violation or exit 2, never exit 0.
5. Tests cover the design's `Testing` classifier bullet, using real temporary git repositories.
6. A Snyk code scan of the new files reports no new issue.

**Scope estimate:** under 600 changed lines excluding the documents.

**Excluded:** any workflow file, registry file, changelog or version change.

## Task C7b (planned, not yet authorised to start)

Review-package delivery, condition 12 and wiring tests per the design. Written in detail after #411 merges.

## Task C7c (planned)

The `docs-upkeep` skill, registry, routing, matrix, evals, ADR 0008 amendment and tracker rows per the design.
