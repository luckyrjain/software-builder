# Cross-skill escalation (shared)

**Normative.** Symmetric escalation matrix for pr-review, pr-gatekeeper, incident-rca, incident-triage-agent, k8s-overprovisioning-datadog, domain-comprehension, domain-modeling, squad-map, who-owns-x-bot, new-hire-guide, release-readiness-checker, mysql-to-postgres-sql, loop-task-implementer, backlog-runner, migration-program-manager, cost-optimization-sprint-planner, weekly-squad-digest, prd-architect, test-writer, unit-test-creator, integration-test-creator, contract-test-creator, e2e-test-creator, api-test-creator, architecture-review, system-design, module-design, codebase-architecture-review, engineering-decision-discovery, api-design-review, database-review, security-review, performance-review, capacity-planner, observability-review, deployment-risk-review, dependency-upgrade-review, tech-debt-assessor, change-impact-analyzer, resilience-review, implementation-planner, local-diff-review, bug-diagnosis, research-brief, production-readiness-review, issue-triage,
initiative-mapper, merge-conflict-analysis, stakeholder-questionnaire, and architecture-remediation-loop.

**Consumers:** `SKILL.md` in each skill (link here; keep ≤10 skill-specific rows max).

**This table is optional escalations only — not mandatory subroutine calls.** One row below is not
optional: domain-comprehension's Session 0b *always* invokes squad-map as a required phase (produces
`SQUAD_MAP.md`, consumed by later phases), not a suggestion the agent may skip — see
[phase-index.md](../../../skills/domain-comprehension/reference/phase-index.md). It's listed here anyway,
marked **(subroutine, not optional)**, because it's still a real cross-skill call other skills should
know about — don't treat it as a "you may want to" row the way every other row in this table is.

All other rows are optional, human-visible handoff offers, not values emitted in a producing skill's typed
result. A receiving skill is invoked only after a separate user-authorized request. In particular,
`codebase-architecture-review` retains the `module-design` and `domain-comprehension` offers while its
`codebase_architecture_report.recommended_next_skill` remains exactly `null`; the same is true of its
`engineering-decision-discovery` offer above — the handoff is a user-visible offer, never automatic
dispatch, and `codebase-architecture-review`'s `composition.invokes` does not gain this edge.

## 1. Symmetric matrix (forward escalations)

| Trigger | From → To | Handoff artifact | User prompt template |
|---------|-----------|------------------|----------------------|
| Critical security / bad deploy in prod | pr-review → incident-rca | Incident window + MR link + service | "RCA for `{service}` {window} — deploy regression from MR !{iid}" |
| K8s/infra perf regression in MR | pr-review → k8s | Deployment + env + resource diff | "Assess rightsizing for `{deployment}` in `{env}` — MR !{iid} reduced resources" |
| Resource-down MR merged + outage | pr-review → k8s + incident-rca | MR + post-merge window | "RCA `{service}` {window}; then k8s assessment for `{deployment}`" |
| Deploy regression confirmed | incident-rca → pr-review | Causative MR URL/IID + window | "Review MR !{iid} for deploy regression tied to `{service}` outage {window}" |
| Infra capacity (OOM/throttle/crashloop) | incident-rca → k8s | [report-template.md#k8s-skill-handoff](../../../skills/incident-rca/report-template.md#k8s-skill-handoff-infra-capacity-confirmed) block | "Assess rightsizing for `{service}` in `{env}` — OOMKilled during {window}" |
| Kafka consumer lag | incident-rca → k8s | Service + consumer group + lag metrics | "Assess `{deployment}` replicas vs partitions — consumer lag spike {window}" |
| OOM / crashloop on assessed deployment | k8s → incident-rca | Time window + OBS evidence | "RCA for `{service}` {window} — OOMKilled pods on `{deployment}`" |
| Manifest drift + active incident | k8s → incident-rca | Drift summary + deploy timeline | "RCA `{service}` {window} — manifest drift detected during assessment" |
| Spike + recent deploy | k8s → pr-review | Suspect MR from deploy event | "Review MR !{iid} — deploy preceded utilization spike on `{deployment}`" |
| Squad ownership only (no domain map) | domain-comprehension → squad-map | In-scope repo census + `domain-config.yaml` ownership | "Map squads for repos in `{workspace}` — org prefix `{org}`, segment `{n}`" |
| **Session 0b (subroutine, not optional)** — every domain-comprehension run | domain-comprehension → squad-map | Workspace root + repo census | Not user-facing — Session 0b invokes squad-map directly per [session-0b.md](../../../skills/domain-comprehension/workflow/session-0b.md) |
| Full domain map after squad map | squad-map → domain-comprehension | `SQUAD_MAP.md` + workspace root | "Map bounded contexts and data ownership for `{domain}` — full domain comprehension" |
| Incident + unclear service owner | incident-rca → squad-map | Service name + window | "Who owns `{service}`? — need squad for RCA follow-up" |
| Caller wants the full mapping table, not one Slack answer | who-owns-x-bot → squad-map | `workspace_root` | "Map squads for repos in `{workspace}` — org prefix `{org}`, segment `{n}`" |
| Caller wants bounded contexts / domain map, not just ownership | who-owns-x-bot → domain-comprehension | `query` (repo/service name) | "Map bounded contexts and data ownership for `{domain}` — full domain comprehension" |
| `query` names a service mid-incident (surfaced as a suffix line appended to the single reply — a single-shot Slack reply cannot itself switch skills; exact trigger keywords and template: [who-owns-x-bot/reference/slack-format.md § Escalation suffix](../../../skills/who-owns-x-bot/reference/slack-format.md#escalation-suffix-mid-incident-query)) | who-owns-x-bot → incident-rca | Service name from `query` | "RCA for `{service}` — is there an active incident?" |
| Caller wants a one-off ownership lookup, not a tour | new-hire-guide → squad-map | `workspace_root` | "Who owns `{repo}`?" |
| Caller wants the full org-wide domain map, not scoped to one person | new-hire-guide → domain-comprehension | `workspace_root` | "Map bounded contexts and data ownership for `{domain}` — full domain comprehension" |
| Caller wants one MR reviewed, not a release-wide sweep | release-readiness-checker → pr-review | MR !IID + project | "Review MR !{iid} for `{project}`" |
| Caller wants one service's rightsizing question, not a release sweep | release-readiness-checker → k8s-overprovisioning-datadog | Service + env | "Assess rightsizing for `{deployment}` in `{env}`" |
| A flagged service needs the full incident investigation | release-readiness-checker → incident-rca | Service + window (same used for the Phase 1 check) | "RCA for `{service}` `{window}`" |
| Caller wants an interactive, on-demand review instead of the webhook-triggered auto-run | pr-gatekeeper → pr-review | MR !IID + project | "Review MR !{iid} for `{project}`" |
| Caller wants an interactive, on-demand RCA instead of the paging-webhook-triggered triage/postmortem | incident-triage-agent → incident-rca | Service + window | "RCA for `{service}` `{window}`" |
| Caller wants an interactive, on-demand ownership lookup instead of the paging-webhook-triggered flow | incident-triage-agent → squad-map | Service name | "Who owns `{service}`?" |
| Caller wants a single, interactive, on-demand task instead of the scheduled overnight queue sweep | backlog-runner → loop-task-implementer | Task/ticket ID | "Implement `{task_id}`" |
| Security finding in domain analysis (P3b) | domain-comprehension → pr-review | Repo + file path + finding type | "Review MR !{iid} for credential exposure in `{service}`" |
| Architecture smell needs RCA context | domain-comprehension → incident-rca | Service + smell + time window | "RCA for `{service}` {window} — recurring {smell} identified in domain analysis" |
| Domain map reveals overprovisioned service | domain-comprehension → k8s | Service + env from runtime validation | "Assess rightsizing for `{service}` in `{env}` — domain analysis found low utilization" |
| Domain analysis produced `MYSQL_TO_PG_SQL_REWRITES.md` | domain-comprehension → mysql-to-postgres-sql | Comprehension artifact + repo list | "Implement PG rewrites for `{service}` per domain-comprehension artifact" |
| `RISK_MAP.md` § Change risk flags a critical/high-fan-out path with weak `Test signal` | domain-comprehension → unit-test-creator / integration-test-creator | `RISK_MAP.md` row (repo/context, risk, fan-out) — unit vs integration per whether the flagged path is isolated or crosses a real dependency | "Backfill tests for `{repo/context}` — domain-comprehension's RISK_MAP.md flags weak test signal on a critical path" |
| `BUSINESS_FLOWS.md` documents a journey with no e2e coverage | domain-comprehension → e2e-test-creator | `BUSINESS_FLOWS.md` journey name + entry route | "Write an e2e test for the `{journey}` journey per domain-comprehension's BUSINESS_FLOWS.md" |
| `API_CATALOG.md` documents an endpoint with `exercise: none` | domain-comprehension → api-test-creator | `API_CATALOG.md` row (method, path, implementation) | "Write an API test for `{method} {path}` per domain-comprehension's API_CATALOG.md" |
| Migration MR needs review | mysql-to-postgres-sql → pr-review | Service path + MR !IID | "Review MR !{iid} for MySQL→PostgreSQL migration in `{service}`" |
| Cutover wrong results / outage | mysql-to-postgres-sql → incident-rca | Service + window + shadow diff | "RCA for `{service}` {window} — PG cutover query regression" |
| RCA recommends monitor/alert fix | incident-rca → kubesense-alerts | Monitor query + threshold from RCA | "Create or update alert for `{query}` — RCA `{service}` {window}" |
| RCA needs dashboard for verification | incident-rca → kubesense-dashboards | Metric panels from RCA evidence | "Dashboard for `{service}` post-incident / soak verification" |
| Builder needs an MR reviewed beyond its own lenses | loop-task-implementer → pr-review | MR !IID + task ID | "Review MR !{iid} for task `{task_id}`" |
| Task implementation causes or needs incident investigation | loop-task-implementer → incident-rca | Service + window + task ref | "RCA for `{service}` {window} — regression from task `{task_id}`" |
| Task requires understanding an unfamiliar domain/codebase first | loop-task-implementer → domain-comprehension | Repo/workspace + task ref | "Map domain for `{workspace}` before implementing task `{task_id}`" |
| Task touches MySQL-dialect SQL during a PG migration | loop-task-implementer → mysql-to-postgres-sql | Service + repo | "Scan/rewrite MySQL dialect in `{service}` for task `{task_id}`" |
| Task selection finds a candidate task's acceptance criteria insufficiently concrete for safe implementation (`orchestrator.md` §2, gap-backlog B1) | loop-task-implementer → engineering-decision-discovery | `decision_scope` (task_id, target_paths, title, dependencies) | "Grill me on task `{task_id}`'s acceptance criteria before implementation" |
| Caller wants one workspace's own migration status, not an org-wide rollup | migration-program-manager → mysql-to-postgres-sql | `workspace_root` | "What's the migration status for `{workspace}`?" |
| A workspace in the rollup has no `SQUAD_MAP.md` (services join as `squad: UNKNOWN`) | migration-program-manager → squad-map | `workspace_root` | "Map squads for repos in `{workspace}` — org prefix `{org}`, segment `{n}`" |
| Caller wants one deployment's own rightsizing question, not a sweep | cost-optimization-sprint-planner → k8s-overprovisioning-datadog | Deployment + env | "Assess rightsizing for `{deployment}` in `{env}`" |
| A deployment in the rollup has no `SQUAD_MAP.md`/`ownership.datadog.service_aliases` match | cost-optimization-sprint-planner → squad-map | `workspace_root` | "Map squads for repos in `{workspace}` — org prefix `{org}`, segment `{n}`" |
| Caller wants a fresh single-source migration rollup, not the combined digest | weekly-squad-digest → migration-program-manager | `program_manifest` | "Migration status across all repos" |
| Caller wants a fresh single-source cost/waste sweep, not the combined digest | weekly-squad-digest → cost-optimization-sprint-planner | `sweep_scope` | "Where's the money?" |
| Generated/verified test surfaces a probable production bug (any of the five `*-test-creator` skills) | unit/integration/contract/e2e/api-test-creator → loop-task-implementer | Failing assertion + expected/actual + test file:line | "Fix `{function}` so `{test_file}` passes — {skill} found: {finding}" |
| Generated/verified test surfaces a probable production bug on an MR under review | unit/integration/contract/e2e/api-test-creator → pr-review | Failing assertion + test file:line + MR !IID | "Flag `{finding}` on MR !{iid} — the generated test fails against current behavior" |
| Caller wants the *existing* test suite reviewed for quality, not new tests written | pr-review → test-writer | MR !IID + flagged files with missing/weak coverage | "Write tests for MR !{iid} — missing coverage on `{files}`" |
| Task implementation needs generated tests for a subsystem it just touched | loop-task-implementer → test-writer | Repo/task ref + changed files | "Write tests for task `{task_id}`'s changes in `{repo}`" |
| test-writer classified the request's level (its own dispatch, not a suggestion) | test-writer → unit/integration/contract/e2e/api-test-creator | `target`, `repo_root`, and every other input, passed through unchanged | Not user-facing — an internal dispatch per [skill-routing.md](skill-routing.md); test-writer relays the dispatched skill's own report verbatim |
| Caller wants a real adjacent dependency tested, not a mocked unit | unit-test-creator → integration-test-creator | Target + repo_root | "Write an integration test for `{target}` against a real `{dependency}`" |
| Caller wants the full user journey through the UI, not just the API/service seam | integration-test-creator → e2e-test-creator | Journey description | "Write an e2e test for `{journey}`" |
| Caller wants a consumer/provider interaction agreement, not a live integration test | integration-test-creator → contract-test-creator | Consumer/provider services + interaction | "Write a Pact contract test for `{consumer}` calling `{provider}`" |
| Caller wants a standalone black-box HTTP suite, not an in-process/testcontainers-backed test | integration-test-creator → api-test-creator | Endpoint + repo_root | "Write an API test for `{method} {path}`" |
| Caller wants a black-box request/response suite, not a consumer/provider interaction agreement | contract-test-creator → api-test-creator | Endpoint + repo_root | "Write an API test for `{method} {path}`" |
| Caller wants a consumer/provider interaction agreement, not a standalone black-box suite | api-test-creator → contract-test-creator | Consumer/provider services + interaction | "Write a Pact contract test for `{consumer}` calling `{provider}`" |
| PRD Ready; caller wants implementation | prd-architect → loop-task-implementer | Final PRD + Build Readiness verdict | "Implement `{feature}` per the PRD — task `{prd_title}`" |
| PRD depends on unfamiliar existing system behavior | prd-architect → domain-comprehension | Feature area + workspace root | "Map domain for `{subsystem}` before finalizing PRD for `{feature}`" |
| PRD defines critical paths needing test coverage | prd-architect → test-writer | PRD acceptance criteria + target scope | "Write tests for `{feature}` per PRD section `{section}`" |
| PRD security finding needs review of existing code on an MR | prd-architect → pr-review | MR !IID + finding | "Review MR !{iid} for `{finding}` flagged during PRD review" |
| Task needs a PRD before implementation | loop-task-implementer → prd-architect | Task description + constraints | "Write an implementation-ready PRD for task `{task_id}`" |
| Domain map suggests a new product initiative | domain-comprehension → prd-architect | Bounded context + problem statement | "Write a PRD for `{initiative}` based on domain-comprehension findings" |
| Ready PRD needs implementation-level design | prd-architect → system-design | Final PRD | "Design the implementation for `{feature}` from the ready PRD" |
| Implementation-level design needs architecture validation | system-design → architecture-review | System design + PRD | "Review the architecture for `{feature}` from the implementation design" |
| Architecture decision approved, needs implementation-level design | architecture-review → system-design | Architecture decision + PRD | "Design the implementation for `{feature}` per the approved architecture decision" |
| Architecture decision approved and ready to build | architecture-review → loop-task-implementer | Architecture decision | "Implement `{feature}` per the approved architecture decision" |
| Architecture decision approved and needs a dependency-ordered multi-task plan first | architecture-review → implementation-planner | Architecture decision + PRD | "Create the implementation plan for `{feature}` per the approved architecture decision" |
| A specific security/trust-boundary concern needs a deep audit | architecture-review → security-review | Architecture decision + trust-boundary concern | "Security review of `{concern}` — trust-boundary concern found during architecture review" |
| The PRD itself has gaps, not the architecture | architecture-review → prd-architect | PRD gap found during architecture review | "Revise the PRD for `{feature}` — architecture review found `{gap}`" |
| A selected existing-code candidate needs one concrete module/interface/seam design | codebase-architecture-review → module-design | Candidate ID, bounded paths, evidence, and falsification result | "Design the module/interface/seam for candidate `{candidate_id}` in `{scope}` using the attached evidence" |
| A retained existing-code finding needs current-state domain reconstruction | codebase-architecture-review → domain-comprehension | Candidate ID, bounded paths, evidence, and domain gap | "Map the current-state domain for `{scope}` using candidate `{candidate_id}` and the attached evidence" |
| A selected candidate has unresolved engineering decisions before module/interface design begins | codebase-architecture-review → engineering-decision-discovery | `selected_candidate` (candidate ID, bounded scope, evidence refs, unresolved questions) | "Grill me on the unresolved decisions for candidate `{candidate_id}` in `{scope}` using the attached evidence" |
| Scope expansion from one module now spans multiple components, APIs, events, or data flows | module-design → system-design | Module spec, affected components, and expanded implementation scope | "Create the implementation design for `{scope}`; the module boundary now spans `{components}`" |
| Scope expansion from one module requires an architecture-wide correctness, risk, or scale decision | module-design → architecture-review | Module spec, alternatives, and architecture-wide trade-off | "Review the proposed architecture decision for `{scope}`; the module boundary now changes `{trade_off}`" |
| Resolved decisions describe one module's contract, seam, or interface | engineering-decision-discovery → module-design | `engineering_decision_record` (resolved decisions + evidence refs) | "Design the module/interface/seam for `{scope}` using the resolved decision record" |
| Resolved decisions describe a domain-model term, glossary entry, or ADR-worthy naming decision, not a module contract | engineering-decision-discovery → domain-modeling | `engineering_decision_record` (resolved decisions + evidence refs) | "Propose the CONTEXT.md/ADR update for `{scope}` using the resolved decision record" |
| Scope now spans reconstructing an entire unfamiliar domain from scratch, not one session's terms | domain-modeling → domain-comprehension | `domain_model_update` + session terms/decisions in scope | "Map bounded contexts and data ownership for `{domain}` — full domain comprehension" |
| A crystallized decision describes one concrete module's contract, seam, or interface | domain-modeling → module-design | `domain_model_update` (ADR draft + evidence refs) | "Design the module/interface/seam for `{scope}` using the resolved decision record" |
| A crystallized decision needs an architecture-wide risk/scale/trade-off verdict | domain-modeling → architecture-review | `domain_model_update` (ADR draft + rejected alternatives) | "Review the proposed architecture decision for `{scope}` using the attached decision record" |
| Genuinely contested alternatives block ADR readiness and need an interactive interview before a decision crystallizes | domain-modeling → engineering-decision-discovery | `domain_model_update` (contested terms/alternatives + evidence refs) | "Grill me on the unresolved decision for `{scope}` using the attached evidence" |
| The frontier itself needs an architecture-wide risk/scale/trade-off verdict, not a decision interview | engineering-decision-discovery → architecture-review | `engineering_decision_record` (frontier + alternatives rejected) | "Review the proposed architecture decision for `{scope}` using the attached decision record" |
| System design defines an API surface needing contract review | system-design → api-design-review | API surface from design spec | "Review the API design for `{feature}`" |
| System design defines a data model needing schema review | system-design → database-review | Data model from design spec | "Review the database schema for `{feature}`" |
| System design ready, needs an observability plan review | system-design → observability-review | Observability plan from design spec | "Review observability coverage for `{feature}`" |
| Design approved and ready for a dependency-ordered implementation plan | system-design → implementation-planner | System design spec + architecture decision | "Create the implementation plan for `{feature}` from the approved design" |
| API design finding looks exploitable | api-design-review → security-review | Endpoint + authorization gap | "Security review of `{endpoint}` — authorization gap found in API design review" |
| Reviewing one already-merged MR's API change, not a standalone design | api-design-review → pr-review | MR !IID + API design findings | "Review MR !{iid} for the API design change found during API design review" |
| The API's underlying data model needs review | api-design-review → database-review | Data model/schema from API spec | "Review the database schema for `{feature}` — flagged during API design review" |
| Review request is actually a MySQL→Postgres dialect migration, not a general schema review | database-review → mysql-to-postgres-sql | Schema/query findings + service path | "Scan/rewrite MySQL dialect in `{service}` — flagged as a PG migration during schema review" |
| Reviewing one MR's migration, not a standalone schema review | database-review → pr-review | MR !IID + schema/migration findings | "Review MR !{iid} for the schema/migration change found during database review" |
| Database review finding suggests a broader performance problem | database-review → performance-review | Query/index finding | "Performance review of `{service}` — {finding} found in database review" |
| Security-sensitive finding on an MR under review | pr-review → security-review | MR !IID + finding | "Security review of `{finding}` flagged on MR !{iid}" |
| Vulnerable dependency is the root cause of a security finding | security-review → dependency-upgrade-review | Dependency + CVE | "Review upgrade path for `{dependency}` — CVE `{cve_id}` found during security review" |
| Upgrade CVE looks exploitable in this codebase's actual usage | dependency-upgrade-review → security-review | Dependency + CVE | "Security review of `{dependency}` usage — CVE `{cve_id}` may be exploitable" |
| A vulnerability finding has a concrete, fixable code-level remediation and is not rotation-requiring (per classify_security_finding — see [security-review-handoff.md](security-review-handoff.md)) | security-review → loop-task-implementer | `security_review_report` (finding category, severity, evidence refs — file:line citations only, never raw redacted-excerpt text) | "Fix the {category} finding in {file/symbol} per security-review's own recommendation" |
| A dependency upgrade has a Safe-to-upgrade or Upgrade-with-mitigations verdict (per classify_dependency_upgrade — see [dependency-upgrade-handoff.md](dependency-upgrade-handoff.md)) | dependency-upgrade-review → loop-task-implementer | `dependency_upgrade_report` (dependency name, version hop, verdict, mitigation text, rollout-risk citation) | "Upgrade {dependency} from {current_version} to {target_version} per dependency-upgrade-review's own mitigations" |
| A Preventive action is a concrete, code-level fix with no existing task/branch (per classify_incident_preventive_action — see [incident-rca-handoff.md](incident-rca-handoff.md)); distinct from the regression-tied-to-a-task-branch row in cross-skill-escalation.md's reverse table, which requires an existing `task_id`/branch, whereas this row fires only when none exists | incident-rca → loop-task-implementer | `incident_rca_report` (incident class, confidence, the qualifying Preventive-action row's own Action/Owner/Priority/Notes cells) | "Fix: {action_text} — preventive action from RCA for {service} {window}" |
| A performance finding in a wall-time-measurable area has a Python benchmark gate (per classify_performance_finding — see [performance-review-handoff.md](performance-review-handoff.md)) | performance-review → loop-task-implementer | `performance_review_report` (verdict, focus area, the row's `Location`, a report reference) | "Improve performance of {location} ({area}) — benchmark-gated, per performance-review" |
| A `Transactions` or N+1-shaped `Query plans` finding with status `Changes required` has an application-code fix (per classify_review_finding — see [database-observability-resilience-handoff.md](database-observability-resilience-handoff.md)) | database-review → loop-task-implementer | `database_review_report` (section, row ordinal, optional row identifier, a report reference) | "Fix {section} defect found by database-review in {row_id}" |
| A `Metrics`, `Logs`, `Tracing` or `Correlation IDs` instrumentation gap with an allowlisted status has an application-code fix (per classify_review_finding — see [database-observability-resilience-handoff.md](database-observability-resilience-handoff.md)) | observability-review → loop-task-implementer | `observability_review_report` (section, check label, row ordinal, optional row identifier, a report reference) | "Fix {section} defect found by observability-review in {row_id}" |
| A `FAIL` finding in `timeout_budgets`, `retry_policy`, `idempotency` or `backpressure` has an application-code fix (per classify_review_finding — see [database-observability-resilience-handoff.md](database-observability-resilience-handoff.md)) | resilience-review → loop-task-implementer | `resilience_review_report` (the finding category, row ordinal, a report reference) | "Fix {section} defect found by resilience-review in {row_id}" |
| A `READY` CPU or memory request recommendation changes one existing value in one YAML file, within half to double (see [k8s-rightsizing-handoff.md](k8s-rightsizing-handoff.md)) | k8s-overprovisioning-datadog → loop-task-implementer | `k8s_rightsizing_change` (path, field, current, target, recommendation id) and a report reference | "Set {field} in {path} from {current} to {target}" |
| Performance finding means the service needs re-forecasted capacity | performance-review → capacity-planner | Service + finding | "Forecast capacity for `{service}` — {finding} found during performance review" |
| Capacity forecast should be checked against live rightsizing data | capacity-planner → k8s-overprovisioning-datadog | Service + forecast | "Assess rightsizing for `{deployment}` in `{env}` against forecasted capacity" |
| Observability gap directly explains slow incident detection | observability-review → incident-rca | Service + gap | "RCA for `{service}` `{window}` — observability gap may have delayed detection" |
| Gaps found ahead of an upcoming release | observability-review → deployment-risk-review | Service + gap list + release date | "Assess deployment risk for `{service}` — observability gaps found ahead of release" |
| Caller wants the full multi-repo release go/no-go sweep, not one change | deployment-risk-review → release-readiness-checker | Release manifest | "Is this release ready to ship?" |
| Deploy already happened and something broke | deployment-risk-review → incident-triage-agent | Service + change | "Triage `{service}` — deploy-related incident after {change}" |
| Dependency risk finding names a hard dependency with no documented timeout/retry/fallback | deployment-risk-review → resilience-review | Assessment target + dependency finding | "Resilience review of `{dependency}`'s failure handling — flagged during deployment risk review" |
| A "Now" priority debt item is really a multi-service migration | tech-debt-assessor → migration-program-manager | Debt item + affected repos | "Plan migration for `{item}` across `{repos}`" |
| A "Now" priority debt item is really a resource/cost problem | tech-debt-assessor → cost-optimization-sprint-planner | Debt item + affected services | "Cost sweep for `{services}` — {item} flagged as a resource problem" |
| A `Now` or `Next` debt item got a `Loop offer` (see [tech-debt-handoff.md](tech-debt-handoff.md)) | tech-debt-assessor → architecture-remediation-loop | Bounded `review_scope`, row numbers, question | "Run the architecture remediation loop on `{review_scope}`. Question: {question}" |
| A person read a ticket draft (see [tech-debt-handoff.md](tech-debt-handoff.md)), accepts that the configured `tracker_query` may select it for unattended work, and will file it | tech-debt-assessor → backlog-runner | The ticket that person files | Not a chat prompt: file the draft in the tracker that `backlog-runner` queries |
| Plan is approved and its tasks are ready to execute | implementation-planner → loop-task-implementer | `implementation_plan` v1 (task DAG + wave order) | "Execute the implementation plan for `{project}` — start with wave 1" |
| A blocked service's migration MR needs reviewing, not the portfolio rollup | migration-program-manager → pr-review | MR !IID + project (`mr_url`) | "Review MR !{iid} for `{project}`" |
| Caller wants one specific dimension deep-dived, not the aggregated readiness rollup | production-readiness-review → pr-review / change-impact-analyzer / deployment-risk-review / security-review / observability-review / resilience-review / api-design-review / database-review / performance-review / capacity-planner / dependency-upgrade-review | Candidate + flagged dimension | "{Dimension} review for `{candidate}` — flagged during production readiness review" |
| Caller wants the multi-repo release go/no-go sweep, not one candidate's readiness | production-readiness-review → release-readiness-checker | Release manifest | "Is this release ready to ship?" |
| Production readiness review needs exact-head PR/MR code-review evidence | production-readiness-review → pr-review | `mr_context` (no-post, chat-only result consumed) | "Review MR !{iid} for `{project}` — chat-only, no post" |
| A Standards finding is security-sensitive | local-diff-review → security-review | `local_diff_review` (finding + evidence refs) | "Security review of `{finding}` flagged during local diff review" |
| Caller wants this diff reviewed once it's posted as a real PR/MR | local-diff-review → pr-review | Diff scope + spec context | "Review MR !{iid} for `{project}`" |
| Root cause is confirmed and ready to fix | bug-diagnosis → loop-task-implementer | `bug_diagnosis_report` (root cause + evidence refs; optionally carries `regression_gate` when the repro is automatable) | "Fix `{function}` per the confirmed root cause in `{symptom}`'s diagnosis" |
| Evidence reveals this is actually a live production incident | bug-diagnosis → incident-rca | `bug_diagnosis_report` (symptom + evidence) | "RCA for `{service}` `{window}` — surfaced during bug diagnosis" |
| Root cause is structural, not a local bug | bug-diagnosis → codebase-architecture-review | `bug_diagnosis_report` (root cause + evidence refs) | "Review the architecture around `{scope}` — bug-diagnosis found a structural cause" |
| Findings surface a decision that needs interrogating | research-brief → engineering-decision-discovery | `research_brief` (findings + evidence refs) | "Grill me on the decision surfaced by researching `{research_question}`" |
| Findings become the input to a PRD | research-brief → prd-architect | `research_brief` (cited findings) | "Write a PRD for `{initiative}` based on the research-brief findings" |
| Question turns out to be about this codebase's own current behavior | research-brief → domain-comprehension | `research_brief` (question + partial findings) | "Map bounded contexts and data ownership for `{domain}` — full domain comprehension" |
| An issue is security-sensitive | issue-triage → security-review | `issue_triage_report` (issue + finding) | "Security review of `{finding}` flagged during issue triage" |
| An issue describes an active incident, not a backlog bug | issue-triage → incident-rca | `issue_triage_report` (issue + incident-shaped evidence) | "RCA for `{service}` — flagged as active during issue triage" |
| An issue is a feature request needing a PRD | issue-triage → prd-architect | `issue_triage_report` (issue text) | "Write an implementation-ready PRD for `{feature}` per triaged issue" |
| An issue is a debt item needing ranking | issue-triage → tech-debt-assessor | `issue_triage_report` (issue + classification) | "Rank `{item}` in the tech debt backlog — flagged during issue triage" |
| Ownership is unclear from available evidence | issue-triage → squad-map | `issue_triage_report` (issue + repo) | "Who owns `{repo}`?" |
| A mapped ticket is one unresolved decision | initiative-mapper → engineering-decision-discovery | `initiative_map` (ticket + evidence refs) | "Grill me on the unresolved decision for ticket `{ticket_id}` in `{initiative}`" |
| A mapped ticket is scoped enough for a PRD | initiative-mapper → prd-architect | `initiative_map` (ticket + evidence) | "Write an implementation-ready PRD for ticket `{ticket_id}` in `{initiative}`" |
| A mapped ticket already has an approved design | initiative-mapper → implementation-planner | `initiative_map` (ticket + evidence) | "Create the implementation plan for ticket `{ticket_id}` in `{initiative}`" |
| Recommendations are ready to apply | merge-conflict-analysis → loop-task-implementer | `merge_conflict_analysis` (per-hunk recommendations + cited intent) | "Apply the recommended resolutions for the in-progress merge conflict" |
| The recipient's (future) answers would resolve a decision that still needs interrogating | stakeholder-questionnaire → engineering-decision-discovery | `stakeholder_questionnaire` (decision context + questions) | "Grill me on the decision now that `{recipient}` has answered" |
| Every cycle — discover fresh architecture candidates for the ledger | architecture-remediation-loop → codebase-architecture-review | `review_scope` | "Review architecture friction in `{scope}`" |
| Every candidate — grill and disposition before it can proceed | architecture-remediation-loop → engineering-decision-discovery | Candidate ID, scope, evidence, falsification result | "Grill me on the unresolved decisions for candidate `{candidate_id}` in `{scope}` using the attached evidence" |
| An accepted candidate needs a concrete module/interface/seam design | architecture-remediation-loop → module-design | `engineering_decision_record` (resolved decisions + evidence refs) | "Design the module/interface/seam for `{scope}` using the resolved decision record" |
| A batch of accepted, dispositioned candidates is ready to implement | architecture-remediation-loop → loop-task-implementer | `implementation_task` (batch candidate IDs, evidence, disposition, design spec) | "Implement the accepted candidates in batch `{batch_id}` for `{scope}`" |
| This cycle's accepted batches are merge-confirmed; confirm the resulting state is clean before rediscovery | architecture-remediation-loop → production-readiness-review | `assessment_context` (merge-confirmed `source_revision` + inputs) | "Is the merge-confirmed state for `{scope}` production ready?" |
| A candidate needs unfamiliar-domain context before disposition | architecture-remediation-loop → domain-comprehension | Candidate ID, bounded scope, domain gap | "Map the current-state domain for `{scope}` using candidate `{candidate_id}`" |
| The recipient's (future) answers would become PRD input | stakeholder-questionnaire → prd-architect | `stakeholder_questionnaire` (decision context + questions) | "Write a PRD for `{title}` once `{recipient}`'s answers are in" |

Skill-specific rows in each `SKILL.md` MUST be a subset of this table plus local deltas only.

## 2. Reverse escalations

| After skill completes | Next action | User prompt template |
|-----------------------|-------------|----------------------|
| k8s recommends Ready cut applied | Re-run k8s in **7d** (PostChangeVerification) | "Re-run rightsizing assessment for `{deployment}` `{env}` — 7d post-change verification" |
| incident-rca ranks `deploy_regression` HIGH | pr-review on identified MR | "Review MR !{iid} for deploy regression tied to `{service}` outage {window}" |
| pr-review flags underprovisioned resources | k8s assessment before merge | "Assess rightsizing for `{deployment}` in `{env}` before merging MR !{iid}" |
| pr-review finds critical security in deployed code | incident-rca on incident window (if outage) | "RCA for `{service}` {window} — security finding PRR-{id} in MR !{iid}" |
| incident-rca finds `configuration_change` + code MR | pr-review on code MR if not yet reviewed | "Review MR !{iid} — config spike + code change in `{service}` window" |
| k8s assessment during active incident | incident-rca if not already run | "RCA for `{service}` {window} — correlate with k8s OBS findings" |
| domain-comprehension P3b flags security issue | pr-review on affected MR/repo | "Review MR !{iid} for `{finding_type}` in `{service}` — flagged during domain analysis" |
| domain-comprehension completes P5 | squad-map refresh if ownership changed | "Refresh squad map — domain comprehension found new services in `{workspace}`" |
| PG cutover regression confirmed in RCA | mysql-to-postgres-sql audit on failing query | "Audit native SQL in `{service}` for PG semantic mismatch — RCA found query regression" |
| pr-review approves a mysql-to-postgres-sql migration MR | mysql-to-postgres-sql marks that repo's rewrites complete in `MIGRATION_STATUS.yaml` | "Mark `{repo}` migration complete — MR !{iid} for MySQL→PostgreSQL rewrites merged" |
| mysql-to-postgres-sql completes rewrites from a domain-comprehension handoff artifact | domain-comprehension records the outcome (e.g. `PROGRESS.md`) | "Record MySQL→PG rewrite completion for `{service}` in domain comprehension progress" |
| pr-review approves a loop-task-implementer task MR | loop-task-implementer resumes and selects the next task | "Continue loop-task-implementer — MR !{iid} merged, select next task" |
| mysql-to-postgres-sql completes rewrites for a loop-task-implementer task's repo | loop-task-implementer resumes remediation/verification for that task | "Continue task `{task_id}` — PG rewrites applied to `{repo}`" |
| incident-rca confirms a regression tied to a task branch | loop-task-implementer dispatches Builder remediation | "Dispatch Builder remediation for task `{task_id}` — RCA confirmed regression {window}" |
| squad-map resolves the owning team for an incident | incident-rca resumes with squad context (e.g. paging, ownership-scoped evidence) | "Resume RCA for `{service}` {window} — owning squad is `{squad}`" |
| incident-rca links a recurring architecture smell to a service | domain-comprehension re-run or update on that bounded context | "Update domain analysis for `{service}` — RCA found recurring {smell} across {n} incidents" |
| k8s confirms a service is overprovisioned per domain-comprehension's referral | domain-comprehension records the outcome in its runtime-validation section | "Record k8s rightsizing outcome for `{service}` in domain comprehension runtime validation" |
| domain-comprehension identifies implementation work loop-task-implementer should carry out | loop-task-implementer picks up the resulting task(s) | "Implement `{task_id}` per domain-comprehension findings for `{workspace}`" |
| codebase-architecture-review selects one code-level candidate | module-design receives the candidate evidence and bounded scope | "Design the module/interface/seam for candidate `{candidate_id}` in `{scope}` using the attached evidence" |
| codebase-architecture-review retains a finding needing current-state domain reconstruction | domain-comprehension receives the bounded evidence and domain gap | "Map the current-state domain for `{scope}` using candidate `{candidate_id}` and the attached evidence" |
| codebase-architecture-review selects a candidate with unresolved engineering decisions | engineering-decision-discovery receives the `selected_candidate` evidence and unresolved questions | "Grill me on the unresolved decisions for candidate `{candidate_id}` in `{scope}` using the attached evidence" |
| module-design expands beyond one module into components/APIs/events/data | system-design receives the expanded implementation scope | "Create the implementation design for `{scope}`; the module boundary now spans `{components}`" |
| module-design expands into an architecture-wide correctness/risk/scale decision | architecture-review receives the alternatives and trade-off | "Review the proposed architecture decision for `{scope}`; the module boundary now changes `{trade_off}`" |
| engineering-decision-discovery resolves decisions describing one module's contract, seam, or interface | module-design receives the resolved `engineering_decision_record` | "Design the module/interface/seam for `{scope}` using the resolved decision record" |
| engineering-decision-discovery resolves decisions describing a domain-model term or ADR-worthy naming decision | domain-modeling receives the resolved `engineering_decision_record` | "Propose the CONTEXT.md/ADR update for `{scope}` using the resolved decision record" |
| engineering-decision-discovery's frontier needs an architecture-wide risk/scale/trade-off verdict | architecture-review receives the `engineering_decision_record` frontier and rejected alternatives | "Review the proposed architecture decision for `{scope}` using the attached decision record" |
| domain-modeling's scope spans reconstructing an entire unfamiliar domain from scratch | domain-comprehension receives the `domain_model_update` and session terms/decisions in scope | "Map bounded contexts and data ownership for `{domain}` — full domain comprehension" |
| domain-modeling crystallizes a decision describing one module's contract, seam, or interface | module-design receives the `domain_model_update` ADR draft and evidence refs | "Design the module/interface/seam for `{scope}` using the resolved decision record" |
| domain-modeling crystallizes a decision needing an architecture-wide risk/scale/trade-off verdict | architecture-review receives the `domain_model_update` ADR draft and rejected alternatives | "Review the proposed architecture decision for `{scope}` using the attached decision record" |
| domain-modeling finds contested alternatives blocking ADR readiness | engineering-decision-discovery receives the `domain_model_update` contested terms/alternatives and evidence refs | "Grill me on the unresolved decision for `{scope}` using the attached evidence" |
| local-diff-review flags a security-sensitive Standards finding | security-review receives the finding and evidence | "Security review of `{finding}` flagged during local diff review" |
| security-review confirms a finding with a concrete, non-rotation-requiring code-level fix | loop-task-implementer receives the finding's category, severity, and evidence refs | "Fix the {category} finding in {file/symbol} per security-review's own recommendation" |
| dependency-upgrade-review confirms a Safe-to-upgrade or Upgrade-with-mitigations verdict for one version hop | loop-task-implementer receives the dependency, version hop, verdict, and mitigation/rollback citations | "Upgrade {dependency} from {current_version} to {target_version} per dependency-upgrade-review's own mitigations" |
| incident-rca's own Preventive actions table contains a qualifying, freestanding code-level fix (no existing task/branch — unlike the "regression tied to a task branch" row above) | loop-task-implementer receives the incident class, confidence, and the one qualifying action's own citation | "Fix: {action_text} — preventive action from RCA for {service} {window}" |
| performance-review's report has a `Fail — regression risk` finding in a wall-time-measurable area with a validated benchmark gate | loop-task-implementer receives the focus area, the `Location`, a report reference and the benchmark gate | "Improve performance of {location} ({area}) — benchmark-gated, per performance-review" |
| database-review's report has a `Transactions` or N+1-shaped `Query plans` finding with status `Changes required` that classify_review_finding accepts | loop-task-implementer receives the section, the row ordinal, an optional row identifier and a report reference | "Fix {section} defect found by database-review in {row_id}" |
| observability-review's report has a `Metrics`, `Logs`, `Tracing` or `Correlation IDs` instrumentation gap with an allowlisted status that classify_review_finding accepts | loop-task-implementer receives the section, the row ordinal, an optional row identifier and a report reference | "Fix {section} defect found by observability-review in {row_id}" |
| resilience-review's report has a `FAIL` finding in `timeout_budgets`, `retry_policy`, `idempotency` or `backpressure` that classify_review_finding accepts | loop-task-implementer receives the section, the row ordinal, an optional row identifier and a report reference | "Fix {section} defect found by resilience-review in {row_id}" |
| k8s-overprovisioning-datadog has a `READY` CPU or memory request recommendation naming one current and one target value | loop-task-implementer receives the file path, field, current and target values, recommendation id and a report reference | "Set {field} in {path} from {current} to {target}" |
| bug-diagnosis confirms a root cause ready to fix | loop-task-implementer receives the confirmed root cause and evidence, optionally including `regression_gate` when the repro is automatable | "Fix `{function}` per the confirmed root cause in `{symptom}`'s diagnosis" |
| bug-diagnosis's evidence reveals a live production incident | incident-rca receives the symptom and evidence | "RCA for `{service}` `{window}` — surfaced during bug diagnosis" |
| bug-diagnosis's root cause is structural, not a local bug | codebase-architecture-review receives the root cause and evidence refs | "Review the architecture around `{scope}` — bug-diagnosis found a structural cause" |
| research-brief surfaces a decision needing interrogation | engineering-decision-discovery receives the `research_brief` findings | "Grill me on the decision surfaced by researching `{research_question}`" |
| issue-triage flags an issue as security-sensitive | security-review receives the finding | "Security review of `{finding}` flagged during issue triage" |
| initiative-mapper finds a ticket that's one unresolved decision | engineering-decision-discovery receives the `initiative_map` ticket and evidence | "Grill me on the unresolved decision for ticket `{ticket_id}` in `{initiative}`" |
| tech-debt-assessor gives a `Now` or `Next` debt item a `Loop offer` (see [tech-debt-handoff.md](tech-debt-handoff.md)) | architecture-remediation-loop receives the bounded `review_scope`, row numbers, and question | "Run the architecture remediation loop on `{review_scope}`. Question: {question}" |
| A person read a tech-debt-assessor ticket draft (see [tech-debt-handoff.md](tech-debt-handoff.md)), accepts that the configured `tracker_query` may select it for unattended work, and will file it | backlog-runner receives the ticket that person files | Not a chat prompt: file the draft in the tracker that `backlog-runner` queries |
| loop-task-implementer's task selection finds acceptance criteria insufficiently concrete | engineering-decision-discovery receives the `decision_scope` built from the task's target_paths/title/dependencies | "Grill me on task `{task_id}`'s acceptance criteria before implementation" |

## 3. Handoff block (required fields)

Paste into chat from `report-template.md` anchors or generate inline:

```markdown
**Handoff → <skill>**
- Service: `<name>`
- Env: `<env>`
- Window: `<from>` – `<to>` (UTC)
- Trigger: `<hypothesis or finding>`
- Evidence: <links, MR !IID, metric queries>
- Ask: "<one-line user prompt>"
```

Confidence at handoff: use categorical band from [confidence-bands.md](confidence-bands.md); receiving skill recomputes per its own rules.

### domain-comprehension → mysql-to-postgres-sql (artifact)

When `MYSQL_TO_PG_SQL_REWRITES.md` exists in the workspace deliverable directory:

```markdown
**Handoff → mysql-to-postgres-sql**
- Artifact: `<workspace>/<deliverable_dir>/MYSQL_TO_PG_SQL_REWRITES.md`
- Service: `<primary service from artifact header>`
- Repos: `<paths listed in artifact>`
- Risk tier focus: P0 / P1 (from artifact tables)
- Ask: "Implement PG rewrites for `{service}` per domain-comprehension MYSQL_TO_PG_SQL_REWRITES.md"
```

## 4. When NOT to escalate

| User request | Correct skill |
|--------------|---------------|
| Size K8s deployment / rightsizing | k8s-overprovisioning-datadog |
| Review GitLab MR (interactive, conversational) | pr-review |
| Automated, unattended review on every push (webhook-triggered) | pr-gatekeeper |
| Post-incident RCA / root cause (interactive, conversational) | incident-rca |
| Non-incident bug/test-failure/perf-regression root-cause diagnosis | bug-diagnosis |
| PagerDuty/Opsgenie page-fire or incident-resolved webhook (unattended) | incident-triage-agent |
| Squad / repo ownership mapping (interactive, conversational) | squad-map |
| Single-shot automated ownership lookup (Slack `/who-owns` slash command) | who-owns-x-bot |
| New-hire onboarding tour scoped to one person's repos | new-hire-guide |
| Release go/no-go report across MRs/services since last release | release-readiness-checker |
| Domain / subsystem map, bounded contexts, data ownership | domain-comprehension |
| Current-state domain reconstruction | domain-comprehension |
| Existing codebase architecture friction / refactoring candidates | codebase-architecture-review |
| Grill me / stress-test this decision / unresolved engineering decisions before design or implementation | engineering-decision-discovery |
| One code-level module / interface / seam / package / test surface | module-design |
| Domain model / ubiquitous language / glossary term / sharpen terminology / propose an ADR from a crystallized session decision | domain-modeling |
| Proposed architecture correctness | architecture-review |
| System/component/API/event/data implementation design | system-design |
| Caller-supplied debt backlog ranking | tech-debt-assessor |
| MySQL scrub / native SQL PG migration / jdbc:postgresql cutover | mysql-to-postgres-sql |
| Org-wide migration status rollup across many workspaces/squads | migration-program-manager |
| Org-wide cost/waste ranking sweep across many deployments/squads | cost-optimization-sprint-planner |
| Combined weekly squad digest across both migration and cost rollups | weekly-squad-digest |
| Autonomous multi-task implement → review → remediate → PR loop (interactive, human-driven) | loop-task-implementer |
| Scheduled overnight ticket-queue sweep (unattended) | backlog-runner |
| Write / generate / backfill automated tests, level unspecified | test-writer (dispatches to one of the five below) |
| Unit tests — isolated, mocked externals | unit-test-creator directly |
| Integration tests — real adjacent dependency | integration-test-creator directly |
| Consumer-driven contract / Pact tests | contract-test-creator directly |
| E2E / browser user-journey tests | e2e-test-creator directly |
| Black-box API tests — Postman/Newman, no browser | api-test-creator directly |
| Live rollback / kubectl apply | Out of scope — human operator |
| Security-only deep review | security-review |
| Cost/billing investigation across services | Canvas + appropriate skill; not auto-routed |
| Is one exact PR/MR/release-candidate production ready / ready to release | production-readiness-review |
| Local or uncommitted diff review, not a numbered PR/MR | local-diff-review |
| General cited research question, not this codebase's own behavior | research-brief |
| Raw, unscoped issue/bug/feature-request classification, human turn available | issue-triage |
| Large, foggy, too-big-for-one-session effort decomposition | initiative-mapper |
| In-progress git merge/rebase conflict needing a preserved-intent resolution recommendation | merge-conflict-analysis |
| The blocker is one named person's knowledge, not the caller's own reasoning | stakeholder-questionnaire |
| Autonomous, repeated, whole-codebase architecture remediation loop to convergence | architecture-remediation-loop |

See each skill's **when NOT to use** table in `SKILL.md`.

## 5. Canvas hint

Use [canvas skill](~/.cursor/skills-cursor/canvas/SKILL.md) when the deliverable is multi-tabular, timeline-heavy, or benefits from interactive layout. Chat markdown suffices for single MR summary or short RCA.

| Skill | Canvas when | Chat suffices when |
|-------|-------------|---------------------|
| incident-rca | Multi-service timeline, hypothesis score comparison, correlation across 3+ services | Single-service RCA with ≤2 hypotheses |
| k8s | Cost/waste table, decision graph summary, namespace ranking across deployments | Single deployment Human Report |
| pr-review | Finding severity distribution, dimension scores heatmap, large MR finding map | Single MR executive summary |
| domain-comprehension | Multi-repo dependency graph, bounded context map, data ownership matrix | Single-repo orientation or quick five-questions summary |
| squad-map | Multi-repo ownership table, conflict matrix across squads | Single-repo ownership lookup |
| mysql-to-postgres-sql | Multi-service migration status table, scan hit matrix across repos | Single-service scan + rewrite summary |

Trigger phrases: "show in canvas", billing/timeline investigations, or when user has canvas open beside chat.
