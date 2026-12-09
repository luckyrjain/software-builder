# C5 follow-ups: tech-debt handoff review leftovers — design note

Base: `origin/main` at `7e6834d4` (C5, PR #397). Parent design:
[C5 design, revision 7](2026-12-03-c5-tech-debt-handoff-design.md). Documentation only; no code, no new
outcome, no permission change. Revision 7's decision stands: a loop offer whose scope holds a routing
trigger phrase or a request-number shape is withdrawn, never widened, and the remaining routing ambiguity
stays a disclosed residual.

## Changes

Normative text lives in `docs/skill-framework/shared/tech-debt-handoff.md`; skill files only point to it
or mirror its report template.

1. **Offer scope equals the checked area.** Replace the first `## Offer rules` bullet with: `review_scope`
   is exactly the bounded area that rules 3 and 4 checked for every row the offer lists. Items share an
   offer only when their areas are identical; sibling areas get separate offers. A scope is never widened,
   merged into a parent or renamed. New pressure-test row: two structural items at `src/billing/invoices/`
   and `src/billing/refunds/` → two loop offers, one per folder, and no offer names `src/billing/`.
   Closes the gap where two clean siblings could be merged into a parent that rule 4 never checked.
2. **`Existing ticket` and personal accounts.** An `owner/repo#123` key whose owner is a person's
   account, or where it is unclear whether it is, shows as `not shown`. Reason: a personal account name
   is personal data under the content rules. Fail-closed, like the owner table's "unclear means applies".
3. **Rule 5 covers forbidden identifiers.** Rule 5 also matches when an identifier the offer or draft
   would need (a path or subsystem name) is one the content rules forbid, for example one that reads as
   a queue label, tracker status, assignee, merge or review instruction, or any other instruction. The
   outcome label `Not offered: identifier redacted` is kept (the identifier is withheld either way), and
   the rule text says it covers both cases. A scope holding a routing trigger phrase or request-number
   shape still gets `Not offered: area not bounded` (the offer rule, which rule 3 reaches first); rule 5
   does not change that.
4. **Ticket drafts and excluded work: decided, not checked.** Drafts are not checked for overlap with
   security or outside-the-repository items. Rule 4 exists because a loop run may retain anything inside
   its scope; a draft covers only its own item, which already passed rules 1 and 2, and its acceptance
   criteria bound the work. Recorded as a new disclosed residual: a draft whose area also holds excluded
   work relies on the person filing it and on the executor's general Blocking standard.
5. **`Status: not filed` is not ticket text.** The filing guidance (shared doc `## Filing and the
   backlog runner`) and the rendered line above the drafts (shared template and the mirrored template in
   `skills/tech-debt-assessor/reference/report-format.md`, kept identical) say to leave the `Status` line
   out of the filed ticket.
6. **Examples.** `skills/tech-debt-assessor/examples.md` shows the `Handoff offers` section in every
   scenario's expected fragment (with `None — no Now or Next items` where it applies) and gains one
   scenario with a ticket draft and a loop offer. `SKILL.md`'s `definition_of_done` names the section in
   required_artifacts / required_checks.
7. **Stale C5 spec text.** In the C5 design, the `## Testing` bullet's claim that the loop prompt matches
   the loop's patterns "and not `codebase-architecture-review`'s", and in the C5 plan, task C5-4
   acceptance criterion 2's sentence that the bare template "routes to `architecture-remediation-loop`
   alone", are each marked superseded by revision 7 (task C5-5 acceptance criterion 2). Historical text is
   kept, not rewritten.

Version: `tech-debt-assessor` 1.1.0 → 1.1.1 with a CHANGELOG entry (rule clarifications, examples).

## Not changed

`skills/loop-task-implementer`, `skills/backlog-runner`, `skills/architecture-remediation-loop`, the
routing rules, the escalation matrix, permissions and artifact fields.

## Checks

`make generate-check` passes; `make lint` has no failure beyond the known `test_sb_wheel_smoke` and
stale `cli/sb/_registry_snapshot/` baselines. The two report templates stay identical.

## Reported, not fixed

`scripts/registry/skills.d/backlog-runner.yaml:37` declares `merge: true`, but `backlog-runner` never
merges. Left for a separate change.
