# C6 database/observability/resilience handoff — implementation plan

Input: [design revision 5](2026-12-09-c6-database-observability-resilience-handoff-design.md) (clean after five review rounds). Two stacked pull requests; each under 1,500 changed lines and 40 files. Executor for the build: subagent-driven (task-implementer, task-verifier, adversarial-code-reviewer).

## C6a — classifier and tests (this branch)

**Task C6a-1.** Add `skills/loop-task-implementer/scripts/classify_review_finding.py` and `skills/loop-task-implementer/tests/test_classify_review_finding.py`.

Target paths: those two files only (plus the spec and plan already in the branch).

Acceptance criteria:

1. Signature, eight axes, allowlists and exclusion tokens exactly as the design's Classifier section; pure, no I/O, never raises, fail-closed on every axis including `bool` for `row_ordinal` and any `str` `row_id` for resilience.
2. Module docstring states the caller-convention limits (axis 5 extraction, axis 7, axis 8) and that nothing in the workflow calls the function.
3. Tests: baseline qualifying case per allowlisted (skill, section, row_key); each axis flipped alone; every human-only section and dimension; every status value; control chars, non-ASCII, 300/301 characters; each exclusion stem and whole-token word (`slow` and `alternative` do not exclude, `alter` and `slo` do); squashed phrases; `row_id` of 64 and 65 characters, with a newline, `drop_table_users`; Query plans with and without `n+1`/`n1`/`nplusone`; non-`str` and `None` everywhere; real example rows of both report-format files for the non-qualifying cases.
4. `ruff check` clean on both files; tests pass.

Excluded: doc, matrix, reviewer.md, workflow wiring.

## C6b — doc, matrix, reviewer conditions (stacked on C6a, rebased onto main after C6a merges)

Tasks: shared doc `docs/skill-framework/shared/database-observability-resilience-handoff.md`; six matrix rows in `cross-skill-escalation.md` with the regenerated README block; `reviewer.md` condition 9 origin keys and condition 11; edits to `test_incident_rca_handoff_condition9.py`, `test_benchmark_gate_wiring.py::test_w3_...`, origin text in `incident-rca-handoff.md` and `performance-review-handoff.md` (pinned sentences kept); new `test_database_observability_resilience_handoff_doc.py` (allowlists equal the doc tables) and matrix-row test modelled on `test_performance_review_matrix_rows.py`; `skills/loop-task-implementer/CHANGELOG.md`; tracker row C6.

Acceptance: design sections Decisions D4/D5, Envelope, Disclosed residuals reproduced in the doc without weakening; make generate --check clean; packaging tests pass with new docs `git add`ed.
