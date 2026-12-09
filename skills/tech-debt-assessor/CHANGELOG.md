# Changelog — tech-debt-assessor

## 1.1.2 — 2026-12-09

### Changed

- `Existing ticket` shows only the three named key shapes (`ABC-123`, `#123`, `owner/repo#123`, subject to
  the person-account rule); any other shape shows `not shown`. New pressure-test row.
- The `ready-for-agent` pressure-test row states that rule 2 does not exclude the item.
- The export-header ticket draft in `examples.md` says why no responsibility moves and that no public
  name, signature or file format changes. It uses one term (`hardcodes`) with the item description, and
  its loop offer reads `Row 1:`.

## 1.1.1 — 2026-12-08

### Changed

- A loop offer's `review_scope` is exactly the area the rules checked; sibling areas get separate
  offers, and a scope is never widened, merged into a parent or renamed.
- An `owner/repo#123` ticket key whose owner is, or may be, a person's account shows as `not shown`.
- Rule 5 (`Not offered: identifier redacted`) also covers an identifier the content rules forbid.
- New disclosed residual: ticket drafts are not checked for overlap with excluded work.
- The `Status` line of a draft is left out of the filed ticket.
- `examples.md` shows the `Handoff offers` section in every scenario and adds a scenario with a ticket
  draft and a loop offer. `definition_of_done` names the section.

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
