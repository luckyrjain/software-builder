# C8 infra change handoff Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development.

**Goal:** Let `loop-task-implementer` make one reviewed Kubernetes resource-request change, checked offline.

**Architecture:** A standard-library-plus-PyYAML check script that the Reviewer runs over base and head
(C8a), then the handoff document, escalation rows and workflow wiring (C8b).

**Tech Stack:** Python 3.10+, PyYAML, git, pytest.

**Spec:** [2026-12-10-c8-infra-iac-executor-design.md](2026-12-10-c8-infra-iac-executor-design.md)

## Global Constraints

- Rules 1 to 9 of spec D4 exactly: none weakened, added or reordered. Exit 0 `OK`, 1 `REJECT:<code>`, 2 undecided.
- Never run `git stash`, `checkout`, `reset`, `restore` or `clean`; commit by explicit path; never touch
  `.gitignore` or `.ignore`; no `make install`; no Docker; do not retry or route around a denied command.
- Run pytest and `ruff check` from the repository root.
- Do not describe anything as enforced by code that is an instruction an agent follows.

## Review Focus

1. A change that passes the text rule but not the meaning rule (line inside a block string) must be refused.
2. An unquoted number versus a quoted `current` (`cpu: 1` with `current: "1"`) must pass; the loader keeps strings.
3. CRLF files or a missing final newline must not crash; a line-ending change must be refused.
4. A repository whose git config sets `diff.relative`, a replace ref or a graft must not change the verdict.
5. A hostile object (extra keys, non-string values, huge strings, nested YAML bombs) ends in exit 1 or 2, never 0.

---

### Task 1 (PR C8a): check script

**Files:**
- Create: `skills/loop-task-implementer/scripts/check_k8s_resource_change.py`
- Test: `skills/loop-task-implementer/tests/test_check_k8s_resource_change.py`

**Interfaces (produces):**
- `check_change(specialist_inputs: object, base_blob: bytes, head_blob: bytes) -> str`: `"OK"` or
  `"REJECT:<code>"`; covers rules 1 to 4 and 7 to 9; pure.
- `main(argv: list[str]) -> int`: flags `--specialist-inputs --repo --base --head`; rules 5 and 6 with git;
  prints `OK` or `REJECT:<code>`; exit 0, 1, or 2.
- Codes: `OBJECT`, `PATH`, `FIELD`, `VALUE`, `RANGE`, `DIFF`, `TEXT`, `MEANING`, `LIMIT` (rule 1 to 9 in order).

- [ ] **Step 1:** Write failing tests: a passing cpu reduce and memory increase (Helm values and Deployment);
  one refusing case per sentence of each of rules 1 to 9; the five Review Focus cases; `main` against real
  temporary git repositories (two changed files, mode change, rename, symlink, non-ancestor base, short sha,
  PyYAML import failure gives exit 2).
- [ ] **Step 2:** Run `python3 -m pytest skills/loop-task-implementer/tests/test_check_k8s_resource_change.py -q`;
  expect failure (module missing).
- [ ] **Step 3:** Implement. Load the module under test by path as the sibling tests do. Compare quantities
  with `fractions.Fraction`. Any unexpected exception in `main` is exit 2.
- [ ] **Step 4:** Tests pass; `ruff check` the two files.
- [ ] **Step 5:** Commit the two files.

### Task 2 (PR C8b): document and wiring

**Files:**
- Create: `docs/skill-framework/shared/k8s-rightsizing-handoff.md`
- Create: `skills/loop-task-implementer/tests/test_k8s_rightsizing_wiring.py`
- Modify: `docs/skill-framework/shared/cross-skill-escalation.md` (forward and reverse row,
  `k8s-overprovisioning-datadog` and `loop-task-implementer`), then `make generate`
- Modify: `skills/loop-task-implementer/workflow/reviewer.md` (Inputs, condition 12),
  `workflow/orchestrator.md` (§6 bullet and base-commit sentence, §9 sentence, §17 no-merge)
- Modify: `skills/loop-task-implementer/tests/test_review_package_origin_markers.py`,
  `test_benchmark_gate_wiring.py` (`range(1, 13)`, renamed)
- Modify: `skills/loop-task-implementer/CHANGELOG.md`, the tracker row C8 and Epic C paragraph

**Interfaces (consumes):** the CLI of Task 1.

- [ ] **Step 1:** Write failing tests: the doc, `reviewer.md` and `orchestrator.md` name both keys; condition 12
  names the command form, the prefix `"k8s_rightsizing: "` and "any way other than exit 0"; §17 contains the
  no-merge sentence; the two matrix rows exist; every field the doc lists equals the script's allowed fields and
  recommendation ids.
- [ ] **Step 2:** Run them; expect failure.
- [ ] **Step 3:** Write the doc (spec D2 table, D3 object and conventions, envelope, conditions, residuals) and
  make the workflow edits. Keep every sentence pinned by existing tests, or edit that test in the same commit.
- [ ] **Step 4:** `python3 -m pytest skills/loop-task-implementer/tests tests -q` (long: run in background);
  `git add` new docs first.
- [ ] **Step 5:** Commit by explicit path.
