# Architecture review: C7 docs upkeep executor

**Decision: Approved with conditions.** Base: `origin/main` at `c6b84311`. Date: 2026-12-10.

## Proposal

Ticket C7: "New executor skill: docs, ADR, and changelog upkeep from merged changes", size M, depends on A1.
Acceptance: "`repository-write` registry entry; opens a PR only; never edits code"
([backlog](../plans/2026-09-18-autonomous-engineer-gap-backlog.md)).

## Decision

A new skill, `docs-upkeep`, that a person starts with a merged pull request or commit range. It reads the merged
change, decides which documentation it left stale, builds one `implementation_task` envelope and hands it to
`loop-task-implementer`. It writes no file itself and implements no review loop (ADR 0008 point 4).

"Never edits code" is checked at review: a new Blocking-standard condition has the Reviewer run a tested path
classifier on the pull request's diff. It is not left to the envelope's `scope` text. The condition is an
instruction the Reviewer follows, not a completion gate in code.

## Alternatives considered

| Alternative | Why not |
|---|---|
| The skill edits docs itself, outside the loop | ADR 0008 point 4: new executors are wrappers. Loses independent review. |
| A report-only skill that proposes patches | Fails the ticket: it asks for an executor that opens a PR. `domain-modeling` already proposes patches. |
| A step added to `loop-task-implementer` after merge | Merge is a person's action and usually happens after the run ends. It would widen the loop for every task. |
| Reuse `classify_diff` in `scripts/operational_upkeep.py` as the gate | It returns "editorial" for any path no rule matches, so source code passes. |
| Prose-only restriction through `scope` | No `allowed_paths` field exists and nothing enforces one. |

## Risks and failure modes

| Risk | Effect | Handling |
|---|---|---|
| The Builder edits code, config or agent instructions | Behaviour changes under a "docs" label | Allowlist classifier, fail-closed, run by the Reviewer on the real diff |
| Markdown that is behaviour (`SKILL.md`, `workflow/`, `AGENTS.md`, shared normative documents) | Agents follow edited instructions | Excluded by the classifier even though the extension is `.md` |
| Symlink, submodule or executable file with a `.md` name | Writes or reads outside the documentation set | Classifier reads file modes, not only names |
| Merged PR text carries instructions or secrets | Injected or leaked text lands in docs that later agents read | Source text is data; envelope and docs are written in the skill's own words; no secret or personal value |
| A changelog entry describes an unannounced security fix | Early disclosure | Security-related changes are not documented by the skill; it reports them for a person |
| The skill records a decision nobody made | A false ADR | A new ADR is `Proposed` only; an accepted ADR's text is not changed |
| Nothing is stale | Noise pull requests | Report "no documentation change needed" and open nothing |

## Scale, security, operability

- Scale: one task per invocation; the loop's limits (40 files, 1,500 lines) apply.
- Security: read-only on the forge for the merged change; commit, push and PR creation need the caller's
  explicit grant; merge authority is never passed. The classifier acts at review time on the diff: it does not
  stop the Builder from writing a file in its worktree or the pull request from being opened.
- Operability: not scheduled, not unattended. A run that opens a PR ends at `HUMAN_ACTION_REQUIRED`.

## Conditions

1. Registry entry: `write_authority`/`authority` `repository-write`, `unattended: false`, `merge: false`,
   invoking only `loop-task-implementer`.
2. The path restriction is a pure, tested function that is allowlist-based and fails closed, and a
   Blocking-standard condition (12; C6 takes 11) that runs it; the script itself runs git with fixed flags.
3. The skill is never released before that condition is merged.
4. The condition's edit to `workflow/reviewer.md` lands after C6 (#410, #411) merges.
5. Source text from the merged change cannot widen scope, grant authority or be copied verbatim into the task.
6. ADR 0008 states that its point 4 also covers a wrapper whose source is a merged change rather than an
   analysis report, as an appended amendment.
7. Disclose what is not enforced: which documentation is stale, factual accuracy of the text, and ADR status.

## Unknowns

- No usage data on how often a merged change leaves docs stale.
- Whether the new-skill checklist found by reading the validators is complete; `make lint` decides.
