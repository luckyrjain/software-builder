# Kubernetes rightsizing → executor handoff (shared)

**Normative.** Reference doc for the `k8s-overprovisioning-datadog → loop-task-implementer` escalation declared in
[cross-skill-escalation.md](cross-skill-escalation.md) (one forward row and one reverse row). The design and its
evidence are in [the C8 design](../../superpowers/specs/2026-12-10-c8-infra-iac-executor-design.md); where this doc
and the script `check_k8s_resource_change.py` differ, the script is authoritative for the check's behaviour.

## Status

One kind of infrastructure change may become an `implementation_task`: **changing one existing CPU or memory request
value in one YAML file**, from a `READY` recommendation of `k8s-overprovisioning-datadog`. The Reviewer runs a check
script over the real base and head (Blocking-standard condition 12), and a person merges. No new skill, artifact,
permission or registry edge.

**Honest scope of the guarantee.** The script is real, tested code, but running it, blocking on its result and not
merging are workflow instructions an agent follows. No code reads its exit status, and nothing runs it when the task
is authored.

## What an agent may change

| Change | Decision |
|---|---|
| One existing `resources.requests.cpu` or `resources.requests.memory` value in a plain YAML file (manifest, kustomize patch, Helm values), within half to double of its current value | Reviewed PR |
| A cut below half or a rise above double the current value | Human |
| A request equal to its limit (Guaranteed) | Human |
| Defaults inside policy or other non-workload resources | Human |
| Resource limits; replicas; HPA, KEDA or VPA settings | Human |
| Adding or removing a request, new manifests, Helm templates, kustomization structure, image tags | Human |
| Terraform, CloudFormation, CDK, Pulumi, OpenTofu, and their state | Human |
| Apply, deploy, sync, rollback, or anything needing cluster or cloud access (`REC_MANIFEST_RECONCILE` included) | Human |
| IAM, RBAC, policies, secrets and secret references; networking; CI/CD pipelines; Dockerfiles | Human |

The half-to-double bound excludes many real trims (1000m to 300m stays human). A `delivery_pointer` whose `format` is
`terraform` or `gitops` never qualifies; one with no `field` yields no task.

## The change object

The task carries these `specialist_inputs` keys, `specialist_inputs.k8s_rightsizing_origin` and
`specialist_inputs.k8s_rightsizing_change`:

```yaml
k8s_rightsizing_origin: true
k8s_rightsizing_change:
  path: deploy/helm/payment/values.yaml   # delivery_pointer.path
  field: resources.requests.cpu           # delivery_pointer.field
  current: "500m"                         # the value in the repository now
  target: "300m"                          # the value the recommendation names
  recommendation_id: REC_CPU_REDUCE
```

| `field` | `recommendation_id` |
|---|---|
| `resources.requests.cpu` | `REC_CPU_REDUCE`, `REC_CPU_INCREASE` |
| `resources.requests.memory` | `REC_MEMORY_REDUCE`, `REC_MEMORY_INCREASE` |

All five values are strings. The decision graph has no numeric target field, so the caller reads `current` and
`target` from the report; the Builder does not compute them. If the report names no single target value, there is no
task.

Caller conventions, **not enforced by any code**: recommendation `status: READY`, `delivery_pointer.verified: true`,
`format` absent or one of `helm_values`, `kustomize`, `manifest`, no critical invariant violation, no existing task
or PR for the same change, one task per recommendation.

## Envelope-population mapping

The existing legacy `implementation_task` envelope (16 fields). **No report prose is copied into any field.**

| Field | Population rule |
|---|---|
| `task_id` | Existing convention, suffix `canonical_payload_digest({"path","field","current","target","rightsizing_report_ref"})[:12]`; any existing shared state for it means a task already exists |
| `scope` | `"Set {field} in {path} from {current} to {target}"`. Author it only for an object that would pass rules 2 to 4 of the check; no code checks that at authoring time |
| `acceptance_criteria` | Only that one line changes. No test is added. Run the repository's own offline manifest checks if it has any. Run nothing that contacts a cluster or cloud account, and no apply, sync or deploy. Stop and escalate if the file's value is not `{current}`, if `field` occurs more than once, or if an autoscaler in the repository targets this workload's utilization of the same resource |
| `request` | `"Apply {recommendation_id} to {path}"` |
| `repo_root` | Caller-supplied, never derived from report text |
| `target` | `path` through `validate_task_target` |
| `specialist_inputs` | The two keys above and `rightsizing_report_ref` (the report by path or ID) |
| `max_files_per_run` | 1 |
| `regression_gate` | `null` |
| `run_tests` | `true` |
| `level_hint`, `deadline`, `session_token_budget`, `output_dir`, `app_run`, `test_framework_hint` | Same defaults as any legacy-envelope task |

## Reviewer condition 12

[`workflow/reviewer.md`](../../../skills/loop-task-implementer/workflow/reviewer.md) declares it, with the command,
and is the authority. `orchestrator.md` §6 copies both keys from the task input into the review package and requires
`Base commit`. A task whose `specialist_inputs` carries either key, with any value, is blocked when the script ends
any way other than exit 0 (`PROPOSED_BLOCKING`, evidence prefix `"k8s_rightsizing: "`, either lens). With no base
commit the condition is an `origin_base_commit: ` `NEEDS_EVIDENCE` item, which blocks completion.

The script exits 0 only when all of these hold: the object has the shape above and no other `*_origin` key is
present; the path is a relative `.yaml` or `.yml` file outside `templates` and dot-directories; field and
recommendation agree; both values are quantities within half to double, in the recommended direction; base is an
ancestor of head and the whole diff is that one file, one line, `current` replaced by `target`; a parse shows the
same single value change, in a workload kind or a document with no `kind`, not under `global`; and the request stays
strictly below a sibling limit (an increase with no sibling limit needs a full container definition). The full rules
are D4 of the design.

Conditions 9 and 11 are unchanged: this key is deliberately not in condition 9's origin list, because the task's
purpose is to edit one file condition 9's path set would match. Condition 12 replaces that blocklist with an
allowlist of one value in one file.

## Delivery

No autonomous merge: `orchestrator.md` §17 treats `autonomous_merge_authorized` and `allowed_actions.merge` as
`false`, because in a GitOps repository the merge is the deploy. The completion report asks the person to check live
utilization and autoscalers first.

## Not checked

That the value is right for the workload, that the repository value matches the running one, how an autoscaler
reacts, whether pods still schedule, admission or quota policy, or what a Helm or kustomize render produces after
overrides.

## Disclosed residuals

- Conditions are workflow text an agent follows. The Orchestrator may adjudicate a finding `REJECTED`; no code gate
  reads the script's exit, and the no-merge rule is text too. The person who merges is the last control.
- Condition 12 depends on the task carrying one of the two keys. A hand-written task without them that edits
  manifests, or a rebuilt task that lost its `specialist_inputs`, is reviewed as an ordinary task.
- Nothing calls the script at authoring time; the caller conventions are not enforced.
- `current` and `target` are only as good as the report and the caller who read it.
- The check judges the net diff, not intermediate commits.
- Pushing the branch can itself trigger pipelines in some repositories (preview environments, branch auto-sync). The
  caller who grants push accepts that.
- A limit set in another file (kustomize base, chart default) or added by admission is not seen: a reduction can
  start from request equal to limit, and in an overlay of a full container the result can exceed it.
- In a document with no `kind` the check cannot tell one workload's request from a default applied to many pods,
  beyond refusing a `global` key.
- The same value may be overridden elsewhere (another values file, an overlay), so the change can have no effect.
- The YAML library refuses some tab usage that cluster tooling may accept; such a file is refused.
- `python3 -I` ignores user site-packages; where PyYAML is only installed there the check exits 2 and the task is
  blocked.
- No live eval case, as for the other Epic C handoffs.
