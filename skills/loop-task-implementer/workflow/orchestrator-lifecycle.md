---
workflow_version: 1.7
phase: orchestrator-lifecycle
produces:
  change_identity: object
  lens_a_review_evidence: object
  lens_b_review_evidence: object
  lifecycle_validation: object
consumes:
  required:
    task_state: object
    repository_policy: object
  optional: {}
  conditional: {}
---

# Orchestrator lifecycle overlay

This file is a **mandatory normative overlay** for `workflow/orchestrator.md`. Load it with the Orchestrator from task initialization through completion. For lifecycle freshness, readiness, and completion semantics, this overlay is authoritative wherever it conflicts with legacy Orchestrator text — including change-identity freshness, review-isolation exceptions, and the separation of verified readiness from merge authority. Legacy instructions that do not conflict with this overlay remain in force.

## After Builder result verification

Rebuild the current shared `change_identity` from a fresh provider/Git snapshot using the canonical shared contract. Persist it as `workspace.change_identity` together with `workspace.current_head_commit`. Preserve legacy fingerprint fields only as diagnostics; they are not sufficient review or completion proof.

Normalize the current authoritative task/issue requirements surface into `task.requirements_ref` (object or explicit `null`). A missing field is not equivalent to no requirements.

Before every reviewer dispatch, adjudication, CI observation, and completion action, re-read the branch head and classify any third-party branch update. `workspace.third_party_change_detected` must be an explicit boolean produced by that refresh, and persist the exact head inspected as `workspace.third_party_change_checked_head`. A missing check head, or a check head different from `workspace.current_head_commit`, is stale evidence and blocks readiness even when `third_party_change_detected` still says `false`. An unresolved third-party change invalidates lifecycle readiness and any evidence that predates the new content.

## After each Reviewer returns

For every returned reviewer result, increment that lens's positive integer `review_generation` exactly once, even if the code identity is unchanged, and clear all prior isolation-exception fields **before adjudication**. Do not advance `review_evidence_generation` yet: leaving it at the prior value makes stale CLEAN evidence fail closed during adjudication or crash/resume. First perform the normal Orchestrator adjudication against the reviewer report and persist the rich audit result. **Then** apply `workflow/reviewer-evidence.md`. Only after the new adjudicated envelope validates may the Orchestrator persist `reviewed_change_identity`, `review_evidence`, and `review_evidence_generation = review_generation`; record lifecycle `CLEAN` only after those writes represent the same generation.

Portable classification is post-adjudication: accepted/open blocking findings become `defect`; evidence-backed non-blocking improvements become `suggestion`; unresolved evidence requests become `question`. A `PROPOSED_BLOCKING` item adjudicated `REJECTED` remains in the rich audit trail but is not a portable defect and does not require a redundant reviewer rerun merely to clear a rejected proposal.

A lifecycle-clean lens requires all of the following:

- lens status `CLEAN` after adjudication;
- positive integer `review_generation`;
- `review_evidence_generation == review_generation`;
- `review_evidence.inspection_status: complete`;
- no `unable_to_inspect` entries;
- zero `findings.defect` entries;
- fresh evidence for the current `change_identity` and current `requirements_ref`;
- `isolation_status: ISOLATED`, unless a human explicitly accepted degraded isolation in the current authorized context. Preserve the actual `NOT_ISOLATED` status and record that exception separately as `isolation_exception_authorized: true` plus non-empty `isolation_exception_provenance`; never relabel the review as isolated. Bind that exception both to this exact reviewed identity in `isolation_exception_change_identity` and to this exact integer lens generation in `isolation_exception_review_generation`.

For every security-sensitive `NEEDS_EVIDENCE` item from the legacy Orchestrator rules, populate `merge_readiness.security_sensitive_needs_evidence_unresolved`. It must be integer `0` before readiness. A human residual-risk acceptance resolves the item only when the decision/provenance is recorded in official escalation/adjudication state; do not silently decrement the counter.

If content changes, requirements change, a third-party change is accepted into the task, conflict resolution occurs after a lens produced evidence, **or a lens reruns on the same unchanged identity**, invalidate/replace that lens evidence and clear all associated isolation-exception fields. Every returned rerun increments `review_generation`; prior `review_evidence_generation` remains stale until the rerun's new adjudicated evidence is validated and persisted. A conflict that happened **before** a rerun does not permanently poison new evidence already bound to the current identity.

## Base/merge-base transitions

When a stored lens evidence identity and the freshly rebuilt current identity differ in any of `base_sha`, `head_sha`, or `merge_base_sha`, establish both:

- `workspace.conflict_resolution_occurred`: explicit `true` or `false`;
- `workspace.conflict_resolution_provenance`: non-empty provider/Git evidence supporting that value.

Never infer `false` from silence. Unknown status or missing provenance fails closed. Pass `conflict_resolution_occurred=true` to shared freshness validation only for evidence that predates that conflict-bearing identity transition; fresh evidence already bound to the post-conflict current identity validates normally.

## CI and completion

Required CI is authoritative only when `ci.required_checks_green: true` and `ci.commit` equals the exact `workspace.current_head_commit`. Green CI for an older commit never satisfies readiness.

Before setting task status `READY`, before setting `COMPLETE`, and immediately before any authorized merge/completion action:

1. refresh current `change_identity`, current `requirements_ref`, branch-actor/third-party state plus `third_party_change_checked_head`, reviewer generation/evidence-generation/isolation/exception state, unresolved security-sensitive evidence, approvals/threads/integration state, and required CI;
2. populate the existing merge-readiness gates from authoritative repository state;
3. resolve `skill_root` to the directory containing this skill's `SKILL.md`, select a Python 3 interpreter available on the host (`python3` on the supported Unix/macOS setup, or the configured equivalent elsewhere), serialize the official state as JSON, and run `python3 "<skill_root>/scripts/validate_loop_lifecycle.py" --state "<state.json>"` on the documented Unix/macOS setup (or pass `--state -` and provide JSON on stdin); do not assume the current working directory is the software-builder source checkout;
4. require process exit code `0`. Failure to locate a Python 3 interpreter or validator is a fail-closed inability to validate, not a pass. Exit `1` means lifecycle validation errors; exit `2` means the input/runtime could not be validated and therefore fails closed.

The validator must prove, independent of the current `ready` flag:

- acceptance criteria complete;
- Lens A and Lens B lifecycle-clean for the same current identity, with positive integer review generations and `review_evidence_generation` equal to each current lens generation;
- reviewer isolation gate satisfied or explicit human exception recorded with provenance and bound to the same reviewed identity **and current integer review generation**;
- zero unresolved security-sensitive `NEEDS_EVIDENCE` items;
- no accepted blocking finding open;
- required approvals satisfied;
- zero blocking review threads;
- valid integration state;
- circuit breaker explicitly inactive;
- `third_party_change_detected: false` from a refresh bound to the exact current head;
- required checks green for the exact current head;
- current identity/requirements freshness, including conflict provenance when SHAs transitioned.

Only after this zero-error gate may the Orchestrator set `merge_readiness.ready: true` or task status `READY`/`COMPLETE`.

Verified readiness is separate from merge authority. If `autonomous_merge_authorized` or `allowed_actions.merge` is false, stop at verified readiness and report the exact human action required. If merge is authorized, rerun the lifecycle validator immediately before the merge write; a head/base/requirements/approval/thread/isolation/evidence/CI change after the previous validation blocks the write.

### Gated tasks (performance-review-originated)

A gated task is one whose `specialist_inputs.performance_review_origin` is `true`, or that carries a `specialist_inputs.benchmark_gate` key (any value, including `null`). For a gated task only:

**Staleness.** For a gated task **any** change of head commit or merge-base, a clean rebase or merge-queue integration included, invalidates both lens approvals and the gate result and acceptance.

**Positive rule.** The task completes only if the gate result this Orchestrator session read with `read-result` ([orchestrator.md](orchestrator.md) §6a) for the current head and the current merge-base is `IMPROVED`, and a human acceptance of the benchmark and the fix, quoting that `head_commit`, is recorded. A missing result counts as unresolved. Until both hold the Orchestrator keeps `security_sensitive_needs_evidence_unresolved` at 1 or more **whether or not Lens B raised an item**. A rejected or rebutted finding, or any other residual-risk acceptance, satisfies nothing; there is no override inside the loop (a human may merge manually, outside the gate, with the gap reported). `autonomous_merge_authorized` and `allowed_actions.merge` are treated as `false` for a gated task. **On resume** the stored gate result and acceptance are discarded, the pins are gone, and the gate runs again; without the caller's `expected_harness_sha256` a resumed task has no result and goes to a human.

The earlier sentence that a human residual-risk acceptance resolves the item does not apply to `benchmark_gate: ` items (evidence beginning with that prefix). Those items are counted into `merge_readiness.security_sensitive_needs_evidence_unresolved` (a name stretch, no schema change). The Orchestrator records one at the latch, with evidence `benchmark_gate: latched <gate_sha256>` ([orchestrator.md](orchestrator.md) §4), so the task stays latched on resume even before the first gate result. Once the positive rule holds for the current head and merge-base, every unresolved `benchmark_gate: ` item raised for that head or merge-base or for a superseded one, and any raised for the accepted head after acceptance, is closed as `REJECTED` with a rationale quoting the accepted `head_commit` (§9 of [orchestrator.md](orchestrator.md)); nothing closes them before the rule holds. A tamper-signal item (`HARNESS_MISMATCH`, `EXPECT_MISMATCH`, or `ISOLATION_REJECTED` with detail `EXPORT_CHANGED` at stage `ran`) is excluded and closes only by an explicit human decision quoting it.
