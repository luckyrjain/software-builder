# Database, observability and resilience review → executor handoff (shared)

**Normative.** Reference doc for the `database-review → loop-task-implementer`,
`observability-review → loop-task-implementer` and `resilience-review → loop-task-implementer` escalations declared
in [cross-skill-escalation.md](cross-skill-escalation.md) (three forward rows and three reverse rows). The matrix has
no room for this content, so this doc holds the section and dimension allowlists, the classification function's
contract, the envelope-population mapping, the per-row task text, the axis conventions, the Reviewer's conditions 9
and 11, and the disclosed residuals. The design and its evidence are in
[the C6 design, revision 5](../../superpowers/specs/2026-12-09-c6-database-observability-resilience-handoff-design.md);
where this doc and the script `classify_review_finding.py` differ, the script is authoritative for behaviour.

## Status

A finding from one of the three review skills may become **one independent `implementation_task`** for
`loop-task-implementer` when, and only when, the pure classifier `classify_review_finding` says so. The classifier
decides from enums (skill, report section or dimension, status cell, evidence status) plus one validated identifier;
finding prose is never copied into the task.

**Honest scope of the guarantee.** The classifier is real, tested code, but extracting those enums from a report row
is a caller convention, and **nothing in the workflow calls the classifier** (see the residuals). The controls
enforced downstream are the Reviewer's conditions (9 extended, 11 new, both gated on an origin marker the task
author sets) and the failing-first acceptance test. No new artifact, registry edge or permission.

### Input shapes (decision D1)

One shared doc and one classifier with a per-skill allowlist table, because the three skills share the 16-field
envelope mapping, `regression_gate: null`, the axis-8 population convention of
[incident-rca-handoff.md](incident-rca-handoff.md), the target rule, the Reviewer conditions and the residuals;
only the selection bars and the input shapes differ.

| Skill | Finding shape (real source) | Structural key |
|---|---|---|
| `database-review` | Markdown table rows `(Table/Object \| Finding \| Severity)` in 8 H2 sections (`reference/report-format.md`); the `Severity` column holds verdict-vocabulary values (`Changes required`, `Rejected`, `Approved with conditions`, `Unknown`), not a severity scale | H2 heading + `Severity` cell |
| `observability-review` | Rows `(Check \| Status \| Evidence)` in 7 H2 sections; no severity column | H2 heading + fixed `Check` label + `Status` cell |
| `resilience-review` | Artifact-v2 finding `{id: "failure-<dim>", category: <dim>, summary: <fixed template>, blocking, evidence_status}` built by `scripts/resilience_review.py` (repository root, not under the skill) (`DIMENSIONS`, 10 values) | `category` + `evidence_status` |

### Enums decide, prose is never copied (decision D3)

- Qualification uses `skill`, `section`, `row_key`, `status`, `row_id`, `evidence_status`,
  `has_existing_task_branch`, plus the free text for exclusion (and, for Query plans, one positive N+1 check).
- Free text is never copied into `scope`, `request` or `acceptance_criteria`. Task text is a fixed per-(skill,
  section, row_key) template plus `row_id`, an ASCII identifier that fully matches `[A-Za-z_][\w.:$#-]{0,63}` (the
  `validate_task_target` symbol form, capped at 64 instead of its 128; anything else makes the finding
  `NOT_QUALIFYING`). The service or subject name is never interpolated (untrusted report text); the task uses
  `row_id` or the fixed words "the reviewed component".
- Extraction of section, row_key, status and row_id from a report row is a **caller convention**.

## Allowlist and human-only sections

What is safe for the executor (a code change with a verifiable test) and what stays human (decision D4). The
executor edits files in a repository and runs tests; anything whose completion needs production access, touches
production data, or is infrastructure or routing configuration stays human. The first table is the allowlist; a test
compares it, in both directions, with the script's `_RULES` (a row key of `none` means `row_key` must be `None`).

| Skill | Section | Row key | Statuses |
|---|---|---|---|
| `database-review` | `Transactions` | none | `Changes required` |
| `database-review` | `Query plans` | none | `Changes required` |
| `observability-review` | `Metrics` | none | `Missing`, `Partial` |
| `observability-review` | `Logs` | `Structured (parseable key-value/JSON)`, `Correlatable (carries a correlation/trace ID field)` | `No`, `Partial` |
| `observability-review` | `Tracing` | none | `No spans`, `Partial` |
| `observability-review` | `Correlation IDs` | `Generated at ingress`, `Propagated across every critical-path hop` | `No`, `Partial` |
| `resilience-review` | `timeout_budgets` | none | `FAIL` |
| `resilience-review` | `retry_policy` | none | `FAIL` |
| `resilience-review` | `idempotency` | none | `FAIL` |
| `resilience-review` | `backpressure` | none | `FAIL` |

Why each qualifies: database Transactions is an application-code boundary, isolation or atomicity fix, testable with
an injected failure. Query plans is an application query fix (batch or eager load), testable by asserting a
query-count bound; `Unknown` rows never qualify and the N+1 check (axis 6) is positive. Observability Metrics, the two
Logs checks, Tracing hops and the two Correlation IDs checks are instrumentation code with a test asserting the
metric, field, span or propagated header. The four resilience dimensions are a code-level bound, deadline,
idempotency key or bounded buffer, testable with fault injection.

Everything else is human, even when the report calls it a finding:

| Skill | Section or dimension | Why |
|---|---|---|
| `database-review` | `Schema`, `Indexing`, `Locking`, `Migrations`, `Replication`, `Partitioning` | The remedy is DDL, a migration or a data operation (`CREATE INDEX` on a hot table, `ALTER`, backfill, drop). Autonomous DDL is out of scope for C6; disclosed as a limit, not hidden |
| `database-review` | Any section, severity `Rejected` | Destructive or blocking-lock finding by the report's own definition |
| `observability-review` | `Dashboards`, `Alerts`, `SLOs` | Alert routing, thresholds, dashboards and SLO objects live in external systems or are judgment; the brief names alert routing as human |
| `observability-review` | Logs, check `Log level usage…` | Log-level preference; the Reviewer already rejects it as blocking |
| `observability-review` | Correlation IDs, check `Present consistently in logs, traces, and alerts` | Spans alerts and external systems |
| `observability-review` | Tracing, sampling | Sampling is a tuned production setting |
| `resilience-review` | `circuit_breaking`, `load_shedding`, `queue_handling`, `downstream_behavior`, `partial_failure_consistency`, `recovery_reconciliation` | Thresholds tuned to production, client-visible degradation, dead-letter infrastructure, fallback design, saga or outbox design, replay and data repair |

Resilience finding limits found in source: its `summary` is a fixed template (`"{label} has a resilience failure
requiring remediation."`) with no location and no described behaviour, and the skill states it "does not itself
judge whether the described behavior is sound" (the `FAIL` comes from the caller's `dimension_assessments`). So a
resilience task cannot be concrete from the finding alone. Its acceptance criteria therefore require a
**failing-first test**, and the task escalates if the Builder cannot write one.

## classify_review_finding

Implemented at
[`skills/loop-task-implementer/scripts/classify_review_finding.py`](../../../skills/loop-task-implementer/scripts/classify_review_finding.py)
and tested at
[`skills/loop-task-implementer/tests/test_classify_review_finding.py`](../../../skills/loop-task-implementer/tests/test_classify_review_finding.py).
This doc cites the contract; the script and its tests are authoritative for behaviour.

- **Signature:**
  `classify_review_finding(skill, section, row_key, status, row_id, row_ordinal, finding_text, evidence_status, has_existing_task_branch) -> Literal["QUALIFYING", "NOT_QUALIFYING"]`
- **Pure function:** no I/O, no network, no state, deterministic. It **fails closed** toward `NOT_QUALIFYING` on any
  wrong type, unknown value or `None` on a required axis, and never raises. Every string argument must be exactly
  `str` (or `None` where optional); a `str` subclass fails, because a subclass can override `lower` and equality.
- **Not wired.** No step of `orchestrator.md` or `builder.md` calls it (see the residuals).

All eight axes must hold:

1. **Axis 1.** `skill` is exactly `database-review`, `observability-review` or `resilience-review`.
2. **Axis 2.** `section` is exactly one allowlisted for that skill (case-sensitive): the H2 heading text for database
   and observability, the finding `category` for resilience. The real row columns are database Transactions
   `Boundary`, Query plans `Query`; observability Metrics `Component`, Tracing `Critical-path hop`, Logs and
   Correlation IDs `Check`.
3. **Axis 3.** `row_key` is `None` except for observability Logs and Correlation IDs, where it must equal, in full,
   one of that section's two fixed `Check` cells (the table above). A short form or extra spaces fail. It selects
   the per-row template.
4. **Axis 4.** `status` is exactly one allowlisted for (skill, section) (the table above). `Unknown`, `Yes`,
   `Present`, `Rejected`, `Approved with conditions`, the empty string and `None` all fail.
5. **Axis 5.** `row_ordinal` is an `int` (not `bool`) from 1 to 999: the 1-based position of the row within its
   report section (resilience: position among the finding list), derived from the report structure and never from
   cell text; it keeps two qualifying rows of one section distinct. `row_id` is **optional**: `None`, or an ASCII
   `str` of at most 64 characters fully matching `[A-Za-z_][\w.:$#-]{0,63}` that also passes the axis-6 exclusion
   check (tokenized the same way). Anything else, including any string for resilience, is `NOT_QUALIFYING`.
6. **Axis 6.** `finding_text` and `row_id` exclusion. `finding_text` must be a `str`, ASCII, at most 300 characters,
   with no code point below 32 or equal to 127; it and any `row_id` are then lowercased and tokenized on
   `[a-z0-9]+`. A token excludes if it starts with an `_EXCLUSION_STEMS` entry or equals an `_EXCLUSION_WORDS` entry
   (whole token, so `slow` and `alternative` do not exclude), or the squashed text (lowercased, every
   non-alphanumeric removed; cross-word false matches such as `upload balancer` are the accepted over-match)
   contains an `_EXCLUSION_PHRASES` entry. The lists are below. Deliberately over-matching (`sample`, `scalar`,
   `lockstep` exclude); recall is unvalidated. Exclusion only, with one exception: database **Query plans**
   `finding_text` also needs the token `n1` or `nplusone`, or the substring `n+1`, so a missing-index or seq-scan row
   is not sent to the N+1 template.
7. **Axis 7.** `evidence_status` is exactly the string `"OBSERVED"`. For resilience the script hard-codes it on every
   `FAIL` finding, so the axis adds nothing there. For database and observability the report tables have no such
   column, so the axis is **a pure caller convention** (`None` fails closed; the literal can be passed without any
   lookup): a visible fail-closed hook, not a control.
8. **Axis 8.** `has_existing_task_branch is False` (the literal), the same Orchestrator-side convention and
   fail-closed `None` as axis 5 of [incident-rca-handoff.md](incident-rca-handoff.md).

## Exclusion lists

Each line is the script's constant; a test compares each with the script, in both directions. Matching is by token
prefix for `_EXCLUSION_STEMS`, whole-token equality for `_EXCLUSION_WORDS`, and substring of the squashed text for
`_EXCLUSION_PHRASES`. `finding_text` is at most 300 characters.

`_EXCLUSION_STEMS`: `migrat`, `ddl`, `drop`, `truncate`, `backfill`, `index`, `constraint`, `schema`, `unique`, `column`, `foreign`, `privilege`, `grant`, `apikey`, `partition`, `replica`, `shard`, `vacuum`, `lock`, `alert`, `dashboard`, `runbook`, `pager`, `oncall`, `route`, `routing`, `threshold`, `sampl`, `collector`, `terraform`, `helm`, `kube`, `k8s`, `iam`, `secret`, `credential`, `password`, `token`, `dlq`, `deadletter`, `replay`, `reconcil`, `repair`, `scal`, `autoscal`, `capacit`, `loadshed`, `shed`, `circuit`, `breaker`, `saga`, `outbox`

`_EXCLUSION_WORDS`: `alter`, `altered`, `altering`, `alters`, `slo`, `slos`

`_EXCLUSION_PHRASES`: `loadshedding`, `deadletter`, `circuitbreaker`, `networkpolicy`, `securitygroup`, `loadbalancer`

## Envelope-population mapping

A qualifying row is authored into the real, existing legacy `implementation_task` envelope (the 16-field schema; no
new typed artifact, no registry edge). All 16 fields are addressed individually:

| Field | Population rule |
|---|---|
| `task_id` | Existing convention, suffix `review_finding_id = canonical_payload_digest({"skill","section","row_key","row_ordinal","report_ref"})[:12]` (`row_ordinal` keeps two qualifying rows of one section distinct; `row_id` is not in the digest; `report_ref` must match the symbol regex or pass `validate_task_target` as a path, else no dispatch). Any existing shared state for it, `COMPLETE` and `ESCALATED` included, means `has_existing_task_branch=True` |
| `scope` | `"{row_id or 'the reviewed component'}: {template text}"`; template from the task-text table; **no cell text, no service or subject name** |
| `acceptance_criteria` | (a) the per-section synthesized clause in the task-text table, mandatory; (b) always: `"A test that fails on the base commit for this defect and passes at head; if no such test can be written, or the code for {row_id or 'the reviewed component'} cannot be located, stop and escalate."` Builder-reported for all three skills; nothing verifies it (`regression_gate` is null); the Reviewer checks it only under condition 1 (c) no copied report text |
| `request` | `"Fix {section} defect found by {skill} in {row_id or 'the reviewed component'}"` |
| `repo_root` | Caller-supplied, never derived from report text |
| `target` | `row_id` passed through `validate_task_target(repo_root, row_id)` (symbol form), else `None`; never any other cell text. For database the finding names a table or query, usually `None`; for resilience it is always `None` (axis 5 rejects any `row_id`) and the Builder locates the code, disclosed |
| `specialist_inputs` | `<skill_underscored>_origin: true` (`database_review_origin`, `observability_review_origin`, `resilience_review_origin`; the keys conditions 9 and 11 gate on); `review_finding_id`; `review_report_ref` (path or ID, by reference); `review_section` |
| `max_files_per_run` | 3 (code, test, one non-alerting support file) |
| `regression_gate` | `null`, because a review row is not a bug-diagnosis repro and the generic test command passes at base, so populating it yields `UNEXPECTED_PASS` on every dispatch |
| `run_tests` | `true` |
| `level_hint` | Same default as any legacy-envelope task |
| `deadline` | Same default, unchanged |
| `session_token_budget` | Same default, unchanged |
| `output_dir` | Same default, unchanged |
| `app_run` | Same default, unchanged |
| `test_framework_hint` | Same default, left to whoever authors the handoff; a hint for the Builder only, never copied into `regression_gate` |

## Task text and acceptance clauses

Fixed by section; the three skills' `row_id` wording is the only variable text. The signal named for Metrics is the
Builder's to read from the referenced report.

| Section | Task text | Acceptance clause (a) |
|---|---|---|
| database Transactions | "make the multi-statement update atomic and its isolation explicit at the application layer; no schema change" | "A test injecting a failure mid-sequence leaves no partial write" |
| database Query plans | "remove the repeated single-row lookup by batching or eager loading; no schema or index change" | "A test asserts a fixed upper bound on the number of queries for N inputs" |
| observability Metrics | "emit the missing golden-signal metric for this component" | "A test asserts the metric is emitted with a bounded label set and no secret or personal data" |
| observability Logs / `Structured (…)` | "emit structured (key-value/JSON) log records on the path" | "A test asserts one emitted record parses as structured and holds no secret or personal data" |
| observability Logs / `Correlatable (…)` | "add the correlation field to log records on the path" | "A test asserts one emitted record carries the field, with no secret or personal data" |
| observability Tracing | "start and end a span for the hop and propagate context" | "A test asserts the span exists and parents correctly across the hop" |
| observability Correlation IDs / `Generated at ingress` | "generate the id at ingress when absent" | "A test asserts one id is generated once per request and reused" |
| observability Correlation IDs / `Propagated across…` | "forward the id across the hop" | "A test asserts the id is forwarded unchanged on the outbound call" |
| resilience timeout_budgets | "add a bounded timeout/deadline on the outbound call and propagate cancellation" | "A fault-injected slow dependency returns within the bound" |
| resilience retry_policy | "bound attempts, add backoff with jitter" | "A fault-injected failure stops at the cap; no retry on a non-idempotent write without a key" |
| resilience idempotency | "make the handler safe under duplicate delivery using an existing key mechanism; no new data store" | "A test delivers the same message twice and observes one side effect" |
| resilience backpressure | "bound the in-process buffer or concurrency" | "A test over-produces and observes bounded memory/in-flight count" |

## Axis conventions

Caller conventions, applied by whoever authors the handoff and **not code-enforced**:

- **`finding_text` is built from the row's own text cells,** concatenated with one space: for database the `Finding`
  cell, for observability the `Check` cell plus the `Evidence` cell, for resilience the finding `summary`. Evidence
  cells quoting routes, tokens or samples will exclude; accepted over-match.
- **`row_id` is extracted only when the row's cell contains an identifier.** Real cells are mostly prose or SQL
  (`Order-total update`, `SELECT * FROM orders WHERE ...`, `checkout-service to payments-service`), so most rows
  carry `None`. With `None`, task text uses the fixed words "the reviewed component" and the Builder must locate the
  code itself. **Expected consequence: a `None` `row_id` is the common case, so the handoff will usually produce a
  task the Builder may escalate as "cannot locate"; that is the safe direction and the stated cost.**
- **`row_ordinal` comes from the report structure,** never from cell text.
- **`evidence_status`:** database and observability pass the literal `"OBSERVED"`; there is no lookup (axis 7).
- **`has_existing_task_branch` (axis 8)** is computed Orchestrator-side and is `False` only when the lookups
  affirmatively ran and returned nothing; any lookup error, or no SCM or run-log access, passes `None`. The
  lookups are the two of [incident-rca-handoff.md](incident-rca-handoff.md) (provenance of any cited PR or MR, and
  the deterministic `task_id` in shared state, where any existing state, `COMPLETE` or `ESCALATED` included, is
  `True`). Nothing writes a task-ID branch marker, so a branch or PR search is best-effort only.
- **`repo_root` and `target`:** `repo_root` is caller-supplied; `target` goes through `validate_task_target`.
- Each qualifying row is its own single, independent task; no merge group, no chain, no ordering dependency.

## Reviewer conditions 9 and 11

Both gate on an origin marker in `specialist_inputs` that the task author sets (the same convention as conditions 8
to 10); a task authored without the marker is not covered. Disclosed.

### Condition 9 (extended)

Declared in [`workflow/reviewer.md`](../../../skills/loop-task-implementer/workflow/reviewer.md), which is the
authority for the set in force. Condition 9 now applies to a task whose own `specialist_inputs` carries any of six
origin keys: `database_review_origin`, `observability_review_origin` or `resilience_review_origin` (each `true`, added
by this handoff), `incident_rca_origin` or `performance_review_origin` (`true`), or a `benchmark_gate` key (any
value, including `null`). The path set is unchanged (it has `migrations/**`, `alembic/**`, `*.sql` and the
infrastructure paths); see [incident-rca-handoff.md](incident-rca-handoff.md) and
[performance-review-handoff.md](performance-review-handoff.md). The evidence prefix stays `"incident_rca_infra: "`
because the C3 contract pins it as the same for every origin, so it now misleads for every origin other than
`incident_rca_origin`.

### Condition 11 (new)

Evidence prefix `"ops_review_config: "`; the changed paths are computed by the Reviewer as
`git diff --name-only --no-renames` against the base, at any directory depth, never from task text. A task whose own
`specialist_inputs` carries `database_review_origin`, `observability_review_origin` or `resilience_review_origin`
as `true` is itself Blocking-standard condition 11 when the path list contains a match for either part:

- **11(a)** (any of the three origin keys): alerting, dashboard, SLO, paging and collector configuration, one of
  `alerts/**`, `alerting/**`, `*.rules.yml`, `*.rules.yaml`, `alertmanager*.yml`, `alertmanager*.yaml`,
  `prometheus*.yml`, `prometheus*.yaml`, `prometheus/**`, `grafana/**`, `dashboards/**`, `*.dashboard.json`,
  `monitors/**/*.json`, `monitors/**/*.y*ml`, `slo.y*ml`, `slo.json`, `slo-*.y*ml`, `slo_*.y*ml`, `*.slo.y*ml`,
  `slos/**/*.y*ml`, `pagerduty*.y*ml`, `opsgenie*.y*ml`, `*.alert*.json`, `otel-collector*.y*ml`,
  `otelcol*.y*ml` or `otel-collector/**`.
- **11(b)** (`database_review_origin` only): schema-definition paths that condition 9 misses, one of
  `db/migrate/**`, `prisma/**`, `*.prisma`, `schema.rb`, `db/changelog/**`, `flyway/**`, `flyway*.conf` or `*.ddl`.

Glob semantics, as stated for the Reviewer: gitignore-style; `**` matches zero or more directories, `*` does not
cross `/`, every pattern matches at any directory depth (including patterns containing `/`, as condition 9 states:
`infra/terraform/**` matches, and `deploy/alerts/x.yml` matches `alerts/**`), and a pattern without `/` matches a
basename. Each pattern carries a config extension or a config directory, so application code such as
`metrics/prometheus.py` does not match; a test pins both lists, in `reviewer.md` and here, against the design, and
checks sample paths with a matcher of these semantics.

**Why it is new.** Condition 7 covers credentials only and condition 9 covers infrastructure and DDL paths, so
neither covers alerting, dashboards, SLOs, paging, collector configuration or the schema-definition paths of 11(b).

**False-block cost.** Files under `alerts/`, `alerting/`, `dashboards/`, `grafana/`, `prometheus/`,
`otel-collector/`, `prisma/` and `flyway/` (a Python package of those names holds application code) escalate to a
human; extension qualifiers limit it for the rest. The set is best-effort and layout-dependent, as condition 9.

A finding under either condition is an ordinary `PROPOSED_BLOCKING` finding using the existing finding schema
unmodified. Telemetry content (secrets or personal data in a log field) is covered only by the acceptance clause and
Lens A judgment, not by a path gate.

## Disclosed residuals

- **How the markers reach the Reviewer.** `orchestrator.md` §6 copies the origin markers from the task input into
  the review package, and requires `Base commit` for an origin task. Before this change the package carried
  neither for these tasks (nor for the dependency-upgrade and incident-RCA ones), so conditions 8, 9 and 11
  could not fire. Both steps are workflow text an agent follows, not code. The markers are only in the task input:
  a run that rebuilds a task without its `specialist_inputs` loses them.
- No data migration, `CREATE INDEX`, destructive DDL, production data change, alert, dashboard, SLO or routing
  change, or access to a live system is ever an autonomous task. Those findings stay in the report.
- **Not wired.** Nothing in `orchestrator.md` or `builder.md` calls the classifier (C4 needed a separate wiring
  ticket, C4f). C6 does not wire it; only conditions 9 and 11 are enforced downstream, and only with the origin
  marker. Wiring is a follow-up.
- An identifier-shaped `row_id` of up to 64 characters that passes the exclusion tokens still reaches `scope`,
  `request` and the criteria; a short injected phrase in identifier form is a residual channel (as
  `validate_task_target`).
- Expected consequence: a `None` `row_id` is the common case, so most tasks tell the Builder to locate the code
  itself and may escalate as "cannot locate".
- Observability Metrics: the Builder picks the golden signal; a test asserting any new metric passes.
- The classifier cannot see what remedy a `Changes required` Transactions row implies; a row whose true fix is a
  schema constraint is caught only by the exclusion stems and condition 9's diff paths.
- Condition 11's path set is best-effort and layout-dependent; telemetry content (secrets or personal data in a log
  field) is covered only by the acceptance clause and Lens A judgment, not by a path gate.
- Database and observability reports have no machine-checked row→finding mapping; axis 5 and 7 depend on a caller
  convention (`None` fails closed).
- Resilience findings carry no location or behaviour description; failing-first test is the only concreteness and
  is Builder-reported, checked by the Reviewer against condition 1.
- Axis 7 population is a convention (as C3); duplicates remain possible without shared state.
- Retry additions can amplify load even when bounded; the clause forbids unkeyed retry on writes but no code checks
  it.
- Reviewed material may not match repository head; the Builder works at head and may find nothing to fix, in which
  case it escalates.
- Precision/recall of the exclusion stems against real finding phrasing is unvalidated, as C1.
- `Reviewer` Blocking standard says optional observability improvements are not blocking; observability tasks are
  still accepted or rejected on their acceptance clauses (condition 1), not that sentence.
- The unchanged evidence prefix `incident_rca_infra: ` of condition 9 misleads for every origin other than
  `incident_rca_origin`.
