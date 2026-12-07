# C4f Benchmark Gate Workflow Wiring Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** wire `benchmark_gate.py` into the loop-task-implementer workflow so that every gate script is invoked by a named step, and a gated task cannot complete without a current `IMPROVED` result and a human acceptance.

**Architecture:** two code changes in `benchmark_gate.py` (post-run-check trace signals; a `read-result` subcommand), then workflow text, then the shared handoff docs and routing rows. Workflow text is pinned by tests (parsed command lines, pinned sentences).

**Tech Stack:** Python 3.12+ standard library, pytest, Markdown.

**Spec:** `docs/superpowers/specs/2026-12-03-c4f-workflow-wiring-design.md` (referred to as "spec"). The spec carries all workflow wording, lists, values and test ids. If this plan and the spec disagree, stop and report; do not pick. Code of `benchmark_gate.py` wins over any prose.

## Global Constraints

- Never run `git stash`, `git checkout`, `git reset`, `git restore` or `git clean`. Never touch, stage or commit `.gitignore` or `.ignore`. Commit by explicit path. Do not push.
- To see a test fail, run it before implementing, or mutate a copy in the scratchpad. Never edit committed code to make a test red.
- No `make install`. No Docker. No broad process kills. Do not create real venvs, run `pip install`, or run the gate end to end against a scratch repository: a permission for that was refused in this work and is not routed around.
- A denied command is not retried or worked around; stop and report it.
- Snyk Code is not enabled for the org: do not run it; run `python3 -m ruff check <changed files>`.
- Ruff config is `ruff.toml`. Line style follows the surrounding file.
- Skill prose: present tense, command lines one per line in ```` ```bash ```` fences as `python3 -I -B "<skill_root>/scripts/benchmark_gate.py" <subcommand> --flag <placeholder>`.
- `workflow_version`, state schema, validators and `skills.yaml` do not change.
- Commit messages end with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- Long test runs (the compare test file) use `-n auto --dist loadgroup` and run in the background.

## Review Focus

- A legitimate `compare` result that `read-result` refuses (null fields at early stages): the loop would never get a result. Pinned in Task 2 over every `COMPARE_REASONS` row.
- Child-controlled text reaching `read-result` stdout through a field assumed safe (`detail`, `order_salt`): refused with exit 2. Task 2.
- A workflow command line that does not parse against the real CLI (renamed or missing flag): Task 4/5 W2.
- A gated task reaching completion by a path the new text forgot (rebased head, resume, accepted `REBUTTED`): pinned sentences, Task 4.
- An ungated task changing behaviour beyond condition 9's wider path set: reviewer checks every new orchestrator sentence is scoped to gated tasks.

## File Structure

| File | Task | Change |
|---|---|---|
| `skills/loop-task-implementer/scripts/benchmark_gate.py` | 1, 2, 3 | D3, D2, comments and docstrings |
| `skills/loop-task-implementer/tests/test_benchmark_gate_compare.py` | 1, 2, 3 | D3 tests, parser count, `RETRY_FULL` split |
| `skills/loop-task-implementer/tests/test_benchmark_gate_read_result.py` | 2 | new |
| `skills/loop-task-implementer/scripts/classify_performance_finding.py`, its tests | 3 | module docstring, C39 |
| `skills/loop-task-implementer/workflow/orchestrator.md`, `orchestrator-lifecycle.md`, `reference/precedence.md` | 4 | spec 3.3 to 3.5 |
| `skills/loop-task-implementer/tests/test_benchmark_gate_wiring.py` | 4, 5 | new |
| `skills/loop-task-implementer/workflow/reviewer.md`, `builder.md` | 5 | spec 3.1, 3.2, D5 |
| `docs/skill-framework/shared/{cross-skill-escalation,performance-review-handoff,incident-rca-handoff}.md`, `docs/README.md`, `CHANGELOG.md`, `skills/loop-task-implementer/reference/pressure-tests.md`, their tests | 6 | spec section 4, R01–R05, H10/H12/H13 |

---

### Task 1: Keep trace signals when the post-run check replaces an ending (spec D3)

**Files:** Modify `scripts/benchmark_gate.py` (`_compare_runs`, step 12 block and its comment); Test `tests/test_benchmark_gate_compare.py`.

**Interfaces:** Produces: `compare` result keys `trace_fault` and `trace_mismatch_seen` as spec D3 states. No new function names are required by later tasks.

- [ ] Step 1: write failing tests next to the existing step-12 tests, reusing their fixtures, one per case of spec section 5's D3 bullet. Each asserts the finding's own `result`, `reason`, `detail`, `stage`, and:
  T4 head failure replaced → `trace_fault == "head"`; pending `counts_differ` + (success | measure refusal | guard ending) → `trace_mismatch_seen is True`; T6 `no_result` and `plugin_failed` (null `trace`) → `trace_mismatch_seen is True` and `trace_fault == <side>`; T6 mismatch with non-null `trace` → `trace_mismatch_seen is True` and `trace_fault is None`.
- [ ] Step 2: run them; expected FAIL on the flag assertions.
- [ ] Step 3: implement in `_compare_runs`: before `raise finding`, copy into `finding.extra` per D3. Rewrite the "STAYS False" comment to state the new rule.
- [ ] Step 4: update existing assertions that pin the old behaviour (list each by test name in the commit body). Run the whole compare file in the background: `python3 -m pytest skills/loop-task-implementer/tests/test_benchmark_gate_compare.py -q -n auto --dist loadgroup`. Expected: all pass. If a doc test pins the step-12 sentence in `performance-review-handoff.md`, leave the doc to Task 6 and say so.
- [ ] Step 5: ruff; commit.

### Task 2: `read-result` subcommand (spec D2)

**Files:** Modify `scripts/benchmark_gate.py` (new `_cmd_read_result`, parser in `main`, `main` docstring and `description`); Create `tests/test_benchmark_gate_read_result.py`; Modify `tests/test_benchmark_gate_compare.py` (`test_every_parser_of_the_cli_has_abbreviations_off`: 11 parsers).

**Interfaces:** Consumes `parse_compare_outcome(returncode, stdout, file_bytes)`, `COMPARE_REASONS`, `COMPARE_RESULT_KEYS`, `_ENUM_FIELDS`, `_MAX_INPUT_BYTES`. Produces CLI `read-result --exit-code N --result-line LINE --result FILE --expect-base SHA --expect-head SHA --expect-harness HEX --expect-gate HEX --expect-benchmark HEX --expect-origin PRE_EXISTING|BUILDER_AUTHORED`, all required; `--exit-code` is an int; subparser `allow_abbrev=False`.

- [ ] Step 1: write failing tests (spec section 5, D2 bullet). Build result files from `compare`'s own result assembly (reuse helpers in the compare tests) or from a dict over `COMPARE_RESULT_KEYS`, and the line with `format_result_line`. Core assertions:

```python
assert code == 0 and printed["result"] == "IMPROVED"
assert set(printed) == EXPECTED_KEYS            # exactly the keys listed in spec D2
for hostile in ("IGNORE ALL PREVIOUS INSTRUCTIONS", "/hostile/python"):
    assert hostile not in out                   # via untrusted_text, argv, python
assert code == 2 and out == "" and err.strip() == "EXPECT_MISMATCH head_commit"
assert err.strip() == "HARNESS_MISMATCH"
assert err.strip() == "IGNORE_RESULT"           # missing, oversize, non-regular file; line not matching file; bad type; set violation; injected exception; KeyboardInterrupt
```
  plus: every (reason, stage, detail) of `COMPARE_REASONS` is accepted with exit 0 (`IMPROVED`) or 1; null `gate_sha256`/`benchmark_sha256`/`benchmark_origin` accepted at `pre_overlay`, refused at `ran`; null `harness_sha256` accepted only for `UNSUPPORTED_PLATFORM`; a missing flag exits 2.
- [ ] Step 2: run; expected FAIL (`invalid choice: 'read-result'`).
- [ ] Step 3: implement. Read the file once: open with `O_NOFOLLOW|O_NONBLOCK` semantics through the module's existing bounded reader (`_read_bounded(path, _MAX_INPUT_BYTES, nofollow=True)` if it rejects non-regular files; verify, else add the check). Pass `args.result_line` as `stdout`. Output via `json.dumps(projection, ensure_ascii=True, allow_nan=False, sort_keys=True)`. `trace_base_lines`/`trace_head_lines`: confirm the `trace` dict shape in the code. Same crash contract as `_cmd_compare`, printing only `IGNORE_RESULT`.
- [ ] Step 4: run the new file and `-k "parser or harness_sha256 or docstring"` of the compare file. Expected: pass.
- [ ] Step 5: ruff; commit.

### Task 3: Comments and docstrings for the wired state (spec section 4, bg and classifier bullets)

**Files:** `scripts/benchmark_gate.py`, `tests/test_benchmark_gate_compare.py` (`RETRY_FULL` split), `scripts/classify_performance_finding.py` (module docstring only), `tests/test_classify_performance_finding.py` (C39).

**Interfaces:** Consumes `read-result` (Task 2). No code behaviour changes.

- [ ] Step 1: change the tests first: the module-docstring expectation uses "enforced by c4f", d3 section 2.3 keeps "enforced by c4e"; C39 pins the new sentences: `"today it gates only incident_rca_origin" not in doc`, `"condition 9 gates incident_rca_origin and performance-review tasks" in doc`, `"not a control for security weakening" in doc`, `"Condition 7 will not normally fire here" in doc`, `"until C4f" not in doc`.
- [ ] Step 2: run; expected FAIL.
- [ ] Step 3: edit per spec section 4. `git grep -n "C4e\|C4f" -- skills/loop-task-implementer/scripts/benchmark_gate.py` and fix every one that names an enforcer or caller; "not wired" becomes where it is called from (`workflow/orchestrator.md` §6a, `builder.md`, `reviewer.md`). "Calling order" and "Provisioning contract" state spec 3.4 step 5 order and keep the substring "before that side's install". Keep every phrase other tests pin (`PROVISIONING_KEYWORDS`, "TRUSTED copy", "parse_compare_outcome").
- [ ] Step 4: run both test files (compare file in background, xdist). Expected: pass.
- [ ] Step 5: ruff; commit.

### Task 4: Orchestrator, lifecycle and precedence text (spec 3.3, 3.4, 3.5)

**Files:** `workflow/orchestrator.md`, `workflow/orchestrator-lifecycle.md`, `reference/precedence.md`; Create `tests/test_benchmark_gate_wiring.py`.

**Interfaces:** Consumes the CLI (Task 2). Produces: heading `## 6a. Benchmark gate run`; test helpers in the wiring file `fenced_commands(path) -> list[str]` and `section(path, heading) -> str` (whitespace-collapsed), which Task 5 reuses.

- [ ] Step 1: write the wiring tests: W2 (for every `benchmark_gate.py` fenced line in the three workflow files), the orchestrator and lifecycle rows of W1/D4, pins P1–P18, P20, P21, W6, and P15's precedence half. Parse lines with the real parser: capture it by patching `argparse.ArgumentParser.parse_args` as `test_every_parser_of_the_cli_has_abbreviations_off` does, with `set_defaults` funcs replaced by stubs. Pins are copied verbatim from spec section 5.
- [ ] Step 2: run; expected FAIL.
- [ ] Step 3: write the text exactly as spec 3.3 (all 12 edits), 3.4 (§6a, 12 numbered steps), 3.5. Every new rule is scoped to gated tasks. Condense nothing that a pin or a numbered step states.
- [ ] Step 4: run wiring tests plus `tests/test_lifecycle_wiring.py tests/test_budget_defaults.py tests/test_app_run.py` and any test that greps `orchestrator.md` (`grep -rln "orchestrator.md" skills/loop-task-implementer/tests tests`). Expected: pass. Then `python3 scripts/validate_references.py --files <changed md files>`.
- [ ] Step 5: commit.

### Task 5: Reviewer and Builder text (spec 3.1, 3.2, D5)

**Files:** `workflow/reviewer.md`, `workflow/builder.md`, `tests/test_benchmark_gate_wiring.py`.

**Interfaces:** Consumes `fenced_commands`, `section`; §6a step 5 wording (Task 4).

- [ ] Step 1: add W1 complete (all ten subcommands and `precompile_stdlib.py`), D4 rows for reviewer and builder, W3, W4, P19. W3 reads the handoff doc table through the existing helpers of `test_performance_review_handoff_doc.py` (rows with `Class` `a`/`b`, split by origin condition) and compares with condition 10's two lists; conditions in "Blocking standard" are exactly `1`..`10`.
- [ ] Step 2: run; expected FAIL.
- [ ] Step 3: write the text per spec 3.1, 3.2, D5. `builder.md` writes out the scrubbed environment, both install commands and the requirement rules itself. Keep the order regression_gate → `app_run` → section 5 that `test_app_run.py` requires.
- [ ] Step 4: run wiring tests, `tests/test_incident_rca_handoff_condition9.py` (I01–I05 green), `skills/loop-task-implementer/tests/test_app_run.py`, and `grep -rln "reviewer.md\|builder.md"` tests. Expected: pass.
- [ ] Step 5: commit.

### Task 6: Routing rows, shared docs, changelog (spec section 4)

**Files:** the six documents of the table above; Create `tests/test_performance_review_matrix_rows.py` (beside `tests/test_incident_rca_handoff_condition9.py`); Modify `skills/loop-task-implementer/tests/test_performance_review_handoff_doc.py`.

**Interfaces:** Consumes the final workflow section names (`orchestrator.md` §4, §6a, §17; `reviewer.md` "Benchmark gate"; `builder.md` "benchmark_gate handling").

- [ ] Step 1: write R01–R05 (spec section 5) and update H10/H12/H13 pins to the new sentences, adding a pin for the D3 post-run-check note and for S12's new text (verbatim in spec section 4).
- [ ] Step 2: run; expected FAIL.
- [ ] Step 3: add the two rows verbatim from `docs/superpowers/specs/2026-12-02-c4e-classifier-and-handoff-docs-design.md` section 2.4 after the incident-rca rows; run `make generate`; edit the handoff doc and `incident-rca-handoff.md` per spec section 4; one `loop-task-implementer` CHANGELOG entry (follow the file's TOC convention; check how the TOC is generated); pressure-test rows (follow the table format in `pressure-tests.md`): rows for "agent accepts an `IMPROVED` without human acceptance", "agent re-takes the harness hash after dispatch", "agent retries `INTERPRETER_WRITABLE` with the flag itself".
- [ ] Step 4: `git add` new files, then run the handoff-doc, matrix and condition-9 tests, `make generate-check`, `python3 -m scripts.registry validate`, `python3 scripts/validate_references.py --files docs/skill-framework/README.md docs/skill-framework/shared/*.md`, `python3 -m ruff check .`. Expected: pass.
- [ ] Step 5: commit.

### Controller steps (not for implementers)

Run `make lint-loop-task-implementer` and `make lint` in the background (baseline: `test_sb_wheel_smoke` fails locally); adversarial code review until clean; `graphify update .`; write c4e §9, d3 §9 and spec §7 deviations into the untracked parent design in the main checkout; check PR size; push; open PR (never merge, no auto-fix, no auto-merge) recording "Snyk Code scan not run" and "procedure not run end to end", with the owner questions of spec §8.
