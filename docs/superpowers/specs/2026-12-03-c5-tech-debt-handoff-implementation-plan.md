# C5 `tech-debt-assessor` handoff — implementation plan

Inputs: [design revision 3](2026-12-03-c5-tech-debt-handoff-design.md), [architecture review](2026-12-03-c5-tech-debt-handoff-architecture-review.md), [change impact](2026-12-03-c5-tech-debt-handoff-change-impact.md). One task, one pull request, executor `loop-task-implementer`.

## Task C5-1

**Target paths**

- `docs/skill-framework/shared/tech-debt-handoff.md` (new)
- `docs/skill-framework/shared/cross-skill-escalation.md`
- `skills/tech-debt-assessor/SKILL.md`, `workflow/report.md`, `reference/report-format.md`, `reference/lazy-load-index.md`, `reference/pressure-tests.md`, `reference/smoke-test.md`, `CHANGELOG.md`
- `scripts/registry/skills.d/tech-debt-assessor.yaml` (version only)
- generated files, by `make generate` only
- the four C5 documents in `docs/superpowers/specs/`

**Acceptance criteria**

1. The shared document states the decision order, definitions, owner table, content rules, offer rules, filing warning and residuals of design revision 3, with no rule weakened, added or reordered.
2. The skill files point to that document as the only normative source and do not restate its rules in a second, divergent form.
3. The report format shows the `Handoff offers` section as designed, always present, with the filing warning.
4. Two forward and two reverse matrix rows as designed; no other row changes.
5. Permissions, escalation targets and artifact fields unchanged. No file under `skills/loop-task-implementer`, `skills/backlog-runner` or `skills/architecture-remediation-loop` changes.
6. Version 1.1.0 with a changelog entry; generated files match `make generate`.
7. Required checks in the change impact pass.

**Scope estimate:** under 400 changed lines including the generated files, excluding the four documents.

**Excluded:** new scripts or tests, tracker connections, the backlog tracker update (done after merge).

## Task C5-2 (review follow-up, same pull request)

Apply design revision 4 to the shared document, the matrix rows, `reference/report-format.md` and `reference/pressure-tests.md`:

1. Every copy of the loop offer prompt reads "Run the architecture remediation loop on `<review_scope>`. Question: ..." (matrix rows use `{review_scope}` and `{question}`).
2. The `Existing ticket` rule and the short-identifier content rule as in revision 4, in the shared document and wherever the report format restates them.
3. Both `tech-debt-assessor → backlog-runner` rows (forward and reverse) link `tech-debt-handoff.md` like the loop rows.
4. Pressure-test rows: "bounded, non-structural task" wording, plus the two new rows (URL `ticket_ref`, loop prompt routing).
5. Regenerate; the generated routing lines match. No other change. The changelog 1.1.0 entry still describes the release accurately.

## Task C5-3 (review follow-up, same pull request)

Apply design revision 5:

1. Add the new offer rule (loop prompt phrases) to the `Offer rules` section of `docs/skill-framework/shared/tech-debt-handoff.md`, word for word as in the design.
2. Add one pressure-test row to `skills/tech-debt-assessor/reference/pressure-tests.md`: an item whose natural question mentions "refactoring opportunities" or a pull request number gets a loop offer whose question is reworded without them.
3. If any other file restates the offer rules, it points to the shared document instead of restating; no other change. Regenerate only if a generated input changed. Version stays 1.1.0; the changelog entry still describes the release accurately.

**Acceptance criteria**

1. The shared document carries the rule exactly as in design revision 5; no other rule changes.
2. The phrase list matches the `codebase-architecture-review` patterns and the `architecture-remediation-loop` exclude pattern in `scripts/registry/routing_rules.yaml`.
3. `make generate-check` and `make lint` results unchanged from 853cf307 apart from this change.

