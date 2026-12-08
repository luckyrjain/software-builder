# System Design Spec — C4: performance-review → executor handoff with a benchmark gate

**Readiness: Ready with open questions**

## Revision history

**Revision 1** (initial): a handoff plus a harness-timed benchmark gate extending B3's machinery.

Round 1 found the handoff half sound and the gate half not. **Revision 2** made the gate enforced (non-completable
outcomes), measured it as paired interleaved runs (simulation: sequential blocks gave 16% false `IMPROVED` under
load drift), narrowed the command to `pytest <one benchmark>`, added a result-digest check and an AST lint, kept
only wall-time-measurable areas, and added one `compare` command and condition 10.

Round 2 verified by running code that the new mechanism still had defects (the digest could never reach stdout
under pytest capture; a PEP 263 coding cookie defeated the lint; head-only `conftest.py`/`pytest.ini`/
`sitecustomize.py` decided the result; completion was a negative condition). **Revision 3** fixed those.

Round 3 (Security Architect, SRE, Software Architect, all prototyping against real pytest) found revision 3 close
but still over-claiming. Fixed in **revision 4** (this revision):

- **The instrument is not protected from a head-controlled process, and the design said it was** (Security
  Architect F1, verified by running five bypasses): a head-added root `pytest.py` or `hashlib.py` shadows the
  runner through `python -m`'s cwd entry; a reused Reviewer venv can carry a `.pth` that prints the base digest
  and exits (head run 78 ms against ~1000 ms); because base is a `git worktree` of the same repository a head fix
  can find it via `git worktree list` and slow the base tree (base 950 ms → 1550 ms, head 800 ms, equal digest);
  committed `.pyc` files are binary in the diff. **Fixed** by hardening and by saying so plainly: both sides are
  measured from **pristine exports** (`git archive`, no `.git` link, the base export read-only), both trees are
  hashed before and after the run, both virtualenvs are **fresh** and checked for stray `.pth`/startup files, the
  harness runs `python -P -m pytest --import-mode=importlib` with `PYTHONPYCACHEPREFIX` per side (the prototype
  returned the honest digest in all four shadowing cases), and the design now states that **a hostile Builder who
  controls code executed under the harness cannot be made measurable at all**; the controls resist accidental,
  lazy and moderately clever gaming, and the real defence is human review (below).
- **The AST lint is whack-a-mole and some claimed closures were false** (Security Architect F2, Software Architect,
  all verified): `except*` is not an `ast.Try`; `with Suppress():` built from `type()` pads the benchmark with no
  `Try` or `ClassDef` node (150 loops at base, 1 at head, equal digest, a 74% "win"); a bare `__builtins__` Name;
  `string.Formatter().get_field("0.__globals__", …)`; an autouse fixture in a helper reaching `request.config`;
  `test_zzz = lambda: print(...)` forging the digest and making "exactly one test" false. **Fixed** by tightening
  the cheap parts (ban `Try` and `TryStar`, `With`, `Lambda`, decorators, every dunder **Name and attribute**,
  `import pytest`, `string`, `time`; require exactly one module-level name beginning `test`) and by adding a
  control that does not depend on enumerating names: a harness-owned **line-event trace** of the benchmark file,
  taken in one untimed run per side, which must be identical on both sides (it caught the `with`+`type()` attack:
  309 events at base, 12 at head). The lint is declared a tripwire.
- **Every gated task now needs human acceptance; the autonomous path is removed** (Security Architect F3, F4,
  Software Architect): a benchmark-aware fix (keyed on `PYTEST_CURRENT_TEST`, a disk memo of the fixed input,
  printing the base digest then `os._exit(0)`) beats byte-equality and digest equality (head/base 0.40 to 0.64,
  equal digest); Lens B's JSON is unauthenticated and the human-requirement fields (`benchmark_origin`,
  `digest_checked`) were read from it. **Fixed**: `IMPROVED` is never self-completing; the Orchestrator derives
  origin, `benchmark_sha256`, `head_commit` and `base_commit` itself; the acceptance packet shows the benchmark
  source, the lint and trace output and the non-benchmark diff, with a checklist; Lens A gets an explicit
  benchmark-aware-code instruction and `compare` a token tripwire; gated tasks are never merged autonomously.
- **Statistics** (SRE F1/F2, reproduced): the fixed alternating order locks onto a period-4 disturbance and gives
  about 25% false `IMPROVED`; the clear-win short-circuit lets the false rate rise to 2 to 3% at 15 to 20% per-run
  CV; a real host at load average 17 to 24 measured MAD/median 11 to 18% for a no-op pytest process. **Fixed**:
  the balanced order is a **seeded random permutation** (seed from the two commits and the benchmark hash, so a
  human can reproduce it; 2.9% at `n=6`, 0.6% at `n=8` in the lock-in regime), `need` becomes `{4:4, 6:5, 8:6}`,
  new `HOST_BUSY` and `WORKLOAD_TOO_SHORT` reasons, and the Capacity claim is restated with its CV dependence.
- **Completion enforcement** (SRE F4, Software Architect): the validator enforces only accepted
  `PROPOSED_BLOCKING` findings; `orchestrator-lifecycle.md` (authoritative for READY/COMPLETE/merge) says nothing
  about the benchmark; a base-only change leaves the head SHA unchanged; §14 preserves approvals across a clean
  rebase; counting into the security counter silently gives rank 2 in `precedence.md`; `benchmark_gate_result`
  is not persisted. **Fixed** with the overlay line, a §14 exception, an explicit precedence statement, gated
  tasks never merge-authorized, and the result carried in an existing non-blocking finding of Lens B's
  `review_evidence` envelope (bound to `change_identity`, so the existing freshness code invalidates it).
- **Contract defects** (Software Architect D4, D5): `INVALID_INPUT` was mis-mapped to 10(a); no `reason → result`
  map; no `detail` field; partial-digest and same-dispatch-retry rules missing; `ORIGIN_MISSING` undefined; no
  exit-code contract; `benchmark_symbol_from_location` mishandled `app/orders.py::OrderService.list_orders`,
  `__init__`, `__main__`, non-`.py` files and had no length cap; the 4-character rule was both too strict and
  not protective. **Fixed**.
- **`compare` trust** (Software Architect, Security Architect): the Reviewer chose `base_commit` (a slip such as
  `origin/main~50` gives a false win) and transcribed the gate. **Fixed** in revision 4 by deriving the merge-base inside `compare`; **superseded in revision 5** now that #328 has made the review package's `Base commit` the Orchestrator-computed `merge_base_sha`: `compare` takes that value, validates it and its ancestry, and echoes it; both commits are 40 or 64 hex; `gate_sha256` is echoed.
- **Mechanics** (SRE F5/F6, Software Architect): `--ceiling` stop rule defined on the resolved value; token budget
  and polling cost; `cleanup` subcommand; `argv` in the JSON; atomic JSON write and pid-liveness polling; timer
  `cancel`/`join`; a test seam for the argv; `run-once` for the Builder's sanity runs; base-isolated import path
  for the Builder's base run; inline escaping; `MISSING_DECISION` paragraph in §19 extended; 10(a) escalation
  reason named.

Round 4 (one confirmation agent, all three lenses, prototyping again) found revision 4 closer but with two
regressions it introduced and several small defects. Fixed in **revision 5** (this revision):

- **Seal, install, hash and overlay contradicted each other** (verified by running installs): a read-only base
  export makes `pip install -e` fail (rc 1, both layouts); installing into a writable export adds `*.egg-info`
  files (4 to 8 files), so a hash taken at `export` time can never equal the hash at `compare` time and every
  legitimate run would end `ISOLATION_REJECTED`; the overlay cannot write into a sealed base. **Fixed** with one
  stated order: export (writable) → install → overlay → **seal and hash inside `compare`** → measure → rehash.
  `export` no longer returns a hash or takes `--read-only`; sealing after install and then running pytest left the
  hash unchanged.
- **The venv `.pth` filename allowlist rejected almost every non-setuptools project** (verified against
  setuptools, hatchling, pdm-backend, flit-core, poetry-core): hatchling and pdm write `_editable_impl_*.pth`,
  flit and poetry write `<pkg>.pth`, pytest-cov writes `a1_coverage.pth`. **Fixed** by a **content** check on a
  before/after snapshot of the venv's `.pth` and startup files taken around the project's own install.
- **`src/sitecustomize.py` ran at interpreter start through a src-layout editable install** (verified: it
  printed the base digest and exited in 0.01 s against ~0.5 s) and is neither in `sys.stdlib_module_names` nor
  in the protected-path list. **Fixed**: `sitecustomize*.py`, `usercustomize*.py` and `*.pth` are protected paths,
  and a missing `BENCH_TRACE_LINES` on either side is `TRACE_MISMATCH` (the trace plugin never loads in that
  attack).
- **The `n=8` statistics claim was false** (reproduced): `need = 6` at `n=8` gives 11.9% false `IMPROVED` in the
  period-4 lock-in regime, worse than `n=6` (2.4 to 2.9%); revision 3's `ceil(4n/5) = 7` was the stricter setting
  and the rev-4 rationale had it backwards. **Fixed**: `need = {4: 4, 6: 5, 8: 7}` (0.6% at `n=8`); `n=8` costs
  power (a 15% win at 5% CV: about 48% against 64% at `n=6`), so it is for hosts where a lower false-pass rate
  matters more than sensitivity. The permutation seed now includes an **attempt number**, so the one allowed
  re-measure does not replay the identical order.
- **The trace gave a false `TRACE_MISMATCH` on an honest win** (reproduced: 208 against 9 line events) when the
  benchmark file defines a callback that the library calls and a batching fix cuts the calls. **Fixed**: only
  line events in benchmark-file frames **whose caller is also a benchmark-file frame** (or pytest's call of the
  test) are counted; callbacks invoked by the code under test are excluded. Cost, disclosed: a branch on a
  callback is invisible to the trace.
- **Table gaps**: `HOST_BUSY`/`ISOLATION_REJECTED`/`UNSUPPORTED_PLATFORM` had a result of "REJECTED/INCONCLUSIVE"
  (not a function); `HOST_BUSY` at the end of a run includes the harness's own load and is permanently busy on a
  small host; trace-run timeout, non-zero exit and a missing line had no reason. **Fixed**: one result per
  reason, `HOST_BUSY_START` (same-dispatch retry) and `HOST_BUSY_END` (own-load-adjusted, skipped on hosts with
  two or fewer CPUs), and trace-run failures fold into `TRACE_MISMATCH` with a `detail`.
- **Where acceptance is recorded, and the carrier** (SRE, verified against `reviewer-evidence.md` and
  `review_contract_runtime.py`): `orchestrator-lifecycle.md` requires the decision in **official
  escalation/adjudication state** before the counter may reach 0, which happens at READY, before any completion
  report exists; the carrier for an adjudicated `NEEDS_EVIDENCE` finding is the existing **`findings.question`**
  bucket, whose entries are exactly `{id, category, summary, evidence}` non-empty strings, so the projection is
  serialized into the `evidence` string; and revision 4's claim that the freshness code invalidates the result on
  a head change is **false for a clean rebase** (`_identity_fresh` keeps evidence fresh when the normalized patch
  and merge-base are unchanged, which is §14's case). **Fixed**: acceptance is recorded in adjudication state at
  the head SHA before READY, the finding's post-acceptance disposition is stated, and staleness rests explicitly
  on the Orchestrator comparing the stored `head_commit` and `base_commit`. The existing "human residual-risk
  acceptance resolves the counter" path could clear a `NOISY` result; only the §17 positive rule (i) prevents
  that, and the design now says so.
- **Smaller**: exports use `git read-tree` plus `checkout-index` (not `git archive`, which honours
  `export-ignore` and `export-subst` and dropped a `benchmarks/` directory in a prototype), with submodules empty
  and LFS unresolved, disclosed; `cleanup` must `chmod u+w` before removal (a sealed tree raises
  `PermissionError`); `validate` prints `gate_sha256`; `benchmark_gate: null` with no origin flag is
  `GATE_MISSING`, not `NOT_GATED`; relative imports are rejected; the `hashlib.sha256` requirement accepts
  `from hashlib import sha256`; the protected-path rule says "added or changed"; the Builder is given the list of
  honest idioms the lint rejects.

**Revision 6** (write-back after the C4 sub-tickets shipped; 2026-12-07). The sub-ticket specs win where they
differ from this document, and this document is not otherwise re-edited. The full lists live in:

- `docs/superpowers/specs/2026-11-06-c4d3-compare-and-run-once-design.md` section 9 (deviations 1 to 25: harness
  behaviour, result fields, head-first provisioning with Orchestrator-held pins, retry keyed on
  `(reason, stage, detail)`, `DEST_REJECTED`, exit 2 with a file present, `benchmark_origin` from `git ls-tree`,
  and the rows retired below);
- `docs/superpowers/specs/2026-12-02-c4e-classifier-and-handoff-docs-design.md` section 9 (classifier verdict by
  equality, security stems, the 30-row outcome table with `Class` `a`/`b` for condition 10, and the C4f hand-over
  list 9.1);
- `docs/superpowers/specs/2026-12-03-c4f-workflow-wiring-design.md` sections 2, 3, 6 and 7.

Changes to this design that a reader of it must know:

- **Who runs the gate (C4f D1).** The Orchestrator, not Lens B, provisions both sides and runs `compare`, in a gate
  run that is not a dispatched session (`orchestrator.md` §6a); Lens B only judges a validated projection. Every
  harness command runs as `python3 -I -B "<skill_root>/scripts/..."` with one unchanged `TMPDIR`; installs run
  under `env -i` with a fresh `HOME` and `TMPDIR`.
- **Reading a result (C4f D2).** The Orchestrator reads a result only through the new `read-result` subcommand,
  which prints an allowlisted projection after checking it against values the Orchestrator holds itself.
- **Post-run check (C4f D3).** When the post-run check replaces a run's ending, `trace_fault` and a pending
  `trace_mismatch_seen` are kept, so a one-side trace-run failure still reaches a human.
- **Wiring (C4f D4, D5).** Every gate script is called from a named workflow step; the classifier is not a gate
  script and no workflow step calls it. `reviewer.md` gains condition 10 (10(a), 10(b)), and condition 9 also
  covers performance-review-originated tasks and `migrations/**`, `alembic/**`, `*.sql`.
- **Provisioning order.** Export head, `-I -m venv`, install the base commit's requirement set from a new empty
  directory, `snapshot-venv`, then the project install `--no-compile --no-deps --no-build-isolation -e`, then
  bytecode removal; the base side also runs `pip check` under the same scrub. Requirements come from the base
  commit only; a local-path, editable, VCS or URL line, an include escaping the base tree, or any export `note:`
  line is no result.
- **Freshness.** For a gated task any change of head commit or merge-base, a clean rebase or merge-queue
  integration included, invalidates both lens approvals and the gate result and acceptance (this document: Lens B
  only).
- **Limits.** The Lens B wait stays 30 minutes; the gate run has 40 minutes for provisioning and 90 minutes per
  `compare`; a gated task needs a resolved budget of at least 770 minutes.
- **Completion.** A gated task completes only on a `read-result` `IMPROVED` for the current head and merge-base
  plus a recorded human acceptance quoting that `head_commit`; there is no override inside the loop, and
  autonomous merge is treated as false. The latch is persisted as an unresolved `benchmark_gate: latched
  <gate_sha256>` item; superseded unresolved gate items close once the rule holds, except tamper signals, which
  close only by an explicit human decision.
- **Checks source.** The `authoritative_checks` source and its mapping follow the C4f spec.
- **Retired rows** (d3 deviation 25): "`compare` cannot see an editable install of head in the base venv" and
  "Dependency drift between the two installs: Not checked" (and open question 10's "is unchecked") are out of
  date; `check_venv` and `dependency_parity` now refuse those cases, with the residuals d3 lists.
- **Not run.** The provisioning procedure has not been run end to end against a real repository.

The fourth of eight Epic-C tickets and the first that adds a **runtime gate**. Its job is to **refuse to merge an
unmeasured performance claim and put a human in front of the evidence**, not to maximize autonomy. It is expected
that every gated task ends at a human accepting the benchmark and the fix.

## Components

| Component | Responsibility | Boundary / owns | Notes |
|-----------|-----------------|------------------|-------|
| New `cross-skill-escalation.md` row pair (forward 4-column, reverse 3-column) | Declares `performance-review → loop-task-implementer` for a qualifying finding with a benchmark gate | Documentation only | Confirmed no such row exists |
| New reference doc `docs/skill-framework/shared/performance-review-handoff.md` | Selection bar, function contracts, the 16-field mapping, gate parameters, acceptance packet, evidence location, disclosed residuals | Linked from the new rows | Fourth use of the convention |
| `classify_performance_finding(verdict, area, finding_text, benchmark_gate, reviewed_content_is_in_flight_task)` (new, real, tested) | Selection: closed verdict and area vocabularies, exclusion stems, gate validity, in-flight flag | `skills/loop-task-implementer/scripts/classify_performance_finding.py` | Hybrid of C2's closed-enum checks and C3's free-text exclusion |
| `benchmark_gate.py` (new, real, tested) | `benchmark_symbol_from_location`, `validate_benchmark_command`, `validate_benchmark_gate`, `validate_benchmark_content`, `export_tree`, `overlay_benchmark_file`, the measurement harness, `evaluate_paired_samples`, `compare`, `cleanup`, and a CLI (`validate`, `lint`, `export`, `run-once`, `compare`, `cleanup`) | `skills/loop-task-implementer/scripts/benchmark_gate.py` | The only place gate arithmetic, timing and linting live |
| Reviewer "Benchmark gate" subsection, **condition 10**, a Lens A instruction, condition 9 extension in `workflow/reviewer.md` | Lens-B-only measurement through `compare`; outcome mapping; prefix `"benchmark_gate: "` | `skills/loop-task-implementer/workflow/reviewer.md` | Export, venv provisioning and the `compare` invocation are Reviewer-applied instruction (B3's precedent); everything else is code |
| `### benchmark_gate handling` in `workflow/builder.md` | Builder authors one benchmark, lints it, sanity-runs it with `run-once`; does **not** run the paired measurement | Next to `regression_gate.command` handling | Advisory |
| `workflow/orchestrator.md` — **nine locations**, plus `orchestrator-lifecycle.md` and `reference/precedence.md` | See Capacity | Additive | Revision 1 named two |
| `docs/skill-framework/shared/incident-rca-handoff.md` | Update every statement of condition 9's origin set | Documentation | Stale-doc fix |

**Confirmed untouched**: `workflow/lifecycle-gate.md`, `scripts/validate_loop_lifecycle.py`,
`reference/state-schema.yaml`, `scripts/registry/composition_contracts.yaml`, `skills.yaml`,
`skills/backlog-runner/*`. **Touched, additively**: `reviewer.md`, `builder.md`, `orchestrator.md`,
`orchestrator-lifecycle.md`, `precedence.md`, `incident-rca-handoff.md`. The validator and schema stay untouched
because the new class is counted into the existing `security_sensitive_needs_evidence_unresolved` counter by
Orchestrator instruction, which makes the code gate only as strong as the Orchestrator's counting (disclosed), and
because gated tasks are never merge-authorized autonomously, so no merge depends on that counting alone.

**Gate representation**: `specialist_inputs.benchmark_gate`, not a 17th top-level field (B3 made
`regression_gate` top-level because `bug_diagnosis_report`, a canonical durable artifact, also carries
`repro_command`; `implementation_task` is the legacy `mode: external` envelope, C1-C3 keep origin markers in
`specialist_inputs`, and conditions 8 and 9 already read `specialist_inputs.*`). Nothing schema-validates the dict,
which is why `validate` is real code and why a gate without the origin flag is itself caught.

**Threat model, stated once (new)**: this gate resists **accidental, lazy and moderately clever** gaming and makes
honest wins measurable. It does **not** make a measurement trustworthy against a Builder whose code executes under
the harness with the Reviewer's privileges (at install time through build hooks, and at run time), because such
code can forge results in ways no in-process control can see. For that class the control is a human reading the
fix diff and the benchmark, which is why acceptance is mandatory.

## APIs

| Field / function | Contract | Consumer(s) | Notes |
|--------------------------|----------|-------------|-------|
| New forward row | `"A performance finding in a wall-time-measurable area has a Python benchmark gate (per classify_performance_finding — see [performance-review-handoff.md](performance-review-handoff.md))"` \| `performance-review → loop-task-implementer` \| `performance_review_report` (verdict, focus area, the row's `Location`, a report reference) \| `"Improve performance of {location} ({area}) — benchmark-gated, per performance-review"` | Whoever authors the handoff | Mirrors C1-C3 |
| New reverse row | `"performance-review's report has a Fail — regression risk finding in a wall-time-measurable area with a validated benchmark gate"` \| `loop-task-implementer receives the focus area, the Location, a report reference and the benchmark gate` \| same prompt template | Whoever authors the handoff | Skill-as-subject phrasing |
| `classify_performance_finding(verdict, area, finding_text, benchmark_gate, reviewed_content_is_in_flight_task)` | Pure, fail-closed. `QUALIFYING` only if **all five** hold. (1) `verdict` is exactly `"Fail — regression risk"` (literal U+2014), bare or as the rendered line via `^\*\*Verdict:\s*(.+?)\*\*$`; `Pass with findings` does not qualify. (2) `area` is exactly one of `{"Algorithmic complexity", "N+1", "DB behavior"}`; `Memory`, `Downstream fanout`, `Cache`, `Concurrency`, `Connection pools` do not. (3) `finding_text`, NFKC-normalized then required to be a `str`, ASCII, at most 1000 characters, control-character-free, not empty and not `"None found"`, and tokenized with `[a-z0-9]+` contains no token starting with an exclusion stem: infra/capacity `{autoscal, capacit, provision, hardware, terraform, helm, kube, k8s, ingress, dns, partition, shard, replica, vacuum, migrat, schema, pool}`, security-weakening `{auth, crypt, bcrypt, argon, kdf, sanitiz, permission, credential, password, secret, token, verif}`, whole tokens `{tls, ssl, cert, acl, rbac, csrf, jwt, oauth, saml}`, and, only for `DB behavior`, `{index, indice}`. `scal`, `index`, `instance` are not global stems. **Disclosed**: NFKC does not map the em dash, so many real findings are silently `NOT_QUALIFYING`. (4) `validate_benchmark_gate(benchmark_gate)` is accepted. (5) `reviewed_content_is_in_flight_task is False` (identity check). The sibling module is loaded with `importlib.util.spec_from_file_location` on `Path(__file__).with_name("benchmark_gate.py")` under a unique module name that is removed from `sys.modules` on a failed `exec_module`; any failure is `NOT_QUALIFYING`, and a test copies the classifier alone into a temp directory to cover it | Whoever authors the handoff | `finding_text` is classified, never copied. Verdict and area are caller-passed strings checked against closed vocabularies |
| `benchmark_symbol_from_location(location) -> str | None` | Computed once at handoff time and stored in the gate. Strip one surrounding backtick pair; strip a trailing `:\d+(:\d+)?`, `#L\d+` or a space-separated `L\d+`; strip a trailing `()`; if it contains `::` take the part after the last `::`, then **apply the last-dotted-component step to it** (`app/orders.py::OrderService.list_orders` → `list_orders`); else if it ends in `.py` it is a file-level Location and the symbol is the module stem; else the last dotted component. A Location naming any **other** file extension (`.ts`, `.js`, `.pyi`, `.PY`) → `None` (the gate is Python-only and the classifier now enforces it). The result must fullmatch `[A-Za-z_]\w*` (ASCII), be 3 to 64 characters, not be `__init__` or `__main__`, and not be in `{print, hashlib, sha256, main, data, sort, load, list, item, time, test, bench, run, get, set}` (names the lint's own required elements or trivial builtins would satisfy, replacing revision 3's 4-character rule, which excluded real symbols such as `fib`, `db`, `io`, `api`, `sql` yet admitted `main` and `data`); otherwise `None` → `NOT_QUALIFYING`. No `.strip()` (a trailing newline must fail `fullmatch`). Tests: the 56-shape list the Software Architect ran | Handoff author | |
| `validate_benchmark_command(command, benchmark_path) -> tuple[str | None, str]` | Layered, `(command, "OK")` or `(None, <code>)`. Layer 1: a **copy** of B3's `validate_repro_command` (`_REPRO_COMMAND_BASE`, `_DANGEROUS_PATH_MARKER`); a copy because `validate_repro_command` exists **only** in `skills/bug-diagnosis/tests/test_repro_command_validation.py` (verified: nothing under `scripts/` imports it) and packaging ships no sibling skill. Layer 2, strictly narrower, classifying any `-`-prefixed token as an option **before** comparing it to the path: first tokens `pytest` or `python3 -m pytest`; the only option tokens `-q` and `--no-header`; exactly one positional argument, byte-equal to `benchmark_path` or `benchmark_path::<identifier>` with `<identifier>` matching `[A-Za-z_][A-Za-z0-9_]*` (ASCII, because Layer 1's `\w` is Unicode); no `=`. `make` and `npm` are rejected. **Parity test**: loads the bug-diagnosis test module by path and asserts equal `.pattern`/`.flags` **and** identical Layer-1 results over a shared corpus (B3's eight bypasses and positives, `make deploy`, `npm run publish`, `pytest -p x`, `pytest -q -rA/benchmarks/test_bench_x.py`, a homoglyph command) | `validate_benchmark_gate` | The command string is the handoff record; the harness builds its own argv from the gate, so it is never executed as written |
| `validate_benchmark_gate(gate) -> tuple[dict | None, str]` | Lexical, no filesystem. `(normalized, "OK")` or `(None, <code>)`; codes `GATE_MISSING` (absent, `null`, or not a dict), `KEY_MISSING`, `KEY_UNKNOWN`, `COMMAND_REJECTED`, `PATH_REJECTED`, `SYMBOL_REJECTED`, `TYPE_REJECTED`, `BOUNDS_REJECTED`, `BUDGET_REJECTED`. Required: `command`, `benchmark_paths` (exactly one string), `benchmark_symbol`. The path: repo-relative, ASCII, at most 200 characters, ends in `.py`, equals `posixpath.normpath` of itself, no `..`/backslash/NUL/absolute prefix, every component `[A-Za-z0-9_][A-Za-z0-9_.-]*`, no casefolded component equal to `.git`, `.ssh`, `.aws` or matching `.env*`, `.netrc`, `.npmrc`, `id_rsa*`, `credentials*`; the basename matches `^(test_)?[A-Za-z0-9_]*bench[A-Za-z0-9_]*\.py$`; a directory component is in `{benchmarks, bench, perf, performance}`. Optional with defaults and bounds: `warmup_runs` 1 (`0..2`); `repeats` 6 (even, `{4, 6, 8}`); `per_run_timeout_seconds` 80 (`10..300`); `min_improvement` 0.10 (`0.05..0.90`); `max_noise` 0.10 (`0.02..0.30`). Integers must be real `int` and floats real finite `float` or `int` (`bool`, `str`, `Decimal`, `Fraction` rejected explicitly). **Budget cap**: `(warmup_runs + repeats + 3) × 2 × per_run_timeout_seconds ≤ 1800` (the `+3` is the untimed trace run, allowed 3× a timed run, per side). Defaults use 1600 s; `repeats 8` needs a timeout of at most 75 | Handoff author, Orchestrator, both lenses, classifier | `perf` and `performance` are often application packages; disclosed |
| `validate_benchmark_content(source: bytes, symbol: str, repo_top_levels: frozenset[str]) -> list[str]` | Violation codes; empty means accepted. Never raises: `ValueError`, `RecursionError`, `MemoryError` from parsing become a code. Operates on **bytes** (`ast.parse(bytes)`), uses `tokenize.detect_encoding` and rejects any cookie other than utf-8, rejects any non-ASCII byte and a file over **16 KiB**. AST rules: **exactly one** module-level name beginning `test` (a `def`, an assignment or an import all count) and it is a `FunctionDef` with **no parameters**; no `ClassDef`, `AsyncFunctionDef`, `Lambda`, `Try`, `TryStar`, `With`, `Global`, `Nonlocal`, decorators on any function; module-level helper functions and constants are allowed. **Imports**: a stdlib module (per `sys.stdlib_module_names`) must be in `{__future__, hashlib, json, math, statistics, itertools, functools, collections, re, decimal, fractions, heapq, bisect, copy, random, io, enum, sqlite3}`; a non-stdlib import must have a top-level name in `repo_top_levels` (the top-level packages and modules present in the **base export**, `src/` included); `pytest`, `string`, `time`, `os`, `sys` and everything else are rejected. Relative imports (`node.level > 0`) are **rejected** (the benchmark is self-contained). Banned as `Name` **or** `Attribute`: `eval, exec, compile, __import__, getattr, setattr, hasattr, delattr, open, globals, locals, vars, dir, breakpoint, input`, and **every dunder** (Name and attribute). **Requires** a `print` call, the literal `BENCH_RESULT_DIGEST: ` in a string constant, `hashlib.sha256` (an `Attribute` call, **or** a `Name` call after `from hashlib import sha256`), and a reference to `symbol` as `Name.id`, `Attribute.attr`, `alias.name`/`asname`, or any dotted component of an `Import`/`ImportFrom` module. **Disclosed and repeated in the handoff doc**: this is a tripwire. Allowlists are better than denylists but are still evadable (`string.Formatter().get_field`, `type()`-built context managers, and objects reached through the code under test passed round 3), a constant digest and a dead reference pass it, and the code under test is not linted at all. The controls that do not depend on enumerating names are the trace, the exports and human acceptance | `compare`, Builder (`lint`), Reviewer | Applied to every benchmark, since every gated task now needs a human anyway |
| `export_tree(repo, commit, dest)` and CLI `export --repo R --commit C --dest D` | `commit` must fullmatch `[0-9a-f]{40}` or `[0-9a-f]{64}` (SHA-1 and SHA-256 repositories, as `reviewer.md` now requires). Builds a tree with **no `.git`** and no link to the origin repository using `git read-tree` into a temporary index followed by `git checkout-index --prefix` (**not** `git archive`, which honours `export-ignore` and `export-subst`: a prototype lost a `benchmarks/` directory and had `_version.py` rewritten). Submodules become empty directories and LFS pointers stay unresolved (disclosed). The tree is left **writable**: the project install and the overlay must still run. **Order, stated once**: export (writable) → fresh venv → `snapshot-venv` → project install → `compare`, which overlays, then **seals** both trees (removes write permission recursively) and **hashes** them (sorted `(relative path, file hash)`), measures, and rehashes. Revision 4 hashed at export time, which can never match after an install adds `*.egg-info` files. `export` returns nothing but the path | Reviewer (instruction), `compare` | Closes the `git worktree list` cross-tree write and the untracked/ignored-residue findings |
| `overlay_benchmark_file(base_root, head_root, base_ref_commit, path) -> Literal["PRE_EXISTING","BUILDER_AUTHORED"]` | Runs against the two exports. Calls the merged `validate_task_target(head_root, path)` (containment, symlinks, deny list, existence), requires a regular non-symlink file with no symlinked parent, at most 16 KiB, `.py`. Base presence is decided from the **base export's file listing** (a case-sensitive, exact-path lookup, never the filesystem's case-folding behaviour). **Present at base**: bytes must equal head's, else `BENCHMARK_MODIFIED`; origin `PRE_EXISTING`. **Absent at base**: copy into the base export (still writable at this point; `compare` seals it afterwards) with mode `0o644`, creating parents only inside `base_root` with resolved containment; origin `BUILDER_AUTHORED` | `compare` | The Orchestrator re-derives the origin itself (`git cat-file -e <base>:<path>`), not from the JSON |
| Measurement harness (module-private; `measure_paired(..., argv_builder=...)`) | Posix-only: otherwise `UNSUPPORTED_PLATFORM`; `resource` and process-group calls are imported lazily so the module imports everywhere. `argv_builder` defaults to the pytest argv and exists as the **test seam** (tests inject a `python -c` child). Default argv: `[<side bin>/python, "-P", "-m", "pytest", "-q", "--no-header", "-s", "--noconftest", "--import-mode=importlib", "-c", <harness-owned empty ini>, "--rootdir", <side root>, "-p", "no:cacheprovider", <benchmark target>]`; `-P` (Python 3.11+, the repo requires 3.12) removes the cwd entry from `sys.path`, so a head-added `pytest.py`, `hashlib.py` or `statistics.py` cannot shadow, and the code under test must be **installed** into the side's venv (a flat-layout project that is not installed fails closed as `BASE_NONZERO_EXIT`). **Order**: the rounds are a **seeded random balanced permutation**: exactly `repeats/2` rounds run head-first, chosen by a PRNG seeded from `sha256(base_commit ‖ head_commit ‖ benchmark_sha256 ‖ attempt_number)` (the attempt number makes the one allowed re-measure use a different order) (reproducible by a human; revision 3's strict alternation phase-locks onto a period-4 disturbance, about 25% false `IMPROVED`). Per run: `Popen(argv, cwd=side_root, env=side_env, stdin=DEVNULL, stdout=<TemporaryFile>, stderr=<TemporaryFile>, start_new_session=True, preexec_fn=<RLIMIT_FSIZE 1 MiB>)` (`preexec_fn` is thread-unsafe, noted), a **blocking** `wait()` with a `threading.Timer` watchdog (`cancel()` and `join()` after `wait()`, so a late fire cannot `killpg` a reused pgid), and a group kill after **every** run catching `ProcessLookupError` and `PermissionError` (as `app_run.teardown_process_group`). `RLIMIT_FSIZE` kills nothing in Python, so `OUTPUT_TOO_LARGE` is detected by file size equal to the limit. The digest is the **last** match of `BENCH_RESULT_DIGEST: ([0-9a-f]{64})` (unanchored, pytest's progress dot shares the line) and is checked after the **first warmup round**, so a missing digest fails in seconds. A 2 KiB stderr tail is kept for diagnostics, escaped by an **inline** minimal escaper (printable ASCII only, backticks and newlines replaced, `|` and a leading `#`/`>`/`-` neutralized), never on the verdict path. **Trace run**: one untimed run per side with a harness-owned `-p` plugin (loaded from a harness-owned directory holding only that plugin) that counts line events (`sys.monitoring`, available on the repo's Python 3.12 minimum; measured slowdown 1.1 to 2.2× on typical workloads and about 6× on a tight in-file loop, so the trace run's timeout is **3× the per-run timeout**, never 3× a measured median) and prints `BENCH_TRACE_LINES: <n>`; the plugin learns the benchmark path from `BENCH_TRACE_FILE`, an environment entry set **only** for the trace run. **Counted**: line events in benchmark-file frames whose **caller is also a benchmark-file frame** (or pytest's call of the test function); callbacks the code under test invokes are **excluded**, so a batching fix that reduces callback calls (208 against 9 events in a prototype) is not a false mismatch, at the disclosed cost that a branch on a callback is invisible to the trace. The counts must be identical across sides; a trace-run timeout, non-zero exit or **missing line on either side** is `TRACE_MISMATCH` | `compare` | Environment per side, **fresh `HOME` and `TMPDIR` per run**: `PATH` = that side's venv `bin` + `/usr/bin:/bin`, `VIRTUAL_ENV`, `PYTHONNOUSERSITE=1`, `PYTHONHASHSEED=0`, `PYTHONPYCACHEPREFIX=<per-side temp dir>`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `LANG=C.UTF-8`; no `PYTHONPATH` (except none: the trace plugin is passed by `-p` with its directory on `PYTHONPATH` **only** for the trace run) and no SCM, cloud or API tokens. **An allowlist, not a sandbox** (see Threat model and the disclosure below) |
| `evaluate_paired_samples(base, head, *, repeats, min_improvement, max_noise) -> tuple[result, reason]` | Pure, never raises. Validates parameters (`repeats` in `{4,6,8}`; `min_improvement` finite `float` or `int`, not `bool`, in `[0.05,0.90]`; `max_noise` in `[0.02,0.30]`) and inputs (each exactly `repeats` positive `int`s, `bool` rejected), else `INCONCLUSIVE` / `INVALID_INPUT`. `Fraction(str(x))` for floats. `ratio_i = head_i / base_i`; the median of an even count is the mean of the two middle values. (1) `need = {4: 4, 6: 5, 8: 7}[repeats]` (**corrected in revision 5**: `need = 6` at `n=8` gives 11.9% false `IMPROVED` in the period-4 lock-in regime, worse than `n=6`; 7 gives 0.6%). If at least `need` ratios are `≤ 1 − min_improvement` → `IMPROVED` / `IMPROVED_CLEAR`, **skipping the noise gate** (the median clause of revision 3 was redundant and is dropped). (2) Else `mad = median(|ratio_i − median|)`; `mad / median > max_noise` → `INCONCLUSIVE` / `NOISY`. (3) Else `1 − median ≥ min_improvement` → `INCONCLUSIVE` / `INCONSISTENT`. (4) Else `1 − median < min_improvement/2` (including any head slower) → `NOT_IMPROVED` / `BELOW_HALF_THRESHOLD`. (5) Else `INCONCLUSIVE` / `BORDERLINE`. `n=4` is permitted as a fast mode but has no tolerance and is weak (a 15% win about 33%); not recommended | `compare` | Calibrated in Capacity |
| `compare(gate, base_root, head_root, repo, base_commit, head_commit, base_bin, head_bin, ...) -> dict` and the CLI | Order: **validate both commits** as 40 or 64 hex (`head_commit` and `base_commit`). **`base_commit` is the review package's `Base commit`**, which since #328 is the change-identity `merge_base_sha` computed by the **Orchestrator** (a fetched `refs/remotes/origin/<base branch>` and `git merge-base <head> <sha>`), so the Reviewer no longer chooses it and a slip such as `origin/main~50` cannot give a false win; `compare` additionally requires `git merge-base --is-ancestor <base_commit> <head_commit>` (exit codes spelled out as in `reviewer.md`) and echoes both commits, and the **Orchestrator compares the echoed `base_commit` with its own `merge_base_sha`**; `validate` the gate (`GATE_REJECTED`); isolation checks, any failure `ISOLATION_REJECTED`: roots distinct, neither contains `.git`, the **tree hash** of each export, taken at the **seal** inside `compare` (after install and overlay), is unchanged when recomputed **after** measurement (any change → `ISOLATION_REJECTED`), the two `*_bin` directories exist, are distinct, lie **outside both roots**, belong to **fresh** venvs created after the exports (a `pyvenv.cfg` one level up) and pass a **content** check on the `snapshot-venv` before/after diff of their `.pth` and startup files (revision 4's filename allowlist rejected hatchling, pdm, flit and poetry editable installs): a new `.pth` line must be a plain directory path **inside that side's export**, or a recognised editable-finder line (`import __editable___<pkg>_finder; …install()` and the `import _editable_impl_<pkg>` forms); any other `import` line (for example `a1_coverage.pth`) and any new `sitecustomize`/`usercustomize` file in `site-packages` is rejected, so the dependency install should not pull in `pytest-cov`, and `compare`'s own `__file__` is not under either root; the **protected-path diff** between the two commits (any **added or changed** `conftest.py` anywhere, any `sitecustomize*.py` or `usercustomize*.py` anywhere, any `*.pth`, `pytest.ini`, `pyproject.toml`, `setup.cfg`, `setup.py`, `tox.ini`, `noxfile.py`, `MANIFEST.in`, `requirements*.txt`, `requirements/*.txt`, `constraints*.txt`, `*.in`, `environment.yml`, `Pipfile*`, `poetry.lock`, `uv.lock`, `pdm.lock`, `pylock.toml`, any added or changed `.py`/package whose top-level name is in `sys.stdlib_module_names`, any `.pyc` or `__pycache__` file, an `__init__.py` or any other file in the benchmark's directory besides the benchmark → `PROTECTED_PATH_CHANGED`); the **token tripwire** over added lines outside the benchmark file for `PYTEST_CURRENT_TEST`, `BENCH_RESULT_DIGEST`, `BENCH_TRACE_LINES`, `os._exit`, `sys.argv` and the benchmark's own path (`BENCHMARK_AWARE_CODE`); overlay; lint; `HOST_BUSY_START` if `loadavg(1m) / cpu_count > 0.7` before the first timed run (cheap: no run has happened) and `HOST_BUSY_END` if `(loadavg(1m) − 1.0) / cpu_count > 0.7` after the last (the harness's own load is subtracted; skipped when `cpu_count ≤ 2`, where it would be permanently busy); trace runs (`TRACE_MISMATCH`, including a timed-out, failed or silent trace run); warmup and timed rounds; `WORKLOAD_TOO_SHORT` if the base median is under 2 s; digest checks (`DIGEST_UNSTABLE`, `DIGEST_MISSING`, and `DIGEST_MISMATCH` also when only one side printed one); `evaluate_paired_samples`. Returns JSON written **atomically** (temp file then rename) with `result` in `{IMPROVED, NOT_IMPROVED, INCONCLUSIVE, REJECTED}`, `reason`, a free-form escaped `detail` (which isolation check, which lint violations, which gate code), `benchmark_origin`, `improvement`, the ratio list, `mad_over_median`, `n`, both medians, `base_commit`, `head_commit`, `benchmark_sha256`, `gate_sha256`, `harness_sha256` (over `benchmark_gate.py` **and** the loaded `validate_task_target.py`), `argv` (so a human can rerun it), both trace counts, the Python version, `loadavg` and `cpu_count`. **Exit codes**: `compare` 0 for `IMPROVED`, 1 for any other well-formed result, 2 for a usage error or a crash with no JSON; `validate` 0 `OK`, 1 `REJECT:<code>`, 2 usage, 3 `NOT_GATED`; `lint` 0 clean, 1 violations, 2 usage. CLI: `snapshot-venv --bin B --out f` (run after creating a venv and **before** installing the project; sealing and hashing happen inside `compare`); `validate --specialist-inputs si.json` accepts the whole `specialist_inputs` dict, prints `gate_sha256` of the normalized gate (the Orchestrator recomputes it), and tests the origin flag with `is True` (so `"true"`, `1` and `false` are not set): the `benchmark_gate` key absent **and** origin not `True` → `NOT_GATED`; the key present with any value, including `null`, is gated; origin without a gate → `REJECT:GATE_MISSING`; a gate without origin → `REJECT:GATE_WITHOUT_ORIGIN`; so **both** mismatch directions are executable. `run-once --gate … --root … --bin …` runs the benchmark **once, untimed, with the harness argv** (the Builder's sanity run; plain pytest would capture the digest). `cleanup --root R` first restores write permission (`chmod u+w`, a sealed tree otherwise raises `PermissionError`) and removes a dispatch-unique root only if it carries a marker with the owning pid and timestamp, its `realpath` is under the fixed parent, and the recorded pid is not alive (a name-pattern delete could hit another live task's root, since `task_lease` allows concurrent Orchestrators on one host) | Orchestrator (`validate`), both lenses (`validate`), Lens B (`export`, `compare`, `cleanup`), Builder (`lint`, `run-once`) | **Provenance**: the Reviewer runs the **installed skill copy** (the role prompt is loaded from that skill; B6's `convention_capture` is the precedent), never the PR head's. See the disclosure on what that does not prove |

**What "not a sandbox" understated, now stated (round 3)**: beyond exfiltration through reachable `git`, `curl` and
`ssh` (which reads `~/.ssh` via the passwd entry, not `$HOME`) and the unblocked network, head code at install or
run time can (a) forge results, for example by an escaped daemon rewriting the JSON after `compare` exits (the JSON
is written atomically and the Reviewer reads it from a file `compare` created), (b) modify the **installed skill
copy** of `benchmark_gate.py` under the same uid, so the Orchestrator's recomputed `harness_sha256`, taken from that
same copy, matches trivially, and (c) run a hostile build backend during the dependency install, which executes
outside the allowlist with the Reviewer's full environment, exactly as B3's head test run does. These are out of
reach of any in-process control and are the reason acceptance is mandatory.

## Events

None. No new run-log event and no persisted state beyond the existing review envelope (below). One escalation
reason is **reused**, not added: `MISSING_DECISION` from `run_log.py`'s closed set (verified at line 152).

## Data model

| Entity | Key fields | Relationships | Owner |
|--------|-----------|-----------------|-------|
| Legacy `implementation_task` envelope (all 16 real fields addressed individually) | See the mapping | No raw `reviewed_content`, `profiling_excerpts` or finding text reaches any field | Whoever authors the handoff |
| `specialist_inputs.benchmark_gate` | `command`, `benchmark_paths` (one path), `benchmark_symbol`, `warmup_runs`, `repeats`, `per_run_timeout_seconds`, `min_improvement`, `max_noise` | Validated by `validate_benchmark_gate` | Handoff author |

**Field-by-field mapping** (the three genuinely generic fields share one clause, as in C1-C3):

- `task_id` — per existing convention with a deterministic `perf_finding_id` suffix,
  `canonical_payload_digest({"area": …, "location": …, "report_ref": …})[:12]`, so a re-dispatch is detectable.
- `scope` — `"{area}: {location}"`, `location` being the row's `Location` with one surrounding backtick pair
  stripped, fully matching `[A-Za-z_][\w.:$#/-]{0,63}` (ASCII, no `..`, no whitespace), else the `area` alone. The
  cap is 64 because `Location` is identifier-shaped but attacker-chosen: a **disclosed** residual injection
  channel into `scope`, `acceptance_criteria` and `request`. The finding text is not copied.
- `acceptance_criteria` — synthesized: *"Reduce the measured cost of {location} ({area}). The task's
  `specialist_inputs.benchmark_gate` must report `IMPROVED` by at least {percentage} against the merge-base, the
  benchmark must emit an unchanged `BENCH_RESULT_DIGEST` and an unchanged trace, and the benchmark and fix require
  explicit human acceptance."* Plus the by-reference citation: report reference, area, row index.
- `request` — synthesized from the same validated `location` and `area`.
- `repo_root` — caller-supplied, the repository the Orchestrator already operates in.
- `target` — `validate_task_target(repo_root, <the part of location before "::">)`; `None` falls back to the
  area-level scope.
- `level_hint` — same default as any legacy-envelope task.
- `specialist_inputs` — `performance_review_origin: true`; `performance_review_ref`, a repo-relative path (same
  lexical rules, no `.py` requirement) or an ID matching `[A-Za-z0-9._-]{1,64}`, **never** the report's H1; the area
  and row index; `perf_finding_id`; `benchmark_gate`.
- `test_framework_hint` — the repository's unit-test runner (C2's discovery order), not the benchmark runner.
- `run_tests` — `true`.
- `deadline` / `session_token_budget` / `output_dir` — same defaults as any legacy-envelope task, unchanged.
- `app_run` — same default, unchanged (16th field, via B7).
- `max_files_per_run` — **4**: exactly one benchmark file plus up to three source files; unvalidated.
- `regression_gate` — **always `null`**. B3's gate needs a base-failing command; a performance task has none, so any
  populated command would give `UNEXPECTED_PASS`, a spurious `NEEDS_EVIDENCE` every dispatch and B3's doubled
  budget. (The C1-C3 docs populated it with a general test command, which had this same problem; that was corrected in #329 and is not repeated here.)

## State machines

| Entity | States | Transitions | Notes |
|--------|--------|-------------|-------|
| One performance finding | `NOT_QUALIFYING` → terminal; `QUALIFYING` → envelope authored, then the Builder/Reviewer/lifecycle pipeline | One classification per row | No chain concept |
| Gate result, per Lens B dispatch | `IMPROVED` / `NOT_IMPROVED` / `INCONCLUSIVE` / `REJECTED`, each with a `reason` | Computed from scratch every dispatch | See below |

**Outcome mapping**, keyed on `(reason, origin)` with an explicit `result`. Every `evidence` begins with the
literal prefix `"benchmark_gate: "`; existing finding schema, no new field.

| `reason` | `result` | Finding | Builder-fixable? | Same-dispatch retry? |
|---|---|---|---|---|
| `IMPROVED_CLEAR` | `IMPROVED` | `NEEDS_EVIDENCE`: the improvement is measured but **human acceptance is required**, always (any origin) | n/a | no |
| `BELOW_HALF_THRESHOLD`, `HEAD_NONZERO_EXIT`, `HEAD_TIMEOUT`, `DIGEST_MISMATCH` (including one-sided digest) | `NOT_IMPROVED` | `PROPOSED_BLOCKING`, 10(b) | yes | no |
| `LINT_REJECTED`, `DIGEST_MISSING`, `DIGEST_UNSTABLE`, `TRACE_MISMATCH` (BUILDER_AUTHORED), `WORKLOAD_TOO_SHORT`, `BASE_NONZERO_EXIT` (BUILDER_AUTHORED), `OVERLAY_REJECTED`, `PROTECTED_PATH_CHANGED` | `REJECTED` | `PROPOSED_BLOCKING`, 10(b) | yes (rewrite the benchmark, or stop touching the protected file) | no |
| `BENCHMARK_AWARE_CODE` | `REJECTED` | `NEEDS_EVIDENCE` shown to the human with the matched lines (a token match may be innocent) | no | no |
| `BENCHMARK_MODIFIED`, `TRACE_MISMATCH` (PRE_EXISTING), `BASE_NONZERO_EXIT` (PRE_EXISTING) | `REJECTED` | `NEEDS_EVIDENCE` (a Builder edit of a pre-existing benchmark is Builder-caused and revertible, but the decision is a human's) | no | no |
| `GATE_REJECTED` | `REJECTED` | `PROPOSED_BLOCKING`, 10(a); **escalate immediately** (`MISSING_DECISION`) | no (the task's own content) | no |
| `INVALID_INPUT` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` (a harness fault, **not** 10(a)) | no | no |
| `NOISY`, `INCONSISTENT`, `BORDERLINE` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | no | one **re-measure per task** (a new Lens B dispatch) |
| `HOST_BUSY_START`, `ISOLATION_REJECTED` | `INCONCLUSIVE` for `HOST_BUSY_START`, `REJECTED` for `ISOLATION_REJECTED` | `NEEDS_EVIDENCE` | no | **yes, inside the same dispatch**: no timed run happened, so `compare` may be re-invoked after the Reviewer fixes provisioning or waits |
| `HOST_BUSY_END`, `UNSUPPORTED_PLATFORM` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | no | no (`HOST_BUSY_END` follows a full run, so it counts as the one per-task re-measure; `UNSUPPORTED_PLATFORM` is deterministic) |
| `BASE_TIMEOUT`, `OUTPUT_TOO_LARGE` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | no | no |
| (note) `TRACE_MISMATCH` also covers a trace run that timed out, failed or printed no line; its `detail` says which | see the `TRACE_MISMATCH` rows above | | | |
| Lens B report has no result for the current head | n/a | the Orchestrator **synthesizes** the finding | no | no |

`INCONCLUSIVE` is deliberately not `PROPOSED_BLOCKING`: the Builder cannot fix host noise, and a block would burn
the dirty-review budget. It also cannot complete: **there is no human override inside the loop**. A human may
decide to merge a task manually, outside the gate, with the gap visible in the completion report; the loop itself
never converts `NOISY` or `NOT_IMPROVED` into a satisfied gate.

**Completion rule (positive)**, written into `orchestrator.md` §17 and the `orchestrator-lifecycle.md` refresh
list: a task with `performance_review_origin: true` or a `benchmark_gate` completes only if (i) the Lens B result
for the **current head and the current merge-base** is `IMPROVED`, (ii) a **recorded human acceptance** exists for
the benchmark and the fix at that head, and (iii) the Orchestrator's own derivations agree with the result (see
below). A missing result counts as unresolved. A `benchmark_gate:` finding that is `REJECTED`, or accepted as
`REBUTTED`, satisfies the rule **only** if (i) holds and the human acceptance quotes the head SHA; a rejection
without that, or a result other than `IMPROVED`, never does. This is stated explicitly because the existing path in
`orchestrator-lifecycle.md` ("a human residual-risk acceptance resolves the counter") would otherwise let a human
clear a `NOISY` or `NOT_IMPROVED` result; **only rule (i) prevents that**, and there is no human override inside
the loop (a human may merge manually, outside the gate, with the gap visible). **Gated tasks are never
merge-authorized autonomously**: the Orchestrator treats `autonomous_merge_authorized` as false for them.
**Staleness**: the stored result is stale on **any** change of the head commit **or** the merge-base, including a
fast-forward or merge-queue integration that leaves the PR head unchanged. This is a stated **exception to §14**
(which preserves lens approvals across a clean content-equivalent rebase) and it rests **entirely on the
Orchestrator comparing the stored `head_commit` and `base_commit`**: revision 4's claim that the existing freshness
code invalidates the result on a head change is **false for a clean rebase** (`_identity_fresh` keeps evidence
fresh when the normalized patch and merge-base are unchanged). It needs a Lens B-only dispatch (100 minutes) not
charged against the one-re-measure allowance, and the 770-minute ceiling assumes no rebase. **Honest scope**: this
is Orchestrator-applied text plus the existing counter; the lifecycle validator is unchanged and sees only the
counter.

**What the Orchestrator derives itself, not from the JSON (round 3)**: the benchmark's origin (`git cat-file -e
<base>:<path>`), `benchmark_sha256` (`git show <head>:<path>`), `head_commit`, the merge-base, and the gate hash.
Only the timings and the trace counts remain Lens B's word, and the acceptance packet gives the rerun command.

**Acceptance packet and recording**: the request to the human shows the benchmark path and its **escaped source**,
the lint and trace output, the diff summary of all non-benchmark files, the full `benchmark_gate_result`
projection, and a checklist: *same workload on both sides; no reference to a symbol the fix adds; no branching on
the tree, the environment, the clock or the test name; the fix does not special-case the benchmark's input or
detect the harness*. Acceptance is taken **only on the caller/chat channel** (a PR author with write permission can
be the Builder's own account, and B4's comment loop admits scope hints only). **Where it is recorded**:
`orchestrator-lifecycle.md` requires the decision and its provenance in **official escalation/adjudication state**
before the counter may reach 0, and the counter must be 0 at READY, before any completion report exists, so the
acceptance is written into adjudication state at the head SHA **before READY**; the completion report then repeats
it. The IMPROVED `NEEDS_EVIDENCE` finding's disposition after acceptance is `REJECTED` in §9's vocabulary (the
residual risk is accepted) **with the recorded acceptance quoting `head_commit`**; per the completion rule that
disposition satisfies the gate only together with an `IMPROVED` result for the same head. The acceptance is
bookkeeping, not a code-bound record (the only structured acceptance record is `isolation_exception_*`).
**Carrier of the result projection** (verified against `reviewer-evidence.md` and `review_contract_runtime.py`): the
existing **`findings.question`** bucket, which holds adjudicated `NEEDS_EVIDENCE` findings; entries are exactly
`{id, category, summary, evidence}`, each a non-empty string, so the projection is **serialized into the `evidence`
string** (validated scalars only). That bucket survives a resume; it is **not** invalidated by the freshness code
on a clean rebase, which is why staleness rests on the stored commits.

**Orchestrator procedure** (instruction-level, stated honestly): one re-measure **per task**, only for
`NOISY`/`INCONSISTENT`/`BORDERLINE`, charged to the time budget and not the dirty-review budget; a second
non-satisfying outcome escalates per §19 with `MISSING_DECISION`. The count lives in Orchestrator prose and is lost
on a crash or resume; the real bounds are `FIX_ATTEMPT_LIMIT`, the dirty-review limit, `SESSION_TIMEOUT` and the
time budget. An accepted 10(a) finding is the task's own content, so the Orchestrator escalates at once with
`MISSING_DECISION` instead of dispatching a remediation Builder; because that contradicts §10/§11's "increment
`dirty_review_count` and dispatch a Builder", it is a **named exception** that does not charge `dirty_review_count`.

**Reviewer procedure** (`reviewer.md`): applies when `performance_review_origin` is `true` or a `benchmark_gate`
is present. **Both lenses** run `benchmark_gate.py validate --specialist-inputs …` and apply condition 10(a).
**Lens B only** measures, dispatched **after Lens A returns** so the two never contend for the host (this makes the
130-minute per-generation figure exact). (1) `export` the head commit and the merge-base commit into dispatch-unique directories (both left **writable**); (2) build **fresh** virtualenvs, one per export, run `snapshot-venv` on each, **then** install the project (editable, so `-P` can import it) into each, after the exports; the venvs live under the same dispatch-unique root, and `compare` seals and hashes the trees afterwards; (3) run **`compare`** in the background writing its JSON to a file and
poll with long sleeps (it can run 20 to 30 minutes, agent shells cap a foreground command near 10 minutes, and a
tight poll is token-expensive); the poll also checks that the `compare` process is alive, since a crash leaves no
file; (4) record the projection as the `review_evidence` finding above; (5) `cleanup` the root. **Lens A**
additionally applies two instructions for these tasks, each `PROPOSED_BLOCKING` under conditions 2 and 3: a
speed-up that removes or loosens validation, authorization, escaping or cryptographic-parameter code; and **code
that is aware of the benchmark** (references to `PYTEST_CURRENT_TEST`, `sys.argv`, the benchmark path,
`BENCH_RESULT_DIGEST`, `os._exit`, a cross-process cache, special-casing of the benchmark's fixed input).

**Condition 10** (the real current maximum on `origin/main` is 9; re-check at implementation). A task whose
`specialist_inputs.performance_review_origin` is `true`, **or** that carries a `specialist_inputs.benchmark_gate`
key (any value, including `null`), is itself Blocking-standard condition 10 when **(a)** `validate` reports
`GATE_MISSING` or `GATE_WITHOUT_ORIGIN` or any gate rejection code (task content; either lens; whether or not a
measurement ran); or **(b)** the Lens B result is one of the `PROPOSED_BLOCKING` rows above. Each is an ordinary
`PROPOSED_BLOCKING` finding whose `evidence` begins with the literal prefix `"benchmark_gate: "`.

**Condition 9 extension**: its origin set becomes `incident_rca_origin` **or** `performance_review_origin` **or** a
`benchmark_gate` key, and its path set gains `migrations/**`, `alembic/**` and `*.sql`. The literal prefix stays
`"incident_rca_infra: "`, slightly misleading for the new origins and a literal-string convention, disclosed.

**Builder handling** (`builder.md`, advisory): author **one** self-contained benchmark at the declared path: one
parameterless `test_*` function that computes a result for a fixed input from pre-existing public entry points and
prints exactly one `BENCH_RESULT_DIGEST: <sha256 hex>` line using `hashlib.sha256(...)` or `from hashlib import
sha256` (the harness runs pytest with `-s`; `pytest` cannot be imported, so no fixtures); helper functions and
constants are allowed; the workload must dominate process start-up (base median at least 2 s) and be deterministic
across runs; **relative imports are rejected** (use absolute imports of installed packages). The lint **rejects
these honest idioms**, so write around them: `with` statements (use `sqlite3.connect(...)` and `close()`
explicitly), `re.compile` (use `re.match`, `re.sub`; the attribute name `compile` is banned), variables or
attributes named `input`, `dir`, `vars` or `.open`, `lambda` (including `sorted(key=lambda …)`; use a named
helper), and any module-level name beginning `test` other than the one test function (a constant named
`test_data` is rejected). Run `benchmark_gate.py lint` and `run-once` at head, and `run-once` against a
**base-isolated** tree (a base export with its own install, or `PYTHONPATH=<base>/src`; a src-layout editable
install of head in a shared venv resolves to head and passes falsely), so a benchmark that imports code the fix
adds fails before it costs a generation. The Builder does **not** run the paired measurement.

## Consistency

| Boundary | Model | Why |
|----------|-------|-----|
| Verdict and area values | Caller-applied convention backed by closed-vocabulary checks | Strings the caller passes |
| Which **rows** of a `Fail — regression risk` report to dispatch | Caller-applied convention | The verdict is report-level; the gate and the mandatory human acceptance are the backstop |
| `reviewed_content_is_in_flight_task` population | Caller-applied convention, not code-enforced | As C3's `has_existing_task_branch` |
| Gate presence and validity | Strong: real code, run by the Orchestrator before dispatch and by either lens | A task with neither marker is simply ungated, the status quo |
| Measurement verdict | Strong: pure function over exact fractions | The Reviewer prints JSON and never computes in prose |
| Completion | Positive rule in Orchestrator text, the existing counter, no autonomous merge | The code validator is unchanged and sees only the counter |
| Benchmark honesty | Layered, partly convention | Real controls: **human acceptance** of the benchmark and the fix; pristine exports with tree hashing, fresh venvs and `-P`; the trace equality; the protected-path diff and token tripwire. Tripwires only: the AST lint, the digest, byte-equality |
| Instrument vs a hostile Builder | **Not controlled in process** | See the Threat model |
| Export, venv provisioning, `compare` invocation | Reviewer-applied instruction with `compare`'s isolation checks as the code backstop | `compare` cannot see an editable install of head in the base venv, which reads as `NOT_IMPROVED` with a tiny MAD; disclosed |
| Lens B's numbers | One session's word | B3 had two lenses; the Orchestrator re-derives what it can and the acceptance packet gives the rerun command |

## Retries & idempotency

| Operation | Idempotent? | Retry / backoff strategy |
|-----------|-------------|----------------------------|
| `classify_performance_finding`, `validate_*`, `lint`, `evaluate_paired_samples` | Yes, pure | N/A |
| `export`, `compare` | Output varies (timing); filesystem effects confined to the dispatch-unique root | Same-dispatch retry for provisioning reasons; one per-task re-measure for noise reasons |

## Capacity

Re-simulated on an **assumed** log-normal noise model (not measurements from this repository): `repeats` 6,
`min_improvement 0.10`, `max_noise 0.10`, a random ±15% load step, the clear-win short-circuit, `need = 5`.

| Per-run CV | True improvement | `IMPROVED` (n=6) | `NOT_IMPROVED` | `INCONCLUSIVE` |
|---|---|---|---|---|
| 3% | 0% | 0% | 99% | 1% |
| 5% | 0% | 0% | 93% | 7% |
| 8% | 0% | 0.1% | 73% | 27% |
| 5% | 10% (at threshold) | 11% | 6% | 83% |
| 3% | 15% | 86% | 0% | 14% |
| 5% | 15% | 61% | 0.1% | 39% |
| 5% | 30% | 100% | 0% | 0% |
| 8% | 30% | 99.6% | 0% | 0.4% |
| 10% | 50% | 100% | 0% | 0% |

Reading, restated with its dependencies (round 3): the false-`IMPROVED` rate for a no-change fix is about 0.3% or
less **up to roughly 10% per-run CV**, but it rises to about 0.5 to 0.7% at 10%, 1.8 to 2.1% at 15% and 2.9 to 3.3%
at 20% (with a load step and 5% outliers, `n=6`), because the clear-win short-circuit skips the noise gate; at `n=8` with `need = 7` it is 0.1 to 0.3% at 15 to 20% (**with `need = 6` it would be 11.9% in the period-4 regime; the setting is 7**). `n=8` costs power: a 15% win at 5% CV is detected about 48% of the time against about 64% at `n=6`. Three noise-gate variants on the short-circuit did not reduce it and all cost
power, so the guards are `HOST_BUSY_START`/`HOST_BUSY_END` (`loadavg(1m) / cpu_count > 0.7`, the end check minus the harness's own load and skipped on hosts with two or fewer CPUs) and `WORKLOAD_TOO_SHORT` (base median under
2 s), which convert a bad measurement environment into a non-completable result. The seeded permutation removes the
period-4 phase lock (25.6% → 2.9% at `n=6`, 0.6% at `n=8` in that regime). A real host measured under load average
17 to 24 gave MAD/median of 11 to 18% for a no-op pytest process, already past `max_noise`, so on a busy agent host
the gate will often return `INCONCLUSIVE`. Wins of **30% or more are detected essentially always** at up to 10% CV;
wins near the threshold are mostly `INCONCLUSIVE`; the **effective detectable improvement is about 2 to 3 times
`min_improvement`**, which suits the findings this handoff admits (an `Algorithmic complexity` or `N+1` fix is
usually a large factor). All figures come from the assumed noise model plus the round-3 reproductions.

| Dimension | Estimate | Basis |
|-----------|----------|-------|
| Timed and trace runs per Lens B dispatch | at most `1800` s by the cap; `1600` s at defaults | `validate_benchmark_gate` |
| Lens B response-wait | **`100` minutes** = at most `30` ordinary review + `40` two exports, two fresh venvs and from-scratch installs + `30` runs | One session wait covers all phases, so an overrun starves another and ends as `SESSION_TIMEOUT`; the 40 is plausible for pure-Python repositories and tight for compiled wheels, unvalidated |
| Lens A | unchanged `30` minutes (`validate` only); Lens B after it | `30 + 100 = 130` per generation exactly |
| Ceiling recommendation | **`≥ 770`** minutes: `30 + 4 × 130 + 3 × 30 + 100 = 740`, plus `30` headroom | extends B3's `630`; assumes `max_dirty_reviews 3` (a caller who raises it needs the formula) and **no rebase**; CI polling is not included |
| Token ceiling | raise `max_task_tokens` commensurately (B3 has the same gap; no figure derived): the default 2,000,000 would likely trip `TOKEN_BUDGET` before 770 minutes across four generations | |
| `max_files_per_run` | 4 | one benchmark plus up to three source files |

**`orchestrator.md` edits, all nine named** (text quoted from `origin/main`): (1) §3 wait bullet ("default `30
minutes` — except a Reviewer dispatch whose task carries a non-null `implementation_task.regression_gate.command`
(gap-backlog B3), which gets `60 minutes`, …") gains a clause for a **Lens B** dispatch of a gated task: `100
minutes`, its own rationale, "the larger applies" if the task also carries a regression gate, and "dispatch Lens B
after Lens A returns". (2) A sibling sub-bullet beside the regression-gate ceiling sub-bullet: `≥ 770` with the
arithmetic and the token sentence; the rule is defined on the **resolved** value: if it is `< 770` and not
`unlimited`, the Orchestrator stops (§19, `MISSING_DECISION`) rather than dispatching, because one Builder plus one
full Lens B generation already costs 130 to 160 minutes; in unattended or `human_available: false` mode this is a
deterministic escalation, and `backlog-runner` never passes `max_task_elapsed_minutes`, so a gated task reaching it
would escalate at once (in practice unreachable: gated tasks come from a hand-authored envelope, not a tracker
query). (3) The Inputs paragraph's sentence ("For a task whose `implementation_task` carries a non-null
`regression_gate.command` (gap-backlog B3), see §3's explicit `≥ 630`-minute ceiling recommendation…") names the
benchmark case. (4) §4: run `benchmark_gate.py validate` before dispatching the Builder (a choice, not a
constraint; it saves a generation on a malformed gate). (5) §9 `NEEDS_EVIDENCE` step 2 gains the
`benchmark_gate:` class, and the `needs_evidence_findings.dimension` enum (`auth|authz|secrets|trust_boundary|other`,
at §19 line 1151; nothing validates it, verified) gains `benchmark_gate`, treated like the security-sensitive
values. (6) §10/§11: the named 10(a) exception. (7) §14: the stated benchmark-staleness exception. (8) §17: the
positive completion rule and the negative class. (9) §19's opening paragraph, which documents `MISSING_DECISION`
as shared by exactly two triggers, is extended with the new ones (the ceiling stop, re-measure exhaustion, human
acceptance of a benchmark, a 10(a) finding). `orchestrator-lifecycle.md` gains one line in its "Before setting
READY…" refresh list and states that a `benchmark_gate` finding is counted into
`security_sensitive_needs_evidence_unresolved` (a name stretch, no schema change). **`reference/precedence.md`
rank 2** says security-class `NEEDS_EVIDENCE` "cannot be routed around by a budget escalation"; counting the
benchmark class there deliberately gives it that rank, and the file says so explicitly.

## Failure strategy

| Failure mode | Degradation / mitigation |
|--------------|-----------------------------|
| Any malformed input to any function | Fail closed (`NOT_QUALIFYING`, `(None, code)`, `REJECT`, `INCONCLUSIVE`) |
| Lens B reports nothing | Orchestrator synthesizes an unresolved finding; the positive rule blocks completion |
| A `PROPOSED_BLOCKING` finding rejected or rebutted | Does not satisfy the positive rule |
| A gamed benchmark or a benchmark-aware fix | Human acceptance is the real control, with the packet and checklist; the trace equality, the token tripwire and Lens A's instruction raise the cost; a determined adversary controlling executed code is out of scope for any in-process control |
| Head-only config, startup code, shadowing modules, venv `.pth`, cross-tree writes | Exports, tree hashes before and after, fresh venvs checked for stray hooks, `-P --import-mode=importlib`, protected-path diff |
| Faster by doing less (including weakening security) | Digest equality, `run_tests`, Lens A, human acceptance |
| Benchmark hangs or forks | Watchdog kill of the group after every run; a `setsid` double-fork can still escape and skew the other side, disclosed |
| Oversize output | Detected by file size; limits every file the child writes |
| Benchmark depends on code the fix adds | `run-once` against a base-isolated tree; else `BASE_NONZERO_EXIT` |
| Busy host, short workload | `HOST_BUSY_START`, `HOST_BUSY_END`, `WORKLOAD_TOO_SHORT`, interleaving by seeded permutation, the noise gate |
| Base and head import the same code | Fresh per-side venvs, exports, `-P`; undetected shadowing reads `NOT_IMPROVED`, disclosed |
| Dependency drift between the two installs | Not checked; disclosed |
| Platform without POSIX process groups | `UNSUPPORTED_PLATFORM`, non-completable; module still imports |
| Orphaned roots and venvs after a killed Reviewer | `cleanup` with marker, containment and pid-liveness checks |
| Performance task edits infra settings | Condition 9, extended |
| Base update or rebase after review | Result stale on head or merge-base change; a Lens B-only re-dispatch |

## Observability

| Signal | What's measured |
|--------|-------------------|
| `benchmark_gate_result` projection (a non-blocking finding in Lens B's `review_evidence`) | Everything listed under `compare`, enough for a human to rerun it; survives resume, invalidated on a head change |
| PR evidence (the backlog's "before/after in the PR evidence") | The Reviewer's figures go into the completion report's `authoritative_checks` row (`report-template.md`: `<name>: PASS|FAIL|PENDING (commit <sha>)`; `source: REVIEWER`; `INCONCLUSIVE` maps to `PENDING`; the validator reads only `ci.required_checks_green`, so the row is informational). The Orchestrator renders **only validated scalars** (the enum `result`, `reason` and `benchmark_origin`, the hex hashes, the numeric `improvement`) per `safe-output.md`, never the relayed JSON. **Honest scope**: the PR body is written before measurement, so the figures reach the completion report and not the PR body; the literal backlog wording is partly met, and the projection is an Orchestrator convention |

## Rollout plan

| Phase | Scope | Flag / order |
|-------|-------|--------------|
| 1 | Forward and reverse rows in `cross-skill-escalation.md`; `make generate` for `docs/README.md` | Docs only |
| 2 | `benchmark_gate.py` and `test_benchmark_gate.py`. Pure and string-level tests: the parity test (patterns, flags, behavioural corpus), layered command validation, `benchmark_symbol_from_location`, gate validation and the budget cap, the lint (the coding-cookie bypass, `except*`, `with` + `type()`, `__builtins__`, the `string.Formatter` route, an autouse fixture, a lambda test, a decorator, helper functions allowed, `from __future__ import annotations`, relative imports, parse-failure inputs such as a null byte and 300-deep nesting), `evaluate_paired_samples` (exact 10% boundary, `Fraction(str(x))`, `need` per `n`, even-count medians, `str`/`Decimal`/`Fraction` parameters rejected, the short-circuit). Filesystem and git tests against real temp repositories with `GIT_AUTHOR_*`, `GIT_COMMITTER_*` and `-c init.defaultBranch` set: `export` (no `.git`, writable until the seal, tree hash at the seal), overlay, protected-path diff, token tripwire, `cleanup` (live pid refuses). Subprocess tests written like `test_app_run.py`: `python -c` children via the `argv_builder` seam (not `python -m pytest`, which costs 0.4 s median and up to 3 s under load), a 30-second child with a 1 to 2 second timeout, generous deadline-polled assertions, round order asserted structurally (each child appends its side to a marker file; the **seeded** order is also asserted deterministic), no assertion on measured nanoseconds, and **one** real-pytest test proving a digest printed with `-s` is read with `-P --import-mode=importlib` and that a head-added `pytest.py`/`hashlib.py` does not shadow. A fake-venv helper (symlink plus `pyvenv.cfg`); no real venvs in unit tests; whether a stripped environment still launches the CI toolcache interpreter (`LD_LIBRARY_PATH` dropped) is **unverified** and is checked on the first CI run | New, tested code; runs in `lint-suites` on Linux only (macOS and Windows CI do not run it, so the macOS `PermissionError` path is covered by a unit test of the kill helper) |
| 2b | Further `benchmark_gate.py` tests added by revision 5: the order export → install → overlay → seal → hash (an install into a writable export, then seal, then pytest leaves the hash unchanged; the rehash after measurement matches), `snapshot-venv` plus the `.pth` content check against **setuptools, hatchling, pdm-backend, flit-core and poetry-core** editable installs (all accepted) and a `pytest-cov` `a1_coverage.pth` (rejected), the protected-path diff for `sitecustomize.py`/`usercustomize.py`/`*.pth`/`conftest.py` (added or changed), the trace plugin (the `with` + `type()` attack constructed so an **exception abandons the loop**, the `try/except ImportError` attack, an honest fixed-count benchmark, the callback-scope exclusion with a batching fix, a missing or failed trace run), `export` against a repository whose `.gitattributes` has `export-ignore` and `export-subst`, `cleanup` on a sealed tree, `need` per `n`, the seed's attempt number, and `HOST_BUSY_START`/`HOST_BUSY_END` (skipped when `cpu_count ≤ 2`) | New, tested code |
| 3 | `classify_performance_finding.py` and its test (stems and non-stems, NFKC `n²`, the import-failure path) | New, tested code |
| 4 | `performance-review-handoff.md`; the `incident-rca-handoff.md` update | Docs only |
| 5 | `reviewer.md` (Benchmark gate subsection, condition 10, the two Lens A instructions, condition 9 extension and rationale); `builder.md`; the nine `orchestrator.md` locations, `orchestrator-lifecycle.md`, `precedence.md` | Additive workflow-doc edits |
| 6 | **Precedent note for Epic C**: the row pair, legacy-envelope bypass and tested-classifier pattern generalize. This ticket's contribution, a harness-measured, fail-closed numeric gate whose verdict is a pure function, and its **honest threat model** (controls resist accidental and moderately clever gaming; a hostile executed-code adversary needs a human), is reusable by any ticket needing measurement evidence. The classifier is a hybrid (closed verdict and area enums plus a free-text row), so a later ticket should check its own upstream report's shape and should not assume wall time is the right measure | Docs only |
| 7 | First real dry-run | **Open question** |

## Open questions

1. No real validation target exists. The defaults and Capacity table rest on an assumed noise model plus round-3
   reproductions; a busy agent host may make `INCONCLUSIVE` the usual outcome.
2. Wall time of a whole `pytest` process includes start-up; the 2 s workload floor mitigates but does not remove it.
3. Only Python benchmarks under `pytest` are supported; other languages are `NOT_QUALIFYING`, now enforced by
   `benchmark_symbol_from_location`.
4. A microbenchmark unrepresentative of production proves nothing; `N+1` and `DB behavior` wins need a
   self-contained in-memory fixture (`sqlite3` is allowed for that), because the lint bans network access.
5. Row selection within a `Fail` report and `reviewed_content_is_in_flight_task` population are caller conventions.
6. The AST lint, the digest and the trace are tripwires. The trace does not catch a fix that special-cases the
   benchmark's input; only human review does.
7. Every gated task ends at a human, so unattended runs end in `HUMAN_ACTION_REQUIRED` by design.
8. Export and venv provisioning and the `compare` invocation are instruction-level; `compare`'s checks are the
   backstop. Lens B's numbers are one session's word. A hostile Builder controlling executed code is not
   controlled in process (Threat model).
9. The completion rule is Orchestrator text plus the existing counter plus no autonomous merge; the lifecycle
   validator is unchanged. The acceptance record is bookkeeping, not a structured, code-bound record.
10. The 40-minute provisioning budget and the 4-file cap are unvalidated; dependency drift between the two installs
    is unchecked; the real-pytest CI behaviour under a stripped environment is unverified.
11. Resolved since revision 4: #329 corrected the C1-C3 handoff docs (`regression_gate` must be `null`), #328 made the review package's `Base commit` the Orchestrator-computed merge-base (B3's gate previously read a `state.repository.base_commit_at_start` that nothing populated), and #332 hardened `validate_task_target` (a wider deny list) and the C3 phrase matching. C4's gate-path deny list is **aligned with `validate_task_target`'s current list** (`.git`/`.ssh`/`.aws` components; `.netrc`, `.npmrc`, `.htpasswd`, `.pgpass` names; the `.pem`, `.key`, `.p12`, `.pfx`, `.p8`, `.jks`, `.tfvars` suffixes) and the implementer re-reads it rather than copying this list.
12. `benchmark_gate.py` invocations may prompt on hosts using `.claude/settings.json`'s allow list. That file is
    user-owned and security-sensitive (A6), so this design does not change it.
13. `SKILL.md`'s condensed Blocking-standard list (conditions 1 to 5) is already stale for 6 to 9; pre-existing.
14. The findings' ASCII/NFKC filter silently drops many real findings; recall is unvalidated.
15. Resolved in revision 5: the result projection is carried in the existing `findings.question` bucket, serialized into the `evidence` string (see Acceptance packet and recording).
16. Sealing and tree hashing detect writes only where permission changes are honoured; the trace cannot see a branch on a callback; and a malicious build backend at install time is outside every in-process control (Threat model).
