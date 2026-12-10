"""Pins `docs/skill-framework/shared/database-observability-resilience-handoff.md` to the C6a classifier and to the
Reviewer's conditions 9 and 11 (C6 design revision 5, decisions D1, D4, D5; envelope and residual sections).

The script `classify_review_finding.py` is authoritative: the doc's allowlist tables and exclusion lists are parsed and
compared with it. Condition 11's pattern lists are compared with `reviewer.md`, and a small gitignore-style matcher
checks the glob semantics the doc and the Reviewer state. Every text comparison collapses whitespace first.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]
_DOC = _ROOT / "docs" / "skill-framework" / "shared" / "database-observability-resilience-handoff.md"
_REVIEWER = Path(__file__).resolve().parents[1] / "workflow" / "reviewer.md"
_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "classify_review_finding.py"
_SPEC_LINK = "../../superpowers/specs/2026-12-09-c6-database-observability-resilience-handoff-design.md"

_spec = importlib.util.spec_from_file_location("classify_review_finding_doc_test", _SCRIPT)
assert _spec is not None and _spec.loader is not None
script = importlib.util.module_from_spec(_spec)
sys.modules["classify_review_finding_doc_test"] = script
_spec.loader.exec_module(script)

_ORIGIN_KEYS = (
    "database_review_origin",
    "observability_review_origin",
    "resilience_review_origin",
    "incident_rca_origin",
    "performance_review_origin",
    "benchmark_gate",
)
_ENVELOPE_FIELDS = {
    "task_id", "scope", "acceptance_criteria", "request", "repo_root", "target", "specialist_inputs",
    "max_files_per_run", "regression_gate", "run_tests", "level_hint", "deadline", "session_token_budget",
    "output_dir", "app_run", "test_framework_hint",
}
_TASK_TEXT_ROWS = 12
_HEADINGS = (
    "## Status",
    "## Allowlist and human-only sections",
    "## classify_review_finding",
    "## Exclusion lists",
    "## Envelope-population mapping",
    "## Task text and acceptance clauses",
    "## Axis conventions",
    "## Reviewer conditions 9 and 11",
    "## Disclosed residuals",
)
# One distinctive phrase per disclosed residual of the design, none weakened.
_RESIDUALS = (
    "No data migration, `CREATE INDEX`, destructive DDL",
    "**Not wired.**",
    "identifier-shaped `row_id` of up to 64 characters",
    "Observability Metrics: the Builder picks the golden signal",
    "The classifier cannot see what remedy a `Changes required` Transactions row implies",
    "Condition 11's path set is best-effort and layout-dependent",
    "Database and observability reports have no machine-checked row→finding mapping",
    "Resilience findings carry no location or behaviour description",
    "Axis 7 population is a convention",
    "Retry additions can amplify load even when bounded",
    "Reviewed material may not match repository head",
    "Precision/recall of the exclusion stems against real finding phrasing is unvalidated",
    "optional observability improvements are not blocking",
    "a `None` `row_id` is the common case",
)


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _text() -> str:
    return _DOC.read_text(encoding="utf-8")


def _section(heading: str) -> str:
    text = _text()
    start = text.index(f"\n{heading}\n") + 1
    end = text.find("\n## ", start + len(heading))
    return text[start:] if end == -1 else text[start:end]


def _backticked(text: str) -> list[str]:
    return re.findall(r"`([^`]+)`", text)


def _table(section: str, header: str) -> list[list[str]]:
    lines = section.split("\n")
    start = lines.index(header) + 2
    rows = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def test_doc_title_headings_and_spec_link():
    text = _text()
    assert text.startswith("# Database, observability and resilience review → executor handoff (shared)\n")
    assert text.count("**Normative.**") == 1
    assert [h for h in _HEADINGS if f"\n{h}\n" not in text] == []
    assert f"]({_SPEC_LINK})" in text


def test_allowlist_table_equals_the_script_rules():
    rows = _table(_section("## Allowlist and human-only sections"), "| Skill | Section | Row key | Statuses |")
    parsed = {}
    for skill, section, row_key, statuses in rows:
        (skill,), (section,) = _backticked(skill), _backticked(section)
        keys = frozenset(_backticked(row_key)) or None
        assert (skill, section) not in parsed
        parsed[(skill, section)] = (frozenset(_backticked(statuses)), keys)
        if keys is None:
            assert row_key == "none"
    assert parsed == script._RULES


def test_human_only_table_names_no_allowlisted_section_and_covers_the_design_list():
    rows = _table(_section("## Allowlist and human-only sections"), "| Skill | Section or dimension | Why |")
    pairs = set()
    for skill, section, _why in rows:
        (skill,) = _backticked(skill)
        pairs.update((skill, name) for name in _backticked(section))
    assert pairs.isdisjoint(script._RULES)
    expected = {
        *(("database-review", name) for name in (
            "Schema", "Indexing", "Locking", "Migrations", "Replication", "Partitioning")),
        *(("observability-review", name) for name in ("Dashboards", "Alerts", "SLOs")),
        *(("resilience-review", name) for name in (
            "circuit_breaking", "load_shedding", "queue_handling", "downstream_behavior",
            "partial_failure_consistency", "recovery_reconciliation")),
    }
    assert expected <= pairs


def _constant(section: str, name: str) -> list[str]:
    match = re.search(rf"^`{name}`: (.+)$", section, re.M)
    assert match, name
    return _backticked(match.group(1))


def test_exclusion_lists_equal_the_script():
    section = _section("## Exclusion lists")
    assert tuple(_constant(section, "_EXCLUSION_STEMS")) == script._EXCLUSION_STEMS
    assert set(_constant(section, "_EXCLUSION_WORDS")) == set(script._EXCLUSION_WORDS)
    assert tuple(_constant(section, "_EXCLUSION_PHRASES")) == script._EXCLUSION_PHRASES
    limits = _collapse(section)
    assert f"{script._MAX_FINDING_TEXT_CHARS} characters" in limits
    assert f"1 to {script._MAX_ROW_ORDINAL}" in _collapse(_section("## classify_review_finding"))


def test_classifier_section_states_the_signature_and_eight_axes():
    section = _collapse(_section("## classify_review_finding"))
    assert (
        "classify_review_finding(skill, section, row_key, status, row_id, row_ordinal, finding_text, "
        "evidence_status, has_existing_task_branch)" in section
    )
    assert "`scripts/classify_review_finding.py`" not in section or "classify_review_finding.py" in section
    for number in range(1, 9):
        assert f"**Axis {number}.**" in section
    assert "fail-closed" in section.lower() or "fails closed" in section.lower()


def test_envelope_table_has_all_16_fields_once():
    rows = _table(_section("## Envelope-population mapping"), "| Field | Population rule |")
    fields = [_backticked(row[0])[0] for row in rows]
    assert len(fields) == len(set(fields)) == 16
    assert set(fields) == _ENVELOPE_FIELDS
    by_field = {_backticked(row[0])[0]: _collapse(row[1]) for row in rows}
    assert by_field["regression_gate"].startswith("`null`")
    assert by_field["max_files_per_run"].startswith("3")
    assert all(key in by_field["specialist_inputs"] for key in _ORIGIN_KEYS[:3])


def test_task_text_table_has_a_row_and_an_acceptance_clause_per_template():
    rows = _table(_section("## Task text and acceptance clauses"), "| Section | Task text | Acceptance clause (a) |")
    assert len(rows) == _TASK_TEXT_ROWS
    for _section_cell, task_text, clause in rows:
        assert task_text.startswith('"') and task_text.endswith('"')
        assert clause.startswith('"') and clause.endswith('"')
    labels = " ".join(row[0] for row in rows)
    for needed in ("Transactions", "Query plans", "Metrics", "Tracing", "timeout_budgets", "retry_policy",
                   "idempotency", "backpressure", "Structured", "Correlatable", "Generated at ingress", "Propagated"):
        assert needed in labels
    assert "no schema" in _collapse(rows[0][1]) or "no schema" in _collapse(rows[1][1])


def test_every_origin_key_is_named_in_the_conditions_section():
    section = _section("## Reviewer conditions 9 and 11")
    assert [key for key in _ORIGIN_KEYS if key not in section] == []
    assert '"incident_rca_infra: "' in section
    assert '"ops_review_config: "' in section


def test_disclosed_residuals_are_all_present():
    text = _collapse(_text())
    assert [phrase for phrase in _RESIDUALS if _collapse(phrase) not in text] == []
    section = _section("## Disclosed residuals")
    assert [phrase for phrase in _RESIDUALS[:-1] if _collapse(phrase) not in _collapse(section)] == []


# Condition 11 -----------------------------------------------------------------------------------------------


def _condition_11_reviewer() -> str:
    text = _REVIEWER.read_text(encoding="utf-8")
    start = re.search(r"^11\. ", text, re.M)
    assert start
    end = text.index("\nDo not mark as blocking:\n", start.end())
    return text[start.start() : end]


def _patterns(text: str, start_marker: str, end_marker: str) -> list[str]:
    collapsed = _collapse(text)
    start = collapsed.index(start_marker) + len(start_marker)
    block = collapsed[start : collapsed.index(end_marker, start)]
    return [item for item in _backticked(block) if not item.endswith("_origin")]


def _reviewer_patterns() -> tuple[list[str], list[str]]:
    text = _condition_11_reviewer()
    return (
        _patterns(text, "**11(a)**", "**11(b)**"),
        _patterns(text, "**11(b)**", "Glob semantics"),
    )


def _doc_patterns() -> tuple[list[str], list[str]]:
    text = _section("## Reviewer conditions 9 and 11")
    return (
        _patterns(text, "**11(a)**", "**11(b)**"),
        _patterns(text, "**11(b)**", "Glob semantics"),
    )


_PATTERNS_A = (
    "alerts/**", "alerting/**", "*.rules.yml", "*.rules.yaml", "alertmanager*.yml", "alertmanager*.yaml",
    "prometheus*.yml", "prometheus*.yaml", "prometheus/**", "grafana/**", "dashboards/**", "*.dashboard.json",
    "monitors/**/*.json", "monitors/**/*.y*ml", "slo.y*ml", "slo.json", "slo-*.y*ml", "slo_*.y*ml", "*.slo.y*ml",
    "slos/**/*.y*ml", "pagerduty*.y*ml", "opsgenie*.y*ml", "*.alert*.json", "otel-collector*.y*ml",
    "otelcol*.y*ml", "otel-collector/**",
)
_PATTERNS_B = ("db/migrate/**", "prisma/**", "*.prisma", "schema.rb", "db/changelog/**", "flyway/**",
               "flyway*.conf", "*.ddl")


def test_condition_11_pattern_lists_equal_the_design_in_reviewer_and_doc():
    for found in (_reviewer_patterns(), _doc_patterns()):
        assert tuple(found[0]) == _PATTERNS_A
        assert tuple(found[1]) == _PATTERNS_B


def test_condition_11_states_prefix_origins_and_glob_semantics_in_reviewer_and_doc():
    for text in (_condition_11_reviewer(), _section("## Reviewer conditions 9 and 11")):
        collapsed = _collapse(text)
        assert '"ops_review_config: "' in collapsed
        assert "`**` matches zero or more directories" in collapsed
        assert "`*` does not cross `/`" in collapsed
        assert "any directory depth" in collapsed
        assert "a pattern without `/` matches a basename" in collapsed
        assert "`git diff --name-only --no-renames`" in collapsed
        for key in _ORIGIN_KEYS[:3]:
            assert key in collapsed


def _regex(pattern: str) -> re.Pattern[str]:
    """Gitignore-style translation of the stated semantics: any depth, `**` zero or more directories."""
    segments = pattern.split("/")
    out = []
    for index, segment in enumerate(segments):
        last = index == len(segments) - 1
        if segment == "**":
            out.append(".+" if last else "(?:[^/]+/)*")
            continue
        out.append("".join("[^/]*" if ch == "*" else re.escape(ch) for ch in segment))
        if not last:
            out.append("/")
    return re.compile("(?:.*/)?" + "".join(out))


def _blocked(patterns: tuple[str, ...], path: str) -> bool:
    return any(_regex(p).fullmatch(path) for p in patterns)


@pytest.mark.parametrize(
    "path",
    [
        "alerts/cpu.yml", "deploy/alerts/cpu.py", "ops/prometheus.yml", "a/b/alertmanager.yaml",
        "monitors/a.json", "monitors/a/b/c.yml", "monitors/a/b/c.yaml", "config/slo-checkout.yaml",
        "slo.yml", "svc/slo.json", "x/checkout.slo.yml", "slos/a/b.yaml", "infra/otel-collector/config.yaml",
        "otelcol-contrib.yml", "grafana/d.json", "x/y/dashboards/z.txt", "ops/pagerduty-main.yml",
        "x/latency.alert.json", "ops/node.rules.yml", "ops/checkout.dashboard.json", "prometheus/anything.py",
    ],
)
def test_condition_11a_matches_alerting_dashboard_and_collector_config(path):
    assert _blocked(_PATTERNS_A, path)


@pytest.mark.parametrize(
    "path",
    [
        "metrics/prometheus.py", "src/alerting.py", "src/dashboard.py", "monitors/check.py", "slo.py",
        "src/slos.py", "src/otel_collector.py", "app/grafana.py", "src/alerts.py", "service/metrics.py",
        "slos/a.py", "docs/alerting-guide.md",
    ],
)
def test_condition_11a_does_not_match_application_code(path):
    assert not _blocked(_PATTERNS_A, path)


@pytest.mark.parametrize(
    "path",
    ["db/migrate/001_add.rb", "x/db/migrate/a/b.rb", "prisma/schema.prisma", "app/schema.rb", "model.prisma",
     "db/changelog/1.xml", "ops/flyway/V1.sql", "flyway.conf", "flyway-prod.conf", "sql/orders.ddl"],
)
def test_condition_11b_matches_schema_definition_paths(path):
    assert _blocked(_PATTERNS_B, path)


@pytest.mark.parametrize("path", ["app/schemas.py", "db/models.py", "src/flyway_client.py", "src/migrate.py"])
def test_condition_11b_does_not_match_application_code(path):
    assert not _blocked(_PATTERNS_B, path)


def test_condition_11b_applies_to_database_origin_only_per_the_text():
    for text in (_condition_11_reviewer(), _section("## Reviewer conditions 9 and 11")):
        collapsed = _collapse(text)
        assert "**11(a)** (any of the three origin keys)" in collapsed
        assert "**11(b)** (`database_review_origin` only)" in collapsed
