# Performance review → executor handoff (shared)

**Normative.** Reference doc for the `performance-review → loop-task-implementer` handoff: the selection bar,
the classification function's documented contract, the benchmark gate and symbol rules, the
envelope-population mapping, the outcome table for a gate result, the completion rule, the obligations on the
caller of `compare`, and the disclosed residuals. The escalation matrix
([cross-skill-escalation.md](cross-skill-escalation.md)) has no room for this content; it holds the forward and
reverse rows of this handoff.

## Status

The handoff is wired into the `loop-task-implementer` workflow, and the two escalation rows and the
docs/README.md routing line are in place. Where each part lives:

- **Authoring.** Whoever authors a handoff from a report selects rows (see Selection bar). No workflow step calls
  `classify_performance_finding`: the loop receives no report.
- **Orchestrator.** [`orchestrator.md`](../../../skills/loop-task-implementer/workflow/orchestrator.md): the budgets (§3), the latch and the
  expected `harness_sha256` (§4), the gate run (§6a), lens order (§7), unresolved items (§9), the immediate
  escalation of a rejected gate (§10, §11), staleness (§14), the positive completion rule (§17) and escalation
  (§19). [`orchestrator-lifecycle.md`](../../../skills/loop-task-implementer/workflow/orchestrator-lifecycle.md) ("Gated tasks") and rank 2 of
  [`precedence.md`](../../../skills/loop-task-implementer/reference/precedence.md) carry the completion side.
- **Reviewer.** [`reviewer.md`](../../../skills/loop-task-implementer/workflow/reviewer.md): "Benchmark gate", Blocking-standard conditions 9 and
  10, and the Lens A instructions for gated tasks.
- **Builder.** [`builder.md`](../../../skills/loop-task-implementer/workflow/builder.md): `benchmark_gate` handling.
- **Harness.** [`benchmark_gate.py`](../../../skills/loop-task-implementer/scripts/benchmark_gate.py).

Reviewer condition 9 applies to performance tasks too: its origin set includes `performance_review_origin: true`
and any `benchmark_gate` key, and its path set includes `migrations/**`, `alembic/**` and `*.sql` (see
[incident-rca-handoff.md](incident-rca-handoff.md)).

Gating is Orchestrator, Reviewer and Builder instruction text, not validator code. The provisioning procedure
has not been run end to end against a real venv and a real project install.

## Selection bar

Not every row of a `performance-review` report becomes a `loop-task-implementer` task. A row qualifies only
when `classify_performance_finding` (see below) returns `QUALIFYING`, i.e. **all five** of the following hold:

1. The report verdict is `Fail — regression risk` (with the em dash), bare or as the rendered verdict line of
   [report-format.md](../../../skills/performance-review/reference/report-format.md).
   `Pass with findings` does not qualify.
2. The row's focus area is exactly `Algorithmic complexity`, `N+1` or `DB behavior`. `Memory`,
   `Downstream fanout`, `Cache`, `Concurrency` and `Connection pools` do not.
3. The row's `finding_text` passes the text preconditions and hits no infrastructure, capacity or
   security-weakening exclusion.
4. A benchmark gate for the row is accepted by `validate_benchmark_gate`.
5. The reviewed content is not an in-flight task: `reviewed_content_is_in_flight_task is False`.

A row that fails any one of these stays in the report for a human to read; it is never silently dropped, and
it never becomes an autonomous task by default.

Caller conventions, applied by whoever authors the handoff and **not code-enforced**:

- Classify only rows of a `Fail — regression risk` report, in the three areas, whose Finding cell is not
  `None found`. The verdict is report-level, so row selection within a `Fail` report is the caller's judgment.
- finding_text is the row's second cell, one space, then the Finding cell; the Location cell is not part of it.
- Pass the verdict line unpadded: a trailing space or newline is a `NOT_QUALIFYING`.
- `reviewed_content_is_in_flight_task` is the handoff author's lookup: pass `False` only when the lookup
  affirmatively ran and returned nothing, and `None` on any error.
- Derive the symbol with `benchmark_symbol_from_location(Location)` and put exactly that symbol in the gate's
  `benchmark_symbol`. `None` means no gate can be built, so the row never reaches the classifier.
- Build the gate from exact built-in types, and build the envelope and `gate_sha256` from your **own**
  validated normalized copy of it.
- `repo_root` is caller-supplied, and `target` goes through `validate_task_target`.

## classify_performance_finding

Implemented at
[`skills/loop-task-implementer/scripts/classify_performance_finding.py`](../../../skills/loop-task-implementer/scripts/classify_performance_finding.py)
and tested at
[`skills/loop-task-implementer/tests/test_classify_performance_finding.py`](../../../skills/loop-task-implementer/tests/test_classify_performance_finding.py).
This doc cites the contract; the module and its tests are authoritative for behavior.

- **Signature:**
  `classify_performance_finding(verdict, area, finding_text, benchmark_gate, reviewed_content_is_in_flight_task) -> Literal["QUALIFYING", "NOT_QUALIFYING"]`
- **Reads** one sibling file, `benchmark_gate.py`, lazily, once per successful load (a loaded module is cached
  under a lock). A failed load is not cached: the next call retries it and re-executes the file. It reads no
  bytecode cache and writes nothing.
- **Fail-closed.** Anything unexpected is `NOT_QUALIFYING`. It never raises on any argument value or any
  failure of that load, except `KeyboardInterrupt` and `GeneratorExit`. It does not defend against a sibling
  that ends the process or never returns: the sibling is trusted installed code, not input.

Rules, each pinned by a test:

- **(a) Verdict forms.** Equality with one of two strings, the verdict literal or the verdict line rendered as
  `**Verdict: ` + literal + `**`. No regex, no trimming, no NFKC on the verdict.
- **(b) Area.** Equality with one of the three area literals; no trimming, no casefolding.
- **(c) In-flight flag.** An identity check against `False`; `0`, `None`, an empty string and `True` fail.
- **(d) Text.** An exact `str` of at most 1000 characters, then NFKC, then the fold, then at most 1000
  characters again, ASCII, no code point below 32 or equal to 127, and at least one token.
- **(e) Fold.** The parent design left the em dash unmapped; this function folds six punctuation characters
  (the em dash, the en dash and the four curly quotes) to ASCII after NFKC. Every other non-ASCII character
  rejects the text. The verdict is not folded.
- **(f) String types.** Every `str` argument must be of exactly that type; a `str` subclass fails.
- **(g) Exclusion groups.** A text is excluded when any token of any view hits any group: infrastructure
  and capacity stems match a token **prefix**; security substrings match **anywhere** in a token; edge terms
  match the **start or end** of a token; crypto prefixes match a token **prefix**; short stems match a
  **whole token**, with an optional plural `s` and an optional `sum` or `sums` suffix.
- **(h) `DB behavior` index.** For that area only, `index` or `indice` anywhere in a token excludes, so
  `unindexed` is caught.
- **(i) Blank and "none found".** A text with no token, or with the token sequence `none found`, is rejected.
- **(j) Sibling load.** By path, next to the real file of the classifier, with a source-only loader (no
  bytecode read or written), removed from `sys.modules` on any failure; any failure is `NOT_QUALIFYING`.
- **(k) Gate check.** Accepted only when `validate_benchmark_gate` returns a normalized gate and the code `OK`.
  The classifier reads neither the origin flag, the symbol nor the path of the gate.
- **(l) Order.** In-flight flag, verdict, area, text, gate snapshot and caps, then the validation, the only
  step that loads code.
- **(m) Gate argument.** An exact `dict` of at most 8 allowed exact-`str` keys. Each value is an exact `str` of
  at most 4096 characters, an exact `list` of at most 4 such strings, an exact `int` of magnitude below
  `2**63`, or an exact `float`; `bool`, `Fraction`, `Decimal` and every subclass are rejected. Anything else is
  `NOT_QUALIFYING` without calling the validator, which receives a fresh plain copy.
- **(n) Concurrent and re-entrant calls.** The first load runs once under a reentrant lock; a re-entrant call
  from the loading thread is `NOT_QUALIFYING`, not a deadlock. The lock is not fork-safe.
- **(o) Token views.** Three: the contiguous lowercase tokens; the tokens split on case boundaries and between
  letters and digits (`MyTlsConfig` gives `my`, `tls`, `config`); and every run of two or more capitals that is
  followed by a plural `s` or by `v` and digits, with no further lowercase letter (`userACLs` gives `acl`,
  `useTLSv1` gives `tls`), because the case split would hand the last capital to the suffix. Exclusion groups
  apply to all three views; rules (h), (i) and the at-least-one-token test use the contiguous view only.

The constants (a test compares each line with the module, in both directions; the `_FOLD` items are code
points, every other item is the literal string):

`_VERDICT`: `Fail — regression risk`

`_AREAS`: `Algorithmic complexity`, `N+1`, `DB behavior`

`_INFRA_STEMS`: `autoscal`, `capacit`, `provision`, `hardware`, `terraform`, `helm`, `kube`, `k8s`, `ingress`, `dns`, `partition`, `shard`, `replica`, `vacuum`, `migrat`, `schema`, `pool`

`_SECURITY_SUBSTRINGS`: `crypt`, `auth`, `argon`, `credential`, `password`, `passwd`, `secret`, `sanitiz`, `permission`, `token`, `verif`, `certif`, `hmac`, `kerberos`, `cipher`, `nonce`, `ecdsa`, `x509`, `pkcs`, `bearer`, `secur`, `privileg`, `jwt`, `saml`, `openssl`, `libssl`, `boringssl`, `certbot`, `certmanager`, `aesgcm`, `aesni`, `aescbc`

`_SECURITY_EDGE_TERMS`: `mfa`, `tls`, `jwe`, `jws`, `jwk`, `oidc`, `ldap`, `totp`, `2fa`, `md5`, `kdf`, `csrf`, `xsrf`

`_CRYPTO_PREFIXES`: `ssl`, `rbac`, `rsa`, `sso`, `salt`, `otp`

`_SHORT_TOKEN_STEMS`: `acl`, `cert`, `aes`, `sha`

`_DB_INDEX_FRAGMENTS`: `index`, `indice`

`_FOLD`: `U+2013`, `U+2014`, `U+2018`, `U+2019`, `U+201C`, `U+201D`

`_MAX_TEXT_CHARS`: `1000`

**Caller contract for the gate.** Pass exact built-in types (JSON-decoded data is). The classifier returns a
label only, never the normalized gate: build the envelope and `gate_sha256` from your **own** validated
normalized copy (`normalized, code = validate_benchmark_gate(copy)`), not from the object you passed in, which
you might mutate afterwards.

**Over-matching is the safe direction**, and costs recall: `author`, `authors`, `authored`, `authorization`,
`authentic`, `unauthenticated`, `secretary`, `tokens`, `tokenize`, `tokenizer`, `verify`, `verified`,
`verification`, `permissions`, `sanitize`, `cryptic`, `sslx`, `tlsx`, `salted`, `saltwater`, `decipher`,
`secure`, `security`, `securities`, `privilege`, `pooled` and `pooling` are all `NOT_QUALIFYING`. `session`,
`hash`, `cookie` and `login` are deliberately not stems.

## Gate and symbol

The gate is `specialist_inputs.benchmark_gate`, validated lexically (no filesystem) by
`validate_benchmark_gate` in
[`benchmark_gate.py`](../../../skills/loop-task-implementer/scripts/benchmark_gate.py).

| Key | Default | Accepted values |
|-----|---------|-----------------|
| `command` | required | - |
| `benchmark_paths` | required | - |
| `benchmark_symbol` | required | - |
| `warmup_runs` | 1 | 1..2 |
| `repeats` | 6 | 4, 6, 8 |
| `per_run_timeout_seconds` | 80 | 10..300 |
| `min_improvement` | 0.10 | 0.05..0.90 |
| `max_noise` | 0.10 | 0.02..0.30 |
| `budget_cap_seconds` | - | 1800 |

`benchmark_paths` is a list of exactly one repository-relative ASCII `.py` path of at most 200 characters whose
basename looks like a benchmark, under a `benchmarks`, `bench`, `perf` or `performance` directory, with no
denied (credential or tool-configuration) component; `benchmark_symbol` is an ASCII identifier of 3 to 64
characters. The module owns the exact rules.

The budget cap is `(warmup_runs + repeats + 3) * 2 * per_run_timeout_seconds <= 1800`. It budgets the child
time of one `compare` only, not the Orchestrator's wait.

| warmup_runs | repeats | per_run_timeout_seconds | Code |
|-------------|---------|-------------------------|------|
| 1 | 6 | 80 | `OK` |
| 1 | 8 | 75 | `OK` |
| 1 | 8 | 76 | `BUDGET_REJECTED` |
| 2 | 8 | 69 | `OK` |
| 2 | 8 | 70 | `BUDGET_REJECTED` |

The 75 and 69 second figures hold only at repeats 8.

**Symbol.** `benchmark_symbol_from_location(location)` in the same module derives the symbol the benchmark must
reference from the finding's `Location`; its docstring owns the rules, and `None` means no gate can be built.
**The check for a non-Python file sits there, not in the classifier**: that function rejects a `Location` whose
file has a non-`.py` extension, but an extensionless file (`bin/deploy`, `Makefile`) and a bare dotted name with
an extension it does not list (`orders.rake`) pass. The classifier takes no `Location` and does not bind the
gate's symbol to it (residual K6), so the handoff author must derive the symbol with that function.

**Command.** `validate_benchmark_command` is layered. Layer 1 is a copy of the `bug-diagnosis` repro-command
validator, pinned by a parity test. Layer 2 is strictly narrower: the command starts with
`pytest` or `python3 -m pytest`, the only options are `-q` and `--no-header`, there is exactly one positional
argument, equal to the benchmark path or to that path followed by `::` and an ASCII identifier, and it carries
no `=`. The string is only the handoff record: the harness builds its own argv and never executes it.

**Lint.** `validate_benchmark_content` is an allowlist AST lint of the benchmark file.
The AST lint is a tripwire: allowlists are still evadable, the code under test is not linted, and the controls
that do not depend on enumerating names are the trace, the exports and human acceptance. Known routes include
`string.Formatter().get_field`, `type()`-built context managers and objects reached through the code under
test; a constant digest and a dead reference also pass it.

**Trace and tripwire.** One untimed run per side counts line and jump events in the traced code set (the test
body and its decorator chain), and each side reports through a harness-owned result file with a per-run nonce.
`TRACE_UNAVAILABLE` is returned only when both sides report the same unavailability. A separate textual
tripwire over the added lines outside the benchmark file looks for twelve tokens plus the benchmark's own path
(`BENCHMARK_AWARE_CODE`).

## Envelope-population mapping

A qualifying row is authored into the existing legacy `implementation_task` envelope (the 16 fields of
`skills.yaml`; no new typed artifact and no registry change). Each qualifying row is its own task.

| Field | Value |
|-------|-------|
| `task_id` | the existing task-id convention with the suffix `perf_finding_id`, `canonical_payload_digest({"area", "location", "report_ref"})[:12]` (`scripts/registry/assessment_target.py`), so a re-dispatch is detectable |
| `scope` | `"{area}: {location}"`, `location` being the row's `Location` with one surrounding backtick pair stripped and fully matching `[A-Za-z_][\w.:$#/-]{0,63}` (ASCII, no `..`, no whitespace), else the `area` alone; the finding text is not copied |
| `acceptance_criteria` | synthesized: "Reduce the measured cost of {location} ({area}). The task's `specialist_inputs.benchmark_gate` must report `IMPROVED` by at least {percentage} against the merge-base, the benchmark must emit an unchanged `BENCH_RESULT_DIGEST` and an unchanged trace, and the benchmark and fix require explicit human acceptance." plus the by-reference citation (report reference, area, row index); `{percentage}` is the gate's `min_improvement` as a percentage |
| `request` | synthesized from the same validated `location` and `area` only: "Improve performance of {location} ({area}) — benchmark-gated, per performance-review" |
| `repo_root` | caller-supplied: the repository the Orchestrator already operates in |
| `target` | `validate_task_target(repo_root, <the part of location before "::">)`; `None` falls back to the area-level scope |
| `level_hint` | the same default as any legacy-envelope task |
| `specialist_inputs` | `performance_review_origin: true`; `performance_review_ref` (see below); the area and row index; `perf_finding_id`; `benchmark_gate` |
| `test_framework_hint` | the repository's unit-test runner (C2's discovery order), not the benchmark runner |
| `run_tests` | `true` |
| `max_files_per_run` | `4`: exactly one benchmark file plus up to three source files; unvalidated |
| `deadline` | the same default as any legacy-envelope task, unchanged |
| `session_token_budget` | the same default as any legacy-envelope task, unchanged |
| `output_dir` | the same default as any legacy-envelope task, unchanged |
| `regression_gate` | `null`, always: a performance task has no command that fails at the base commit, so a populated gate would give `base_test_result: UNEXPECTED_PASS` and a spurious `NEEDS_EVIDENCE` finding on every review dispatch (the reason [incident-rca-handoff.md](incident-rca-handoff.md) gives for the same value) |
| `app_run` | the same default, unchanged (the 16th field, via B7) |

No raw reviewed content, profiling excerpt or finding text reaches any field of the envelope.

The Location is attacker-chosen: it is capped at 64 characters, and its reach into scope, acceptance_criteria
and request is a disclosed residual injection channel.

When the `Location` fails the validation of the `scope` row, `scope`, `request` and `acceptance_criteria` all use
the area-only form: the `area` stands without `{location}`, and the raw `Location` reaches none of the three.

performance_review_ref is a repo-relative path (the same lexical rules as a gate benchmark path, with no .py
requirement) or an ID matching [A-Za-z0-9._-]{1,64}, never the report's H1.

test_framework_hint is the repository's unit-test runner, not the benchmark runner.

## Gate-result outcome table

One row per `compare` reason (`COMPARE_REASONS`). Every finding that comes from a gate result uses the existing
finding schema, and its `evidence` begins with the literal prefix `"benchmark_gate: "`. `finding_builder_authored`
and `finding_pre_existing` are the finding for each value of `benchmark_origin` (`BUILDER_AUTHORED` or
`PRE_EXISTING`, taken from `git ls-tree` on the base commit).

| Reason | Result | finding_builder_authored | finding_pre_existing | Class | Builder-fixable | Retry | Basis |
|---|---|---|---|---|---|---|---|
| `IMPROVED_CLEAR` | `IMPROVED` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | n/a: human acceptance is always required | `no` | `parent` |
| `BELOW_HALF_THRESHOLD` | `NOT_IMPROVED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes | `no` | `parent` |
| `HEAD_NONZERO_EXIT` | `NOT_IMPROVED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes | `no` | `parent` |
| `HEAD_TIMEOUT` | `NOT_IMPROVED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes | `no` | `parent` |
| `HEAD_OUTPUT_TOO_LARGE` | `NOT_IMPROVED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes: the head prints too much, the base did not | `no` | `PROPOSED` |
| `DIGEST_MISMATCH` | `NOT_IMPROVED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes | `no` | `parent` |
| `LINT_REJECTED` | `REJECTED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes: rewrite the benchmark | `no` | `parent` |
| `DIGEST_MISSING` | `REJECTED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes | `no` | `parent` |
| `DIGEST_UNSTABLE` | `REJECTED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes | `no` | `parent` |
| `WORKLOAD_TOO_SHORT` | `REJECTED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes | `no` | `parent` |
| `OVERLAY_REJECTED` | `REJECTED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes | `no` | `parent` |
| `PROTECTED_PATH_CHANGED` | `REJECTED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `b` | yes: stop touching the protected file | `no` | `parent` |
| `TRACE_MISMATCH` | `REJECTED` | `PROPOSED_BLOCKING` | `NEEDS_EVIDENCE` | `b` | yes when builder-authored, no when pre-existing | `no` | `parent` |
| `BASE_NONZERO_EXIT` | `REJECTED` | `PROPOSED_BLOCKING` | `NEEDS_EVIDENCE` | `b` | yes when builder-authored, no when pre-existing | `no` | `parent` |
| `GATE_REJECTED` | `REJECTED` | `PROPOSED_BLOCKING` | `PROPOSED_BLOCKING` | `a` | no: the task's own content; escalate at once (`MISSING_DECISION`) | `no` | `parent` |
| `BENCHMARK_MODIFIED` | `REJECTED` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no: a human decides | `no` | `parent` |
| `BENCHMARK_AWARE_CODE` | `REJECTED` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no: matched lines come from the commit diff (d3 deviation 20) | `no` | `parent` |
| `ISOLATION_REJECTED` | `REJECTED` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no: an environment fault | `human-flag` | `parent` |
| `DIFF_UNCHECKABLE` | `REJECTED` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no: the instrument cannot check this diff | `no` | `PROPOSED` |
| `EXPORT_REJECTED` | `REJECTED` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no: a hostile or broken export is not an ordinary fix | `no` | `PROPOSED` |
| `HOST_BUSY_START` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no | `automatic` | `parent` |
| `HOST_BUSY_END` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no | `no` | `parent` |
| `NOISY` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no | `remeasure` | `parent` |
| `INCONSISTENT` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no | `remeasure` | `parent` |
| `BORDERLINE` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no | `remeasure` | `parent` |
| `BASE_TIMEOUT` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no | `no` | `parent` |
| `BASE_OUTPUT_TOO_LARGE` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no | `no` | `PROPOSED` |
| `UNSUPPORTED_PLATFORM` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no | `no` | `parent` |
| `INVALID_INPUT` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no: a harness fault | `no` | `parent` |
| `TRACE_UNAVAILABLE` | `INCONCLUSIVE` | `NEEDS_EVIDENCE` | `NEEDS_EVIDENCE` | `-` | no: never degrade to a measurement without the trace | `no` | `PROPOSED` |

**What is code-pinned and what is policy text.** A test compares the `Reason`, `Result` and `Retry` columns with
`benchmark_gate.py` (`COMPARE_REASONS`, `COMPARE_RESULT_OF_REASON` and the three retry constants). The
`finding_builder_authored`, `finding_pre_existing`, `Class`, `Builder-fixable` and `Basis` columns are policy
text that no code knows: the test over them is a change detector (literal lists of the blocking, Builder-fixable
and `PROPOSED` reasons, and consistency rules for `Class`), not a derivation from code.

- **Class `a`:** the gate itself is rejected by `validate`, so the fault is the task's own content: either lens
  raises it, and the Orchestrator escalates at once.
- **Class `b`:** a Lens B comparison result that the Builder can be asked to fix.
- `-` means the row raises no blocking finding.

`Basis` is `parent` for a row taken from the parent design and `PROPOSED` for the five rows this handoff
proposes itself; their classes were confirmed as written on 2026-12-03, and the marking records where they came
from. The parent design names one `OUTPUT_TOO_LARGE`, `INCONCLUSIVE` with `NEEDS_EVIDENCE`; the code splits it
by side. `BASE_OUTPUT_TOO_LARGE` keeps that mapping, while `HEAD_OUTPUT_TOO_LARGE` departs from it
(`NOT_IMPROVED`, blocking: the head prints more than the base, which the Builder caused and can fix).
`DIFF_UNCHECKABLE`, `EXPORT_REJECTED` and `TRACE_UNAVAILABLE` are not in the parent design and take the safe
default, `NEEDS_EVIDENCE`.

Notes:

- `HOST_BUSY_END` follows a full run, so it spends the one per-task re-measure (also spent by `attempt=2`).
- `ISOLATION_REJECTED` is retryable only for the triple `(ISOLATION_REJECTED, pre_overlay, INTERPRETER_WRITABLE)`
  and only after a human sets `--allow-writable-interpreter`.
- `ISOLATION_REJECTED` with detail `EXPORT_CHANGED` at stage `ran` is a tamper signal: a human matter, never
  retried.
- `HOST_BUSY_START` is retried automatically on the same exports at most 3 times, at least 60 s apart (the
  module docstring's "Retry budget" owns the numbers).
- An environment fault is not a Builder fault.
- A trace fault maps by side. A result with `trace_fault` set, or `trace_mismatch_seen` true, is also shown to a
  human as a review signal, whatever its row says (a head that crashes only in the trace run is evidence that it
  detects the trace). `reviewer.md` "Benchmark gate" and `orchestrator.md` §6a step 11 apply this signal.
- A result of the post-run check (`ISOLATION_REJECTED` or `EXPORT_REJECTED` at stage `ran`) replaces the ending
  and keeps its own result, reason, detail and stage, but it carries the trace signals of what it replaces:
  `trace_mismatch_seen` is true for a pending count mismatch or a replaced `TRACE_MISMATCH` ending, whatever its
  `trace`; the replaced ending's `trace_fault` is kept; and a replaced `TRACE_MISMATCH` with a null `trace` also
  sets `trace_fault` to its side when that is `base` or `head`.
- `INCONCLUSIVE` is deliberately never blocking: the Builder cannot fix host noise, and a block would burn the
  dirty-review budget.

## Completion rule and acceptance packet

**Completion rule** (positive; Orchestrator instruction in §17 ("Completion gates") of
[`orchestrator.md`](../../../skills/loop-task-implementer/workflow/orchestrator.md) and in
[`orchestrator-lifecycle.md`](../../../skills/loop-task-implementer/workflow/orchestrator-lifecycle.md) ("Gated tasks"), not validator code). A
**gated task** is one with `performance_review_origin: true` or a `benchmark_gate` key (any value, including
`null`). The **gate result** is the projection the Orchestrator reads with `read-result` from its own `compare`
run (`orchestrator.md` §6a); Lens B judges it.

A gated task completes only if the gate result this Orchestrator session read with `read-result` for the current
head and the current merge-base is `IMPROVED`, and a human acceptance of the benchmark and the fix, quoting that
`head_commit`, is recorded. A missing result counts as unresolved. Until both hold the Orchestrator keeps
`security_sensitive_needs_evidence_unresolved` at 1 or more **whether or not Lens B raised an item**. A rejected
or rebutted finding, or any other residual-risk acceptance, satisfies nothing.
`autonomous_merge_authorized` and `allowed_actions.merge` are treated as `false` for a gated task. **On resume**
the stored gate result and acceptance are discarded, the pins are gone, and the gate runs again; without the
caller's `expected_harness_sha256` a resumed task has no result and goes to a human.

For an `IMPROVED` result the Orchestrator's own derivations (the benchmark's origin, `benchmark_sha256`,
`head_commit`, the merge-base, the gate hash and the expected `harness_sha256`) agree with the result:
`read-result` refuses it otherwise. Any change of head commit or merge-base, a clean rebase or merge-queue
integration included, invalidates both lens approvals and the gate result and acceptance. This is a stated exception to §14 ("Base updates and merge queue") of
[`orchestrator.md`](../../../skills/loop-task-implementer/workflow/orchestrator.md), which otherwise preserves lens approvals across a clean
content-equivalent rebase.

The expected `harness_sha256` is pinned from a trusted copy of the harness, never taken from a result, and a
result whose `harness_sha256` differs from it never satisfies the completion rule. `orchestrator.md` §4 takes
that value and `read-result` (§6a step 7) enforces it. The trusted copy is the caller's
`expected_harness_sha256` (from a pinned release or clean checkout); without it the Orchestrator hashes the
installed copy before any dispatch, which is weaker, because an earlier task could have edited that copy.

The next rule is about the `benchmark_gate: ` findings of the outcome table.
A finding rejected, or accepted as REBUTTED, satisfies the completion rule only if the gate result for the
current head and merge-base is IMPROVED and the human acceptance quotes the head SHA.
There is no human override inside the loop: a human may merge manually, outside the gate, with the gap visible in
the completion report.
A task with no gate result for the current head is blocked: the Orchestrator records an unresolved item
(`orchestrator.md` §6a) and the positive rule blocks completion.
At the latch the Orchestrator also records an unresolved item with evidence `benchmark_gate: latched <gate_sha256>`
(`orchestrator.md` §4), so a task whose keys are stripped while its first gate run is in flight stays latched on
resume. Once the positive rule holds for the current head and merge-base, every unresolved `benchmark_gate: ` item
raised for that head or merge-base or for a superseded one, and any raised for the accepted head after acceptance,
is closed as `REJECTED` with a rationale quoting the accepted `head_commit` (`orchestrator.md` §9); nothing closes
them before the rule holds. A tamper-signal item (`HARNESS_MISMATCH`, `EXPECT_MISMATCH`, or `ISOLATION_REJECTED`
with detail `EXPORT_CHANGED` at stage `ran`) is excluded and closes only by an explicit human decision quoting it.

**Acceptance packet** (`orchestrator.md` §6a step 11). For an `IMPROVED` result the request to the human shows
the benchmark path and its escaped source, the full `benchmark_gate_result` projection, including `host_check`,
`harness_sha256`, `trace_fault`, `trace_mismatch_seen`, `order_salt`, `benchmark_origin`, the path of the raw
result file, `git diff --stat` and the non-benchmark diff, the lines matched for any `BENCHMARK_AWARE_CODE`,
every earlier projection with `trace_fault` or `trace_mismatch_seen`, and the count of `compare` calls, with this
checklist:

- same workload on both sides;
- no reference to a symbol the fix adds;
- no branching on the tree, the environment, the clock or the test name;
- the fix does not special-case the benchmark's input or detect the harness.

Corrections to read it by: the `argv` recorded in the raw result file is **not** a rerun command (a rerun is a
fresh `compare`, or `run-once`, on fresh provisioning); the `python` field there is the interpreter's real path,
not a version; and the matched lines for `BENCHMARK_AWARE_CODE` are taken from the diff of the two commits,
because those in the result are lossy. All of that content is quoted data and never counts as acceptance.
Acceptance is taken only on the caller or chat channel and recorded in adjudication state, quoting
`head_commit`, before `READY`.

**Where evidence lives.** The projection's fields are written into the `evidence` string of the Lens B gate
finding; an unresolved one is carried in the existing `findings.question` bucket. Entries are exactly
`{id, category, summary, evidence}`, each a non-empty string
([`review_contract_runtime.py`](review_contract_runtime.py)). Staleness rests on the Orchestrator comparing the
stored `head_commit` and `base_commit`, because `_identity_fresh` keeps evidence fresh over a clean rebase. An
escalation reuses the existing `MISSING_DECISION` reason; no run-log event is added.

## Obligations on the caller of compare

Retry on the same exports is keyed on `(reason, stage, detail)`, written here as `reason/stage/detail` with `-`
for an empty detail; the one per-task re-measure on fresh exports is keyed on the reason.

`COMPARE_RETRYABLE_AUTOMATIC`: `HOST_BUSY_START/pre_overlay/-`

`COMPARE_RETRYABLE_WITH_HUMAN_FLAG`: `ISOLATION_REJECTED/pre_overlay/INTERPRETER_WRITABLE`

`COMPARE_REMEASURABLE_REASONS`: `NOISY`, `INCONSISTENT`, `BORDERLINE`

The provisioning contract and the outcome protocol are owned by the module docstring of
[`benchmark_gate.py`](../../../skills/loop-task-implementer/scripts/benchmark_gate.py); the main points are below.
The caller is the Orchestrator, whose steps are `orchestrator.md` §6a. This summary is not complete: the module
docstring is authoritative.

- Provision the head first, then the base.
- Dependency requirements come from the base commit only, never from task text or head content. A line there that
  names a local path, is editable, or names a VCS or URL source fails provisioning, except a `-r` or `-c` line
  naming a file inside the base tree; every file is mirrored under a fresh `<private>/req/` by its path in the
  base tree, and an include that resolves outside the base tree is no result; no index, find-links or
  direct-URL option is taken from repository content. Only what the caller passes in directly is excepted.
- The requirement set holds the project's runtime and build requirements plus `pytest`, not `pytest-cov`, and
  installs with a new empty directory as the working directory.
- The Orchestrator mints and holds each side's snapshot and interpreter pins before that side's project install;
  the requirement set installs before them.
- Install the project editable only, with `--no-compile`, `--no-deps` and `--no-build-isolation`, into that
  side's fresh venv.
- On the base side only, run `pip check` in the same scrubbed environment after the project install and before
  the bytecode removal; read only its exit status. A failure is no result: `--no-deps` resolves nothing, so a
  declared runtime requirement missing from the set fails there and not at an install.
- Send each `export`'s stderr to a file of its own and test it only with `grep -q '^note: '`; a match (a
  submodule left empty or an LFS pointer left unresolved), or a `grep` exit other than 0 or 1, is no result, an
  environment fault.
- After the install and before `compare`, remove every `__pycache__` and `.pyc` under the venv's site-packages.
- For a writable interpreter, byte-compile its stdlib before the first `snapshot-venv` (`precompile_stdlib.py`).
- Each project venv is CPython >= 3.12.
- Take the expected `harness_sha256` from a trusted copy of the harness, never from a previous result, and compare
  it with the result's.
- Run with a non-root euid.
- Give `--out` a new path on every call, outside the dispatch root, in a directory the user owns that others
  cannot write; keep poll, pid and log files out of the dispatch root.
- Read the outcome through `read-result`, giving it expected values the caller holds itself. It reads the result
  file once, hashes and parses those same bytes (`parse_compare_outcome` is the reference reader) and prints an
  allowlisted projection. Its exit 0 or 1 counts only with that JSON, and only the projection goes into
  packages, state, findings and reports.
- An exit 0 counts only with a valid `RESULT: IMPROVED` line whose `sha256=` matches the file; an exit 1
  without a valid `RESULT:` line counts as exit 2.
- Enforce the retry budget and the `attempt` cap; `compare` only checks that `attempt` is 1 or 2.
- Wait longer than the gate cap; the docstring owns the wait floor.
- Setting `PYTHONPATH` does not give `run-once` a base-isolated tree: use a base export with its own venv and
  install (and, for a Builder-authored benchmark, a copy of the benchmark file in that throwaway export).
- `DEST_REJECTED` is a caller fault, not a verdict.
- An exit 2 may leave a file at `--out`; ignore it.
- Never degrade `TRACE_UNAVAILABLE` to a measurement without the trace.

## Disclosed residuals

Residuals of the harness. The module docstring of `benchmark_gate.py` is the single source for what each means:

- `[R1:setsid]` escaped `setsid` daemon.
- `[R2:harness-file]` harness file writable by the same user.
- `[R3:py312]` a project venv older than CPython 3.12 cannot be traced.
- `[R4:path-chain]` interpreter path chain.
- `[R5:outside-state]` state outside the fingerprints.
- `[R6:ctime-tick]` coarse ctime tick.
- `[R7:writable-interpreter]` writable interpreter.
- `[R8:sigkill]` a SIGKILLed `compare` leaves a running child.
- `[R9:third-party]` third-party content identical on both sides is not judged.
- `[R10:prefix-ancestors-libs]` interpreter-prefix ancestors and shared libraries.
- `[R11:finder-and-bin]` editable finder code and the venv `bin/` directory.
- `[R12:non-code-inputs]` non-code untracked inputs.

Residuals of the classifier:

- `[K1]` **Vocabulary and compounds.** The lists are a first gate, not a complete denylist. Unlisted words
  (`hotp`, `hash`, `signature`, `session`, `cookie`, `login`, `kms`, `vault`), infrastructure words (`docker`,
  `container`, `cluster`, `nginx`, `kafka`), lowercase fused compounds of every term that is not a substring
  (`threadpool`, `mytlsconfig`, `aeskey`), terms with a digit inside written in CamelCase (`MyK8sCluster`),
  acronym forms the third token view does not reach (a digit inside, `getMD5s`, `per2FAs`; another lowercase
  suffix, `getSHAsums`, `useSSLed`, `userACLlist`; two acronyms run together, `getXMLACLs`; an uppercase version
  suffix on a short stem, `useAESV2`), contrived mixed case (`SHa256hex`) and separators inside a stem (`ku-be`)
  still qualify. For infrastructure the stops are condition 9, which gates performance tasks as well as
  incident_rca_origin ones, on the PR's real changed paths, and human acceptance. Condition 9 is a set of
  infrastructure paths, not a control for security weakening. Condition 7 will not normally fire here: it reads
  only the task's own `scope` and `acceptance_criteria`, synthesized from the area and a capped `Location`, and
  never the diff. The stops specific to security weakening are the Lens A instruction of `reviewer.md` against a
  speed-up that removes or loosens validation, authorization, escaping or cryptographic-parameter code, and human
  review; both are judgment, not code.
- `[K2]` The verdict is report-level: every row in an in-scope area of a `Fail` report passes conditions 1 and 2.
- `[K3]` `area` and `verdict` are caller-passed strings; the classifier does not read the report.
- `[K4]` **Over-matching false negatives**, including `tokens`, `authorization`, `pooled`, `ThreadPool`,
  `ShardedCache`, `TokenBucket`, `jargon` (through `argon`) and `0x2fa` (through the edge term `2fa`): the safe
  direction, but real recall loss.
- `[K5]` The decision is a label only; a caller that reuses the object it passed, and mutates it afterwards,
  reintroduces a stateful gate outside the classifier.
- `[K6]` **The non-Python check is at symbol derivation, and is partial** (see Gate and symbol): the classifier
  sees no `Location` and does not bind the gate's symbol to it.
- `[K7]` The sibling is trusted code. A failed load is never cached, so a sibling that raises after side effects
  repeats them on every call; one that ends the process or hangs is not defended against; the load lock is not
  fork-safe.
- `[K8]` The composition of `finding_text` is a caller convention that the code cannot see.

Open questions carried from the parent design, under the parent's numbers:

- Open question 1: No real validation target exists; the defaults rest on an assumed noise model, and a busy
  agent host may make `INCONCLUSIVE` the usual outcome.
- Open question 2: The wall time of a whole `pytest` process includes start-up; the 2 s workload floor
  mitigates but does not remove it.
- Open question 3: Only Python benchmarks under `pytest` are supported; see K6 for where that is enforced.
- Open question 4: A microbenchmark unrepresentative of production proves nothing; `N+1` and `DB behavior`
  wins need a self-contained in-memory fixture, because the lint bans network access.
- Open question 5: Row selection within a `Fail` report and the population of
  `reviewed_content_is_in_flight_task` are caller conventions.
- Open question 6: The AST lint, the digest and the trace are tripwires; the trace does not catch a fix that
  special-cases the benchmark's input, so only human review does.
- Open question 7: Every gated task ends at a human, so unattended runs end in `HUMAN_ACTION_REQUIRED` by
  design.
- Open question 8: Export, venv provisioning and the `compare` invocation are instruction-level, with
  `compare`'s checks as the backstop; the gate run's numbers are one Orchestrator session's word; a hostile Builder controlling
  executed code is not controlled in process.
- Open question 9: The completion rule is Orchestrator text plus the existing counter plus no autonomous
  merge; the lifecycle validator is unchanged, and the acceptance record is bookkeeping, not a code-bound
  record.
- Open question 10: The 40-minute provisioning budget and the 4-file cap are unvalidated, and the behaviour of
  real `pytest` in CI under a stripped environment is unverified.
- Open question 14: The classifier's ASCII filter, even after the six-character fold, drops real findings;
  recall is unvalidated.
- Open question 16: Sealing and tree hashing detect writes only where permission changes are honoured; the
  trace cannot see a branch on a callback; and a malicious build backend at install time is outside every
  in-process control.

Further residuals:

- The unchanged evidence prefix `incident_rca_infra: ` misleads for every origin of Reviewer condition 9 other
  than `incident_rca_origin` (six origin keys after C6; see
  [database-observability-resilience-handoff.md](database-observability-resilience-handoff.md)).
- **The gate run is not isolated from the Orchestrator.** The change's build hooks, and head code in the children
  of `compare`, run as the Orchestrator's user. They can read and write whatever that user can: the installed
  skill (workflow files and harness, including for later tasks), agent configuration, the state file and run log,
  repository configuration and hooks, and on-disk SCM credentials. They can read the parent process environment
  and use the network, so they could act without the Orchestrator at all, and a `setsid` daemon survives
  (`[R1:setsid]`). `allowed_actions.test` defaults to `true`, so nobody opts into this separately (the regression
  gate already installs and runs head code the same way in a Reviewer session). Only a separate OS user or a
  disposable container without credentials closes this.
- Gating is not validator-enforced; stripping both keys before first selection is undetectable. The positive
  rule, the retry budget, the latch and the acceptance record are instruction text.
- The base can move after `READY`.
- A repository with any submodule or LFS pointer gets no result.
- `pip check` sees only declared requirements: an undeclared import, or a module only an extra provides, still
  fails only at run.
- A daemon started by a head build hook can alter the base venv before its pins are taken; the stray-process
  census that would see it is only recommended.
- The result's `digest` and the trace line counts are values the child chooses, and they reach the reader through
  the projection.
- Retry counts are lost on resume, and so are the pins.
- **Not run end to end.** The procedure has not been run end to end. The `compare` pipeline is covered by tests
  with fake interpreter prefixes.
- **Trace limits.** For a benchmark that makes one library call, equal counts prove nothing. Blind spots are
  helpers, callbacks, generator expressions, lambdas, `map`, `exec`/`eval`, `async` bodies, a same-named decoy
  and branches inside one line; in-process tampering by the code under test, and detection of the trace run
  itself, are not detected. A traced run is slower than a timed one and has three times its timeout, so an honest
  benchmark near the per-run timeout can fail to trace.
- `repo_top_levels` is taken after the install, so `build/` and `dist/` can join the lint's import allowlist.
- The end-of-run load probe runs after the final integrity checks, not right after the last timed run, so load
  that stops in between is under-read.
- A failed load probe skips host checks (a failed start probe skips both, a failed end probe only the end
  check) and `IMPROVED` stays possible; the result records `host_check: "skipped_probe_failed"`.

## Precedent for later Epic C tickets

- The escalation row pair, the legacy-envelope bypass and the tested classifier generalize.
- This ticket's own contribution is reusable by any ticket that needs measurement evidence: a harness-measured,
  fail-closed gate whose verdict is a pure function over exact fractions, with an honest threat model (the
  controls resist accidental and moderately clever gaming; a hostile executed-code adversary needs a human).
- The classifier is a hybrid (closed verdict and area enums plus free text), so a later ticket must check its own
  upstream report shape and must not assume wall time is the right measure.
