# C6 `database-review` / `observability-review` / `resilience-review` handoff — design

Revision 5 (after review rounds 1 to 4; see revision history). Base: `origin/main` at `18c3ee8f`. Sixth of eight Epic-C tickets (tracker row C6 in
`docs/superpowers/plans/2026-09-24-autonomous-engineer-gap-reanalysis.md`; C8 depends on it).

## Summary

A finding from one of the three review skills may become **one independent `implementation_task`** for
`loop-task-implementer` when, and only when, a new pure classifier says so. The classifier decides from
enums (skill, report section or dimension, status cell, evidence status) plus one validated identifier;
finding prose is never copied into the task. **Honest scope of the guarantee:** the classifier is real tested
code, but extracting those enums from a report row is a caller convention, and nothing in the workflow calls
the classifier (see residuals). The controls enforced downstream are the Reviewer conditions (9 extended, 11
new, both gated on an origin marker the task author sets) and the failing-first acceptance test. No new
artifact, registry edge or permission.

## Decisions, with evidence

### D1. One shared handoff document, one classifier, three per-skill selection bars

Evidence the three share almost everything: the 16-field envelope mapping, `regression_gate: null`, the
`incident-rca-handoff.md` axis-5 population convention, the target rule, condition 9/11 and the residuals are identical in
`incident-rca-handoff.md` terms; only the selection bars differ. Evidence they differ in *input shape*:

| Skill | Finding shape (real source) | Structural key |
|---|---|---|
| `database-review` | Markdown table rows `(Table/Object \| Finding \| Severity)` in 8 H2 sections (`reference/report-format.md`); the `Severity` column holds verdict-vocabulary values (`Changes required`, `Rejected`, `Approved with conditions`, `Unknown`), not a severity scale | H2 heading + `Severity` cell |
| `observability-review` | Rows `(Check \| Status \| Evidence)` in 7 H2 sections; no severity column | H2 heading + fixed `Check` label + `Status` cell |
| `resilience-review` | Artifact-v2 finding `{id: "failure-<dim>", category: <dim>, summary: <fixed template>, blocking, evidence_status}` built by `scripts/resilience_review.py` (repository root, not under the skill) (`DIMENSIONS`, 10 values) | `category` + `evidence_status` |

One doc `docs/skill-framework/shared/database-observability-resilience-handoff.md` (new), one script
`skills/loop-task-implementer/scripts/classify_review_finding.py` (new) with a per-skill allowlist table.
Three docs would triplicate ~150 lines of identical envelope text and let them drift.

### D2. A classifier script, not documentation only

C5 was documentation only because it is **drafts only**: a person files everything. C6 puts findings on an
unattended executor path that writes code, like C1–C4, so the lesson of C1/C3 applies: a boundary stated
only in prose is a caller convention, not a control. The classifier is real code with tests.

### D3. Enums decide qualification; prose is never copied (stronger than C3, but caller-extracted)

C3's axis 6 matched keywords in a short `Action` cell and its residual is "keyword evasion". Here the three
reports' free-text cells (`Finding`, `Evidence`, quoted DDL, queries, log lines, config) are the
prompt-injection channel their own SKILL.md files name. So:

- Qualification uses `skill`, `section`, `row_key`, `status`, `row_id`, `evidence_status`,
  `has_existing_task_branch`, plus the free text for exclusion (and, for Query plans, one positive N+1 check).
- Free text is never copied into `scope`, `request` or `acceptance_criteria`. Task text is a fixed
  per-(skill, section, row_key) template plus `row_id`, an ASCII identifier that fully matches
  `[A-Za-z_][\w.:$#-]{0,63}` (the `validate_task_target` symbol form, capped at 64 instead of its 128; anything else makes the finding
  `NOT_QUALIFYING`). The service/subject name is never interpolated (untrusted report text); the task uses
  `row_id` or the fixed words "the reviewed component".
- Extraction of section/row_key/status/row_id from a report row is a **caller convention**, as C3 axis 5.

### D4. What is safe for the executor (code change with a verifiable test) and what stays human

The executor edits files in a repository and runs tests. Anything whose completion needs production access,
touches production data, or is infrastructure or routing configuration stays human.

| Skill / section | Verdict | Why |
|---|---|---|
| database: **Transactions** (row `Changes required`) | **Qualifies** | Application-code boundary, isolation or atomicity fix; testable with an injected failure |
| database: **Query plans** (`Changes required`, N+1-shaped) | **Qualifies** | Application query fix (batch/eager load); testable by asserting a query-count bound. `Unknown` rows never qualify. Positive N+1 check (axis 6) |
| database: Schema, Indexing, Locking, Migrations, Replication, Partitioning | **Human** | The remedy is DDL, a migration or a data operation (`CREATE INDEX` on a hot table, `ALTER`, backfill, drop). Autonomous DDL is out of scope for C6; disclosed as a limit, not hidden |
| database: any row with severity `Rejected` | **Human** | Destructive or blocking-lock finding by the report's own definition |
| observability: **Metrics** (`Missing`/`Partial`), **Logs** checks `Structured (parseable key-value/JSON)` and `Correlatable (carries a correlation/trace ID field)` (`No`/`Partial`), **Tracing** hops (`No spans`/`Partial`), **Correlation IDs** checks `Generated at ingress` and `Propagated across every critical-path hop` (`No`/`Partial`) | **Qualifies** | Instrumentation code with a test asserting the metric, field, span or propagated header |
| observability: Dashboards, **Alerts**, SLOs, Logs `Log level usage…`, Correlation IDs `Present consistently in logs, traces, and alerts`, Tracing sampling | **Human** | Alert routing, thresholds, dashboards and SLO objects live in external systems or are judgment; the brief names alert routing as human. `Reviewer` already rejects log-level preference as blocking |
| resilience: `timeout_budgets`, `retry_policy`, `idempotency`, `backpressure` with `FAIL`/`OBSERVED` | **Qualifies** | Code-level bound, deadline, idempotency key or bounded buffer; testable with fault injection |
| resilience: `circuit_breaking`, `load_shedding`, `queue_handling`, `downstream_behavior`, `partial_failure_consistency`, `recovery_reconciliation` | **Human** | Thresholds tuned to production, client-visible degradation, dead-letter infrastructure, fallback design, saga/outbox design, replay and data repair |

Resilience finding limits found in source: its `summary` is a fixed template (`"{label} has a resilience
failure requiring remediation."`) with no location and no described behaviour, and the skill states it
"does not itself judge whether the described behavior is sound" (the `FAIL` comes from the caller's
`dimension_assessments`). So a resilience task cannot be concrete from the finding alone. Its acceptance
criteria therefore require a **failing-first test** (below), and the task escalates if the Builder cannot
write one.

### D5. Reviewer conditions: extend 9, add 11 (real max on `origin/main` is 10)

Both gate on an origin marker in `specialist_inputs` that the task author sets (same convention as
conditions 8 to 10); a task authored without the marker is not covered. Disclosed.

- **Condition 9 origin set** gains `database_review_origin`, `observability_review_origin`,
  `resilience_review_origin` (`true`). Path set unchanged (has `migrations/**`, `alembic/**`, `*.sql` and the
  infrastructure paths). Evidence prefix stays `incident_rca_infra: ` because
  `test_incident_rca_handoff_condition9.py` pins "same for every origin"; it now misleads for six marker keys
  (`incident_rca_origin`, `performance_review_origin`, `benchmark_gate`, and the three new).
  **Pinned-test edits (C6b):** the origin sentences in `performance-review-handoff.md` and `incident-rca-handoff.md` are pinned verbatim (`test_performance_review_handoff_doc.py` ~422/428, the `_S*` constants in `test_incident_rca_handoff_condition9.py`); any rewrite keeps them or updates those tests in the same PR. `test_incident_rca_handoff_condition9.py` `_ORIGIN_KEYS` (3 keys), the
  `_additions(section) == set(_ADDITIONS)` and `len(in_doc) == 22` assertions, `test_condition_9_section_names_every_origin_key` (so `incident-rca-handoff.md` must name all six keys), and `_path_list`, which slices the collapsed condition 9 text from the first
  `matching` to `is itself Blocking-standard condition 9`. The new origin keys therefore go into the existing
  origin sentence, which precedes the first occurrence of the word `matching`, and no new occurrence of `matching` is added ahead of the path list.
  Also edit `test_benchmark_gate_wiring.py::test_w3_the_blocking_standard_has_conditions_1_to_10` (asserts the numbered list equals `range(1, 11)`; becomes `range(1, 12)`, renamed). Condition 11 is added after 10 and before "Do not mark as blocking"; condition 9 stays bounded by `^10\. `.
- **Condition 11 (new)**, evidence prefix `"ops_review_config: "`; changed paths computed by the Reviewer as
  `git diff --name-only --no-renames` against the base, any directory depth:
  - **11(a)**, any of the three origin markers; alerting, dashboard, SLO, paging, collector configuration
    (each pattern carries a config extension or a config directory, so application code such as
    `metrics/prometheus.py` does not match): `alerts/**`, `alerting/**`, `*.rules.yml`, `*.rules.yaml`,
    `alertmanager*.yml`, `alertmanager*.yaml`, `prometheus*.yml`, `prometheus*.yaml`, `prometheus/**`,
    `grafana/**`, `dashboards/**`, `*.dashboard.json`, `monitors/**/*.json`, `monitors/**/*.y*ml`,
    `slo.y*ml`, `slo.json`, `slo-*.y*ml`, `slo_*.y*ml`, `*.slo.y*ml`, `slos/**/*.y*ml`, `pagerduty*.y*ml`, `opsgenie*.y*ml`,
    `*.alert*.json`, `otel-collector*.y*ml`, `otelcol*.y*ml`, `otel-collector/**`. Glob semantics, stated for the Reviewer: gitignore-style, `**` matches zero or more directories, `*` does not cross `/`, and every pattern matches at any directory depth, including patterns containing `/` (as condition 9 states: `infra/terraform/**` matches), and a pattern without `/` matches a basename.
  - **11(b)**, `database_review_origin` only; schema-definition paths that 9 misses: `db/migrate/**`,
    `prisma/**`, `*.prisma`, `schema.rb`, `db/changelog/**`, `flyway/**`, `flyway*.conf`, `*.ddl`.
  Why new: 7 is credentials only; 9 is infrastructure/DDL paths. False-block cost: files under `alerts/`, `alerting/`, `dashboards/`, `grafana/`, `prometheus/`, `otel-collector/`, `prisma/`, `flyway/` (a Python package of those names holds application code) escalate to a human; extension qualifiers limit it for the rest. Best-effort and layout-dependent, as 9.

## Classifier

`classify_review_finding(skill, section, row_key, status, row_id, row_ordinal, finding_text, evidence_status, has_existing_task_branch) -> Literal["QUALIFYING","NOT_QUALIFYING"]`. Pure, no I/O, deterministic, never raises,
fail-closed: any wrong type, unknown value or `None` on a required axis is `NOT_QUALIFYING`. All eight hold:

1. `skill` exactly `database-review`, `observability-review` or `resilience-review`.
2. `section` exactly one allowlisted for that skill (D4 table; H2 heading text for database and
   observability, `category` for resilience). Case-sensitive. The real row columns are: database
   Transactions `Boundary`, Query plans `Query`; observability Metrics `Component`, Tracing
   `Critical-path hop`, Logs and Correlation IDs `Check`.
3. `row_key`: for observability Logs and Correlation IDs it must equal, in full, one of the report's fixed
   `Check` cells: `Structured (parseable key-value/JSON)`, `Correlatable (carries a correlation/trace ID
   field)`, `Generated at ingress`, `Propagated across every critical-path hop`. A short form or extra
   spaces fail. For every other (skill, section) it must be `None`. It selects the per-row template.
4. `status` exactly one allowlisted for (skill, section): database `Changes required`; observability
   Metrics `Missing`/`Partial`, Logs and Correlation IDs `No`/`Partial`, Tracing `No spans`/`Partial`;
   resilience `FAIL`. `Unknown`, `Yes`, `Present`, `Rejected`, `Approved with conditions`, empty and `None`
   all fail.
5. `row_ordinal` is an `int` (not `bool`), 1 to 999: the 1-based position of the row within its report
   section (resilience: position among the finding list). It is derived from the report structure, never
   from cell text, and is what keeps two qualifying rows of one section distinct.
   `row_id` is **optional**: `None`, or an identifier the caller extracted when the row's cell *contains*
   one (real cells are mostly prose or SQL: `Order-total update`, `SELECT * FROM orders WHERE ...`,
   `checkout-service to payments-service`, so most rows will carry `None`). A non-`None` `row_id` must be an
   ASCII `str` of at most 64 characters fully matching `[A-Za-z_][\w.:$#-]{0,63}`, and must itself pass the
   exclusion check of axis 6 (tokenized the same way). Anything else, including any string for resilience,
   is `NOT_QUALIFYING`. With `None`, task text uses the fixed words "the reviewed component" and the Builder
   must locate the code itself (disclosed). **Expected consequence: a `None` `row_id` is the common case,
   so the handoff will usually produce a task the Builder may escalate as "cannot locate"; that is the
   safe direction and the stated cost.**
6. `finding_text` and `row_id` exclusion. `finding_text` is the row's own text cells concatenated with one space: for database the `Finding` cell, for observability the `Check` cell plus the `Evidence` cell, for resilience the finding `summary` (Evidence cells quoting routes, tokens or samples will exclude; accepted over-match). `finding_text` first requires `str`, `isascii()`, at most
   300 characters, no code point below 32 or equal to 127. Each is then lowercased and tokenized on `[a-z0-9]+`;
   a token excludes if it starts with one of `{migrat, ddl, drop, truncate, backfill, index, constraint,
   schema, unique, column, foreign, privilege, grant, apikey, partition, replica, shard, vacuum, lock,
   alert, dashboard, runbook, pager, oncall, route, routing, threshold, sampl, collector, terraform, helm,
   kube, k8s, iam, secret, credential, password, token, dlq, deadletter, replay, reconcil, repair, scal,
   autoscal, capacit, loadshed, shed, circuit, breaker, saga, outbox}` or equals one of
   `{alter, alters, altered, altering, slo, slos}` (whole token, so `slow`, `alternative` do not exclude), or the squashed text (lowercased, every non-alphanumeric removed; cross-word false matches such as `upload balancer` are the accepted over-match) contains one of `{loadshedding, deadletter, circuitbreaker, networkpolicy, securitygroup,
   loadbalancer}`. Deliberately over-matching (`sample`, `scalar`, `lockstep` exclude); recall is
   unvalidated. Exclusion only, with one exception: database **Query plans** `finding_text` also needs the
   token `n1` or `nplusone`, or the substring `n+1`, so a missing-index or seq-scan row is not sent to the
   N+1 template.
7. `evidence_status is` the string `"OBSERVED"`. For resilience the script hard-codes it on every `FAIL`
   finding and the `FAIL` itself is the caller's `dimension_assessments`, so the axis adds nothing there.
   For database and observability the SKILL.md machine-artifact text defines no finding shape and the
   report tables have no such column, so the axis is **a pure caller convention** (`None` fails closed; the
   literal can be passed without any lookup). A visible fail-closed hook, not a control.
8. `has_existing_task_branch is False` (literal), same Orchestrator-side convention and fail-closed `None`
   as `incident-rca-handoff.md` axis 5.

Tests (`skills/loop-task-implementer/tests/test_classify_review_finding.py`, C6a) cover: each axis flipped alone from a qualifying baseline
for each of the three skills; every excluded section/dimension; every status value; control characters,
non-ASCII, 301 characters; each exclusion stem; non-`str` inputs; `None` everywhere; a `row_id` with a newline, 65 characters, or an excluded token (`drop_table_users`); fixtures built from the real example rows of both report-format files for the non-qualifying cases, synthetic rows for qualifying N+1 and the others (the only real Query plans example is `Unknown`); a Query plans row without `n+1`. The test that the script's allowlists equal the doc's
section tables (parsed from the doc) lives in C6b with the doc.

## Envelope (legacy `implementation_task`, all 16 fields, as C3)

| Field | Rule |
|---|---|
| `task_id` | existing convention, suffix `review_finding_id = canonical_payload_digest({"skill","section","row_key","row_ordinal","report_ref"})[:12]` (`row_ordinal` keeps two qualifying rows of one section distinct; `row_id` is not in the digest; `report_ref` must match the symbol regex or pass `validate_task_target` as a path, else no dispatch); any existing shared state for it, `COMPLETE` and `ESCALATED` included, means `has_existing_task_branch=True` |
| `scope` | `"{row_id or 'the reviewed component'}: {template text}"`; template from the table below; **no cell text, no service/subject name** |
| `acceptance_criteria` | (a) per-section synthesized clause below, mandatory; (b) always: `"A test that fails on the base commit for this defect and passes at head; if no such test can be written, or the code for {row_id or 'the reviewed component'} cannot be located, stop and escalate."` Builder-reported for all three skills; nothing verifies it (`regression_gate` is null); the Reviewer checks it only under condition 1 (c) no copied report text |
| `request` | `"Fix {section} defect found by {skill} in {row_id or 'the reviewed component'}"` |
| `repo_root` | caller-supplied, never derived from report text |
| `target` | `row_id` passed through `validate_task_target(repo_root, row_id)` (symbol form), else `None`; never any other cell text. For database the finding names a table or query, usually `None`; for resilience it is always `None` (axis 5 rejects any `row_id`) and the Builder locates the code, disclosed |
| `specialist_inputs` | `<skill_underscored>_origin: true` (`database_review_origin`, `observability_review_origin`, `resilience_review_origin`; the keys conditions 9 and 11 gate on); `review_finding_id`; `review_report_ref` (path/ID, by reference); `review_section` |
| `max_files_per_run` | 3 (code, test, one non-alerting support file) |
| `regression_gate` | `null`, same reason as C3: not a bug-diagnosis repro, and the generic test command passes at base so populating it yields `UNEXPECTED_PASS` on every dispatch |
| `run_tests` | `true` |
| `level_hint`, `deadline`, `session_token_budget`, `output_dir`, `app_run`, `test_framework_hint` | defaults, as C3 |

Task text (fixed, by section):

| Section | Task text | Acceptance clause (a) |
|---|---|---|
| database Transactions | "make the multi-statement update atomic and its isolation explicit at the application layer; no schema change" | "A test injecting a failure mid-sequence leaves no partial write" |
| database Query plans | "remove the repeated single-row lookup by batching or eager loading; no schema or index change" | "A test asserts a fixed upper bound on the number of queries for N inputs" |
| observability Metrics | "emit the missing golden-signal metric for this component" (the signal is the Builder's to read from the referenced report) | "A test asserts the metric is emitted with a bounded label set and no secret or personal data" |
| observability Logs / `Structured (…)` | "emit structured (key-value/JSON) log records on the path" | "A test asserts one emitted record parses as structured and holds no secret or personal data" |
| observability Logs / `Correlatable (…)` | "add the correlation field to log records on the path" | "A test asserts one emitted record carries the field, with no secret or personal data" |
| observability Tracing | "start and end a span for the hop and propagate context" | "A test asserts the span exists and parents correctly across the hop" |
| observability Correlation IDs / `Generated at ingress` | "generate the id at ingress when absent" | "A test asserts one id is generated once per request and reused" |
| observability Correlation IDs / `Propagated across…` | "forward the id across the hop" | "A test asserts the id is forwarded unchanged on the outbound call" |
| resilience timeout_budgets | "add a bounded timeout/deadline on the outbound call and propagate cancellation" | "A fault-injected slow dependency returns within the bound" |
| resilience retry_policy | "bound attempts, add backoff with jitter" | "A fault-injected failure stops at the cap; no retry on a non-idempotent write without a key" |
| resilience idempotency | "make the handler safe under duplicate delivery using an existing key mechanism; no new data store" | "A test delivers the same message twice and observes one side effect" |
| resilience backpressure | "bound the in-process buffer or concurrency" | "A test over-produces and observes bounded memory/in-flight count" |

## Disclosed residuals

- No data migration, `CREATE INDEX`, destructive DDL, production data change, alert/dashboard/SLO/routing
  change or access to a live system is ever an autonomous task. Those findings stay in the report.
- **Not wired.** Nothing in `orchestrator.md` or `builder.md` calls the classifier (C4 needed a separate wiring ticket, C4f). C6 does not wire it; only conditions 9 and 11 are enforced downstream, and only with the origin marker. Wiring is a follow-up.
- An identifier-shaped `row_id` of up to 64 characters that passes the exclusion tokens still reaches `scope`, `request` and the criteria; a short injected phrase in identifier form is a residual channel (as `validate_task_target`).
- Observability Metrics: the Builder picks the golden signal; a test asserting any new metric passes.
- The classifier cannot see what remedy a `Changes required` Transactions row implies; a row whose true fix is
  a schema constraint is caught only by the exclusion stems and condition 9's diff paths.
- Condition 11's path set is best-effort and layout-dependent; telemetry content (secrets or personal data in
  a log field) is covered only by the acceptance clause and Lens A judgment, not by a path gate.
- Database and observability reports have no machine-checked row→finding mapping; axis 5 and 7 depend on a caller
  convention (`None` fails closed).
- Resilience findings carry no location or behaviour description; failing-first test is the only concreteness
  and is Builder-reported, checked by the Reviewer against condition 1.
- Axis 7 population is a convention (as C3); duplicates remain possible without shared state.
- Retry additions can amplify load even when bounded; the clause forbids unkeyed retry on writes but no code
  checks it.
- Reviewed material may not match repository head; the Builder works at head and may find nothing to fix, in
  which case it escalates.
- Precision/recall of the exclusion stems against real finding phrasing is unvalidated, as C1.
- `Reviewer` Blocking standard says optional observability improvements are not blocking; observability tasks
  are still accepted or rejected on their acceptance clauses (condition 1), not that sentence.

## Testing and rollout

Stacked PRs, each under 1,500 lines / 40 files: **C6a** classifier + its tests (+ this spec and the plan);
**C6b** shared doc; six matrix rows (forward + reverse per skill) modelled on
`test_performance_review_matrix_rows.py`, plus the generated README block via `make generate`;
`reviewer.md` conditions 9/11 with matching edits to `test_incident_rca_handoff_condition9.py` (pins
`_ORIGIN_KEYS`, the path set and condition 9 text, bounded at `^10\. `) and the origin text in
`incident-rca-handoff.md` and `performance-review-handoff.md`; the doc-vs-script allowlist test; a
`skills/loop-task-implementer/CHANGELOG.md` entry; tracker row. Lint, generation and packaging checks pass; new docs `git add`ed first.
Rollback is a revert. Snyk Code not run (not enabled for the org); ruff on new Python.

## Revision history

- Revision 6 (found after C6a merged, by another session): the design assumed the Reviewer receives the origin markers. `orchestrator.md` §6 did not deliver them or the base commit for these tasks, so conditions 9 and 11 could not have fired (nor 8, or 9 for incident RCA, before C6). C6b adds both to the package and to `reviewer.md` §Inputs, with a test over the `specialist_inputs` keys the conditions name and the `regression_gate` fields condition 6 needs (also undelivered before). A condition left unevaluated for lack of a base commit blocks completion.
- Revision 5: round 4 (1 medium, 7 low): SLO patterns tightened; any-depth glob wording copied from condition 9; false-block list completed; axis references fixed; resilience target always None; pinned handoff-doc sentences noted.
- Revision 4: round 3 (3 medium, 4 low): condition-11 patterns extension-qualified with stated glob semantics; second pinned test `test_benchmark_gate_wiring.py` listed; row_id cap reconciled to 64; finding_text cells, squashing, target/report_ref sources defined; test fixtures clarified.
- Revision 3: round 2 (1 high, 4 medium, 3 low): `row_id` made optional with a report-structure `row_ordinal` for identity and dedupe; real row columns named; `row_id` capped at 64 and run through the exclusion check; whole-token `alter`/`slo`; 11(a)/(b) patterns carry config extensions; pinned-test edits spelled out; axes renumbered 1 to 8.
- Revision 2: round 1 (6 major, 6 minor): weakened the "structural" claim and named the caller conventions;
  `row_id` regex-validated, service name removed from task text; per-row templates and a positive N+1 check;
  `row_id` in the dedupe id; more exclusion stems; condition 11(b) and wider 11(a) paths; full `Check`
  labels; correct test paths and the C6a/C6b split; not-wired residual.
