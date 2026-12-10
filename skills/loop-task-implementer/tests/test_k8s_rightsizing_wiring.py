"""Pins the `k8s-overprovisioning-datadog -> loop-task-implementer` handoff doc, matrix rows and workflow wiring
(C8b). Spec: docs/superpowers/specs/2026-12-10-c8-infra-iac-executor-design.md (revision 4)."""

from __future__ import annotations

import importlib.util
import re
import shlex
import sys
from pathlib import Path

import pytest
import yaml

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
SHARED = ROOT / "docs" / "skill-framework" / "shared"
DOC_NAME = "k8s-rightsizing-handoff.md"
DOC = (SHARED / DOC_NAME).read_text(encoding="utf-8")
MATRIX = (SHARED / "cross-skill-escalation.md").read_text(encoding="utf-8")
README = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
REVIEWER = (SKILL / "workflow" / "reviewer.md").read_text(encoding="utf-8")
ORCHESTRATOR = (SKILL / "workflow" / "orchestrator.md").read_text(encoding="utf-8")
KEYS = ("specialist_inputs.k8s_rightsizing_origin", "specialist_inputs.k8s_rightsizing_change")

_spec = importlib.util.spec_from_file_location("k8s_check_for_wiring_test", SKILL / "scripts" / "check_k8s_resource_change.py")
check = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = check
_spec.loader.exec_module(check)


def _flat(text: str) -> str:
    return " ".join(text.split())


def _section(text: str, heading: str) -> str:
    assert text.count(f"\n{heading}\n") == 1, heading
    return text.split(f"\n{heading}\n", 1)[1].split("\n## ", 1)[0]


def _condition_12() -> str:
    body = _section(REVIEWER, "## Blocking standard")
    match = re.search(r"^12\. .*?(?=^Do not mark as blocking:)", body, re.M | re.S)
    assert match, "no condition 12"
    return match.group(0)


@pytest.mark.parametrize("key", KEYS)
@pytest.mark.parametrize(
    "text",
    [DOC, _section(REVIEWER, "## Inputs"), _condition_12(), _section(ORCHESTRATOR, "## 6. Neutral review package")],
    ids=["doc", "reviewer_inputs", "condition_12", "orchestrator_package"],
)
def test_both_keys_are_named(text, key):
    assert f"`{key}`" in text


@pytest.mark.parametrize("pinned", [
    '`"k8s_rightsizing: "`', "any way other than exit 0", "`PROPOSED_BLOCKING`", "either lens", "with any value",
    "outside the repository", "with a file tool, never through a shell string", "never the repository's copy",
    "the package's `Base commit` and `Head commit`", "`origin_base_commit: `",
])
def test_condition_12_states_the_rule(pinned):
    assert pinned in _flat(_condition_12())


def test_condition_12_command_is_accepted_by_the_real_parser(monkeypatch):
    (line,) = [line.strip() for line in _condition_12().splitlines() if "check_k8s_resource_change.py" in line and "python3" in line]
    assert line.startswith('python3 -I -B "<skill_root>/scripts/check_k8s_resource_change.py" ')
    seen = []
    monkeypatch.setattr(check, "_decide", lambda args: seen.append(args) or "OK")
    assert check.main(shlex.split(line)[4:]) == 0
    (args,) = seen
    assert (args.base, args.head) == ("<base-commit>", "<head-commit>")


@pytest.mark.parametrize("name, text", [("orchestrator", ORCHESTRATOR), ("reviewer", REVIEWER)])
def test_no_sentence_still_lists_the_base_commit_conditions_without_12(name, text):
    flat = _flat(text)
    assert not re.search(r"conditions? 8, 9 (and|or) 11\b", flat), name
    assert re.search(r"8, 9, 11 (and|or) 12\b", flat), name


def test_the_package_bullet_counts_eight_origin_keys():
    assert "A task with any of these eight keys is an **origin task**" in _flat(ORCHESTRATOR)


def test_section_17_forbids_autonomous_merge():
    flat = _flat(_section(ORCHESTRATOR, "## 17. Completion gates"))
    assert (
        "For a task whose `specialist_inputs` carries `k8s_rightsizing_origin` or `k8s_rightsizing_change`, with any "
        "value, `autonomous_merge_authorized` and `allowed_actions.merge` are treated as `false`" in flat
    )
    assert "check live utilization and autoscalers first" in flat


def _rows(heading: str) -> list[list[str]]:
    return [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in _section(MATRIX, heading).splitlines()
        if line.startswith("|")
    ]


PROMPT = '"Set {field} in {path} from {current} to {target}"'


def test_matrix_has_one_forward_and_one_reverse_row():
    (forward,) = [
        row for row in _rows("## 1. Symmetric matrix (forward escalations)")
        if row[1] == "k8s-overprovisioning-datadog → loop-task-implementer"
    ]
    assert f"]({DOC_NAME})" in forward[0] and forward[3] == PROMPT
    (reverse,) = [row for row in _rows("## 2. Reverse escalations") if row[-1] == PROMPT]
    assert len(reverse) == 3
    assert reverse[1].startswith("loop-task-implementer receives")
    trigger = forward[0].replace(f"]({DOC_NAME})", f"](skill-framework/shared/{DOC_NAME})")
    assert README.count(f"| k8s-overprovisioning-datadog | {trigger} | loop-task-implementer |") == 1


def _doc_object() -> dict:
    (block,) = re.findall(r"^```yaml\n(.*?)^```$", DOC, re.M | re.S)
    return yaml.safe_load(block)


def test_the_doc_example_object_is_one_the_script_accepts():
    example = _doc_object()
    assert set(example["k8s_rightsizing_change"]) == check._KEYS
    assert check._check_object(example) == "OK"


def test_the_doc_field_table_equals_the_script():
    table = DOC.split("| `field` | `recommendation_id` |\n|---|---|\n", 1)[1].split("\n\n", 1)[0]
    rows = {}
    for line in table.splitlines():
        field, ids = line.strip("|").split("|")
        rows[field.strip().strip("`")] = set(re.findall(r"`(REC_[A-Z_]+)`", ids))
    assert rows == {
        field: {f"REC_{prefix}_REDUCE", f"REC_{prefix}_INCREASE"} for field, prefix in check._FIELDS.items()
    }


def test_the_doc_stays_short_and_does_not_claim_code_enforcement():
    assert len(DOC.splitlines()) < 180
    assert "are workflow instructions an agent follows. No code reads its exit status" in _flat(DOC)


def test_a_run_that_did_not_happen_blocks_and_a_moved_base_reruns_the_check():
    assert "A run that did not happen (execution denied, script not found) counts the same as a non-zero exit" in _flat(
        _condition_12()
    )
    assert (
        "The same holds for the lens approvals of a task carrying `specialist_inputs.k8s_rightsizing_origin` or "
        "`specialist_inputs.k8s_rightsizing_change`"
    ) in _flat(_section(ORCHESTRATOR, "## 14. Base updates and merge queue"))


def test_the_script_docstring_no_longer_says_nothing_calls_it():
    assert "Nothing in the workflow calls this script yet" not in check.__doc__
