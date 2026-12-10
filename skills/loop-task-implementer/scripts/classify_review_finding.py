#!/usr/bin/env python3
"""Classification gate for the database / observability / resilience review -> loop-task-implementer handoff (Epic C, C6a).

Implements the "Classifier" section of the design's revision 5 -- see
``docs/superpowers/specs/2026-12-09-c6-database-observability-resilience-handoff-design.md``. This
module states only this function's own contract; the envelope it feeds and the per-section task text are
specified in that design.

Why this function exists: it separates the few review rows whose remedy is application code (a
transaction boundary, a repeated single-row lookup, a missing metric, span or log field, a timeout,
retry bound, idempotency guard or buffer bound) from everything that needs a human (schema, index,
migration, locking, replication, partitioning, dashboards, alerts, SLOs, routing, capacity, breakers).
The distinction is explicit, fail-closed parameters at the function boundary instead of prose.

Eight axes; all must hold, any other value is ``NOT_QUALIFYING``:

1. ``skill`` is exactly ``database-review``, ``observability-review`` or ``resilience-review``.
2. ``section`` is exactly one allowlisted for that skill (case-sensitive): database ``Transactions``,
   ``Query plans``; observability ``Metrics``, ``Logs``, ``Tracing``, ``Correlation IDs``; resilience
   ``timeout_budgets``, ``retry_policy``, ``idempotency``, ``backpressure`` (the finding ``category``).
3. ``row_key`` is ``None`` except for observability ``Logs`` (``Structured (parseable key-value/JSON)``
   or ``Correlatable (carries a correlation/trace ID field)``) and ``Correlation IDs``
   (``Generated at ingress`` or ``Propagated across every critical-path hop``), where it must equal one
   of that section's two fixed ``Check`` strings in full.
4. ``status`` is exactly allowlisted for (skill, section): database ``Changes required``; observability
   Metrics ``Missing``/``Partial``, Logs and Correlation IDs ``No``/``Partial``, Tracing
   ``No spans``/``Partial``; resilience ``FAIL``.
5. ``row_ordinal`` is an ``int`` (not ``bool``) from 1 to 999. ``row_id`` is ``None`` or an ASCII
   ``str`` of at most 64 characters fully matching ``[A-Za-z_][\\w.:$#-]{0,63}`` that also passes the
   axis 6 exclusion check; for resilience any non-``None`` ``row_id`` fails.
6. ``finding_text`` is a ``str``, ASCII, at most 300 characters, with no code point below 32 or equal
   to 127, and it passes the exclusion check (stem-prefix tokens, whole-token words, squashed phrases;
   deliberately over-matching, the safe direction). Database ``Query plans`` additionally needs the
   token ``n1`` or ``nplusone`` or the substring ``n+1`` in the lowercased text.
7. ``evidence_status`` is exactly ``"OBSERVED"``.
8. ``has_existing_task_branch is False`` (literal).

Caller-convention limits (stated honestly, not claimed as controls):

* Axis 5: ``row_ordinal`` and ``row_id`` extraction are caller conventions. The caller derives the
  ordinal from the report structure and extracts a ``row_id`` only when the cell contains an
  identifier; most real cells are prose or SQL, so ``None`` is the common case.
* Axis 7: for database and observability reviews the report has no evidence-status column and the
  SKILL.md machine-artifact text defines no finding shape, so the caller can pass the literal without
  any lookup. It is a visible fail-closed hook, not a control (``None`` fails closed).
* Axis 8: population is an Orchestrator-side lookup convention (``None`` on any lookup failure); the
  literal ``False`` can be passed without running one.
* Keyword lists are a best-effort first gate on untrusted text; recall is unvalidated, and a
  qualifying row whose true fix is infrastructure can still classify ``QUALIFYING``. The downstream
  control is the Reviewer's diff-path conditions, not this function.

**Nothing in the workflow calls this function.** It is not wired into ``orchestrator.md`` or
``builder.md``; wiring is a follow-up.

The single most important safety property: it fails closed toward ``NOT_QUALIFYING`` on any malformed,
``None``, empty, wrong-typed (a ``str`` subclass included) or unrecognized input on any argument, and never raises. It is pure: no
I/O, no network, no state.
"""

from __future__ import annotations

import re
from typing import Literal

Classification = Literal["QUALIFYING", "NOT_QUALIFYING"]

_STRUCTURED = "Structured (parseable key-value/JSON)"
_CORRELATABLE = "Correlatable (carries a correlation/trace ID field)"
_INGRESS = "Generated at ingress"
_PROPAGATED = "Propagated across every critical-path hop"

# (skill, section) -> (allowed statuses, allowed row_keys or None meaning row_key must be None).
_RULES: dict[tuple[str, str], tuple[frozenset[str], frozenset[str] | None]] = {
    ("database-review", "Transactions"): (frozenset({"Changes required"}), None),
    ("database-review", "Query plans"): (frozenset({"Changes required"}), None),
    ("observability-review", "Metrics"): (frozenset({"Missing", "Partial"}), None),
    ("observability-review", "Logs"): (
        frozenset({"No", "Partial"}),
        frozenset({_STRUCTURED, _CORRELATABLE}),
    ),
    ("observability-review", "Tracing"): (frozenset({"No spans", "Partial"}), None),
    ("observability-review", "Correlation IDs"): (
        frozenset({"No", "Partial"}),
        frozenset({_INGRESS, _PROPAGATED}),
    ),
    ("resilience-review", "timeout_budgets"): (frozenset({"FAIL"}), None),
    ("resilience-review", "retry_policy"): (frozenset({"FAIL"}), None),
    ("resilience-review", "idempotency"): (frozenset({"FAIL"}), None),
    ("resilience-review", "backpressure"): (frozenset({"FAIL"}), None),
}

_MAX_FINDING_TEXT_CHARS = 300
_MAX_ROW_ORDINAL = 999

_ROW_ID_RE = re.compile(r"[A-Za-z_][\w.:$#-]{0,63}", re.ASCII)
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

# Any token that STARTS WITH one of these stems excludes. Deliberately over-matching.
_EXCLUSION_STEMS = (
    "migrat", "ddl", "drop", "truncate", "backfill", "index", "constraint", "schema", "unique",
    "column", "foreign", "privilege", "grant", "apikey", "partition", "replica", "shard", "vacuum",
    "lock", "alert", "dashboard", "runbook", "pager", "oncall", "route", "routing", "threshold",
    "sampl", "collector", "terraform", "helm", "kube", "k8s", "iam", "secret", "credential",
    "password", "token", "dlq", "deadletter", "replay", "reconcil", "repair", "scal", "autoscal",
    "capacit", "loadshed", "shed", "circuit", "breaker", "saga", "outbox",
)  # fmt: skip

# Whole-token equality only, so "slow" and "alternative" do not exclude.
_EXCLUSION_WORDS = frozenset({"alter", "alters", "altered", "altering", "slo", "slos"})

# Matched against the lowercased text with every non-alphanumeric removed.
_EXCLUSION_PHRASES = (
    "loadshedding", "deadletter", "circuitbreaker", "networkpolicy", "securitygroup", "loadbalancer",
)  # fmt: skip

_NPLUS1_TOKENS = frozenset({"n1", "nplusone"})


def _text_safe(text: object) -> bool:
    """Preconditions on untrusted text: str, ASCII, bounded, no control characters."""
    if not isinstance(text, str):
        return False
    if not text.isascii() or len(text) > _MAX_FINDING_TEXT_CHARS:
        return False
    return not any(ord(ch) < 32 or ord(ch) == 127 for ch in text)


def _excluded(lowered: str) -> bool:
    """True iff the lowercased text trips any exclusion stem, word or squashed phrase."""
    tokens = _TOKEN_RE.findall(lowered)
    for tok in tokens:
        if tok.startswith(_EXCLUSION_STEMS) or tok in _EXCLUSION_WORDS:
            return True
    squashed = _NON_ALNUM_RE.sub("", lowered)
    return any(phrase in squashed for phrase in _EXCLUSION_PHRASES)


def _row_id_ok(row_id: object, skill: str) -> bool:
    if row_id is None:
        return True
    if skill == "resilience-review":
        return False
    if not isinstance(row_id, str) or len(row_id) > 64 or not row_id.isascii():
        return False
    if _ROW_ID_RE.fullmatch(row_id) is None:
        return False
    return not _excluded(row_id.lower())


def _classify(
    skill: object,
    section: object,
    row_key: object,
    status: object,
    row_id: object,
    row_ordinal: object,
    finding_text: object,
    evidence_status: object,
    has_existing_task_branch: object,
) -> Classification:
    if not isinstance(skill, str) or not isinstance(section, str):
        return "NOT_QUALIFYING"
    rule = _RULES.get((skill, section))
    if rule is None:
        return "NOT_QUALIFYING"
    statuses, row_keys = rule
    if row_keys is None:
        if row_key is not None:
            return "NOT_QUALIFYING"
    elif not isinstance(row_key, str) or row_key not in row_keys:
        return "NOT_QUALIFYING"
    if not isinstance(status, str) or status not in statuses:
        return "NOT_QUALIFYING"
    if type(row_ordinal) is not int or not 1 <= row_ordinal <= _MAX_ROW_ORDINAL:
        return "NOT_QUALIFYING"
    if not _row_id_ok(row_id, skill):
        return "NOT_QUALIFYING"
    if not _text_safe(finding_text):
        return "NOT_QUALIFYING"
    assert isinstance(finding_text, str)
    lowered = finding_text.lower()
    if _excluded(lowered):
        return "NOT_QUALIFYING"
    if (skill, section) == ("database-review", "Query plans"):
        tokens = set(_TOKEN_RE.findall(lowered))
        if not (tokens & _NPLUS1_TOKENS or "n+1" in lowered):
            return "NOT_QUALIFYING"
    if not isinstance(evidence_status, str) or evidence_status != "OBSERVED":
        return "NOT_QUALIFYING"
    if has_existing_task_branch is not False:
        return "NOT_QUALIFYING"
    return "QUALIFYING"


def classify_review_finding(
    skill: str,
    section: str,
    row_key: str | None,
    status: str,
    row_id: str | None,
    row_ordinal: int,
    finding_text: str,
    evidence_status: str,
    has_existing_task_branch: bool | None,
) -> Classification:
    """Classify one review finding row for the review -> loop-task-implementer handoff.

    Args:
        skill: ``database-review``, ``observability-review`` or ``resilience-review``.
        section: Allowlisted H2 heading text (database, observability) or ``category`` (resilience).
        row_key: ``None``, or for observability Logs / Correlation IDs the full fixed ``Check`` cell.
        status: The row's own status cell value (resilience: ``FAIL``).
        row_id: ``None`` or a caller-extracted identifier (see module docstring); must be ``None`` for
            resilience.
        row_ordinal: 1-based position of the row within its report section, ``int`` 1 to 999.
        finding_text: The row's own text cells (untrusted data); resilience passes the fixed summary
            ``"{label} has a resilience failure requiring remediation."``.
        evidence_status: Must be exactly ``"OBSERVED"`` (caller convention for database/observability).
        has_existing_task_branch: Only the literal ``False`` qualifies.

    Returns:
        ``"QUALIFYING"`` only when all eight axes hold; ``"NOT_QUALIFYING"`` otherwise. Never raises.
    """
    # Exact-type check: a ``str`` subclass can override ``lower``, ``__ne__`` and friends and defeat the
    # exclusion and equality checks, so every string argument must be exactly ``str`` (or ``None``
    # where optional).
    for value, optional in (
        (skill, False),
        (section, False),
        (row_key, True),
        (status, False),
        (row_id, True),
        (finding_text, False),
        (evidence_status, False),
    ):
        if value is None and optional:
            continue
        if type(value) is not str:
            return "NOT_QUALIFYING"
    try:
        return _classify(
            skill,
            section,
            row_key,
            status,
            row_id,
            row_ordinal,
            finding_text,
            evidence_status,
            has_existing_task_branch,
        )
    except Exception:  # fail closed on anything unforeseen
        return "NOT_QUALIFYING"
