"""Pins the two `performance-review -> loop-task-implementer` rows of the escalation matrix and the routing line that
`make generate` derives from the forward one (C4f spec section 5, R01 to R05; row text from the C4e spec, 2.4)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_MATRIX = _ROOT / "docs" / "skill-framework" / "shared" / "cross-skill-escalation.md"
_README = _ROOT / "docs" / "README.md"

_FORWARD_HEADING = "## 1. Symmetric matrix (forward escalations)"
_REVERSE_HEADING = "## 2. Reverse escalations"
_EDGE = "performance-review → loop-task-implementer"
_PROMPT = '"Improve performance of {location} ({area}) — benchmark-gated, per performance-review"'
_TRIGGER = (
    "A performance finding in a wall-time-measurable area has a Python benchmark gate (per "
    "classify_performance_finding — see [performance-review-handoff.md](performance-review-handoff.md))"
)
_FORWARD_ROW = (
    f"| {_TRIGGER} | {_EDGE} | `performance_review_report` (verdict, focus area, the row's `Location`, a report "
    f"reference) | {_PROMPT} |"
)
_REVERSE_ROW = (
    "| performance-review's report has a `Fail — regression risk` finding in a wall-time-measurable area with a "
    "validated benchmark gate | loop-task-implementer receives the focus area, the `Location`, a report reference "
    f"and the benchmark gate | {_PROMPT} |"
)


def _rows(heading: str) -> list[str]:
    lines = _MATRIX.read_text(encoding="utf-8").split("\n")
    start = lines.index(heading) + 1
    end = next(i for i in range(start, len(lines)) if lines[i].startswith("## "))
    return [line for line in lines[start:end] if line.startswith("|")]


def _cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def _forward() -> list[str]:
    return [row for row in _rows(_FORWARD_HEADING) if _cells(row)[1] == _EDGE]


def test_exactly_one_forward_row_for_the_edge_and_it_links_the_handoff_doc():  # R01
    found = _forward()
    assert found == [_FORWARD_ROW]
    assert "](performance-review-handoff.md)" in _cells(found[0])[0]
    rows = _rows(_FORWARD_HEADING)
    previous = rows[rows.index(found[0]) - 1]
    assert _cells(previous)[1] == "incident-rca → loop-task-implementer"
    assert "C4f" not in found[0] and "until" not in found[0].lower()


def test_forward_row_has_four_cells_and_names_the_artifact():  # R02
    (row,) = _forward()
    cells = _cells(row)
    assert len(cells) == 4
    assert cells[2].startswith("`performance_review_report`")
    assert cells[3] == _PROMPT


def test_exactly_one_three_cell_reverse_row_with_the_same_prompt():  # R03
    rows = _rows(_REVERSE_HEADING)
    found = [row for row in rows if _cells(row)[-1] == _PROMPT]
    assert found == [_REVERSE_ROW]
    assert len(_cells(found[0])) == 3
    assert rows[rows.index(found[0]) - 1].startswith("| incident-rca's own Preventive actions table")


def test_readme_routing_block_holds_the_edge_and_is_current():  # R04
    trigger = _TRIGGER.replace(
        "](performance-review-handoff.md)", "](skill-framework/shared/performance-review-handoff.md)"
    )
    line = f"| performance-review | {trigger} | loop-task-implementer |"
    assert _README.read_text(encoding="utf-8").split("\n").count(line) == 1
    done = subprocess.run(
        [sys.executable, "-B", "-m", "scripts.registry", "generate", "--check"],
        cwd=_ROOT, capture_output=True, text=True, timeout=120, check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr


def test_links_of_the_matrix_and_the_readme_resolve():  # R05
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(_ROOT / "scripts" / "validate_references.py"), "--files", str(_MATRIX),
         str(_README)],
        cwd=_ROOT, capture_output=True, text=True, timeout=60, check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
