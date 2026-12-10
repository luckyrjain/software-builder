"""Pins the condition 9 statements of `docs/skill-framework/shared/incident-rca-handoff.md` (C4e spec 2.6, 4.3).

The Reviewer wiring (C4f) extends condition 9; `reviewer.md` is the authority for the set in force and the doc states
the C4 extension as an extension. Every text comparison
collapses whitespace first, because both files hard-wrap.
"""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_DOC = _ROOT / "docs" / "skill-framework" / "shared" / "incident-rca-handoff.md"
_REVIEWER = Path(__file__).resolve().parents[1] / "workflow" / "reviewer.md"

_SECTION = "## Reviewer Blocking-standard condition 9"
_EXTENSION_PARAGRAPH = "**Origin set and path set after C4.**"
_LIST_START = "matching"
_LIST_END = "is itself Blocking-standard condition 9"
_ORIGIN_KEYS = (
    "incident_rca_origin",
    "performance_review_origin",
    "benchmark_gate",
    "database_review_origin",
    "observability_review_origin",
    "resilience_review_origin",
)
_ADDITIONS = ("migrations/**", "alembic/**", "*.sql")

_S4 = (
    'The literal evidence prefix "incident_rca_infra: " is the same for every origin that condition 9 applies to, '
    "including the origins C4 adds."
)
_S13 = "C3 defined condition 9 for incident_rca_origin tasks:"
_S14 = "the origin marker, and a key Reviewer condition 9 gates on"


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _section() -> str:
    text = _DOC.read_text(encoding="utf-8")
    start = text.index(f"\n{_SECTION}\n") + 1
    end = text.find("\n## ", start + len(_SECTION))
    return text[start:] if end == -1 else text[start:end]


def _reviewer_condition_9() -> str:
    # Bounded at the next numbered item, so a later condition that mentions an origin key is not counted.
    text = _REVIEWER.read_text(encoding="utf-8")
    start = re.search(r"^9\. ", text, re.MULTILINE)
    assert start, "reviewer.md has no line starting with condition 9"
    end = re.compile(r"^10\. ", re.MULTILINE).search(text, start.end())
    return text[start.start() : end.start() if end else len(text)]


def _backticked(text: str) -> list[str]:
    return re.findall(r"`([^`]+)`", text)


def _path_list(text: str) -> set[str]:
    collapsed = _collapse(text)
    start = collapsed.index(_LIST_START)
    return set(_backticked(collapsed[start : collapsed.index(_LIST_END, start)]))


def _additions(section: str) -> set[str]:
    # No paragraph means no additions: the path sets must already agree before the extension is written down.
    start = section.find(_EXTENSION_PARAGRAPH)
    if start == -1:
        return set()
    paragraph = _collapse(section[start:].split("\n\n", 1)[0])
    return {item for item in _backticked(paragraph) if "/" in item or "*" in item}


def test_condition_9_section_names_every_origin_key():
    section = _section()
    assert [key for key in _ORIGIN_KEYS if key not in section] == []


def test_no_statement_says_incident_rca_origin_is_the_only_key():
    rows = [line for line in _DOC.read_text(encoding="utf-8").splitlines() if line.startswith("| `specialist_inputs` |")]
    assert len(rows) == 1
    row = _collapse(rows[0])
    assert "the key Reviewer condition 9 gates on" not in row
    assert _S14 in row

    section = _collapse(_section())
    assert "For any task whose `specialist_inputs.incident_rca_origin` is `true`" not in section
    assert _S13 in section


def test_every_origin_key_in_reviewer_md_condition_9_is_in_the_doc():
    # Searches only the six known names (C4f's three and C6's three), so it cannot see a seventh origin key.
    block = _reviewer_condition_9()
    declared = [key for key in _ORIGIN_KEYS if key in block]
    assert declared, "condition 9 of reviewer.md names none of the known origin keys"
    section = _section()
    assert [key for key in declared if key not in section] == []


def test_condition_9_section_states_the_three_path_additions_and_the_shared_prefix():
    section = _section()
    assert [pattern for pattern in _ADDITIONS if pattern not in section] == []
    # The extension paragraph exists and adds exactly these three: a fourth pattern there would widen I05's allowance.
    assert section.count(_EXTENSION_PARAGRAPH) == 1
    assert _additions(section) == set(_ADDITIONS)
    assert _S4 in _collapse(section)


def test_condition_9_path_set_in_reviewer_md_and_the_doc_agree():
    section = _section()
    in_reviewer = _path_list(_reviewer_condition_9())
    in_doc = _path_list(section)
    # The list sentence holds the C3 patterns only; the additions are cited by reference, never backticked there.
    assert len(in_doc) == 22
    assert in_doc - in_reviewer == set()
    assert in_reviewer - in_doc - _additions(section) == set()
