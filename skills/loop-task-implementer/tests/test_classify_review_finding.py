"""Tests for `classify_review_finding` (database/observability/resilience review -> loop-task-implementer, C6a).

Covers each of the eight axes of the design's Classifier section -- see
`docs/superpowers/specs/2026-12-09-c6-database-observability-resilience-handoff-design.md` (revision 5).
The single most important property under test: the function fails CLOSED toward `NOT_QUALIFYING` on
ambiguous/malformed/unrecognized input on every axis, never fails open toward `QUALIFYING`, and never
raises. Non-qualifying fixtures use the real example rows of
`skills/database-review/reference/report-format.md` and
`skills/observability-review/reference/report-format.md`; qualifying N+1 rows are synthetic.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_MODULE_PATH = (
    Path(__file__).resolve().parent.parent / "scripts" / "classify_review_finding.py"
)
_SPEC = importlib.util.spec_from_file_location("classify_review_finding", _MODULE_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_module = importlib.util.module_from_spec(_SPEC)
sys.modules.setdefault("classify_review_finding", _module)
_SPEC.loader.exec_module(_module)

classify = _module.classify_review_finding

STRUCTURED = "Structured (parseable key-value/JSON)"
CORRELATABLE = "Correlatable (carries a correlation/trace ID field)"
INGRESS = "Generated at ingress"
PROPAGATED = "Propagated across every critical-path hop"

NPLUS1 = "Loop issues one query per order row (N+1) on the hot path"

# One qualifying baseline per allowlisted (skill, section, row_key, status).
BASELINES = {
    "db_tx": dict(
        skill="database-review",
        section="Transactions",
        row_key=None,
        status="Changes required",
        finding_text="Runs outside an explicit transaction; concurrent writers can race",
    ),
    "db_qp": dict(
        skill="database-review",
        section="Query plans",
        row_key=None,
        status="Changes required",
        finding_text=NPLUS1,
    ),
    "obs_metrics_missing": dict(
        skill="observability-review",
        section="Metrics",
        row_key=None,
        status="Missing",
        finding_text="Latency metric absent for the checkout component",
    ),
    "obs_metrics_partial": dict(
        skill="observability-review",
        section="Metrics",
        row_key=None,
        status="Partial",
        finding_text="Errors counter covers only one handler",
    ),
    "obs_logs_structured_no": dict(
        skill="observability-review",
        section="Logs",
        row_key=STRUCTURED,
        status="No",
        finding_text=STRUCTURED + " free-text lines only",
    ),
    "obs_logs_correlatable_partial": dict(
        skill="observability-review",
        section="Logs",
        row_key=CORRELATABLE,
        status="Partial",
        finding_text=CORRELATABLE + " field present in half the records",
    ),
    "obs_tracing_no": dict(
        skill="observability-review",
        section="Tracing",
        row_key=None,
        status="No spans",
        finding_text="No span around the outbound payment call",
    ),
    "obs_tracing_partial": dict(
        skill="observability-review",
        section="Tracing",
        row_key=None,
        status="Partial",
        finding_text="Span started but never ended on error",
    ),
    "obs_corr_ingress": dict(
        skill="observability-review",
        section="Correlation IDs",
        row_key=INGRESS,
        status="No",
        finding_text=INGRESS + " none found",
    ),
    "obs_corr_propagated": dict(
        skill="observability-review",
        section="Correlation IDs",
        row_key=PROPAGATED,
        status="Partial",
        finding_text=PROPAGATED + " lost at the queue hop",
    ),
}
for _cat in ("timeout_budgets", "retry_policy", "idempotency", "backpressure"):
    BASELINES["res_" + _cat] = dict(
        skill="resilience-review",
        section=_cat,
        row_key=None,
        status="FAIL",
        finding_text=f"{_cat.replace('_', ' ')} has a resilience failure requiring remediation.",
    )

IDS = list(BASELINES)


def _call(case="db_tx", **overrides):
    args = dict(
        skill=None,
        section=None,
        row_key=None,
        status=None,
        row_id=None,
        row_ordinal=1,
        finding_text=None,
        evidence_status="OBSERVED",
        has_existing_task_branch=False,
    )
    args.update(BASELINES[case])
    args.update(overrides)
    return classify(**args)


def _db(text, **kw):
    return _call("db_tx", finding_text=text, **kw)


# ---------------------------------------------------------------------------
# Baselines and axis 1 / 2 / 3 / 4.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", IDS)
def test_baseline_qualifies(case):
    assert _call(case) == "QUALIFYING"


@pytest.mark.parametrize(
    "label", ["timeout budgets", "retry policy", "idempotency", "backpressure"]
)
def test_resilience_fixed_summary_qualifies(label):
    section = label.replace(" ", "_")
    text = f"{label} has a resilience failure requiring remediation."
    assert _call("res_" + section, finding_text=text) == "QUALIFYING"


@pytest.mark.parametrize("case", IDS)
@pytest.mark.parametrize(
    "skill",
    ["", "Database-Review", "database_review", "security-review", None, 3, b"x"],
)
def test_bad_skill(case, skill):
    assert _call(case, skill=skill) == "NOT_QUALIFYING"


@pytest.mark.parametrize("case", IDS)
def test_skill_from_other_skill_fails(case):
    other = {
        "database-review": "observability-review",
        "observability-review": "resilience-review",
        "resilience-review": "database-review",
    }[BASELINES[case]["skill"]]
    assert _call(case, skill=other) == "NOT_QUALIFYING"


@pytest.mark.parametrize("case", IDS)
@pytest.mark.parametrize(
    "section", ["", None, 1, "transactions", "Transactions ", "Schema"]
)
def test_bad_section_for_each_baseline(case, section):
    if section == BASELINES[case]["section"]:
        pytest.skip("same")
    assert _call(case, section=section) == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "section",
    [
        "Schema",
        "Indexing",
        "Locking",
        "Migrations",
        "Replication",
        "Partitioning",
        "Notes",
        "transactions",
    ],
)
def test_database_human_only_sections(section):
    assert _call("db_tx", section=section) == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "section", ["Dashboards", "Alerts", "SLOs", "Notes", "metrics"]
)
def test_observability_human_only_sections(section):
    assert _call("obs_metrics_missing", section=section) == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "section",
    [
        "circuit_breakers",
        "bulkheads",
        "failure_modes",
        "graceful_degradation",
        "Timeout_Budgets",
        "timeout budgets",
    ],
)
def test_resilience_human_only_sections(section):
    assert _call("res_retry_policy", section=section) == "NOT_QUALIFYING"


def test_section_from_wrong_skill_fails():
    assert _call("db_tx", section="Metrics") == "NOT_QUALIFYING"
    assert _call("obs_metrics_missing", section="Transactions") == "NOT_QUALIFYING"
    assert _call("res_idempotency", section="Tracing") == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "row_key",
    [
        "Structured",
        "Structured (parseable key-value/JSON) ",
        " Structured (parseable key-value/JSON)",
        "structured (parseable key-value/json)",
        "Log level usage is meaningful (not everything INFO/ERROR)",
        "",
        None,
        5,
    ],
)
def test_logs_row_key_must_be_full_check_string(row_key):
    assert _call("obs_logs_structured_no", row_key=row_key) == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "row_key",
    [
        "Generated at",
        "Generated at ingress ",
        "Propagated",
        "Present consistently in logs, traces, and alerts",
        None,
        STRUCTURED,
    ],
)
def test_correlation_ids_row_key_must_be_full_check_string(row_key):
    assert _call("obs_corr_ingress", row_key=row_key) == "NOT_QUALIFYING"


def test_logs_and_correlation_row_keys_do_not_cross():
    assert _call("obs_logs_structured_no", row_key=INGRESS) == "NOT_QUALIFYING"
    assert _call("obs_corr_ingress", row_key=STRUCTURED) == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "case",
    [
        "db_tx",
        "db_qp",
        "obs_metrics_missing",
        "obs_tracing_no",
        "res_retry_policy",
        "res_backpressure",
    ],
)
@pytest.mark.parametrize("row_key", ["x", "", STRUCTURED, INGRESS, 0])
def test_row_key_must_be_none_elsewhere(case, row_key):
    assert _call(case, row_key=row_key) == "NOT_QUALIFYING"


@pytest.mark.parametrize("case", IDS)
@pytest.mark.parametrize(
    "status",
    [
        "Unknown",
        "Yes",
        "Present",
        "Spans present",
        "Rejected",
        "Approved with conditions",
        "",
        None,
        "changes required",
        "fail",
        1,
    ],
)
def test_disallowed_status(case, status):
    assert _call(case, status=status) == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    ("case", "status"),
    [
        ("db_tx", "Changes required"),
        ("obs_metrics_missing", "Missing"),
        ("obs_metrics_missing", "Partial"),
        ("obs_logs_structured_no", "No"),
        ("obs_logs_structured_no", "Partial"),
        ("obs_tracing_no", "No spans"),
        ("obs_tracing_no", "Partial"),
        ("obs_corr_ingress", "No"),
        ("obs_corr_ingress", "Partial"),
        ("res_timeout_budgets", "FAIL"),
    ],
)
def test_each_allowed_status_qualifies(case, status):
    assert _call(case, status=status) == "QUALIFYING"


@pytest.mark.parametrize(
    ("case", "status"),
    [
        ("obs_metrics_missing", "No"),
        ("obs_metrics_missing", "No spans"),
        ("obs_logs_structured_no", "Missing"),
        ("obs_logs_structured_no", "No spans"),
        ("obs_tracing_no", "Missing"),
        ("obs_tracing_no", "No"),
        ("obs_corr_ingress", "Missing"),
        ("db_tx", "FAIL"),
        ("res_idempotency", "Changes required"),
    ],
)
def test_status_from_another_section_fails(case, status):
    assert _call(case, status=status) == "NOT_QUALIFYING"


# ---------------------------------------------------------------------------
# Real example rows from the two report-format files (non-qualifying).
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("section", "status", "text"),
    [
        (
            "Schema",
            "Changes required",
            "Missing `NOT NULL` on `customer_id` despite being a required FK",
        ),
        (
            "Indexing",
            "Changes required",
            "No index - full-table scan on the hot lookup query",
        ),
        (
            "Locking",
            "Rejected",
            "Takes `ACCESS EXCLUSIVE` lock, blocking writes for the migration's duration",
        ),
        (
            "Migrations",
            "Rejected",
            "Irreversible; no rollback path or backfill window documented",
        ),
        ("Query plans", "Unknown", "`Unknown` - no `query_plan` supplied"),
        (
            "Replication",
            "Approved with conditions",
            "Risk of replica lag; no batching noted",
        ),
        (
            "Partitioning",
            "Approved with conditions",
            "No partitioning strategy for an append-only, time-ordered table at this scale",
        ),
    ],
)
def test_real_database_example_rows_do_not_qualify(section, status, text):
    assert (
        _call("db_tx", section=section, status=status, finding_text=text)
        == "NOT_QUALIFYING"
    )


def test_real_database_query_plans_unknown_row_with_changes_required_still_needs_nplus1():
    assert (
        _call("db_qp", finding_text="`Unknown` - no `query_plan` supplied")
        == "NOT_QUALIFYING"
    )


def test_real_database_transactions_row_text_is_not_itself_excluded():
    # Real Transactions example finding: not excluded by axis 6 (status/section decide the rest).
    assert (
        _call(
            "db_tx",
            finding_text="Runs outside an explicit transaction; concurrent writers can race",
        )
        == "QUALIFYING"
    )
    assert (
        _call(
            "db_tx",
            status="Approved with conditions",
            finding_text="Runs outside an explicit transaction",
        )
        == "NOT_QUALIFYING"
    )


@pytest.mark.parametrize(
    ("section", "row_key", "status", "evidence"),
    [
        ("Metrics", None, "Present", "<metric name / definition excerpt>"),
        ("Metrics", None, "Unknown", "no metrics material supplied for this component"),
        ("Logs", STRUCTURED, "Yes", "<log schema/sample excerpt>"),
        ("Logs", STRUCTURED, "Unknown", "<log schema/sample excerpt>"),
        ("Logs", CORRELATABLE, "Yes", "<field name found, or none found>"),
        (
            "Logs",
            "Log level usage is meaningful (not everything INFO/ERROR)",
            "No",
            "<observation>",
        ),
        ("Tracing", None, "Spans present", "<span/instrumentation excerpt>"),
        ("Tracing", None, "Unknown", "no tracing material supplied"),
        ("Dashboards", None, "No", "<dashboard name/description excerpt>"),
        ("Alerts", None, "No", "<alert rule excerpt>"),
        ("SLOs", None, "No", "<SLO definition excerpt>"),
        ("Correlation IDs", INGRESS, "Yes", "<field/mechanism found>"),
        ("Correlation IDs", INGRESS, "Unknown", "<field/mechanism found>"),
        (
            "Correlation IDs",
            "Present consistently in logs, traces, and alerts",
            "No",
            "<cross-reference observation>",
        ),
    ],
)
def test_real_observability_example_rows_do_not_qualify(
    section, row_key, status, evidence
):
    check = row_key or "component"
    assert (
        _call(
            "obs_metrics_missing",
            section=section,
            row_key=row_key,
            status=status,
            finding_text=f"{check} {evidence}",
        )
        == "NOT_QUALIFYING"
    )


def test_real_observability_tracing_hop_with_unknown_status():
    assert (
        _call(
            "obs_tracing_no",
            status="Unknown",
            finding_text="checkout-service to payments-service no tracing material supplied",
        )
        == "NOT_QUALIFYING"
    )


# ---------------------------------------------------------------------------
# Axis 5 -- row_ordinal and row_id.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ordinal", [1, 2, 500, 999])
def test_row_ordinal_in_range_qualifies(ordinal):
    assert _call(row_ordinal=ordinal) == "QUALIFYING"


@pytest.mark.parametrize(
    "ordinal", [0, -1, 1000, True, False, None, "1", 1.0, 1.5, [1], b"1"]
)
@pytest.mark.parametrize("case", IDS)
def test_bad_row_ordinal(case, ordinal):
    assert _call(case, row_ordinal=ordinal) == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "row_id",
    [
        "orders",
        "Order_total",
        "_x",
        "svc.handler:run",
        "a$b#c-d",
        "x" * 64,
        "A" + "1" * 63,
        "payments-service",
    ],
)
@pytest.mark.parametrize(
    "case",
    [
        "db_tx",
        "db_qp",
        "obs_metrics_missing",
        "obs_tracing_no",
        "obs_logs_structured_no",
        "obs_corr_ingress",
    ],
)
def test_valid_row_id_qualifies_for_database_and_observability(case, row_id):
    assert _call(case, row_id=row_id) == "QUALIFYING"


@pytest.mark.parametrize(
    "row_id",
    [
        "",
        "x" * 65,
        "x" * 64 + "\n",
        "ord\ners",
        "1orders",
        "-orders",
        ".orders",
        "has space",
        "a;b",
        "café",
        "orders\x00",
        "drop_table_users",
        "DROP-orders",
        "alter_x",
        "slo",
        "iam_role",
        "migration_runner",
        "token_store",
        "x" * 64 + "y",
        5,
        b"orders",
        ["orders"],
        True,
    ],
)
@pytest.mark.parametrize("case", ["db_tx", "obs_metrics_missing"])
def test_bad_row_id(case, row_id):
    assert _call(case, row_id=row_id) == "NOT_QUALIFYING"


@pytest.mark.parametrize("row_id", ["slowpath", "alternative_path"])
def test_row_id_whole_token_words_do_not_overmatch(row_id):
    assert _call("db_tx", row_id=row_id) == "QUALIFYING"


@pytest.mark.parametrize(
    "cat", ["timeout_budgets", "retry_policy", "idempotency", "backpressure"]
)
@pytest.mark.parametrize("row_id", ["handler", "x", "", "orders_svc", "a.b"])
def test_resilience_rejects_any_row_id(cat, row_id):
    assert _call("res_" + cat, row_id=row_id) == "NOT_QUALIFYING"


# ---------------------------------------------------------------------------
# Axis 6 -- finding_text.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text", [None, 5, b"abc", ["a"], {"a": 1}, object(), 1.5, True]
)
@pytest.mark.parametrize("case", IDS)
def test_non_str_finding_text(case, text):
    assert _call(case, finding_text=text) == "NOT_QUALIFYING"


def test_empty_finding_text_database_transactions_is_exclusion_only():
    # Exclusion only (except Query plans): an empty string has nothing to exclude.
    assert _db("") == "QUALIFYING"
    assert _call("db_qp", finding_text="") == "NOT_QUALIFYING"


@pytest.mark.parametrize("case", IDS)
def test_300_chars_pass_301_fail(case):
    base = BASELINES[case]["finding_text"]
    ok = base + " " + "a" * (300 - len(base) - 1)
    assert len(ok) == 300
    assert _call(case, finding_text=ok) == "QUALIFYING"
    assert _call(case, finding_text=ok + "a") == "NOT_QUALIFYING"


@pytest.mark.parametrize("ch", ["\x00", "\n", "\r", "\t", "\x1f", "\x7f"])
def test_control_characters_fail(ch):
    assert _db(f"Runs outside{ch}a transaction") == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "text", ["café update", "İ update", "а update", "emoji \U0001f600", "— dash"]
)
def test_non_ascii_fails(text):
    assert _db(text) == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "stem",
    [
        "migrat",
        "ddl",
        "drop",
        "truncate",
        "backfill",
        "index",
        "constraint",
        "schema",
        "unique",
        "column",
        "foreign",
        "privilege",
        "grant",
        "apikey",
        "partition",
        "replica",
        "shard",
        "vacuum",
        "lock",
        "alert",
        "dashboard",
        "runbook",
        "pager",
        "oncall",
        "route",
        "routing",
        "threshold",
        "sampl",
        "collector",
        "terraform",
        "helm",
        "kube",
        "k8s",
        "iam",
        "secret",
        "credential",
        "password",
        "token",
        "dlq",
        "deadletter",
        "replay",
        "reconcil",
        "repair",
        "scal",
        "autoscal",
        "capacit",
        "loadshed",
        "shed",
        "circuit",
        "breaker",
        "saga",
        "outbox",
    ],
)
def test_each_exclusion_stem_excludes_as_prefix(stem):
    assert _db(f"update {stem} here") == "NOT_QUALIFYING"
    assert _db(f"update {stem}ation here") == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "stem", ["migrat", "index", "lock", "drop", "token", "scal", "shed", "iam"]
)
def test_stem_is_prefix_not_suffix(stem):
    # "xx" + stem is a different token that does not start with the stem; only matters if no other stem hits.
    token = "zz" + stem
    squashed_ok = not any(
        p in token for p in ("loadshedding", "deadletter", "circuitbreaker")
    )
    assert squashed_ok
    assert _db(f"update {token} here") == "QUALIFYING"


@pytest.mark.parametrize(
    "word", ["alter", "alters", "altered", "altering", "slo", "slos", "ALTER", "SLO"]
)
def test_whole_token_words_exclude(word):
    assert _db(f"the {word} here") == "NOT_QUALIFYING"
    assert _db(f"the {word}-x here") == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "word", ["slow", "alternative", "altern", "slot", "alterx", "sloth", "slos2"]
)
def test_whole_token_words_do_not_overmatch(word):
    assert _db(f"the {word} here") == "QUALIFYING"


@pytest.mark.parametrize(
    "phrase",
    [
        "load shedding",
        "load-shedding",
        "LoadShedding",
        "dead letter",
        "dead_letter",
        "circuit breaker",
        "circuit-breaker",
        "network policy",
        "NetworkPolicy",
        "security group",
        "security_group",
        "load balancer",
        "LoadBalancer",
        "load.balancer",
    ],
)
def test_squashed_phrases_exclude(phrase):
    assert _db(f"update the {phrase} here") == "NOT_QUALIFYING"


def test_cross_word_squash_overmatch_is_accepted():
    assert _db("upload balancer here") == "NOT_QUALIFYING"


@pytest.mark.parametrize(
    "word", ["sample", "scalar", "lockstep", "tokenizer", "unique"]
)
def test_documented_overmatches_exclude(word):
    assert _db(f"the {word} here") == "NOT_QUALIFYING"


def test_tokens_split_on_non_alphanumerics():
    assert _db("fix the drop-in handler") == "NOT_QUALIFYING"
    assert _db("fix_the_ddl_handler") == "NOT_QUALIFYING"
    assert _db("fix the handler") == "QUALIFYING"


@pytest.mark.parametrize("case", [c for c in IDS if c.startswith("obs_")])
def test_observability_exclusion_applies(case):
    text = BASELINES[case]["finding_text"] + " alert rule excerpt"
    assert _call(case, finding_text=text) == "NOT_QUALIFYING"


@pytest.mark.parametrize("case", [c for c in IDS if c.startswith("res_")])
def test_resilience_exclusion_applies(case):
    assert _call(case, finding_text="circuit breaker is open") == "NOT_QUALIFYING"


def test_exclusion_is_case_insensitive():
    assert _db("MIGRATION in flight") == "NOT_QUALIFYING"
    assert _db("DROP TABLE") == "NOT_QUALIFYING"


# Query plans: additionally requires an N+1 marker.


@pytest.mark.parametrize(
    "text",
    [
        "N+1 query on orders",
        "n+1 lookups per row",
        "Repeated n1 lookups in a loop",
        "Classic nplusone pattern",
        "N1 fetch per item",
        "NPlusOne in the serializer",
        "loop of N+1 selects",
        "n + 1 is not a marker but n+1 is",
    ],
)
def test_query_plans_with_nplus1_marker_qualifies(text):
    assert _call("db_qp", finding_text=text) == "QUALIFYING"


@pytest.mark.parametrize(
    "text",
    [
        "Sequential scan on orders with a hot lookup",
        "Slow query on the orders list",
        "n + 1 with spaces",
        "n 1",
        "n-1",
        "n+2 lookups",
        "plus one query per row",
        "n10 rows scanned",
        "an1x lookup",
        "",
    ],
)
def test_query_plans_without_nplus1_marker_fails(text):
    assert _call("db_qp", finding_text=text) == "NOT_QUALIFYING"


def test_query_plans_nplus1_with_exclusion_fails():
    assert _call("db_qp", finding_text="N+1 lookups; add an index") == "NOT_QUALIFYING"
    assert _call("db_qp", finding_text="n+1 inside a migration") == "NOT_QUALIFYING"


def test_nplus1_marker_not_required_elsewhere():
    assert _call("db_tx", finding_text="Order total update is racy") == "QUALIFYING"
    assert (
        _call("obs_metrics_missing", finding_text="Latency metric absent")
        == "QUALIFYING"
    )


# ---------------------------------------------------------------------------
# Axes 7 and 8.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", IDS)
@pytest.mark.parametrize(
    "ev",
    [
        "observed",
        "Observed",
        "OBSERVED ",
        " OBSERVED",
        "INFERRED",
        "UNKNOWN",
        "",
        None,
        True,
        1,
        b"OBSERVED",
    ],
)
def test_evidence_status_must_be_exactly_observed(case, ev):
    assert _call(case, evidence_status=ev) == "NOT_QUALIFYING"


@pytest.mark.parametrize("case", IDS)
@pytest.mark.parametrize("flag", [True, None, 0, 1, "False", "", [], 0.0])
def test_has_existing_task_branch_must_be_literal_false(case, flag):
    assert _call(case, has_existing_task_branch=flag) == "NOT_QUALIFYING"


# ---------------------------------------------------------------------------
# Fail-closed everywhere / never raises / purity.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", IDS)
@pytest.mark.parametrize(
    "field",
    [
        "skill",
        "section",
        "row_key",
        "status",
        "row_ordinal",
        "finding_text",
        "evidence_status",
        "has_existing_task_branch",
    ],
)
def test_none_on_each_required_axis_fails(case, field):
    if field == "row_key" and BASELINES[case]["row_key"] is None:
        pytest.skip("None is the required value")
    assert _call(case, **{field: None}) == "NOT_QUALIFYING"


@pytest.mark.parametrize("case", IDS)
def test_all_none_and_garbage_never_raise(case):
    assert (
        classify(None, None, None, None, None, None, None, None, None)
        == "NOT_QUALIFYING"
    )
    junk = object()
    assert (
        classify(junk, junk, junk, junk, junk, junk, junk, junk, junk)
        == "NOT_QUALIFYING"
    )
    assert _call(case, row_id=junk) == "NOT_QUALIFYING"
    assert _call(case, section=[]) == "NOT_QUALIFYING"
    assert _call(case, row_key={}) == "NOT_QUALIFYING"


def test_unhashable_inputs_do_not_raise():
    assert _call("db_tx", skill=[]) == "NOT_QUALIFYING"
    assert _call("db_tx", section={}) == "NOT_QUALIFYING"
    assert _call("db_tx", status=[]) == "NOT_QUALIFYING"
    assert _call("obs_logs_structured_no", row_key=[]) == "NOT_QUALIFYING"
    assert _call("obs_logs_structured_no", row_key={}) == "NOT_QUALIFYING"


def test_deterministic_and_pure():
    for case in IDS:
        assert _call(case) == _call(case) == "QUALIFYING"


def test_returns_only_the_two_literals():
    assert {_call(c) for c in IDS} == {"QUALIFYING"}
    assert _call("db_tx", status="x") == "NOT_QUALIFYING"


# ---------------------------------------------------------------------------
# str subclasses must not defeat the exclusion or equality checks (review of 8e23ae98).
# ---------------------------------------------------------------------------


class _LowerLiar(str):
    def lower(self):
        return "fine"


class _NeverNotEqual(str):
    def __ne__(self, other):
        return False


def test_str_subclass_cannot_hide_an_excluded_finding_text():
    assert _call(finding_text=_LowerLiar("drop table x")) == "NOT_QUALIFYING"


def test_str_subclass_cannot_hide_an_excluded_row_id():
    assert _call(row_id=_LowerLiar("drop_table")) == "NOT_QUALIFYING"


def test_str_subclass_cannot_fake_evidence_status():
    assert _call(evidence_status=_NeverNotEqual("bogus")) == "NOT_QUALIFYING"


def test_plain_str_subclass_is_not_qualifying():
    class _Plain(str):
        pass

    assert _call(status=_Plain("Changes required")) == "NOT_QUALIFYING"
