# C5 `tech-debt-assessor` handoff — implementation plan

Inputs: [design revision 3, later revisions 4 to 7](2026-12-03-c5-tech-debt-handoff-design.md), [architecture review](2026-12-03-c5-tech-debt-handoff-architecture-review.md), [change impact](2026-12-03-c5-tech-debt-handoff-change-impact.md). One task, one pull request, executor `loop-task-implementer`.

## Task C5-1

**Target paths**

- `docs/skill-framework/shared/tech-debt-handoff.md` (new)
- `docs/skill-framework/shared/cross-skill-escalation.md`
- `skills/tech-debt-assessor/SKILL.md`, `workflow/report.md`, `reference/report-format.md`, `reference/lazy-load-index.md`, `reference/pressure-tests.md`, `reference/smoke-test.md`, `CHANGELOG.md`
- `scripts/registry/skills.d/tech-debt-assessor.yaml` (version only)
- generated files, by `make generate` only
- the four C5 documents in `docs/superpowers/specs/`

**Acceptance criteria**

1. The shared document states the decision order, definitions, owner table, content rules, offer rules, filing warning and residuals of design revision 3 (as amended by revisions 4 to 7 in tasks C5-2 to C5-5), with no rule weakened, added or reordered.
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

## Task C5-4 (review follow-up, same pull request)

Apply design revision 6:

1. In `docs/skill-framework/shared/tech-debt-handoff.md`, replace the revision 5 loop prompt bullet in `## Offer rules` with the revision 6 bullet, word for word except the link target, which is `skill-routing.md` (same folder).
2. In `skills/tech-debt-assessor/reference/pressure-tests.md`, reword the revision 5 row to cover any other skill's trigger phrase (for example "bounded context"), and add one row: a structural item whose `review_scope` is `src/pr2/` and whose parent path is not a bounded area gets `Not offered: area not bounded`.
3. No other change. Version stays 1.1.0.

**Acceptance criteria**

1. The shared document carries the revision 6 rule exactly; no other rule changes.
2. Every example phrase in the rule matches a pattern of a skill other than `architecture-remediation-loop`, or that skill's exclude pattern, in `scripts/registry/routing_rules.yaml` (case-insensitive). The bare template with a clean scope and question routes to `architecture-remediation-loop` alone. (Superseded by revision 7, task C5-5 acceptance criterion 2: the prompt may still match another skill.)
3. `make generate-check` passes; `make lint` has no failure beyond the known `test_sb_wheel_smoke` baseline.

## Task C5-5 (review follow-up, same pull request)

Apply design revision 7:

1. In `docs/skill-framework/shared/tech-debt-handoff.md`, replace the loop prompt bullet in `## Offer rules` with the revision 7 bullet, word for word except the link target, which is `skill-routing.md` (same folder). Add the new residual to `## Disclosed residuals`, word for word, after the residual about filing an item the table did not draft.
2. In `skills/tech-debt-assessor/reference/pressure-tests.md`, replace the `src/pr2/` row with: a structural item whose `review_scope` would be `src/pr2/` or `docs/adr/` → `Not offered: area not bounded`. Add one row: a structural `Now` item at `src/billing/adr/` while another item is a hardcoded secret at `src/billing/keys/` → `Not offered: area not bounded`, and no offer names `src/billing/`. Reword the "offered loop prompt" row's expectation so it does not claim the prompt matches no other skill: it matches `architecture-remediation-loop`'s patterns and contains none of the listed phrases.
3. No other change. Version stays 1.1.0.

**Acceptance criteria**

1. The shared document carries the revision 7 rule and residual exactly; no other rule changes.
2. No text in the shared document or the skill files says the loop prompt routes to `architecture-remediation-loop` alone or matches no other skill.
3. `make generate-check` passes; `make lint` has no failure beyond the known `test_sb_wheel_smoke` and stale `cli/sb/_registry_snapshot/` baselines.

