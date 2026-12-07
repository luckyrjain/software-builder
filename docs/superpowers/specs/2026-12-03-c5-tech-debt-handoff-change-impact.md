# C5 `tech-debt-assessor` handoff — change impact

Target: [design revision 3; revisions 4 to 7 are review follow-ups in the same pull request](2026-12-03-c5-tech-debt-handoff-design.md) against `origin/main` at `4b9ef0c5`. State: proposed. Coverage: `PARTIAL` — validators were read, not run, at analysis time.

## Impacted surfaces

| Surface | Impact |
|---|---|
| `tech-debt-assessor` report | New always-present `Handoff offers` section. Anything that reads the markdown sees one more section |
| `tech_debt_assessment` artifact | None: fields stay `title`, `items` |
| Registry | Assessor version 1.0.0 to 1.1.0 in `scripts/registry/skills.d/tech-debt-assessor.yaml`; generated files re-rendered. No edge, permission or schema change |
| Escalation matrix and generated routing | Two forward and two reverse rows; `docs/README.md` routing lines regenerated |
| `architecture-remediation-loop`, `backlog-runner`, `loop-task-implementer` | No file change. They may now be reached from an offer a person acts on |
| Packaging and install | The assessor package already vendors the shared framework docs; the new document ships with it |

## Change classes

Documentation and skill instructions; registry version metadata. No code, data, API or infrastructure change.

## Required checks

`make generate` then `make generate-check`, `make lint-tech-debt-assessor`, `make lint-static`; CI runs the full suites.

## Review triggers

Security review of the instructions is covered by the dual-lens code review. No database, API, performance or resilience review is triggered.

## Unknowns

- How often a configured `tracker_query` matches newly filed tickets: unknown, outside this repository.
- Whether model behaviour follows the prose rules: only pressure tests, run by hand.
- C4f, in flight elsewhere, edits the same matrix and generated routing: textual conflicts are possible.
