# Architecture review — C5 `tech-debt-assessor` handoff

**Decision: Approved with conditions**

Contributing findings: the ticket route reaches an unattended executor with no category backstop; debt text is untrusted and could shape a ticket a person files; no diagram was supplied. Each is addressed by a condition below.

Reviewed against `origin/main` at `4b9ef0c5`.

## Architecture decision

Ticket C5 asks for a handoff from `tech-debt-assessor` to `architecture-remediation-loop` or `backlog-runner`: "Ranked debt becomes tickets or candidates; no auto-filing without approval."

The handoff is **an offer to a person, with no new write authority anywhere**. It has two routes.

1. **Candidate route (structural debt).** A qualifying item whose remedy is architectural is offered to `architecture-remediation-loop` as a bounded `review_scope` and question. Nothing is written into that skill's candidate ledger. Its own discovery pass finds candidates from repository evidence, and may find none.
2. **Ticket route (bounded debt).** A qualifying item small enough to be one task becomes a **ticket draft** in the assessment report. A person reads it and files it in their tracker, or does not. `backlog-runner` takes it if it matches the configured `tracker_query`, which may be true the moment it is filed, so the person checks that before filing.

Why this shape, from repository evidence:

- `tech-debt-assessor` is a read-only leaf (`repository: read`, `external_actions: none` in `skills.yaml`) and says it "never files tickets".
- `architecture-remediation-loop` names `codebase-architecture-review` as its "sole architecture-discovery engine". Its ledger's `source` values are `architecture`, `holistic` and `regression`. It has no intake for outside candidates.
- `backlog-runner` pulls work only from `tracker_query`, is `disable-model-invocation: true`, never merges, and passes ticket text to `loop-task-implementer` as task input.
- No skill in the repository files a tracker ticket from a ranked list today. Adding one would be new external write authority.

## Risks

| Risk | Section | Severity | Notes |
|------|---------|----------|-------|
| Text from debt notes or linked tickets shapes a draft, a person approves it quickly, and `backlog-runner` implements it overnight | Security | Conditional | Conditions 2, 3 and 7 |
| `tracker_query` already matches newly filed tickets, so filing alone sends the item to unattended work | Security | Conditional | Nothing in this handoff can read the query. The report and reference document tell the filer to check first |
| A ticket filed by a person carries no origin flag, so no origin-keyed Blocking-standard condition (as `dependency_upgrade_origin` or `incident_rca_origin` provide) can apply | Security | Conditional | `backlog-runner` passes ticket text only. Condition 6 |
| Security, dependency, performance, database or infrastructure debt takes this route and skips that handoff's stronger rules | Security | Conditional | Condition 4 |
| Re-running the assessment drafts the same item again and a duplicate gets filed | Failure modes | Conditional | Debt items have no stable ID. Condition 5 |
| Many drafts at once make approval a rubber stamp | Operability | Conditional | Condition 2 caps drafts |
| C4f, in flight in another session, edits the same shared handoff matrix and takes Blocking-standard condition 10 | Operability | Conditional | Condition 8 |
| An inflated score from hostile or careless input promotes an item to `Now` | Security | Informational | Scores only choose what is offered; a person still files or invokes |

## Scale limits

| Dimension | Breaks down at | Evidence |
|-----------|-----------------|----------|
| Drafts per assessment | A person's ability to read each one before filing; no measured figure | Unknown — no usage data. Bounded by the cap in condition 2 |
| Backlog size | No new limit; the assessor already ranks every supplied item | `report-format.md`: every item appears exactly once |
| Overnight throughput | Unchanged: `max_tasks_per_run`, deadline and token budget | `backlog-runner` inputs and queue policy |

## Failure modes

| Failure mode | Detection | Recovery | Notes |
|--------------|-----------|----------|-------|
| Ineligible item drafted | The filing person; pressure tests in the assessor skill | Do not file, or close the ticket before the next run | Eligibility rules are prose applied by a model, not code |
| Duplicate ticket | The filing person; `backlog-runner` skips tickets that already have a branch or PR, which does not catch two ticket IDs | Close one ticket | Condition 5 |
| Candidate route finds nothing for an offered scope | The loop reports an empty ledger | Item stays in the assessment | Correct behaviour, not an error |
| Ticket too vague to implement | `loop-task-implementer` escalates; `backlog-runner` records it as blocked | A person rewrites the ticket | Three escalations in a row stop the run |
| Assessment stale when filed | None | Person's judgment; the draft carries the assessment date and revision when known | Informational |

## Security

| Concern | Trust boundary / data flow | Blast radius | Notes |
|---------|------------------------------|---------------|-------|
| Injection through debt text into an unattended task | Untrusted input → assessment → draft → **person** → tracker → `backlog-runner` → executor | An unwanted pull request. No merge: `autonomous_merge_authorized` is hardcoded false | The person is the only new gate on this path |
| Secrets or personal data copied into a tracker | Report → tracker | Disclosure to everyone who can read the tracker | Existing safe-output redaction must also apply to drafts |
| Scope widening on the candidate route | Offer → loop invocation | Pull requests across an over-broad scope | The loop already requires a bounded `review_scope` and caller-supplied `repo_context` |
| Diagram-based boundary check | Unknown — no diagram supplied | Unknown | Optional input |

## Operability

| Concern | Owner | Operating cost | Notes |
|---------|-------|------------------|-------|
| Reading drafts and filing tickets | Person running the assessment | Minutes per draft | Deliberate: this is the approval |
| Keeping two handoff routes documented | Repository maintainer | One shared reference document and matrix rows | Same pattern as the earlier handoffs |
| No runtime component | — | None | No new script, service or credential is required by this decision |

## Alternatives considered

| Alternative | Why not chosen | Notes |
|-------------|-------------------|-------|
| The assessor files tickets after per-item approval | Gives a read-only leaf external write authority, a tracker dependency and a duplicate-detection problem, to save a copy and paste | The ticket's wording permits it. See "Decision for the owner" |
| Inject debt items into the loop's candidate ledger (`source: debt`) | Bypasses the loop's evidence and falsification steps and changes its contract | — |
| Hand ranked debt straight to `loop-task-implementer` | Not what the ticket asks; removes both the ticket and the discovery step | — |
| `backlog-runner` reads the assessment file as a second queue | New queue source for an unattended runner, and files nothing a person can review in the tracker | — |
| A code classifier that excludes items by keywords in their text | Earlier handoffs spent most of their review effort on evadable keyword lists. Here a person already reads every draft, and a function no workflow step calls is only a convention | The design may revisit this if it finds a step that must call it |

## Conditions

1. **No new write authority.** `tech-debt-assessor` stays `repository: read`, `external_actions: none`. No skill files, labels or edits a tracker item in this handoff. Approval means a person files the ticket or invokes the loop themselves.
2. **Narrow eligibility from structured fields.** Only items with priority `Now` or `Next`, every dimension scored, are offered at all. Only items with effort score 2 or lower (`S` or `M`) get a ticket draft. At most 10 drafts per assessment, highest priority score first; the rest are listed as eligible and not drafted.
3. **Drafts are written, not copied.** A draft is built from named structured fields and the assessor's own statement of scope and acceptance criteria. No verbatim `notes`, ticket bodies or repository text. Redaction and escaping per `safe-output.md`. The draft carries no queue label, status or assignee that would make `backlog-runner` pick it up.
4. **Other owners first.** Security, dependency-upgrade, performance, database or schema or migration, infrastructure or capacity, and cost items are pointed at their own skill and get no draft and no candidate offer here. This is the assessor's judgment, not code, and the document must say so.
5. **No duplicate drafts for tracked work.** An item that already has a `ticket_ref` gets no new draft; the report names the existing ticket instead.
6. **State the missing backstop.** The reference document says that a ticket filed from a draft reaches `loop-task-implementer` with no origin flag, so only the general Blocking standard applies. This ticket adds no Blocking-standard condition.
7. **Candidate route stays bounded.** The offer names a bounded `review_scope` and a question. It never carries a disposition, a ledger row, merge authority or a request to skip any gate.
8. **Coexist with C4f.** Rebase onto `main` before opening the pull request and again before merge; do not use Blocking-standard condition 10; keep edits to shared files to this handoff's own rows.

## Decision for the owner

This review assumes **drafts only**: no agent files a ticket, even after approval. The backlog wording ("no auto-filing without approval") would also allow an agent to file a ticket the person has approved. That is more convenient and needs new write authority, a tracker connection and duplicate handling. It can be added later without undoing this design.

## Open items for system design

- Where the drafts live: a section of `TECH_DEBT_ASSESSMENT.md` only, or also a field of `tech_debt_assessment` (registry fields today: `title`, `items`).
- Whether `backlog-runner` should be a registered escalation target when the real transfer is a person and a tracker, and what the matrix, routing and lint checks require for either choice.
- Effort scale when the caller supplies raw 1–5 scores instead of T-shirt sizes.
- How an item's remedy is judged architectural (candidate route) rather than a bounded task (ticket route).
