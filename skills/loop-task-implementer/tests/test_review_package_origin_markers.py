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
    set(re.findall(r"specialist_inputs\.([a-z_]+)", BLOCKING))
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
    } <= set(CONDITION_KEYS)


@pytest.mark.parametrize("key", CONDITION_KEYS)
@pytest.mark.parametrize("section", [PACKAGE, INPUTS], ids=["orchestrator_package", "reviewer_inputs"])
def test_key_is_delivered_to_the_reviewer(section, key):
    assert f"`specialist_inputs.{key}`" in section


def test_an_origin_task_gets_a_base_commit():
    flat = " ".join(PACKAGE.split())
    assert "Base commit — required only when `regression_gate` is non-null, the task is gated, or it is an origin task" in flat
    assert "conditions 8, 9 and 11 are `NEEDS_EVIDENCE`, never passed" in flat


def test_a_missing_base_commit_never_passes_a_condition():
    assert "never treat it as passed" in " ".join(INPUTS.split())
