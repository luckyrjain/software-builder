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
