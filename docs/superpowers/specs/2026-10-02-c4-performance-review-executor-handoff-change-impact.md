# Change Impact Report — C4: performance-review → executor handoff with a benchmark gate

**Coverage status: COMPLETE** (repository read available; target repo `luckyrjain/software-builder`, assessed
against `origin/main` at `406a5ad9`, which includes C1-C3 (#320-#322) and the follow-ups #328, #329, #330, #332)

## Assessment target

`docs/superpowers/specs/2026-10-02-c4-performance-review-executor-handoff-design.md` (revision 5, "Ready with
open questions"): the architecture review (Approved with conditions, 7 conditions), three full adversarial rounds
and a confirmation pass across Security Architect, SRE and Software Architect, each prototyping against real
pytest, git and Python 3.12. Artifact state: `proposed_state`.

## Criticality

**High: the highest in Epic C so far.** C1-C3 each added one pure classifier and one Blocking-standard condition.
C4 adds a runtime gate: code that exports repositories, builds environments, **executes untrusted pull-request
code** with the Reviewer's privileges, and decides whether a performance claim is satisfied; plus nine edits to
`orchestrator.md`, which every task passes through. Mitigations: everything is gated on
`specialist_inputs.performance_review_origin` or a `benchmark_gate` key, so no existing task type changes; the
completion rule requires a human; the threat model states what is **not** controlled in process.

## Delivery constraint: the executor's size hard stop (decided with the user)

`skills/loop-task-implementer/reference/state-schema.yaml` and `orchestrator.md` §3 set a per-task warning at
`20 files` or `800 changed lines` and a **hard stop at `40 files` or `1500 changed lines`**, and
`scripts/implementation_plan.py` rejects a plan above them. C4 as designed is roughly **5,000 changed lines**
across about 20 files. The user chose, on 2026-10-02, to **split C4 into six sequential PRs**, each under the hard
stop, rather than raise the limit or defer the measuring harness. The split follows dependency order and cohesion:

| PR | Content | Depends on | Estimated size |
|----|---------|------------|----------------|
| C4a | `benchmark_gate.py` core: `benchmark_symbol_from_location`, `validate_benchmark_command` (with the parity test), `validate_benchmark_gate`, `evaluate_paired_samples`, the inline escaper, and a CLI skeleton with `validate`; `test_benchmark_gate_core.py` | none | ~1,000 lines |
| C4b | `validate_benchmark_content` and the CLI `lint`; `test_benchmark_gate_lint.py` | C4a | ~800 lines |
| C4c | `export_tree`, `snapshot-venv`, the venv content check, `overlay_benchmark_file`, the protected-path diff and token tripwire, seal and tree hashing, `cleanup`; tests against real temporary git repositories | C4a | ~1,200 lines |
| C4d | `measure_paired`, the trace plugin, `compare`, `run-once`, the CLI; subprocess tests | C4a, C4b, C4c | ~1,300 lines |
| C4e | `classify_performance_finding.py` and its test; `performance-review-handoff.md`; the forward and reverse rows in `cross-skill-escalation.md`; regenerated `docs/README.md`; the `incident-rca-handoff.md` update | C4a | ~900 lines |
| C4f | Workflow wiring: `reviewer.md` (Benchmark gate subsection, condition 10, the two Lens A instructions, condition 9 extension), `builder.md`, `orchestrator.md` (nine locations), `orchestrator-lifecycle.md`, `reference/precedence.md` | C4a to C4e | ~600 lines |

C4a to C4e add scripts and documents that **nothing calls until C4f lands**. B7's remediation history (Finding 1:
a complete, well-tested `app_run.py` that no workflow file invoked) is the precedent for why that matters, so each
of those PRs states that it is part of the six-PR series with the wiring in C4f, and C4f's Reviewer lenses verify
that every script and subcommand is actually invoked by a named workflow step. Each PR gets the full cycle (Builder,
Lens A, Lens B, CI, the user's explicit "merge"), and each size estimate is a conservative upper bound the planner
must re-check against the real diff before dispatch.

## Change classes

- **New code** (3 files): `benchmark_gate.py` (large, built across C4a to C4d), `classify_performance_finding.py`,
  and the trace plugin, which the planner decides whether to embed as a module-level string in
  `benchmark_gate.py` (recommended: one packaged script, and the plugin directory is created at run time) or ship
  as its own file.
- **New tests** (about 6 files), mirroring the C1-C3 convention, plus real-subprocess, real-git and one real-pytest
  test.
- **New documentation** (1 file): `performance-review-handoff.md`.
- **Additive workflow edits** (6 files): `reviewer.md`, `builder.md`, `orchestrator.md`,
  `orchestrator-lifecycle.md`, `reference/precedence.md`, `incident-rca-handoff.md`; plus a row pair in
  `cross-skill-escalation.md` and the generated `docs/README.md` row.
- **No schema or registry change**: `state-schema.yaml`, `composition_contracts.yaml`, `skills.yaml`,
  `validate_loop_lifecycle.py` and `lifecycle-gate.md` are untouched.

## Impacted services / components

| Component | Impact | Evidence |
|---|---|---|
| `skills/loop-task-implementer` Orchestrator role | **Nine edits to `orchestrator.md`** (§3 wait bullet, a §3 ceiling sub-bullet, the Inputs paragraph, §4, §9 step 2 and the dimension enum, §10/§11 exception, §14 exception, §17, §19 `MISSING_DECISION` paragraph) | Quoted from `origin/main` in the design; the dimension enum at §19 line ~1151 is validated by nothing |
| `skills/loop-task-implementer` Reviewer role | Benchmark gate subsection, condition 10, two Lens A instructions, condition 9 extension | `reviewer.md` on `origin/main`: conditions 1-9 exist, 9 is C3's; #328 changed the Regression gate step 1 and the package's `Base commit` |
| `skills/loop-task-implementer` Builder role | A `### benchmark_gate handling` subsection under `## 4. Test` | `builder.md` structure confirmed |
| `workflow/orchestrator-lifecycle.md`, `reference/precedence.md` | One refresh-list line; one rank-2 statement | First ticket in the series to edit either file |
| `skills/performance-review` | Gains a documented downstream consumer; the skill is unmodified | Verdict strings, the eight H2 headings and the `Location` column verified |
| `docs/skill-framework/shared/cross-skill-escalation.md` | New row pair; none edited | Confirmed no `performance-review → loop-task-implementer` row |
| `docs/skill-framework/shared/incident-rca-handoff.md` | Every statement of condition 9's origin set | Stale-doc fix |
| `skills/backlog-runner` | Not integrated; it never passes `max_task_elapsed_minutes`, so a gated task reaching it would escalate at once (unreachable in practice) | `queue-policy.md` |

## Impacted contracts

- `implementation_task` (16 real fields): **no schema change**; `specialist_inputs` gains keys
  (`performance_review_origin`, `performance_review_ref`, `perf_finding_id`, `benchmark_gate`).
- `reviewer.md` finding schema: unchanged; condition 10 and the gate outcomes are content conventions with the
  literal prefix `"benchmark_gate: "`.
- Lens B's `review_evidence` envelope: the result projection rides in the existing `findings.question` bucket,
  serialized into the `evidence` string (verified against `reviewer-evidence.md` and `review_contract_runtime.py`).
- `needs_evidence_findings.dimension` (§19 YAML in `orchestrator.md`): gains the value `benchmark_gate`; nothing
  validates the enum (grepped scripts, tests and YAML).
- The review package's `Base commit` (since #328, the Orchestrator-computed change-identity `merge_base_sha`):
  consumed, not changed.

## Impacted data

None persisted beyond the existing review envelope. Dispatch-unique roots (exports, venvs) are temporary and removed
by `cleanup`.

## Impacted dependencies

Internal: `canonical_payload_digest` (`scripts/registry/assessment_target.py`, read-only call), `validate_task_target`
(merged, hardened by #332; loaded by sibling path), `skills/bug-diagnosis/tests/test_repro_command_validation.py`
(read by the parity test). External tooling at run time: `git` (`read-tree`, `checkout-index`, `cat-file`,
`merge-base`, `diff`), `pytest` and `python -m venv` on the Reviewer host. The repository's Python minimum is 3.12
(`pyproject.toml`), so `sys.monitoring`, `sys.stdlib_module_names` and `python -P` are all available.

## Impacted owners

Single repository, single maintainer; no new CODEOWNERS entry, consistent with every prior ticket.

## Required tests

1. **`test_benchmark_gate_core.py` (C4a)**: the **parity test** against the bug-diagnosis test module (patterns,
   flags and a behavioural corpus including B3's eight bypasses, `make deploy`, `npm run publish`, `pytest -p x`,
   `pytest -q -rA/benchmarks/test_bench_x.py`, a homoglyph command); layered command validation;
   `benchmark_symbol_from_location` on the 56-shape list; gate validation, bounds, defaults and the budget cap
   `(warmup + repeats + 3) × 2 × timeout ≤ 1800`; `evaluate_paired_samples` (exact 10% boundary with
   `Fraction(str(x))`, `str`/`Decimal`/`Fraction` parameters rejected, even-count medians, `need = {4:4, 6:5, 8:7}`,
   the short-circuit, `INVALID_INPUT`).
2. **`test_benchmark_gate_lint.py` (C4b)**: the coding-cookie bypass, `except*`, `with` + `type()`,
   `__builtins__`, `string.Formatter`, an autouse fixture, a lambda test, decorators, helper functions and constants
   allowed, `from __future__ import annotations`, relative imports rejected, `from hashlib import sha256` accepted,
   parse-failure inputs (null byte, 300-deep nesting), and the honest idioms the lint rejects.
3. **C4c tests**, against real temporary git repositories (with `GIT_AUTHOR_*`, `GIT_COMMITTER_*` and
   `-c init.defaultBranch` set): `export` (no `.git`; a `.gitattributes` with `export-ignore` and `export-subst`;
   writable until the seal), the seal and tree hash (an install then seal then pytest leaves the hash unchanged;
   the rehash matches), `snapshot-venv` and the `.pth` content check against **setuptools, hatchling, pdm-backend,
   flit-core and poetry-core** editable installs (accepted) and `pytest-cov`'s `a1_coverage.pth` (rejected), the
   overlay (symlink, `.git`, case, modified, present and absent at base), the protected-path diff
   (`conftest.py`, `sitecustomize*.py`, `usercustomize*.py`, `*.pth`, manifests and lockfiles, added or changed),
   the token tripwire, and `cleanup` (a sealed tree; a live pid refuses).
4. **C4d tests**: `measure_paired` through the `argv_builder` seam with `python -c` children, written like
   `test_app_run.py` (a 30-second child with a 1 to 2 second timeout, generous deadline-polled assertions, order
   asserted structurally and the seeded permutation asserted deterministic, no assertion on nanoseconds); the
   trace plugin (the `with`+`type()` attack built so an exception abandons the loop, the `try/except ImportError`
   attack, an honest fixed-count benchmark, the callback-scope exclusion with a batching fix, a missing or failed
   trace run); `HOST_BUSY_START`/`HOST_BUSY_END`; and **one** real-pytest test proving a digest printed with `-s` is
   read under `python -P --import-mode=importlib` and that head-added `pytest.py`/`hashlib.py` do not shadow.
5. **`test_classify_performance_finding.py` (C4e)**: the stems and the deliberate non-stems, NFKC `n²`, the
   import-failure path (the classifier copied alone into a temporary directory).
6. **Existing tests that must keep passing unmodified** (found by grep, all concerning text C4 edits):
   `test_app_run.py` asserts `builder.md` order `### \`regression_gate.command\` handling` < `\`app_run\` handling`
   < `## 5. Inspect the final diff` and inspects the `app_run` section's words, so the new `### benchmark_gate
   handling` subsection must sit **between** the regression-gate and `app_run` subsections or after `app_run` and
   before `## 5`, and must not contain the string "`app_run` handling" earlier;
   `test_lifecycle_wiring.py` requires specific tokens in `orchestrator-lifecycle.md` (`exit code \`0\``,
   `current head`, `review_generation`, …), so the one added line must not remove any; `test_budget_defaults.py`
   requires `orchestrator.md` to keep "never treated as unbounded", the `unlimited` opt-out, `--max-tokens` and
   `--max-minutes`, the token default figure and "180 minutes", so the ceiling edit must preserve them (the `< 770
   and not unlimited` rule respects the opt-out). No test pins the text of §9, §17, §19 or the B3 `630` bullet.
   `make generate-check`, `make validate-registry`, `make lint-loop-task-implementer` and
   `test_packaged_runtime_isolation.py` apply to every PR.
7. **Diff-review confirmation per PR** that `lifecycle-gate.md`, `validate_loop_lifecycle.py`, `state-schema.yaml`,
   `composition_contracts.yaml`, `skills.yaml` and `skills/backlog-runner/*` are untouched, and, for C4f, that every
   script and subcommand introduced in C4a to C4e is invoked by a named workflow step.

## Operational impacts

- **Reviewer cost**: a gated task adds a Lens B dispatch of up to 100 minutes and a ceiling recommendation of
  `≥ 770` minutes (the Orchestrator stops and asks if the resolved ceiling is lower), and `max_task_tokens` should be
  raised too.
- **Autonomy**: gated tasks are never merge-authorized autonomously and need a recorded human acceptance, so
  unattended runs end in `HUMAN_ACTION_REQUIRED` by design.
- **Reviewer host**: the gate needs `git`, `python -m venv`, a project installable editable, and a host that is not
  busy; on a busy shared host the usual outcome is `INCONCLUSIVE`.
- **Blocking-standard numbering**: condition 10 is next (the real maximum on `origin/main` is 9); an implementer
  re-checks at implementation time.
- **Settings**: `benchmark_gate.py` invocations may prompt on hosts using `.claude/settings.json`'s allow list; that
  user-owned file is not changed.

## Review triggers

**No design-time specialist report is required as a planning input**: the security surface has had three
dedicated Security Architect rounds with executed attack prototypes. **Implementation-time requirement, stated
rather than omitted**: for **C4c and C4d** (the code that exports, installs and executes untrusted code) Lens A must
execute the attack cases from the design against the built code, not only read it, and a Snyk code scan runs on the
new first-party Python (the user's standing instruction); a finding that the harness can be forged by a
process it executes is a **known, disclosed** limit (the design's Threat model), not a new defect, and is judged by
whether the code matches the disclosure.

## Unknowns / material unknowns

1. **Per-PR size**: each estimate is an upper bound from the design, not a measurement; the planner re-checks
   against the 800-line warning and 1,500-line hard stop before dispatch, and a PR that crosses the warning is
   split further rather than waved through.
2. **Dead-code intermediate state** across C4a to C4e (see the delivery constraint); verified only at C4f.
3. **Real-pytest behavior under a stripped environment on CI** (`LD_LIBRARY_PATH` dropped; the setup-python
   toolcache interpreter) is **unverified** and is checked on the first CI run of C4d.
4. **The 40-minute provisioning budget** (two exports, two venvs, two from-scratch installs) is plausible for
   pure-Python repositories and tight for compiled wheels, unvalidated.
5. **The noise model** behind the defaults is assumed; real per-run CV on a busy host may make `INCONCLUSIVE` the
   usual outcome.
6. **A hostile Builder controlling code executed under the harness** is not controlled in process (design Threat
   model); the real control is human acceptance of the benchmark and the fix.
7. **Completion enforcement** is Orchestrator text plus the existing counter plus no autonomous merge; the lifecycle
   validator is unchanged and sees only the counter.
8. **`SKILL.md`'s condensed Blocking-standard list** (conditions 1 to 5) is already stale for 6 to 9; pre-existing,
   disclosed as in C1-C3.
9. **Concurrent edits**: C4f edits `reviewer.md` and `orchestrator.md`, which other follow-ups (#328) changed
   recently; each Builder rebases on the current `origin/main` and re-reads the real text before editing.

## Evidence refs

- `docs/superpowers/specs/2026-10-02-c4-performance-review-executor-handoff-design.md` (revision 5) and
  `...-architecture-review.md`
- `origin/main` (`406a5ad9`): `skills/loop-task-implementer/reference/state-schema.yaml` (size limits),
  `skills/loop-task-implementer/workflow/{orchestrator,reviewer,builder,orchestrator-lifecycle}.md`,
  `skills/loop-task-implementer/scripts/{validate_task_target,classify_*,app_run,convention_capture}.py`,
  `skills/loop-task-implementer/tests/{test_app_run,test_lifecycle_wiring,test_budget_defaults}.py`,
  `scripts/implementation_plan.py` (hard-stop validation), `skills/performance-review/{SKILL.md,reference/report-format.md}`,
  `skills/bug-diagnosis/tests/test_repro_command_validation.py`, `docs/skill-framework/shared/cross-skill-escalation.md`,
  `scripts/registry/composition_contracts.yaml` (16 fields), `pyproject.toml` (Python 3.12)
- Merged follow-ups #328 (`Base commit` is the Orchestrator-computed merge-base), #329 (`regression_gate` must be
  `null` for C1-C3), #332 (hardened `validate_task_target`)
