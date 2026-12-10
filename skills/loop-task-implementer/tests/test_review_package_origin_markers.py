"""Every `specialist_inputs` key a Blocking-standard condition relies on must reach the Reviewer.

`orchestrator.md` §6 builds a package containing *only* the items it lists, so a condition gated on a key
that is not listed there can never fire.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
ORCHESTRATOR = (SKILL / "workflow" / "orchestrator.md").read_text(encoding="utf-8")
REVIEWER = (SKILL / "workflow" / "reviewer.md").read_text(encoding="utf-8")


def _section(text: str, heading: str, end: str) -> str:
    assert text.count(f"\n{heading}\n") == 1, heading
    return text.split(f"\n{heading}\n", 1)[1].split(end, 1)[0]


BLOCKING = _section(REVIEWER, "## Blocking standard", "\n## ")
INPUTS = _section(REVIEWER, "## Inputs", "\n## ")
PACKAGE = _section(ORCHESTRATOR, "## 6. Neutral review package", "\n## ")

# Condition 8 names its two version keys without the prefix.
CONDITION_KEYS = sorted(
    set(re.findall(r"specialist_inputs\.([a-z0-9_]+)", BLOCKING))
    | {"expected_current_version", "expected_target_version"}
)


def test_the_conditions_still_gate_on_the_expected_keys():
    assert {
        "dependency_upgrade_origin",
        "incident_rca_origin",
        "performance_review_origin",
        "database_review_origin",
        "observability_review_origin",
        "resilience_review_origin",
        "benchmark_gate",
        "k8s_rightsizing_origin",
        "k8s_rightsizing_change",
    } <= set(CONDITION_KEYS)


@pytest.mark.parametrize("key", CONDITION_KEYS)
@pytest.mark.parametrize("section", [PACKAGE, INPUTS], ids=["orchestrator_package", "reviewer_inputs"])
def test_key_is_delivered_to_the_reviewer(section, key):
    assert f"`specialist_inputs.{key}`" in section


def _bullet(section: str, start: str) -> str:
    """One top-level bullet of a package list, whitespace collapsed."""
    assert section.count(f"\n- {start}") == 1, start
    return " ".join(section.split(f"\n- {start}", 1)[1].split("\n- ", 1)[0].split())


ORIGIN_KEYS = [k for k in CONDITION_KEYS if k.endswith(("_origin", "_change")) or k.startswith("expected_")]


@pytest.mark.parametrize("key", ORIGIN_KEYS)
@pytest.mark.parametrize(
    "bullet",
    [_bullet(PACKAGE, "Origin markers:"), _bullet(INPUTS, "Origin task only:")],
    ids=["orchestrator_package", "reviewer_inputs"],
)
def test_key_is_in_the_origin_bullet(bullet, key):
    assert f"`specialist_inputs.{key}`" in bullet
    assert "never include" not in bullet.lower()


def test_the_package_bullet_says_to_copy_the_markers():
    bullet = _bullet(PACKAGE, "Origin markers:")
    assert bullet.startswith("each of `specialist_inputs.dependency_upgrade_origin`")
    assert "that the task input carries, under the same name" in bullet
    assert "Copy them from the task input only" in bullet


@pytest.mark.parametrize("field", ["command", "root_cause_summary"])
@pytest.mark.parametrize("section", [PACKAGE, INPUTS], ids=["orchestrator_package", "reviewer_inputs"])
def test_regression_gate_field_is_delivered(section, field):
    assert any(f"`regression_gate.{field}`" in part for part in section.split("\n- "))


def test_an_origin_task_gets_a_base_commit():
    flat = " ".join(PACKAGE.split())
    assert "Base commit — required only when `regression_gate` is non-null, the task is gated, or it is an origin task" in flat
    assert "conditions 8, 9, 11 and 12 are `NEEDS_EVIDENCE` and the task cannot complete while they are" in flat


def test_an_unevaluated_condition_blocks_completion():
    flat = " ".join(ORCHESTRATOR.split())
    assert "whose evidence begins `origin_base_commit: `" in flat
    assert "step 3 does not apply to it" in flat
    assert "An `origin_base_commit: ` item (§9) is not in that group: it blocks completion" in flat
    assert "with evidence beginning `origin_base_commit: `; never treat it as passed" in " ".join(INPUTS.split())
