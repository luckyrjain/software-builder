"""Pins the six `database-review` / `observability-review` / `resilience-review -> loop-task-implementer` rows of the
escalation matrix (a forward and a reverse row per skill) and the routing lines that `make generate` derives from
the forward ones (C6 design revision 5; modelled on `test_performance_review_matrix_rows.py`)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]
_MATRIX = _ROOT / "docs" / "skill-framework" / "shared" / "cross-skill-escalation.md"
_README = _ROOT / "docs" / "README.md"
_DOC = "database-observability-resilience-handoff.md"

_FORWARD_HEADING = "## 1. Symmetric matrix (forward escalations)"
_REVERSE_HEADING = "## 2. Reverse escalations"

_SKILLS = {
    "database-review": "database_review_report",
    "observability-review": "observability_review_report",
    "resilience-review": "resilience_review_report",
}


def _prompt(skill: str) -> str:
    return f'"Fix {{section}} defect found by {skill} in {{row_id}}"'


def _rows(heading: str) -> list[str]:
    lines = _MATRIX.read_text(encoding="utf-8").split("\n")
    start = lines.index(heading) + 1
    end = next(i for i in range(start, len(lines)) if lines[i].startswith("## "))
    return [line for line in lines[start:end] if line.startswith("|")]


def _cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def _forward(skill: str) -> list[str]:
    return [row for row in _rows(_FORWARD_HEADING) if _cells(row)[1] == f"{skill} → loop-task-implementer"]


def _reverse(skill: str) -> list[str]:
    return [row for row in _rows(_REVERSE_HEADING) if _cells(row)[-1] == _prompt(skill)]


@pytest.mark.parametrize("skill", sorted(_SKILLS))
def test_exactly_one_forward_row_for_the_edge_and_it_links_the_handoff_doc(skill):
    found = _forward(skill)
    assert len(found) == 1
    cells = _cells(found[0])
    assert len(cells) == 4
    assert f"]({_DOC})" in cells[0]
    assert "classify_review_finding" in cells[0]
    assert cells[2].startswith(f"`{_SKILLS[skill]}`")
    assert cells[3] == _prompt(skill)
    assert "until" not in found[0].lower()


def test_the_three_forward_rows_follow_the_performance_review_row():
    rows = _rows(_FORWARD_HEADING)
    perf = next(i for i, row in enumerate(rows) if _cells(row)[1] == "performance-review → loop-task-implementer")
    assert [_cells(row)[1] for row in rows[perf + 1 : perf + 4]] == [f"{s} → loop-task-implementer" for s in _SKILLS]


@pytest.mark.parametrize("skill", sorted(_SKILLS))
def test_exactly_one_three_cell_reverse_row_with_the_same_prompt(skill):
    found = _reverse(skill)
    assert len(found) == 1
    cells = _cells(found[0])
    assert len(cells) == 3
    assert cells[0].startswith(f"{skill}'s report has")
    assert cells[1].startswith("loop-task-implementer receives")


def test_the_three_reverse_rows_follow_the_performance_review_row():
    rows = _rows(_REVERSE_HEADING)
    perf = next(i for i, row in enumerate(rows) if _cells(row)[0].startswith("performance-review's report has"))
    assert [_cells(row)[0].split("'s report")[0] for row in rows[perf + 1 : perf + 4]] == list(_SKILLS)


def test_readme_routing_block_holds_the_edges_and_is_current():
    readme = _README.read_text(encoding="utf-8").split("\n")
    for skill in _SKILLS:
        (row,) = _forward(skill)
        trigger = _cells(row)[0].replace(f"]({_DOC})", f"](skill-framework/shared/{_DOC})")
        assert readme.count(f"| {skill} | {trigger} | loop-task-implementer |") == 1
    done = subprocess.run(
        [sys.executable, "-B", "-m", "scripts.registry", "generate", "--check"],
        cwd=_ROOT, capture_output=True, text=True, timeout=600, check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_links_of_the_matrix_and_the_readme_resolve():
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(_ROOT / "scripts" / "validate_references.py"), "--files", str(_MATRIX),
         str(_README)],
        cwd=_ROOT, capture_output=True, text=True, timeout=60, check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
