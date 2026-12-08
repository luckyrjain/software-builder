# Architecture review — C4: performance-review → executor handoff with a benchmark gate

**Decision: Approved with conditions**

Two coupled pieces, only one of which resembles C1-C3. The **handoff** (a qualifying `performance-review`
finding becomes a legacy-envelope task) reuses the converged Epic-C pattern: `performance-review`'s own
verdict is a closed 4-state enum (`Pass` / `Pass with findings` / `Fail — regression risk` /
`Blocked — insufficient evidence`, confirmed in its `report-format.md`) and its eight focus areas are
fixed H2 headings, so selection can be structural, closer to C2's closed-enum shape than C3's free text.
The **benchmark gate** ("before/after measurement required in the PR evidence", backlog row C4, depends on
B3) is genuinely new: unlike B3's regression gate (a deterministic pass/fail repro), a benchmark is a
noisy, repeated, numeric measurement, and the B3 machinery it extends was costed for a single deterministic
run per lens per generation. Seven conditions need closing before implementation.

## Architecture decision

1. **A new `cross-skill-escalation.md` row pair**, `performance-review → loop-task-implementer`, confirmed
   not yet existing (today `performance-review` has only the `→ capacity-planner` row and inbound rows).
2. **Structural selection, not keyword heuristics.** Qualification is decided from closed vocabularies:
   the report verdict (exact match) and the focus-area H2 heading the finding row sits under. Only areas
   whose fix is a code change with a *measurable* before/after qualify: `Algorithmic complexity`, `N+1`,
   `DB behavior` (query-level only; schema/index changes belong to `database-review`), `Downstream
   fanout`, and `Memory` (allocation patterns). Excluded with stated reasons: `Connection pools`
   (sizing is configuration/capacity, owned by `capacity-planner`), `Concurrency` (races are correctness
   defects, not reliably benchmarkable), `Cache` (invalidation correctness and hit-rate assumptions are not
   measurable offline).
3. **The benchmark gate is mandatory for this handoff, so a task with no usable benchmark does not qualify
   at all.** This is the opposite fallback from B3, where a command that fails re-validation merely falls
   back to the ordinary no-gate path. Here the backlog's acceptance criterion is that before/after
   measurement is *required*, so a missing or non-validating benchmark command makes the finding
   `NOT_QUALIFYING`, never an ungated task.
4. **A pure, tested decision function for the measurement verdict.** Given repeated base and head samples,
   a declared minimum improvement and a noise bound, a real function returns `IMPROVED` / `NOT_IMPROVED` /
   `INCONCLUSIVE`, failing closed to `INCONCLUSIVE`. The Reviewer collects timings and calls it, following
   the existing narrow precedent of a Reviewer running one small deterministic script
   (`convention_capture.fetch_and_score`), not a general license to compute verdicts in prose.
5. **Reuse B3's command validator unchanged.** The benchmark command is derived from report text and runs
   on the Reviewer's machine, the exact risk class B3 spent six design rounds closing in
   `validate_repro_command`. This ticket adds no second validator and no weaker path.

## Risks

| Risk | Section | Severity | Notes |
|------|---------|----------|-------|
| A benchmark command authored from untrusted report text executes arbitrary code on the Reviewer's host | Security | Blocking | See Conditions §1 |
| Wall-clock benchmarks are noisy; a naive single-run comparison produces false passes and false blocks | Architecture decision | Blocking | See Conditions §2 |
| The benchmark file the Builder writes does not exist at the base commit, so a base-commit run fails for the wrong reason and "before" is never measured | Architecture decision | Blocking | See Conditions §3 |
| B3's regression gate is already costed at ~600 minutes worst case; repeating a benchmark N times in two worktrees across two lenses and every generation multiplies that | Scale limits | Blocking | See Conditions §4 |
| Verdict is report-level but findings are free-text rows; a `Fail — regression risk` report may carry minor rows in the same area that should not become tasks | Architecture decision | Conditional | See Conditions §5 |
| `performance-review` quotes `reviewed_content` and `profiling_excerpts` verbatim into its findings; those are untrusted | Security | Conditional | See Conditions §6 |
| "Before/after in the PR evidence" has no defined home; B3's gate result is deliberately not persisted and `state-schema.yaml` must stay untouched | Operability | Conditional | See Conditions §7 |

## Scale limits

| Dimension | Breaks down at | Evidence |
|-----------|-----------------|----------|
| Reviewer wall-clock per generation | Benchmark repeats × 2 worktrees × 2 lenses × generations, on top of B3's from-scratch dependency installs | `orchestrator.md` §3 already carries a `630`-minute recommendation for the regression gate alone |
| Findings per report | Up to eight areas × several rows; each qualifying row would be its own task | No existing bound; same selection-bar discipline as C1 |

## Failure modes

| Failure mode | Detection | Recovery | Notes |
|--------------|-----------|----------|-------|
| Benchmark is too noisy to separate base from head | The decision function's noise bound trips | `INCONCLUSIVE` → ordinary `NEEDS_EVIDENCE`, never a silently satisfied gate | Same convention as B3's inconclusive cases |
| Benchmark passes at head but proves nothing (head change did not touch the measured path) | Not detectable from timing alone | Disclosed residual; ordinary Reviewer review of the diff | Honest limitation, not claimed solved |
| Base-commit run fails because the benchmark file is new | Reviewer procedure must distinguish this from a real failure | Defined overlay or pre-existence rule, Conditions §3 | Without it the gate is vacuous |
| Command fails re-validation | Reuse of `validate_repro_command` | Handoff `NOT_QUALIFYING`; gate-bearing task never authored ungated | Conditions §1 |

## Security

| Concern | Trust boundary / data flow | Blast radius | Notes |
|---------|------------------------------|---------------|-------|
| Benchmark command derived from report text | `performance-review` findings quote untrusted `reviewed_content`/`profiling_excerpts` | Arbitrary command execution on the Reviewer host, twice per lens per generation | Must go through B3's validator unchanged; the accepted residual (runner extensibility such as `conftest.py`, Makefile bodies, npm hooks) is B3's and is inherited, not re-solved |
| Unbounded benchmark runtime | A hostile or buggy benchmark never terminates | Reviewer session hang, budget exhaustion | A per-run timeout is mandatory and fail-closed |
| Profiling excerpts in the envelope | Untrusted text one hop downstream | Injection into Builder context | Citation by reference only, mirroring C1-C3 |

## Operability

| Concern | Owner | Operating cost | Notes |
|---------|-------|------------------|-------|
| Choosing a representative benchmark and a sane improvement threshold | Whoever authors the handoff | Real, new cost class: a bad threshold makes the gate meaningless | Defaults and bounds must be stated, not left blank |
| Raising `max_task_elapsed_minutes` for gate-bearing tasks | Orchestrator / caller | Extends B3's existing recommendation | May require an `orchestrator.md` edit, as B3 did |

## Alternatives considered

| Alternative | Why not chosen | Notes |
|-------------|-------------------|-------|
| Handoff only, no gate | Rejected: contradicts the ticket's own acceptance criterion | Not a real option |
| Reuse `regression_gate` as-is for performance | Rejected: its pass/fail-with-root-cause semantics (`FAILED_AS_EXPECTED` at base) do not describe a numeric before/after comparison | Different failure semantics |
| Parse benchmark tool output (pytest-benchmark JSON, etc.) | Not pre-decided; left to `system-design`. It needs output files and tool-specific parsing, widening the validator's attack surface | Harness-measured wall time is the simpler candidate |
| Run the gate in every lens every generation, like B3 | Left to `system-design` to cost explicitly; the repeat count makes it the most expensive option | See Conditions §4 |
| New top-level `benchmark_gate` envelope field | Left open: registry churn (`skills.yaml`, `make generate`, as B3 did) versus a `specialist_inputs` key | Must be decided with its blast radius stated |

## Conditions

1. **Reuse `validate_repro_command` unchanged for the benchmark command, and make a missing or
   non-validating command `NOT_QUALIFYING`** (never an ungated task). State the accepted runner-extensibility
   residual as inherited from B3. Mandate a per-run timeout.
2. **Define the measurement semantics concretely and implement the verdict as a real, tested pure
   function**: repeat count, statistic (e.g. median), minimum improvement, a noise bound, and the
   fail-closed `INCONCLUSIVE` outcome mapped to an ordinary `NEEDS_EVIDENCE` using the existing finding
   schema.
3. **Resolve the benchmark-bootstrapping problem explicitly**: either a defined overlay of declared
   benchmark paths from head onto the base worktree, or a rule that the benchmark must already exist at the
   base commit. Whichever is chosen, a base-commit failure caused by the benchmark file's absence must be
   distinguishable from a real result.
4. **Cost the gate against B3 explicitly**: state per-generation Reviewer time, the effect on `§3`'s
   response-wait budget and the `630`-minute recommendation, and decide whether the gate runs in one lens or
   both. State whether `orchestrator.md` must change; if it does, name the exact bullets.
5. **State how a single finding row, not the whole report, becomes a task**, given the verdict is
   report-level. Do not let a convention applied by eye stand in for structure (C1-C3's recurring defect).
6. **Citation by reference only** for `reviewed_content`/`profiling_excerpts`, with the same Rule-5
   re-redaction and untrusted-data handling as C1-C3; no raw excerpt reaches the envelope.
7. **Define where "before/after" evidence lives** without touching `state-schema.yaml` or
   `validate_loop_lifecycle.py` (the Builder's completion notes plus the Reviewer's per-dispatch report,
   mirroring B3's non-persisted `regression_gate_result`), and apply the code-enforced-versus-convention
   scrutiny to every mechanism the design names.

None of these seven block starting a `system-design` pass; they are implementable requirements for it, not
open architectural questions.
