# C4e the performance finding classifier and the handoff docs: implementation plan

> **Note: the spec wins over this plan** wherever they differ, and the spec carries its own round ids (R2-n to R6-n). If this plan and the spec disagree, stop and report the
> disagreement; do not pick. The plan only orders the work: it re-states no rule that the spec states. Commands that run Python say `python3`; use any Python 3.12+ with
> PyYAML (no machine-specific interpreter path is part of the plan).

**Goal:** add the pure fail-closed `classify_performance_finding` (verdict, area, finding text, gate, in-flight flag), the normative handoff doc
`performance-review-handoff.md` (with its machine-readable layout and 30-row outcome table), and the condition 9 stale-statement fix in
`incident-rca-handoff.md`, each with its tests. Library and docs only; **nothing is wired until C4f**.

**Architecture:** one new script `classify_performance_finding.py` next to `benchmark_gate.py`; it loads that sibling lazily, by path, with a source-only loader, under an
`RLock` plus a `_loading` re-entry guard, and decides on a snapshot of the gate made of exact built-in types (spec 2.2 rules a to o). The doc is parsed by tests only
through the layout contract of spec 2.5.1 (L1 to L6) and compared with the constants of the script and of `benchmark_gate.py`. The condition 9 edit is a rewrite of
the statements of spec 1.4 that go stale when C4f lands (spec 2.6).

**Tech stack:** Python standard library only (the skill ships `scripts/` wholesale); pytest for tests.

**Spec (binding):** `docs/superpowers/specs/2026-12-02-c4e-classifier-and-handoff-docs-design.md` (rev 6 plus round 6; the whole file is the contract; sections 2.2, 2.5,
2.5.1, 2.6, 2.7, 3, 4, 5, 5.1, 6, 9.1 matter most). The parent design is untracked and not in the worktree; read it at its absolute path
`/Users/luckyjain/Projects/software-builder/docs/superpowers/specs/2026-10-02-c4-performance-review-executor-handoff-design.md` (spec 5.1 says which parts feed which doc section and embeds the text the doc needs).

**Branch / worktree:** `c4e-classifier-docs` in `/Users/luckyjain/Projects/sb-c4e`, base `7e481569` (`origin/main` has since moved to `807a24db`, a docstring-only change to `benchmark_gate.py`; every line number in the spec is that of the base).

**Task split note:** spec section 6 has one classifier task T1 (C01 to C37). Because the lock, re-entry and subprocess tests (C25 to C29, C31, C33 to C36) need the hardened
loader and the rules and vocabulary tests (C01 to C24, C30, C32, C37) do not, the plan splits it into **T1a** (rules, vocabulary, gate snapshot, a plain source-only load) and
**T1b** (failure handling, lock, re-entry, subprocess and AST tests). Same two files, strictly serial; no test id is lost or duplicated (self-review).

## Global constraints

- **Git safety.** Never run `git stash`, `git checkout`, `git reset`, `git restore` or `git clean` (the worktree has uncommitted untracked files that are not yours). Never touch,
  stage or commit `.gitignore` or `.ignore`. Commit **by explicit path** (`git add <path> ...`, then `git commit`), never `git add -A` or `git commit -a`. Do not push; the controller pushes.
- **Red runs on copies.** To see a test fail for the stated reason, or to prove a mutant is killed, copy the file under test into the scratchpad directory, mutate the **copy**, and
  point the test at it (or run the test body by hand there). Never edit the committed implementation to make a test red and then "undo" it. Prototype work only under the scratchpad, with `python3 -I -B`.
- No `make install`. No Docker. No CPU burners, no `pkill` by pattern, no broad process kills; the machine is shared and heavily loaded, so run **targeted** commands, not the whole repository suite, except where a task says so.
- **If a command is denied, do not route around it**; stop and report which command and why it was needed.
- **Snyk Code is not enabled for the org.** Do not run it or change org settings. The PR body says "Snyk Code scan not run: not enabled for the org"; run `python3 -m ruff check <new files>` instead (spec 6, R3-9).
- **No C4f scope.** No rows in `cross-skill-escalation.md`, no `docs/README.md` regeneration, no edit of `skills/loop-task-implementer/workflow/*`, `orchestrator-lifecycle.md`,
  `reference/precedence.md`, no wiring, **no change to `benchmark_gate.py` (code and comments)**, no edit of the parent design, `skills.yaml`, `composition_contracts.yaml`, `SKILL.md`, `CHANGELOG.md`, `docs/skill-framework/README.md`.
- **TDD.** Write the failing test first and see it fail for the stated reason (on the base or on the previous task's commit); then implement. A task's tests are green at its own commit.
  Tests that pass on the base by design (I03, C19, the "existing tests still pass" group) are named in the spec; everything else must fail first.
- **Test module naming** (spec 4 intro, R3-10): the classifier test registers the classifier under `classify_performance_finding_under_test` and loads its oracle `benchmark_gate.py` under
  `benchmark_gate_oracle_classifier_test`; the doc test loads `benchmark_gate.py` under `benchmark_gate_oracle_handoff_doc_test`; registration is a plain assignment into `sys.modules` **before** `exec_module`, never `setdefault`.
- **Subprocess tests** (C26, C27, C29, C33, C34, C35, C36, H08): use `sys.executable` (never `python3` from `PATH`), `-I`, and `-B` except C33; run on a **temp copy**; `subprocess.run(..., timeout=30)`; threads are daemon threads and barriers have a timeout; no test asserts a duration.
  C33 and C35 must evaluate their preconditions and build plant paths **inside the child** (the make targets export `PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX=...`).
- **House style:** comments say *why*; no leftover `print`; imports of the classifier limited to `__future__`, `importlib.machinery`, `importlib.util`, `re`, `sys`, `threading`, `unicodedata`, `pathlib`, `typing`; no `open`, `subprocess`, `os`, `eval`, `exec` (C31).
- **Commits:** one commit per task, message `C4e <task>: <what>`, ending with the line `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- **Test commands** (no engineering profile exists): focused `python3 -m pytest <file> -q`; the lint directory run is `make lint-loop-task-implementer` (controller, T4). Line anchors in the spec are against base `7e481569`; find code by name.

## Review focus (for the final whole-branch rounds)

- **Exact-sentence pins** (spec 2.5.1 L6): S1, S1b (H10), S2 (H11), S3 (H09), S4, S13, S14 (I02, I04), S5 to S12 (H12). House-style backticks around `finding_text`, `Location`, field names, or markdown inside a pinned sentence silently break the pin; whitespace is collapsed on both sides, nothing else is normalized. S12 and S10 to S11 are verbatim from the spec.
- **Mutants that earlier rounds showed surviving**: C34 (`nullcontext` lock survives unless all 8 answers are asserted `QUALIFYING`), C35 (reset the cache and `sys.modules` before **every** load; plant path built in the child), C36 (sibling ran exactly once; the `_loading`-not-cleared mutant is killed by C28), C33 (reset `sys.dont_write_bytecode` to `False` before the classify call), C31 (exactly one `ast.Try` whose `finalbody` clears `_loading`, and its `body[0]` is `_loading = True`), C03/C05 (the **hashable** `str` double), C12 (the words that really kill each term, C32 pins the rest), C13 (names that must qualify, including `lossless` and the 11 identifiers), C37 (two token views).
- **Matching modes** per term (substring, edge, prefix, whole token with `s?(sums?)?`) and the two token views (spec 2.2 g, o): the constants are pinned verbatim by C32 and by the doc test H05 in both directions.
- **Doc/code single sources**: the outcome table against `COMPARE_REASONS`, `COMPARE_RESULT_OF_REASON` and the three retry constants (H02, H07); the 14 `PROPOSED_BLOCKING` literal is a change detector, not a derivation; bounds `1..2` and never `0..2` anywhere in the doc (H03).
- **Fail-closed behaviour** on every odd input; a failed sibling load is never cached and is retried (K7); `KeyboardInterrupt` and `GeneratorExit` propagate, everything else is `NOT_QUALIFYING`.
- **Honest wording of the disclosed residuals** K1 to K8 and the doc's `[R1:...]` to `[R12:...]` set.

## Tasks

### T1a `[CODE]` classifier rules, vocabulary and gate snapshot (C01 to C24, C30, C32, C37)

- **Files (new):** `skills/loop-task-implementer/scripts/classify_performance_finding.py`; `skills/loop-task-implementer/tests/test_classify_performance_finding.py`. Model the file shape and the by-path loader of the test on
  `scripts/classify_incident_preventive_action.py` and `tests/test_classify_incident_preventive_action.py:19-24`.
- **Failing tests first** (spec 4.1; each row names its mutant; write them all, then see the module-missing collection error on the base, then add the module piece by piece and watch each group go green):
  - `C01 C02 C03 C04 C05 C06`: baseline, single-fault matrix, verdict by **equality** (including an instance of ``class S(str): __eq__ = lambda s, o: True; __hash__ = str.__hash__``), the report-format pin (exactly one template line, line 39 today), exact area (same hashable double), identity check for the flag.
  - `C07 C08 C09 C10`: type/length/control characters (and the `str` subclass), NFKC before ASCII, length caps before and after NFKC (spy on `unicodedata.normalize` through the module attribute), the six-character fold (`_FOLD` keys exactly `{0x2014, 0x2013, 0x2018, 0x2019, 0x201C, 0x201D}`).
  - `C11 C12 C13 C14 C15 C16 C17 C18 C19`: every exclusion entry by its own mode (infra prefix, security substring, edge prefix **and** suffix with the entry inside a token **qualifying**, crypto prefix, short whole token; PascalCase forms for letters-only entries), C12 (**88 words x 2 areas = 176 parametrized cases**, word list in spec section 3), over-matching and must-qualify names (C13 includes `lossless` and the 11 identifiers), `scal`/`index`/`instance` not global, DB `index` as substring, `certif`, "none found"/blank/tokenless, disclosed residuals (C19 passes on the base's absence by design; it documents K1).
  - `C20 C21 C22 C23 C24`: gate decision equals `validate_benchmark_gate` over a corpus of at least 20 exact-built-in gates (oracle loaded under `benchmark_gate_oracle_classifier_test`), exact types plus a plain snapshot (spy), size caps and the integer magnitude cap (`2**63` and `-2**63` rejected, `2**63 - 1` reaches the spy), no mutation and no raise on a hostile gate, odd argument grid.
  - `C30`: cheap rejects never call `_load_gate` (substitute it with a function that fails the test).
  - `C32`: literal pins: `_AREAS`, the five stem groups (`_INFRA_STEMS`, `_SECURITY_SUBSTRINGS`, `_SECURITY_EDGE_TERMS`, `_CRYPTO_PREFIXES`, `_SHORT_TOKEN_STEMS`), the three patterns (`.pattern` strings printed raw in spec 2.2), `_FOLD`, `_MAX_TEXT_CHARS`, `_GATE_KEYS`, the three gate caps, and the **value** of `_SIBLING_MODULE_NAME`.
  - `C37`: the camel view as a second token view (camel-only catches, `SHAsum` contiguous-only catch, `ThreadPool` rejects and `threadpool` qualifies, `MyK8sCluster` qualifies, edge mode, 20 ordinary identifiers qualify, camel view not applied to rule h or i).
- **Implementation** (spec 2.2, rules a to m and o, and the constants line; the vocabulary lists are copied from rule g **verbatim**, recount them: 17 infra, 32 substrings, 13 edge terms, 6 crypto prefixes, 4 short stems): module constants as pinned; verdict by equality of two literals; `type(x) is str`; fold table after NFKC; ASCII and control tests; the two token views (`_TOKEN_RE` findall on the lowercased text, `_CAMEL_RE` findall on the text before lowercasing); rules per group; DB `index`; none-found; gate snapshot of exact built-in types with the caps and the magnitude cap; decision order of rule l (flag, verdict, area, text, snapshot and caps, then validation). Include `_gate_module = None`, `_sibling_path()`, `_load_gate()` and `_SourceOnlyLoader` (get_code override, no cache read or write; see T1b for the lock): in T1a `_load_gate()` is the plain source-only by-path load with the cache, **without** the lock, the `_loading` guard or the `BaseException` handling beyond what C20 to C24 need (T1b adds them; T1b must not be committed before the whole of T1a is green). The classifier body already wraps the decision in the `BaseException` catch (re-raising `KeyboardInterrupt` and `GeneratorExit`) so C24 can pass.
- **Command:** `python3 -m pytest skills/loop-task-implementer/tests/test_classify_performance_finding.py -q -k "not (C25 or C26 or C27 or C28 or C29 or C31 or C33 or C34 or C35 or C36)"`, or run the whole file once T1b's tests exist (T1b owns the rest). Plus `python3 -m ruff check skills/loop-task-implementer/scripts/classify_performance_finding.py skills/loop-task-implementer/tests/test_classify_performance_finding.py`.
- **Expected:** red on the base (module missing, collection error); green for the 27 T1a test functions (C12 expands to 176 cases); the three existing classifier test files (194 tests) still pass.
- **Mutants to prove on scratchpad copies** (spec 4.1 mutant columns): at minimum a plain `isinstance` for `str` (C03, C05, C07), the edge rule as a substring (C13), the camel view dropped (C12, C37), `asc` test before NFKC (C08), the fold removed (C10), caps removed (C22).
- **Commit:** `C4e T1a: classify_performance_finding rules, vocabulary and gate snapshot`.

### T1b `[CODE]` loader hardening, lock, re-entry, process-level tests (C25 to C29, C31, C33 to C36)

- **Files (edit):** the two files of T1a. No other file.
- **Failing tests first** (spec 4.1):
  - `C25` in-process: `_sibling_path` and `_gate_module` substituted via `monkeypatch`; `SystemExit`, `ValueError` give `NOT_QUALIFYING` and leave the name out of `sys.modules`; `KeyboardInterrupt` and `GeneratorExit` propagate with the cache unset.
  - `C26 C27 C29` subprocess (`sys.executable -I -B`, temp copy): copied alone (no sibling), broken-sibling variants (raises, `sys.exit(3)` with child return code 0, `SyntaxError`, missing or non-callable `validate_benchmark_gate`), by-path load against a decoy `benchmark_gate.py` that is genuinely tried first.
  - `C28` a failed load is not cached and the next call recovers; the same test kills a `_loading` flag that is not cleared on failure (it also covers C36's flag mutant).
  - `C31` AST: import set within the allowed nine; no `open`/`subprocess`/`os`/`eval`/`exec`; **exactly one** `ast.Try` in `_load_gate` whose `finalbody` assigns `_loading = False`, and its `body[0]` is `_loading = True`.
  - `C33` no bytecode written (child without `-B`, env variables removed, preconditions asserted **in the child**, `sys.dont_write_bytecode` set `True` only around the import and back to `False` before the classify call).
  - `C34` 8 daemon threads on a `Barrier(8, timeout=20)`: marker exactly 1 byte **and** all 8 answers `QUALIFYING` **and** `_gate_module` set.
  - `C35` planted bytecode, four phases in one child with the reset (`_gate_module = None` and `sys.modules.pop(_SIBLING_MODULE_NAME)`) before **every** load and the saved shipped loader restored; plants built in the child; stock loader answers `QUALIFYING`, shipped answers `NOT_QUALIFYING`, for both the unchecked-hash and the timestamp pyc.
  - `C36` re-entrant call: pinned module name registered before exec, the sibling body calls the classifier with the same valid arguments, appends one byte to a marker as its first statement; asserts thread dead, inner `NOT_QUALIFYING`, outer `QUALIFYING`, `_loading` false, **marker exactly 1 byte**.
- **Implementation** (spec 2.2 j, n): `_SourceOnlyLoader.get_code` (compile the source just read, consult no cache, no `path_stats`) and `set_data` returning `None`; `_load_lock = threading.RLock()` and `_loading = False`; `_load_gate()` order: cache check, lock, cache **re-check**, `_loading` test (raise on re-entry), then `try:` whose **first statement** is `_loading = True`, load, register in `sys.modules` before `exec_module`, pop and re-raise on any `BaseException`, require a callable `validate_benchmark_gate`, cache only a fully loaded module, `finally: _loading = False`. The not-fork-safe remark is a comment and K7, untested.
- **Command:** `python3 -m pytest skills/loop-task-implementer/tests/test_classify_performance_finding.py -q` (whole file; subprocess tests take a few seconds each on a loaded machine). Also run C33 and C35 once under `PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX=<a scratchpad dir>` to prove the `make` environment does not make them vacuous. Plus ruff on both files.
- **Expected:** C25 to C29, C31, C33 to C36 red before the implementation (on T1a's commit: no lock, no guard, loader unhardened), then all 37 test functions green and 176 C12 cases; existing classifier tests untouched and green.
- **Mutants to prove on scratchpad copies:** default `SourceFileLoader` (C33, C35), `nullcontext` lock (C34, answers only), lock without the second cache check (C34, marker 8), no `_loading` guard (C36, marker count), flag not cleared in `finally` (C28), `_loading = True` moved above the `try` (C31), `except Exception` instead of `BaseException` (C25, C27), `import benchmark_gate` (C29).
- **Commit:** `C4e T1b: classify_performance_finding loader, lock and re-entry guard`.

### T2 `[CODE]` handoff doc and its tests (H01 to H12)

- **Files (new):** `docs/skill-framework/shared/performance-review-handoff.md`; `skills/loop-task-implementer/tests/test_performance_review_handoff_doc.py`. Nothing else (no matrix row, no README, no index).
- **Failing tests first** (spec 4.2; all fail on the base because the file is absent): `H01` title and the ten H2 headings (L1); `H02` outcome table: 30 rows, reason set equals `COMPARE_REASONS`, `Result` equals `COMPARE_RESULT_OF_REASON`, `Retry` against the three code sets, finding columns, `Basis` PROPOSED for exactly the five, conditional rows exactly `TRACE_MISMATCH` and `BASE_NONZERO_EXIT`, the **literal of 14** `PROPOSED_BLOCKING`, `Class` consistency; `H03` the nine-row gate parameter table (cell grammar of L5) and no `0..2`; `H04` the sixteen envelope fields, `regression_gate` `null`, `max_files_per_run` `4`; `H05` constants lines (L2) set equality in both directions with the script; `H06` residual labels `[R1:...]` to `[R12:...]` against the module docstring and `[K1]` to `[K8]`; `H07` the three retry lines (L3); `H08` link check (`scripts/validate_references.py --files` as a subprocess, no `superpowers` target); `H09` the budget table (five rows) executed against the validator, S3, the L5a outside and boundary values; `H10` S1 and S1b in `## Status` (**the test body carries the C4f comment**); `H11` S2; `H12` S5 to S12 (comment: S12 names C4f).
- **Implementation:** write the doc to the layout contract of spec 2.5.1 and the content of spec 5 and 5.1: "**Normative.**" opening in the voice of `incident-rca-handoff.md`; the ten H2 sections in order; the L2 constant lines copied from the script constants (not retyped from memory: generate them from the module in a scratch script and paste); the 30-row table of spec 2.5 verbatim; the L5 tables; the 14 non-pinned envelope Value cells and the checklist from spec 5.1; the L6 sentences as **exact plain text with no backticks or markup inside**; the L3 lines; the L4 bullets (12 docstring labels read from `benchmark_gate.py`, 8 K labels); open questions 1 to 10, 14, 16 in the residuals. Read the parent at its absolute path for anything spec 5.1 does not embed. The doc links only to files that exist (`../../../skills/loop-task-implementer/scripts/classify_performance_finding.py` and its test, `benchmark_gate.py`) and never to `docs/superpowers/`.
- **Command:** `python3 -m pytest skills/loop-task-implementer/tests/test_performance_review_handoff_doc.py -q`; `python3 scripts/validate_references.py --files docs/skill-framework/README.md docs/skill-framework/shared/*.md`; ruff on the test file. `git add` the new doc **before** running any packaging test (memory `reference_make_lint_baseline`).
- **Expected:** red on the base (file missing); green for 12 test functions; the reference check exits 0.
- **Mutants to prove on scratchpad copies of the doc:** a stale `0..2`, a dropped reason row, a conditional row made unconditional, a backtick inserted inside S2, S12 paraphrased, a constant item added without the code, a link into `docs/superpowers/`.
- **Commit:** `C4e T2: performance-review-handoff doc and its tests`.

### T3 `[CODE]` condition 9 statements in `incident-rca-handoff.md` (I01 to I05)

- **Files:** edit `docs/skill-framework/shared/incident-rca-handoff.md` (only the statements of spec 2.6: the `:129` row, the `## Reviewer Blocking-standard condition 9` section including the new paragraph and S13, S14, S4, and the path-list sentence's by-reference clause); new `skills/loop-task-implementer/tests/test_incident_rca_handoff_condition9.py`.
- **Failing tests first** (spec 4.3): `I01` the section names `incident_rca_origin`, `performance_review_origin` and `benchmark_gate` (fails on the base); `I02` the `:129` row has S14 and not "the key Reviewer condition 9 gates on", the section has S13 and not the flat "For any task whose ..." phrase; `I03` every origin key of `reviewer.md` condition 9 (block from the line `9. ` to the next `10. ` line or end of file) appears in the doc (**passes on the base by design**); `I04` `migrations/**`, `alembic/**`, `*.sql` and S4 in the section; `I05` the 22-pattern path sets of `reviewer.md` and the doc agree (extraction by the two anchors of spec I05, whitespace-normalized, the additions are the backticked items of the new paragraph that contain `/` or `*`; the path-list sentence carries no backticked item beyond the 22). **I05 also passes on the base (22 = 22) by design.**
- **Implementation:** apply spec 2.6 exactly: S14 in plain text at `:129` (no bold), S13 replacing the flat sentence, the new paragraph "**Origin set and path set after C4.**" placed **after** the sentence that lists the 22 patterns (so the first `matching` is the list sentence), with both "once C4f lands" claims inside it, S4 in the sentence that states the prefix, the path-list sentence untouched except for citing the additions by reference **without backticks**. No other line of the file changes. The new paragraph links `performance-review-handoff.md`.
- **Command:** `python3 -m pytest skills/loop-task-implementer/tests/test_incident_rca_handoff_condition9.py -q`; the reference check of T2; ruff on the test file.
- **Expected:** I01, I02, I04 red on the base, I03 and I05 green on the base and after; all five green after.
- **Mutants to prove on scratchpad copies:** the stale `:129` wording kept (I02), the flat origin sentence kept (I02), the additions omitted (I04), a pattern added to a copy of `reviewer.md` condition 9 (I05), a fourth origin key (I03 cannot see it; the spec says so), S4 reverted to "all three origins" (I04).
- **Commit:** `C4e T3: condition 9 statements of incident-rca-handoff and their tests`.

### T4 `[CONTROLLER]` gates, reviews, PR

Not for an implementer. The controller, in the worktree: commits the spec and this plan **by explicit path**; runs `make lint-loop-task-implementer` (the whole `tests/` directory, includes the three new files; background, on a loaded machine); the three existing classifier test files; `python3 -m scripts.registry validate`; `make generate-check` (regression check only: no input changed); `python3 scripts/validate_references.py --files docs/skill-framework/README.md docs/skill-framework/shared/*.md`; `python3 -m ruff check .`; the full `make lint` where the machine allows, remembering the baseline: a pristine HEAD already fails `test_sb_wheel_smoke`, a stale `cli/sb/_registry_snapshot` gives false dangling-link failures, and **new docs must be `git add`ed before the packaging tests** (memory `reference_make_lint_baseline`); the Snyk fallback (record "Snyk Code scan not run: not enabled for the org" in the PR and rely on ruff on the new files); `graphify update .`; confirms `.gitignore` and `.ignore` are neither staged nor committed; whole-branch adversarial review rounds until clean; pushes; opens the PR (body: scope, the five PROPOSED outcome classes for the user to confirm, the disclosed residuals K1 to K8, "nothing calls the classifier until C4f", the C4f hand-over list of spec 9.1, what is not in scope); checks CI.

## Dependency audit

| Task | Reads a prior task's output / edits the same file or section? | Depends on |
|---|---|---|
| T1a | new script and new test file; reads `benchmark_gate.py` (read-only, loaded by path as oracle and by the script) | none |
| T1b | **same two files as T1a**; adds the lock, guard and process-level tests | T1a |
| T2 | new doc and new test file; links the script and its test (must exist); H05 imports the script's constants; H02 to H09 import `benchmark_gate` | T1b (link targets; constants final) |
| T3 | edits `incident-rca-handoff.md` (a different file from T2); the new paragraph links the T2 doc (link target must exist); new test file | T2 |
| T4 | everything | T1a to T3 |

Hidden edges checked: C32 and H05 pin the constants, so the constants must not change after T1a without editing both (T1b only adds `_load_lock`, `_loading`, which neither pins); the doc's L2 constant lines must be generated from the **final** script (hence T2 after T1b); `incident-rca-handoff.md` links the T2 doc and H08/the reference check would fail otherwise (hence T3 after T2); I03 and I05 pass on the base by design and become the guard for C4f; H10 and H12 comments tell C4f to edit them in the same commit; the classifier test and the doc test load `benchmark_gate.py` under distinct module names (no `sys.modules` clash with the nine existing benchmark-gate test modules); `benchmark_gate.py` is **not** edited by any task, so the harness-hash tests are unaffected.

**File overlap:** the only shared file is the pair T1a and T1b (serial, same implementer, never concurrent). T2 and T3 touch disjoint files; all three new test files live in the shared directory `skills/loop-task-implementer/tests/` under unique names, and no existing test file is edited.

**Waves** (a linear chain; the spec's order): W0 T1a, W1 T1b, W2 T2, W3 T3, W4 T4. Nothing runs in parallel: T2 needs the final script constants, T3 needs the T2 link target, and two tasks never edit the same file at the same time.

## Self-review

- **Spec coverage by test id.**
  - T1a: C01, C02, C03, C04, C05, C06, C07, C08, C09, C10, C11, C12, C13, C14, C15, C16, C17, C18, C19, C20, C21, C22, C23, C24, C30, C32, C37 (27 functions).
  - T1b: C25, C26, C27, C28, C29, C31, C33, C34, C35, C36 (10 functions). T1a + T1b = **37 classifier tests, C01 to C37, each exactly once**; C12 is 176 cases (88 words x 2 areas).
  - T2: H01, H02, H03, H04, H05, H06, H07, H08, H09, H10, H11, H12 (**12**).
  - T3: I01, I02, I03, I04, I05 (**5**).
  - Total **54 test functions in three new files**. Spec traceability (4.5): conditions 1, 2, 5 and the text rules -> T1a; load, failure, source-only, lock and re-entry -> T1b; doc structure, tables, constants, labels, retry, links, bounds, Status paragraph, caller sentences -> T2; condition 9 statements and the path set -> T3.
  - Spec sections: 2.2 rules a to m, o -> T1a; rules j, n and K7 -> T1b; 2.5, 2.5.1, 5, 5.1 -> T2; 2.6 -> T3; 2.7 (caller conventions) -> T2 (S2, S5 to S9); section 3 acceptance rows -> the test rows that reproduce them (T1a, T1b); section 9.1 -> not implemented (C4f), only carried by the doc comments of H10/H12 and the PR body (T4).
- **Placeholders:** none. Every task names files, failing tests with their mutants (in the spec's tables), the implementation rule by spec reference, a command and an expected result. The only two items deliberately left to the implementer are the exact test source text and the doc prose, both fully constrained by the spec's tables, layout contract and pinned sentences. T1a's plain `_load_gate` is declared, owned by T1b, and not a scaffold that raises.
- **Name consistency** (used identically in the spec and here): `classify_performance_finding`, `_VERDICT`, `_RENDERED_VERDICT`, `_AREAS`, `_MAX_TEXT_CHARS`, `_FOLD`, `_TOKEN_RE`, `_CAMEL_RE`, `_INFRA_STEMS`, `_SECURITY_SUBSTRINGS`, `_SECURITY_EDGE_TERMS`, `_CRYPTO_PREFIXES`, `_SHORT_TOKEN_STEMS`, `_SHORT_TOKEN_RE`, `_DB_INDEX_FRAGMENTS`, `_GATE_KEYS`, `_MAX_GATE_STRING_CHARS`, `_MAX_GATE_LIST_ITEMS`, `_MAX_GATE_INT_ABS`, `_SIBLING_MODULE_NAME` (`_classify_performance_finding_benchmark_gate`), `_SourceOnlyLoader`, `_load_lock`, `_loading`, `_gate_module`, `_sibling_path`, `_load_gate`; test modules `classify_performance_finding_under_test`, `benchmark_gate_oracle_classifier_test`, `benchmark_gate_oracle_handoff_doc_test`; files `test_classify_performance_finding.py`, `test_performance_review_handoff_doc.py`, `test_incident_rca_handoff_condition9.py`; pinned sentences S1, S1b, S2, S3, S4, S5 to S12, S13, S14.
- **Counts to re-check at the end of each task** (grep or script, never by eye): 17 / 32 / 13 / 6 / 4 vocabulary entries; 88 C12 words; 30 outcome rows with 14 `PROPOSED_BLOCKING` and 5 `PROPOSED`; 22 path patterns in I05; 12 `[R<n>:<slug>]` labels; 16 envelope fields; nine gate-parameter rows; five budget rows.

## Questions for the controller

1. The spec's task table has one classifier task (T1); this plan splits it into T1a and T1b (same files, serial) to keep each implementer dispatch reviewable. Confirm, or merge them.
2. The five PROPOSED outcome classes (spec open question 1) are written as `PROPOSED` rows in the doc; the implementer does not decide them. Confirm the defaults before T2 is dispatched, or accept the change of the H02 literal later.
