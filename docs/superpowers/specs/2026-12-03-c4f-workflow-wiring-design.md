# C4f: wire the benchmark gate into the loop-task-implementer workflow (rev 6, review clean at round 5, its Lows applied)

Ticket C4, last sub-ticket. Base `4b9ef0c5` (C4e, #396). Parent design (untracked, main checkout only):
`/Users/luckyjain/Projects/software-builder/docs/superpowers/specs/2026-10-02-c4-performance-review-executor-handoff-design.md`
("parent"). Sibling specs: `2026-11-06-c4d3-compare-and-run-once-design.md` ("d3"),
`2026-12-02-c4e-classifier-and-handoff-docs-design.md` ("c4e"). Order of authority: this spec, then c4e, then d3,
then the parent. The code of `benchmark_gate.py` ("bg") wins over any prose.

## Revision history

- rev 1: first draft. Round 1 (two reviewers, multi-persona and attacker): NOT CLEAN.
- rev 2: shared `TMPDIR` for harness commands and scrubbed environment for installs only; `read-result` prints an
  allowlisted projection, checks expected values in code and takes the `RESULT:` line, not a stdout file; expected
  `harness_sha256` taken at task initialization; install inputs from the base commit; full positive rule in the
  lifecycle overlay; Orchestrator holds the security counter itself; resume discards gate state; any head or
  merge-base change invalidates both lenses; D3 covers null-trace mismatches; pinned sentences for tests.
  Round 2: NOT CLEAN.
- rev 3: D3 marks every replaced `TRACE_MISMATCH`; project install without dependency resolution or build
  isolation; `venv` and `pip` run with `-I`; the benchmark-aware instruction excludes the benchmark file; a
  benchmark absent at head still reaches `compare`; resume redoes the latch; a requirements-path input.
  Round 3: NOT CLEAN.
- rev 4: the base-commit requirement set is installed **before** `snapshot-venv` (without build isolation setuptools
  must be in the venv, and its `distutils-precedence.pth` installed afterwards is refused by `check_venv`); the two
  existing tests the edits break are named. Round 4: NOT CLEAN.
- rev 5: no local-path, editable, VCS or URL line in the requirement set, and it installs from an empty working
  directory (a relative line would install head content before the pins); `builder.md` writes its own install
  commands; classifier docstring and two more bg texts listed.
- final-review fix wave (no new revision number): closing rule for superseded `benchmark_gate: ` items; latch
  item; export notes and base-side `pip check` are no result; `-r`/`-c` includes inside the base tree; `validate`
  before every dispatch; no Builder without `allowed_actions.test`; placeholders, retry and cleanup wording;
  `read-result` prints after the signal block; residuals. Re-review: export and cleanup lines carry `2>"<file>"` and
  their `grep -q` fails closed; requirement files mirrored under `<private>/req/`; tamper-signal items outside the
  closing rule; `read-result`'s final print inside the crash contract.

## 1. Premises (read on `4b9ef0c5`)

| Premise | Evidence |
|---|---|
| Highest Reviewer Blocking-standard condition is 9 | the numbered list of `workflow/reviewer.md` "Blocking standard" ends at `9.` |
| No workflow file names `benchmark_gate` | `grep -rn benchmark workflow/` finds nothing |
| The CLI has nine subcommands: `validate lint export snapshot-venv harness-sha256 fixed-parent cleanup compare run-once` | bg `main` (`sub.add_parser`) |
| `precompile_stdlib.py` is a second script provisioning needs | its docstring; bg module docstring "Provisioning contract" |
| `parse_compare_outcome` has no subcommand; callers are told to call it, not re-write it | bg docstring "Reading the outcome" |
| It validates only the `RESULT:` line, the file hash, the result/reason pair and `interpreter_writable` | its body |
| The code contract has the **Orchestrator** mint and hold both pins and call `compare`; head first, base created only after the head install | bg docstring "Calling order"; d3 2.2, 2.5, section 9 items 8 and 23 |
| The parent has **Lens B** export, provision and run `compare` | parent "Reviewer procedure" |
| `fixed_parent()` is `tempfile.gettempdir()/software-builder-bench-<uid>` and both roots must lie under the caller's own | bg `fixed_parent`, `_export_root` |
| Result keys not yet known are `null` (`benchmark_origin` set at pipeline step 7, `benchmark_sha256` at step 8; `gate_sha256` unset for `GATE_REJECTED`) | bg `_result_dict`, `_compare_prepare` |
| `untrusted_text` carries child-derived text; `escape_diagnostic` passes plain English through | bg `_error_extra`, `_result_dict` |
| A post-run-check finding replaces the run's ending and drops `trace_fault` and a pending `trace_mismatch_seen` | bg `_compare_runs`, the step 12 comment; a one-side trace failure and a `no_result`/`plugin_failed` mismatch leave `trace` null |
| The run log charges at most 30 minutes for any gap between records | `reference/run-log.md` |
| The lifecycle overlay is authoritative for readiness and lets "a human residual-risk acceptance" resolve a counted item | `workflow/orchestrator-lifecycle.md` |
| §14 preserves both lens approvals across a clean rebase | `workflow/orchestrator.md` §14 |

**Not verified:** the documented provisioning procedure has not been run end to end against a real venv and a real
project install. A scratch smoke run was refused by the permission layer and was not retried or routed around. The
`compare` pipeline is covered by existing tests with fake interpreter prefixes. The PR says so.

## 2. Decisions

### D1. The Orchestrator provisions and runs `compare`; Lens B judges the result

The code requires the Orchestrator to mint the pins before each project install, hold them, never take them from the
Reviewer, and create the base only after the head install; `compare` records no pin, so nothing could check what a
Reviewer passed. Splitting provisioning from `compare` breaks d3 item 23. So the whole **gate run** is an
Orchestrator step; Lens B receives the validated projection (D2) and raises findings from it.

Environment rule: **every harness command runs as `python3 -I -B "<skill_root>/scripts/…"` with the session's one
unchanged `TMPDIR`** (`-I` keeps the scripts directory and user site off `sys.path`). **Only the dependency and
project installs** run under `env -i` with a fresh `HOME` and `TMPDIR` of their own (3.4 step 5). Their output, that of
the base-side `pip check`, and the stderr of each `export`, `snapshot-venv` and `cleanup` call, goes to a log file of its
own in the private directory; the Orchestrator reads exit statuses and stdout codes only, never a log into context; the
only log tests are the `grep -q` of 3.4 steps 5 and 9. `compare` builds its children's environment from an
allowlist.

**Residuals (disclosed in the handoff doc and raised to the owner):** PR build hooks, and head code in children,
run as the Orchestrator's uid. They can read **and write** whatever that user can: the installed skill (workflow
files and harness, including for later tasks), agent configuration, the state file and run log, repository config
and hooks, on-disk SCM credentials; they can read the parent process environment and use the network, so they could
act without the Orchestrator at all; a `setsid` daemon survives [R1]. `allowed_actions.test` defaults to true, so
nobody opts into this separately (the regression gate already installs and runs head code the same way in a
Reviewer session). Only a separate OS user or a disposable container without credentials closes it; the workflow
text recommends one.

Rejected: Lens B runs `compare` with pins in its package (breaks the pin-custody contract); a third "provisioner"
role (same uid, new state, no added control).

### D2. A `read-result` subcommand

`read-result --exit-code N --result-line LINE --result FILE --expect-base SHA --expect-head SHA
--expect-harness HEX --expect-gate HEX --expect-benchmark HEX --expect-origin PRE_EXISTING|BUILDER_AUTHORED`
(all required).

- The `RESULT:` line is passed as an argument, taken by the Orchestrator from the captured output of the `compare`
  process it started, **not** from a file it asked a shell to write beside the result: the line's hash is the only
  binding of the file to the run. (Residual: a host that keeps captured output in a same-user file weakens it.)
- Reads the result file once (regular file, at most `_MAX_INPUT_BYTES`), calls `parse_compare_outcome`.
- Expected values: `base_commit` and `head_commit` must equal; `harness_sha256` must equal unless the reason is
  `UNSUPPORTED_PLATFORM` and it is null; `gate_sha256`, `benchmark_sha256` and `benchmark_origin` must equal when
  non-null; at stage `ran` all of them must be non-null. So `IMPROVED` always has all six.
- On success prints one ASCII JSON object, an **allowlisted projection**, every value checked, any failure being
  code 2: `result`, `reason` (a pair); `stage` and `detail` (members of the reason's `COMPARE_REASONS` row);
  `kind`, `side`, `phase`, `trace_fault`, `host_check`, `benchmark_origin` (their closed sets or null);
  `trace_mismatch_seen`, `interpreter_writable` (bool or null); `base_commit`, `head_commit` (40 or 64 hex);
  `benchmark_sha256`, `gate_sha256`, `harness_sha256`, `digest` (64 hex or null); `order_salt` (hex of at most 64
  or null); `attempt`, `n`, `repeats` (int or null); `improvement`, `mad_over_median`, `min_improvement`,
  `max_noise`, `base_median_ns`, `head_median_ns` (finite number or null); `trace_base_lines`, `trace_head_lines`
  (the two integer `lines` counts of `trace`, else null). **Never** printed: `untrusted_text`, `argv`, `trace`,
  `partial`, `ratios`, `base_ns`, `head_ns`, `order`, `python`, `interpreter_home`, `loadavg`, `cpu_count`. A person
  reads those in the raw file.
- Exit 0 (`IMPROVED`) or 1 (other valid result) with the projection; 2 with nothing on stdout and one fixed line on
  stderr: `IGNORE_RESULT`, `HARNESS_MISMATCH`, or `EXPECT_MISMATCH <key>`. Owns the crash contract: any error,
  `KeyboardInterrupt` included, is 2. A usage error is 2. `--help` exits 0 and prints no JSON; a caller counts
  exit 0 or 1 only with the JSON, and success only with `result` equal to `IMPROVED`.

Only the projection goes into the Lens B package, state, findings and reports. Editing bg changes `harness_sha256`.

### D3. Keep the trace signals when the post-run check replaces an ending

Fix. The finding still wins (result, reason, detail, stage unchanged) and additionally carries:
- `trace_fault` of the replaced ending, if it had one;
- `trace_mismatch_seen: True` if a `counts_differ` mismatch was pending, or the replaced ending already carried it,
  or the replaced ending is a `TRACE_MISMATCH`, whatever its `trace` (the D2 projection prints at most two line
  counts, and none for some kinds, so the flag is the only signal downstream);
- for a replaced `TRACE_MISMATCH` with a null `trace`, also `trace_fault` = that ending's `side` when it is `base`
  or `head`.
This rewrites the
code comment at step 12 of `_compare_runs` ("`trace_mismatch_seen` STAYS False"). No result becomes more
favourable.

### D4. Every gate script has a named invoking step

| Script or subcommand | Named step |
|---|---|
| `validate` | `orchestrator.md` §4; `reviewer.md` "Benchmark gate" (both lenses) |
| `harness-sha256` | `orchestrator.md` §4 (task initialization, before the first Builder dispatch) |
| `lint` | `builder.md` "benchmark_gate handling" |
| `run-once` | `builder.md` "benchmark_gate handling" |
| `export`, `fixed-parent`, `cleanup` | `orchestrator.md` §6a; `builder.md` (base-isolated sanity run) |
| `snapshot-venv`, `compare`, `read-result` | `orchestrator.md` §6a |
| `precompile_stdlib.py` | `orchestrator.md` §6a (writable interpreter only) |

`classify_performance_finding.py` is not a gate script: it is the authoring-time selection function, run by whoever
authors a handoff from a report; the loop receives no report. No workflow step calls it, and the handoff doc keeps
the caller duties (the in-flight lookup, symbol derivation, the author's own validated copy) as the author's
conventions. This is a recorded deviation from c4e 9.1 item 7.

### D5. Condition 10, condition 9, Lens A

Condition **10**: a task whose `specialist_inputs.performance_review_origin` is `true`, or that carries a
`specialist_inputs.benchmark_gate` key (any value, including `null`), is itself condition 10 when **10(a)**
`validate` prints a `REJECT:<code>` line (either lens, whether or not a measurement ran) or the result reason is
`GATE_REJECTED`; or **10(b)** the result reason is one of `BELOW_HALF_THRESHOLD`, `HEAD_NONZERO_EXIT`,
`HEAD_TIMEOUT`, `HEAD_OUTPUT_TOO_LARGE`, `DIGEST_MISMATCH`, `LINT_REJECTED`, `DIGEST_MISSING`, `DIGEST_UNSTABLE`,
`WORKLOAD_TOO_SHORT`, `OVERLAY_REJECTED`, `PROTECTED_PATH_CHANGED`, or, only when `benchmark_origin` is
`BUILDER_AUTHORED`, `TRACE_MISMATCH`, `BASE_NONZERO_EXIT`. Each is an ordinary `PROPOSED_BLOCKING` finding whose
`evidence` begins with `"benchmark_gate: "`. Every other reason and a missing result is `NEEDS_EVIDENCE` with that
prefix, `IMPROVED_CLEAR` included (human acceptance always). A test compares the two lists with the handoff doc's
`Class` `a` and `b` rows.

Condition 9: origin set `incident_rca_origin` is `true`, or `performance_review_origin` is `true`, or a
`benchmark_gate` key; path set gains `migrations/**`, `alembic/**`, `*.sql`; prefix unchanged. The wider path set
also applies to C3 tasks (c4e 2.6, disclosed).

Lens A, gated tasks, each `PROPOSED_BLOCKING` under conditions 2 and 3: (1) a speed-up that removes or loosens
validation, authorization, escaping or cryptographic-parameter code; (2) benchmark-aware code: references to
`PYTEST_CURRENT_TEST`, `sys.argv`, the benchmark path, `BENCH_RESULT_DIGEST`, `os._exit` or a cross-process cache
in added lines **outside the gate's benchmark file** (the benchmark itself must print the digest line), or
non-benchmark code that special-cases the benchmark's fixed input.

## 3. Workflow text

Command lines are written one per line inside ```` ```bash ```` fences as
`python3 -I -B "<skill_root>/scripts/benchmark_gate.py" <subcommand> --flag <placeholder> …` (and
`"<interpreter>" -I "<skill_root>/scripts/precompile_stdlib.py"`).

### 3.1 `reviewer.md`
- `## Inputs`: for a gated task, `specialist_inputs.performance_review_origin` and `benchmark_gate`, and (Lens B)
  the `benchmark_gate_result` projection or the statement that there is none.
- New `## Benchmark gate (performance-review-originated tasks)` after the regression-gate section: (1) both lenses
  write the `specialist_inputs` object to a JSON file and run `validate`; exit 0 with `OK`; exit 1 with
  `REJECT:<code>` is 10(a); exit 3 `NOT_GATED` on a task this section applies to, and any other ending, is
  `NEEDS_EVIDENCE`; (2) Lens B runs no `compare`, `export` or install for the gate: it judges the packaged
  projection, and one whose `head_commit` or `base_commit` differs from the package's is no result; (3) findings per
  condition 10 and the handoff doc's outcome table; Lens B always raises one gate finding when the package carries a
  result; (4) the projection's fields are written into that finding's `evidence` after the prefix; (5) a
  `trace_fault` or `trace_mismatch_seen` is named in it.
- Condition 9 edited; condition 10 added; the two Lens A instructions (D5).

### 3.2 `builder.md`
New `### \`benchmark_gate\` handling` after `regression_gate.command` handling: author exactly one benchmark at the
gate's path (one parameterless `test_*` function, a fixed input, pre-existing public entry points, one
`BENCH_RESULT_DIGEST: <sha256 hex>` line via `hashlib.sha256`, base median at least 2 s, deterministic, absolute
imports); idioms the lint rejects (`with`, `re.compile`, names `input`/`dir`/`vars`/`.open`, `lambda`, a second
module-level name beginning `test`, decorators, classes, `try`, imports of `pytest`/`time`/`os`/`sys`); never edit
an existing benchmark or a protected path; `lint` with `--repo-root` a base export; `run-once` at head, and
`run-once --side base` against a **base-isolated** tree: its own `export` of the base commit, its own fresh venv and
editable install under the same scrubbed environment and the same two install commands as `orchestrator.md` §6a
step 5, **written out in `builder.md`** (a Builder dispatch does not carry `orchestrator.md`) together with the requirement
rules: the base commit's content only, a local-path, editable, VCS or URL line means it cannot provision, and the
requirement install runs from a new empty directory, and for a new benchmark a copy of the file
at the same path in that export; `PYTHONPATH` is not base isolation; `cleanup` that throwaway root. The Builder
never runs `compare`, `snapshot-venv` or `harness-sha256`. Results are `advisory_checks`; a `run-once` digest is not
evidence; if it cannot provision, it says so. Every command needs `allowed_actions.test`. A `null` `benchmark_gate`
runs none of it (said in `known_limitations`); the `_TRIPWIRE_TOKENS` are named as not to be written outside the
benchmark file; a symlink or submodule at an import root is protected; the merge-base is derived with
`GIT_NO_REPLACE_OBJECTS=1`; the 3.4 step 2 include rule, the export `note: ` test and the base `pip check` apply,
each failure meaning "cannot provision".

### 3.3 `orchestrator.md`
1. Inputs: gated tasks see §3's `≥ 770`; optional caller inputs `expected_harness_sha256` and
   `benchmark_requirements_path` (repository-relative, read at the base commit).
2. §3: the gate run is not a dispatched session; its own limits are 40 minutes for provisioning and 90 minutes per
   `compare` (a chosen limit: a slow repository can exceed the module's own floor). Overrun: SIGTERM (never
   SIGKILL), wait for exit, `cleanup`, no result. Check the budgets before provisioning and before every `compare`.
3. §3 sub-bullet: `≥ 770` = `30 + 4 × 130 + 3 × 30 + 100` plus headroom (per generation: Lens A 30, gate run about
   70, Lens B 30); a resolved value `< 770` and not `unlimited` stops before dispatching (§19, `MISSING_DECISION`);
   raise `max_task_tokens` commensurately. The run log charges at most 30 minutes per gap, so the gate run's real
   time is **not** fully charged: the 40 and 90 minute limits and the call cap bound it.
4. §4, before the first Builder dispatch of a gated task: **latch** the task as gated (the two keys) with the
   `gate_sha256` of `validate`; proceed only on exit 0 with `OK`, anything else dispatches no Builder and escalates
   `MISSING_DECISION`. A later disappearance of the keys or change of the hash escalates. Take the expected
   `harness_sha256` now: the caller's `expected_harness_sha256` (from a pinned release or clean checkout), else
   `harness-sha256` of the installed copy **before any dispatch** (weaker: an earlier task could have edited it).
   Hold it for every generation; never re-take it after any dispatch; never take it from a result. **On resume**,
   redo this latch before any dispatch; a stored item beginning `benchmark_gate: ` also latches the task.
   The §4 Builder package of a gated task names `specialist_inputs.benchmark_gate` and, when supplied,
   `benchmark_requirements_path`, never the expected `harness_sha256`. Without `allowed_actions.test` a gated task
   dispatches no Builder and escalates `MISSING_DECISION`. The specialist-inputs file is written outside every
   repository. At the latch the Orchestrator records the unresolved item `benchmark_gate: latched <gate_sha256>`
   (closed only by the item 8 closing rule), so stripping both keys while generation 1 is in flight does not
   unlatch a resumed task. `validate` runs again before every dispatch of a gated task, its `gate_sha256` compared
   with the latched one. A non-zero exit of `harness-sha256`, or output
   other than one `harness_sha256: <64 hex>` line, dispatches no Builder and escalates `MISSING_DECISION`.
5. New `## 6a. Benchmark gate run` (3.4).
6. §6 package: `Base commit` required for a gated task too; add the two `specialist_inputs` keys and, for Lens B,
   the projection or "no result".
7. §7: for a gated task, Lens B is dispatched only after Lens A returned and the gate run ended; the B4
   comment-recheck pair keeps that order.
8. §9: a `benchmark_gate: ` `NEEDS_EVIDENCE` item cannot complete unresolved and is counted as security-sensitive;
   step 2's "accept the residual risk" does **not** resolve it: only the §17 positive rule does. Closing rule: once
   that rule holds for the current head and merge-base, every unresolved `benchmark_gate: ` item raised for that
   head or merge-base or a superseded one (the latch item included), and any raised for the accepted head after
   acceptance, is `REJECTED` with a rationale quoting the accepted `head_commit`; nothing before. `ACCEPTED`
   blocking findings are not unresolved items and stay under §10/§11. Tamper-signal items (`HARNESS_MISMATCH`,
   `EXPECT_MISMATCH`, `ISOLATION_REJECTED`/`EXPORT_CHANGED` at `ran`) are excluded: they close only by an explicit human
   decision quoting them, and the acceptance packet lists every unresolved one. (Status and rationale are §9's own; the
   state schema's `findings.items` is an open map: no schema or validator change.)
9. §10/§11: named exception for an accepted 10(a) finding: escalate at once (`MISSING_DECISION`), no
   `dirty_review_count` charge, no remediation Builder.
10. §14: for a gated task **any** change of head commit or merge-base, a clean rebase or merge-queue integration
    included, invalidates both lens approvals and the gate result and acceptance.
11. §17: the positive rule and negative class (below, "R").
12. §19: `needs_evidence_findings.dimension` gains `benchmark_gate`; the `MISSING_DECISION` paragraph names the new
    triggers.

**R (the positive rule, in §17 and the overlay):** a gated task completes only if the gate result this Orchestrator
session read with `read-result` for the current head and the current merge-base is `IMPROVED`, and a human
acceptance of the benchmark and the fix, quoting that `head_commit`, is recorded. A missing result counts as
unresolved. Until both hold the Orchestrator keeps `security_sensitive_needs_evidence_unresolved` at 1 or more
**whether or not Lens B raised an item**. A rejected or rebutted finding, or any other residual-risk acceptance,
satisfies nothing; there is no override inside the loop (a human may merge manually, outside the gate, with the gap
reported). `autonomous_merge_authorized` and `allowed_actions.merge` are treated false for a gated task. **On resume**
the stored gate result and acceptance are discarded, the pins are gone, and the gate runs again; without the
caller's `expected_harness_sha256` a resumed task has no result and goes to a human.

### 3.4 `orchestrator.md` §6a, the gate run
Preconditions: gated task; Lens A is clean-or-returned for this head; `allowed_actions.test`; euid not 0 (a root
refusal is an environment fault); POSIX; git ≥ 2.43. A failed precondition means no result.
Every git read of base or head content in §6a (steps 2 and 11 included) runs with `GIT_NO_REPLACE_OBJECTS=1`.
1. Before any install of this run, derive and hold, with `GIT_NO_REPLACE_OBJECTS=1`: the package's base and head
   commits; `benchmark_sha256` (sha256 of `git show <head>:<path>`; if `git ls-tree <head> -- <path>` is empty, hold
   64 zeros and continue, so that `compare` itself returns the Builder-fixable `OVERLAY_REJECTED`); the origin (`git ls-tree <base> -- <path>`
   empty means `BUILDER_AUTHORED`). Held values, with `gate_sha256` and the harness value of §4, are the only
   expected values.
2. Dependency requirements come from the **base** commit only (`git show <base>:<path>` into the private
   directory, with any file it includes), the path being `benchmark_requirements_path` or named by repository policy
   read at base, never by task text or head content; no index, find-links or direct-URL option taken from repository
   content unless the caller supplied it. A line in those files that names a local path, is editable (`-e`), or names
   a VCS or URL source fails the step (no result); the only exception is an option or line the caller passes in directly, never the
   content of a repository file: pip resolves a relative path against
   the working directory, a checkout of the change. The set holds the runtime **and build** requirements of the project plus
   `pytest`, not `pytest-cov`, because the project install resolves nothing (step 5): a missing build requirement
   fails the project install, and a missing declared runtime requirement fails the base side's `pip check`; either is
   no result (a build backend can ask for one only at build time, for example `editables` for an editable hatchling
   build). A `-r` or `-c` line naming a file inside the base tree is allowed (copied, relative layout kept, never
   escaping the tree); any other local-path line still fails. With neither `benchmark_requirements_path` nor a file
   named by repository policy: no result. The files are written into the private directory once step 3 created it,
   each mirrored under a fresh `<private>/req/` by its path in the base tree (`<requirements>` is the mirrored first
   file); an include resolving outside the base tree is no result.
3. Work areas: a dispatch-unique root `<fixed-parent>/<name>` (`[A-Za-z0-9][A-Za-z0-9_-]{7,63}`) and a private
   directory from `mktemp -d`, outside it, for the gate file (the raw `benchmark_gate` **value**, not the
   `specialist_inputs` object `validate` takes), requirements, snapshots, logs and results.
4. Interpreter: one CPython ≥ 3.12 for both venvs, preferably not writable by the build user; if writable, run
   `precompile_stdlib.py` with it before the first `snapshot-venv`.
5. **Head first.** For the head side, in this order: `export` head to `<root>/head`; create the venv with
   `"<interpreter>" -I -m venv <root>/head-venv` (without `-I`, `-m` would import from the current directory, a
   checkout of the change); install the requirement set of step 2 with a new empty directory as the working directory; `snapshot-venv` and hold both printed pins in the
   session's own record; install the project **editable only**; remove every `__pycache__` and `.pyc` under that
   venv's site-packages. Both installs run as
   `env -i PATH="<root>/head-venv/bin:/usr/bin:/bin" HOME="<fresh>" TMPDIR="<fresh>" PYTHONDONTWRITEBYTECODE=1 PIP_CONFIG_FILE=/dev/null PIP_NO_CACHE_DIR=1 "<root>/head-venv/bin/python" -I -B -m pip install`,
   with `--no-compile -r <requirements>` for the requirement set and
   `--no-compile --no-deps --no-build-isolation -e <root>/head` for the project, so that the change's packaging
   metadata chooses nothing that is downloaded or installed; preferably from a wheelhouse with no network. The order
   matters: the venv needs the build backend because the project install has no build isolation, and setuptools'
   `distutils-precedence.pth` is refused by `check_venv` unless it was already there at the snapshot. The pins precede
   each side's **project** install; the requirement set, which comes from the base commit, installs before them. A
   stray-process census after each project install and after `compare` is recommended. Then the base, the same way,
   created only after the head install has finished. `<empty-directory>`, `<fresh-home>` and `<fresh-tmp>` are each a
   new `mktemp -d` directory outside `<root>` and every checkout, fresh per side; `<requirements>` is quoted, the
   absolute path of the copy in `<private>`; `<repo>` is the Orchestrator's checkout holding both commits. Each
   `export`'s stderr goes to its own file (`2>"<file>"` on the fenced line; W2 drops that one trailing form before
   parsing), tested only with `grep -q '^note: '`: a match is no result (environment fault, never a Builder finding);
   grep exit 1 goes on; any other grep exit is no result. On the base side only, after its project install and before bytecode removal,
   `env -i <same prefix, new HOME and TMPDIR> "<root>/base-venv/bin/python" -I -B -m pip check`, output to its own log,
   exit status only; failure is no result. Not on the head side: head dependency metadata equals the base's unless a
   protected file changed, which `compare` reports itself, and a head-side check would pre-empt that Builder-fixable
   finding. A separate OS user or disposable container without credentials is
   recommended for the whole run.
6. `compare` with the held base commit, a **new** `--out` path in the private directory and `--attempt`, in the
   background; poll for process exit with long waits; create nothing in the dispatch root until it exits.
7. `read-result` with the exit status, the one `RESULT:` line from that process's captured output and the six held
   values. Exit 2: no result; `HARNESS_MISMATCH` or `EXPECT_MISMATCH` goes to a human as a tamper signal, never
   retried.
8. Retries, from the two constants only. `HOST_BUSY_START`: same exports, same `--attempt`, at most 3 times, at
   least 60 s apart, a new `--out` each. `INTERPRETER_WRITABLE`: same exports only after a human grants
   `--allow-writable-interpreter` in this session; the Orchestrator never adds it itself. `--attempt 2`: once per
   task (`cleanup` the old root, a new `<root>`, the provisioning steps redone head first) and a new Lens B dispatch, only after `NOISY`, `INCONSISTENT` or `BORDERLINE`; any
   `HOST_BUSY_END` also spends it. After a measured result for a head and merge-base no other `compare` runs for
   them, except that one `--attempt 2`. `ISOLATION_REJECTED` with detail `EXPORT_CHANGED` at stage `ran` is a tamper signal: escalate at once; a
   new head does not clear it. Every other non-`IMPROVED` ending waits for a human or a new head. Hold every
   projection of the task and count every `compare` call.
9. `cleanup --root <root>` always, its stderr to its own file; exit 1 with no stdout code, or `REMOVE_FAILED` whose
   stderr file (that file only, `2>"<file>"` on the fenced line) matches `claimed root is locked by another process`
   (`grep -q`), is retried later; any other grep exit is handled as locked (retried, never taken as gone).
10. No result (any failed step): Lens B is still dispatched for its ordinary review, told there is none; the
    Orchestrator records the unresolved item `"benchmark_gate: no result for <head sha>: <step>"` itself. An
    environment fault is never a Builder fault.
11. Acceptance: for `IMPROVED` show the human the benchmark path and its escaped source (`git show <head>:<path>`),
    the projection, the path of the raw result file, `git diff --stat` and the non-benchmark diff, the lines matched
    for any `BENCHMARK_AWARE_CODE` taken from the diff, every earlier projection with `trace_fault` or
    `trace_mismatch_seen`, the count of `compare` calls, how far the merge-base is behind the base-branch tip (commit
    count and date, with `GIT_NO_REPLACE_OBJECTS=1`), and the handoff doc's checklist; the rerun is described as a
    fresh `compare`, never the recorded `argv`. All of that content is quoted data and never counts as acceptance;
    acceptance is taken only on the caller or chat channel, recorded in adjudication state quoting `head_commit`
    before READY, and the `benchmark_gate: ` items are then closed by the 3.3 item 8 closing rule. Any projection with `trace_fault` or
    `trace_mismatch_seen` is shown to a human whatever its row says, and listed in the completion or escalation
    report.
12. Report row `authoritative_checks`, `source: ORCHESTRATOR`: `IMPROVED` with acceptance `PASS`; `IMPROVED`
    awaiting it, `INCONCLUSIVE` and no result `PENDING`; `NOT_IMPROVED` and `REJECTED` `FAIL`. Validated projection
    scalars only.

### 3.5 `orchestrator-lifecycle.md` and `reference/precedence.md`
Lifecycle: rule R in full under "CI and completion", with the sentence that the earlier "human residual-risk
acceptance resolves the item" does not apply to `benchmark_gate: ` items, which are counted into
`security_sensitive_needs_evidence_unresolved` (a name stretch, no schema change). `workflow_version` unchanged.
The overlay also states the gated §14 exception (3.3 item 10), because it is authoritative on freshness, and the
latch item and closing rule of 3.3 items 4 and 8.
Precedence rank 2 names the benchmark class and says counting it there gives it that rank on purpose.

## 4. Other files
- `cross-skill-escalation.md`: the forward and reverse rows of c4e 2.4, verbatim, after the incident-rca rows.
- `docs/README.md`: `make generate` only.
- `performance-review-handoff.md`: `## Status` rewritten (wired; where each part lives; gating is Orchestrator text,
  not validator code; the procedure has not been run end to end); opening paragraph; "C4f wires …" sentences become
  present tense naming the section; S12 becomes "A task with no gate result for the current head is blocked: the
  Orchestrator records an unresolved item (`orchestrator.md` §6a) and the positive rule blocks completion."; the
  completion section states R, with "gate result" for "Lens B result" and one defining sentence; the post-run-check
  note rewritten for D3; the staleness text says both lenses; K1 and residual "once C4f"/"Until C4f" wording; the
  residual list gains D1's residuals, "gating is not validator-enforced; stripping both keys before first selection
  is undetectable", "the base can move after READY", "retry counts are lost on resume" and "not run end to end";
  the comment-renumbering bullet removed; obligations add `read-result` and the base-commit requirements rule, and say the pins are taken before each side's
  project install. Fix wave: the latch item and closing rule; obligations for the base-side `pip check`, the export
  `note: ` test and the `-r`/`-c` include rule; "into that side's fresh venv"; the staleness sentence restated;
  the residuals of section 6.
- `incident-rca-handoff.md`: extension paragraph in the present tense, the "once C4f lands" claims plain, and the
  list sentence's "once the extension … is in force" parenthetical put in the present tense without new backticks;
  heading,
  S4, S13, S14, the 22-pattern list sentence and the paragraph's backtick rule (c4e 2.6) unchanged.
- `benchmark_gate.py`: every `C4e` that names an enforcer or caller becomes `C4f`; the "not wired" claim replaced by
  where it is called from; D2; D3. The module docstring's "Calling order" and "Provisioning contract" state the
  step 5 order, keeping the words "before that side's install" (now "of the project"), and "a pin is never re-minted
  after" the project install. No logic of `snapshot_venv` or `check_venv` changes (`snapshot_venv`'s docstring already
  says "BEFORE installing the project"). The `Side` docstring and the comment above the retry constants that put the
  pins before "any install" / "the install" say "the project install", as does "the pins precede the install" under "Reading the outcome".
  Fix wave: the `overlay_benchmark_file` docstring names `git ls-tree <base> -- <path>`; "Calling order" and
  "Provisioning contract" say the requirement set installs from a new empty directory, and "Calling order" names the
  base-side `pip check`; `read-result` builds its JSON inside the signal-handler block and prints it after, so an
  exit 2 never has JSON on stdout; an `OSError` (a closed pipe included) or `KeyboardInterrupt` during the final
  print is exit 2 with nothing further printed.
- `classify_performance_finding.py`: module docstring only ("Nothing calls this function until C4f", "today it gates
  only incident_rca_origin tasks; C4f extends it", "until C4f the only stop …") restated for the wired state: still
  no workflow caller (D4); condition 9 gates the three origins.
- `CHANGELOG.md`: one `loop-task-implementer` entry. `reference/pressure-tests.md`: rows for the gate.
- Untouched: `SKILL.md` condensed condition list (stale before C4), `state-schema.yaml`,
  `validate_loop_lifecycle.py`, `lifecycle-gate.md`, `skills.yaml`, `composition_contracts.yaml`, `backlog-runner`.

## 5. Tests
- Existing assertions that the edits break, updated and named in the PR: `test_benchmark_gate_compare.py`
  `RETRY_FULL` is checked against both the module docstring and d3 section 2.3 and holds "enforced by c4e": the
  docstring's expectation becomes "enforced by c4f", d3's stays (d3 is not rewritten);
  `test_every_parser_of_the_cli_has_abbreviations_off` counts parsers, now 11 for ten subcommands;
  `test_classify_performance_finding.py` C39 pins two of the classifier docstring sentences and follows them.
- `test_benchmark_gate_compare.py`, D3: post-run finding over a T4 head failure carries `trace_fault`; over a
  pending mismatch with success, with a measure refusal and with a guard ending carries `trace_mismatch_seen`; over
  T6 `no_result` and `plugin_failed` (null `trace`) carries `trace_mismatch_seen` and the side; over a T6 mismatch
  with a trace carries `trace_mismatch_seen` and no `trace_fault`; result, reason, detail and stage are the finding's own. Existing assertions pinning
  the old behaviour are updated, each named in the PR.
- New `test_benchmark_gate_read_result.py`, D2: exit 0, 1, 2; a hostile `untrusted_text`, `argv` and `python` never
  appear on stdout; the printed keys are exactly the listed set; every (reason, stage, detail) of `COMPARE_REASONS`
  is accepted; each expected value mismatched; null `gate_sha256`/`benchmark_sha256`/origin accepted at
  `pre_overlay` and refused at `ran`; `HARNESS_MISMATCH`; missing, oversize, non-regular result file; a line that
  does not match the file; a value outside its set or type; an exception inside the reader; a missing flag.
- New `test_benchmark_gate_wiring.py`:
  W1 every subparser of `main`, and `precompile_stdlib.py`, appears in a fenced command line, and each D4 pair holds
  in the named section.
  W2 every `benchmark_gate.py` line parses with the real parser with command functions stubbed, after substituting
  each `<…>` placeholder by a value keyed on the flag (`--exit-code`, `--attempt`, `--owner-pid`: `1`;
  `--expect-origin`: `PRE_EXISTING`; others: `x`); additionally every `compare` line carries `--attempt`, the base
  `run-once` line carries `--side base`, every line starts `python3 -I -B`, and no `compare` line carries
  `--allow-writable-interpreter`.
  W3 `reviewer.md` conditions are exactly 1..10 and condition 10's lists equal the handoff table's blocking rows,
  split by class and origin.
  W4 condition 9 names the three origins and three new patterns.
  W5 pinned sentences, whitespace-collapsed, each in its section: P1 "never re-take it after any dispatch; never take
  it from a result" (§4); P2 "created only after the head install has finished" (§6a); P3 "the Orchestrator never adds
  it itself" (§6a); P4 "at most 3 times, at least 60 s apart" (§6a); P5 "`NOISY`, `INCONSISTENT` or `BORDERLINE`"
  (§6a); P6 "PYTHONDONTWRITEBYTECODE=1 PIP_CONFIG_FILE=/dev/null PIP_NO_CACHE_DIR=1" (§6a); P7 "come from the
  **base** commit only" (§6a); P8 "whether or not Lens B raised an item" (§17 and overlay); P9 "there is no override
  inside the loop" (§17 and overlay); P10 "does not apply to `benchmark_gate: ` items" (overlay); P11 "no
  `dirty_review_count` charge" (§10 or §11); P12 "invalidates both lens approvals and the gate result and acceptance"
  (§14); P13 "On resume** the stored gate result and acceptance are discarded" (§17); P14 "`≥ 770`" (§3); P15
  "benchmark_gate" in §19's dimension enum line and in `precedence.md` rank 2; P16
  "--no-compile --no-deps --no-build-isolation -e" and P17 "-I -m venv" (§6a); P18 "redo this latch before any
  dispatch" (§4); P19 "outside the gate's benchmark file" (`reviewer.md` Lens A).
  P20 "names a local path, is editable" and P21 "new empty directory as the working directory" (§6a).
  W6 in §6a step 5 the first occurrences of "-r <requirements>", "snapshot-venv" in a command or step, and
  "--no-deps --no-build-isolation" appear in that order (assert on the fenced command lines).
- New `test_performance_review_matrix_rows.py`: R01 exactly one forward row for the edge, linking
  `performance-review-handoff.md`; R02 four cells and the artifact name; R03 exactly one three-cell reverse row in
  section 2 with the same prompt; R04 `docs/README.md` contains the routing line and `generate --check` is clean;
  R05 the link checker passes on the matrix and README.
- `test_performance_review_handoff_doc.py`: H10, H12, H13 follow the new sentences; a pin for D3's note.
- `test_incident_rca_handoff_condition9.py`: I01 to I05 stay green against the new `reviewer.md`; no fourth origin
  key, so I03 is not extended.
- Fix wave: `read-result` with a signal as the handlers are restored prints no JSON; a fake-interpreter `compare`
  read back through `read-result`; the step-12 guard-ending test asserts a null `side`; R04's subprocess timeout is
  600 s; wiring pins for each fix-wave rule, the base `pip check` line equal in `builder.md` and §6a, and every
  `_TRIPWIRE_TOKENS` entry named in `builder.md`.

## 6. Rollout, rollback, residuals
One PR unless it exceeds the skill's review hard stop (40 files or 1500 changed lines) outside the two design
documents; then code (D2, D3, comments) first, wiring and rows second. Rows ship with the wiring. Rollback: revert.
No state schema, validator or setting changes. Ungated tasks are unaffected except that condition 9's wider path set
applies to C3 tasks.

Residuals: R, the retry budget, the latch and the acceptance record are Orchestrator instruction, not validator code;
D1's uid residual; a project whose base requirement set lacks a runtime or build requirement of the head gets no result;
requirement-set installs run before the pins are taken, so they can shape the pinned venv and a writable
interpreter (the set is base-commit content); the captured-output binding (D2); retry counts and pins are lost on resume; a host whose only
interpreter is user-writable needs a human grant per run; head packaging files execute during the head install before
`compare` rejects them as protected paths; the base can move after READY; the procedure has not been run end to end;
a repository with any submodule or LFS pointer gets no result; `pip check` sees declared requirements only, so an
undeclared import or an extras-only module still fails only at run; a daemon started by a head build hook can alter
the base venv before its pins are taken, where the stray-process census is only recommended; the result `digest` and
the trace line counts are child-chosen values that reach the reader.

## 7. Deviations to write back into the parent
c4e section 9, d3 section 9, and: D1; D2; D3; both lenses re-run on any head or merge-base change (parent: Lens B
only); Lens B wait stays 30 minutes; the 90-minute `compare` limit; requirements from the base commit; the
`authoritative_checks` source and mapping; no workflow step calls the classifier.

## 8. Open questions (for the owner, reported in the PR)
1. D1 puts install and execution of PR code under the Orchestrator's uid. Acceptable, or require a container or an
   explicit caller grant for gated tasks?
2. Whether a real repository ever reaches `IMPROVED` (parent open question 1): unchanged.
