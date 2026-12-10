# C8 infra/IaC and Kubernetes manifest change executor: design

Revision 4. Base: `origin/main` at `15a3e22a`. Tracker row C8 in
`docs/superpowers/plans/2026-09-24-autonomous-engineer-gap-reanalysis.md`.

## Summary

One kind of infrastructure change becomes an `implementation_task` for `loop-task-implementer`: **changing one
existing CPU or memory request value in one YAML file**, from a `READY` recommendation of
`k8s-overprovisioning-datadog`. The change is described by a structured object, and the Reviewer runs a script
that compares the real base and head against that object (new Blocking-standard condition 12). A person merges.
Everything else about infrastructure stays human. No new skill, artifact, permission or registry edge.

## D1. Extend `loop-task-implementer`; no new skill

- The loop already owns production writes, isolation, dual-lens review and CI (ADR 0008); C1 to C6 added
  handoffs to it, not executors.
- The analysis side already exists: `k8s-overprovisioning-datadog` is read-only, says applying is the user's
  action, and its `READY` change recommendations carry a `delivery_pointer`. Invariant INV-12 guarantees only a
  non-empty `path` and `verified: true`; `field` is optional (`workflow/validate.md`), `format` is not checked, and
  the shipped `READY` examples have no `format`.
- A new skill would need its own registry entry, routing and evals and would only forward one task.

## D2. What an agent may change, and what stays human

| Change | Decision | Why |
|---|---|---|
| One existing `resources.requests.cpu` or `resources.requests.memory` value in a plain YAML file (manifest, kustomize patch, Helm values), within half to double of its current value | **Reviewed PR** | One scalar, producer has a verified pointer, and the whole diff can be checked offline |
| A cut below half the current value, or a rise above double | Human | Large steps should be a person's decision. This **excludes many real trims** (the skill's own example, 1000m to 300m, stays human) |
| A request equal to its limit (Guaranteed) | Human | Changing it alters eviction order and OOM score; the skill's thresholds say not to trim memory then |
| Defaults inside policy or other non-workload resources | Human | One value can change every pod the policy matches |
| Resource **limits** | Human | A lower limit throttles or OOM-kills running pods |
| Replicas, HPA/KEDA/VPA settings | Human | Availability and controller interaction; needs live behaviour |
| Adding or removing a request, new manifests, Helm templates, kustomization structure, image tags | Human | Not a value change; needs rendering and judgment |
| Terraform, CloudFormation, CDK, Pulumi, OpenTofu | Human | No plan without credentials and state; a static diff does not show what apply will do |
| State changes (`import`, `state mv`, backends), apply, deploy, sync, rollback | Human | Live mutation |
| IAM, RBAC, policies, secrets, secret references | Human | Trust boundary; condition 7 already covers credential systems |
| Networking: ingress, gateway, mesh, NetworkPolicy, security groups, DNS | Human | Reachability cannot be verified offline |
| CI/CD pipelines, Dockerfiles | Human | Change what runs with credentials |
| Anything needing cluster or cloud access, `REC_MANIFEST_RECONCILE` | Human | The executor has none, and drift needs a person to say which side is right |

A pointer whose `format` is present and is `terraform` or `gitops` never qualifies; one with no `field` yields no
task. This is much narrower than the tracker title; widening
(replicas, a second field, `terraform fmt`-level edits) needs its own design and its own check.

## D3. The change object

The task carries, in `specialist_inputs`:

```yaml
k8s_rightsizing_origin: true
k8s_rightsizing_change:
  path: deploy/helm/payment/values.yaml   # delivery_pointer.path
  field: resources.requests.cpu           # delivery_pointer.field
  current: "500m"                         # the value in the repository now
  target: "300m"                          # the value the recommendation names
  recommendation_id: REC_CPU_REDUCE
```

The decision graph has no numeric target field, so `current` and `target` are **read from the report by the
caller**. They are not computed by the Builder. If the report names no single target value, there is no task.
A file in which `field` occurs more than once (several containers or components) is refused by the check:
the report sizes a pod, not a container, so a person picks.

Authoring conventions, applied by the caller and **not enforced by any code**: recommendation `status: READY`,
`delivery_pointer.verified: true`, `format` absent or one of `helm_values`, `kustomize`, `manifest`, no critical
invariant violation, no existing task or PR for the same change, one task per recommendation.

## D4. The check script

`skills/loop-task-implementer/scripts/check_k8s_resource_change.py`:

```text
python3 -I -B "<skill_root>/scripts/check_k8s_resource_change.py" --specialist-inputs <json-file>
    --repo <path> --base <sha> --head <sha>
```

The Reviewer writes the package's `specialist_inputs` object to a JSON file outside the repository with a file
tool (as §Benchmark gate does), so no task value passes through a shell string. The copy of the script inside
the repository under review is never the one run.

Exit 0 prints `OK`. Exit 1 prints `REJECT:<code>`. Exit 2 means it could not decide (bad usage, git failure,
PyYAML missing, any unexpected error). All of these must hold, otherwise it is not exit 0:

1. **Object.** `k8s_rightsizing_origin` is `true`; `k8s_rightsizing_change` has exactly the five keys, all
   strings. No other `specialist_inputs` key ending in `_origin` is present.
2. **Path.** Relative, ASCII `[A-Za-z0-9_./-]`, at most 200 characters, ends `.yaml` or `.yml`, no segment
   empty, starting with `.` or equal (any case) to `templates`.
3. **Field and recommendation.** `field` is `resources.requests.cpu` or `resources.requests.memory`;
   `recommendation_id` is `REC_CPU_REDUCE`/`REC_CPU_INCREASE` for cpu, `REC_MEMORY_REDUCE`/`REC_MEMORY_INCREASE`
   for memory.
4. **Values.** With `N` = `(0|[1-9][0-9]*)(\.[0-9]+)?`, cpu matches `Nm?` and memory matches
   `N(Ki|Mi|Gi|Ti|k|M|G|T)?`. A leading zero is refused: YAML 1.1 readers take it as octal.
   Current is above zero; target is below current for `_REDUCE`, above for `_INCREASE`, and
   `current/2 <= target <= current*2`, compared exactly (rational arithmetic).
5. **Range.** `base` and `head` are full object ids and `base` is an ancestor of `head`.
6. **Diff.** `git diff --raw -z --no-renames --no-relative --ignore-submodules=none base head` is exactly one
   entry: status `M`, both modes `100644`, that path. Git runs with `GIT_NO_REPLACE_OBJECTS=1` and
   `GIT_GRAFT_FILE` set to the null device.
7. **Text.** Both blobs are UTF-8, at most 256 KiB, with the same number of lines, exactly one differing, and
   the new line equals the old line with its single occurrence of `current` replaced by `target`.
8. **Meaning.** Both blobs are loaded with a loader that keeps every scalar as its source string
   (`yaml.BaseLoader`) and rejects aliases and duplicate keys. Across all documents exactly one key path ends
   with `field` (that field only: a cpu change does not count memory); it holds `current` at base and `target`
   at head; and nothing else differs. If the document holding it has a top-level `kind`, that kind is
   `Deployment`, `StatefulSet`, `DaemonSet`, `Job`, `CronJob` or `Rollout`; a document with no `kind` (Helm
   values) is allowed. No segment of that key path is `global` (a chart-wide default).
9. **Limit.** If the same `resources` mapping has `limits` for the resource of `field`, that limit is a valid
   quantity of rule 4 and both `current` and `target` are strictly below it, compared as quantities. If it has
   none, an `_INCREASE` is refused unless the document has a `kind` and the mapping that holds `resources` has
   an `image` (a full container definition, not a patch or values file that may inherit a limit). This only
   covers a limit written in the same mapping. A `<<` merge key in `resources` or `limits`, or a `limits` value
   that is neither empty nor a mapping, is refused.

Rules 7 and 8 back each other: the text rule refuses comment and formatting edits that a parse would hide; the
parse rule refuses a matching line that is really inside a block string or another key.

## D5. Reviewer condition 12 and delivery

- `orchestrator.md` §6 "Origin markers" bullet and `reviewer.md` §Inputs gain
  `specialist_inputs.k8s_rightsizing_origin` and `specialist_inputs.k8s_rightsizing_change`; such a task is an
  origin task, so it gets `Base commit`, and the `origin_base_commit: ` sentences name condition 12.
- **Condition 12:** a task whose `specialist_inputs` carries either key, with any value, is Blocking-standard
  condition 12 when the script ends any way other than exit 0. The finding is `PROPOSED_BLOCKING`, evidence
  prefix `"k8s_rightsizing: "`, on either lens. A missing base commit is the existing `origin_base_commit: `
  `NEEDS_EVIDENCE` item, which blocks completion.
- **No autonomous merge:** `orchestrator.md` §17 treats `autonomous_merge_authorized` and
  `allowed_actions.merge` as `false` for such a task, because in a GitOps repository the merge is the deploy.
  The completion report says so and asks the person to check live utilization and autoscalers first.
- **Moved base:** `orchestrator.md` §14 drops both lens approvals on any change of head or merge-base for such a
  task, since rules 8 and 9 read lines outside the patch. A run that did not happen counts as a non-zero exit.
- Condition numbering: `main` ends at 11. C7 (unmerged, no open PR) also plans condition 12; whichever merges
  second renumbers, and `test_benchmark_gate_wiring.py` `test_w3` follows.

### Fit with conditions 9 and 11

Both stay unchanged. Condition 9 lists origin keys; the new key is deliberately not in the list, because this
task's purpose is to edit one file that condition 9's path set would match. Condition 12 replaces that
blocklist with a stricter allowlist of one value in one file. A task that carries this key **and** another
origin key is refused by script rule 1, so condition 12 blocks it. A task of another origin gains no way into
infrastructure paths.

## Envelope

Legacy `implementation_task`, as C6. Differences:

| Field | Rule |
|---|---|
| `task_id` | existing convention, suffix `canonical_payload_digest({"path","field","current","target","rightsizing_report_ref"})[:12]`; any existing shared state for it means a task already exists |
| `scope` | `"Set {field} in {path} from {current} to {target}"`. The caller should author it only for an object that would pass rules 2 to 4; no code checks that at authoring time |
| `acceptance_criteria` | Only that one line changes. No test is added. Run the repository's own offline manifest checks if it has any. Run nothing that contacts a cluster or cloud account, and no apply, sync or deploy. Stop and escalate if the file's value is not `{current}`, if `field` occurs more than once, or if an autoscaler in the repository targets this workload's utilization of the same resource |
| `request` | `"Apply {recommendation_id} to {path}"` |
| `target` | `path` through `validate_task_target` |
| `specialist_inputs` | the two keys of D3 and `rightsizing_report_ref` |
| `max_files_per_run` | 1 |
| `regression_gate` | `null` |
| `run_tests` | `true` |

No report prose is copied into any field.

## Verification without live access

Checked offline: rules 1 to 9, plus the repository's own offline checks if any. **Not** checked: that the value
is right for the workload, that the repository value matches the running one, how an autoscaler reacts, whether
pods still schedule, admission or quota policy, or what a Helm or kustomize render produces after overrides.

## Files and delivery

Two stacked PRs, each under 1,500 changed lines and 40 files:

- **C8a:** this spec, the plan, the script and its tests.
- **C8b:** `docs/skill-framework/shared/k8s-rightsizing-handoff.md`, two rows (forward and reverse) in
  `cross-skill-escalation.md` and the generated block, `reviewer.md` and `orchestrator.md` edits, pinned-test
  edits (`test_review_package_origin_markers.py`, whose key regex `[a-z_]+` must become `[a-z0-9_]+` or it reads
  `k8s_…` as `k`, and whose origin-bullet check must include `k8s_rightsizing_change`; and
  `test_benchmark_gate_wiring.py`), a doc and wiring test,
  `loop-task-implementer` changelog, tracker row.

Rollback is a revert in reverse order. Snyk Code is not enabled for the org (not run); ruff on new Python.

## Disclosed residuals

- Conditions are workflow text an agent follows. The Orchestrator may adjudicate a finding `REJECTED`; no code
  gate reads the script's exit, and the no-merge rule is text too. The person who merges is the last control.
- Condition 12 depends on the task carrying one of the two keys. A hand-written task without them that edits
  manifests is reviewed as any ordinary task.
- The YAML library refuses some tab usage that cluster tooling may accept; such a file is refused.
- Nothing calls the script at authoring time; D3's conventions are not enforced.
- `current` and `target` are only as good as the report and the caller who read it.
- The check judges the net diff, not intermediate commits.
- Pushing the branch can itself trigger pipelines in some repositories (preview environments, auto-sync of
  branches). The caller who grants push accepts that.
- A limit set in another file (kustomize base, chart default) or added by admission is not seen: a reduction
  can start from request equal to limit, and in an overlay of a full container the result can exceed it.
- In a document with no `kind` the check cannot tell one workload's request from a default applied to many
  pods, beyond refusing a `global` key.
- The same value may be overridden elsewhere (another values file, an overlay), so the change can have no
  effect.
- `python3 -I` ignores user site-packages; where PyYAML is only installed there the check exits 2 and the task
  is blocked.
- Eval coverage: no live case, as for the other Epic C handoffs (tracker F3).

## Revision history

- Revision 1: first draft.
- Revision 2 (review round 1: 3 major, 4 minor): Guaranteed-QoS requests and non-workload kinds refused;
  `delivery_pointer` claim corrected; bound cost, loader wording and the authoring-time gate stated honestly.
- Revision 3 (round 2: 2 major, 1 minor): request must stay strictly below its limit; leading zeros refused
  (octal); delivery-test regex noted.
- Revision 4 (round 3: 1 major, 2 minor): increases without a sibling limit need a full container definition;
  `global` keys refused; source citation corrected; unseen-limit residual added.
