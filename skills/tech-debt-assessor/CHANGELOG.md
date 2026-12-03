# Changelog — tech-debt-assessor

## 1.1.0 — 2026-12-03

### Added

- `TECH_DEBT_ASSESSMENT.md` gains an always-present `Handoff offers` section that gives every `Now` and
  `Next` item one outcome: a ticket draft, an offer to run `architecture-remediation-loop`, the other
  owning skill, or why nothing is offered. Rules:
  [tech-debt-handoff.md](../../docs/skill-framework/shared/tech-debt-handoff.md). The rules are prose the
  model applies; nothing is filed or run, and permissions and artifact fields are unchanged.
- Escalation rows to `architecture-remediation-loop` and `backlog-runner`.

## 1.0.0 — 2026-08-22

### Added

- Initial release: ranks a supplied tech-debt backlog by business impact, engineering drag, operational
  risk, and effort, deriving a `Now | Next | Later | Won't-fix now` verdict per item through the
  Inputs → Analyze → Report pipeline.
