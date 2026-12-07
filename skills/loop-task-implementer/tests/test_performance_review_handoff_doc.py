"""Pins `docs/skill-framework/shared/performance-review-handoff.md` against the code it restates.

Only the forms fixed by the C4e spec's layout contract (2.5.1, L1 to L6) are parsed, so a prose edit cannot silently
defeat or break a test. The finding-class columns of the outcome table are policy text that no code knows: their pin
is a change detector (a literal in this file), not a derivation.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[3]
_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
_DOC = _ROOT / "docs" / "skill-framework" / "shared" / "performance-review-handoff.md"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS / filename)
    module = importlib.util.module_from_spec(spec)
    # Plain assignment before exec_module: the NamedTuples of benchmark_gate.py need the registration, and
    # setdefault would hide a name clash with another test module.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


gate_module = _load("benchmark_gate_oracle_handoff_doc_test", "benchmark_gate.py")
classifier = _load("classify_performance_finding_handoff_doc_test", "classify_performance_finding.py")

_TITLE = "# Performance review → executor handoff (shared)"
_HEADINGS = [
    "## Status",
    "## Selection bar",
    "## classify_performance_finding",
    "## Gate and symbol",
    "## Envelope-population mapping",
    "## Gate-result outcome table",
    "## Completion rule and acceptance packet",
    "## Obligations on the caller of compare",
    "## Disclosed residuals",
    "## Precedent for later Epic C tickets",
]

_OUTCOME_HEADER = (
    "| Reason | Result | finding_builder_authored | finding_pre_existing | Class | Builder-fixable | Retry | Basis |"
)
_ENVELOPE_HEADER = "| Field | Value |"
_BUDGET_HEADER = "| warmup_runs | repeats | per_run_timeout_seconds | Code |"
_GATE_HEADER = "| Key | Default | Accepted values |"

_BLOCKING = "PROPOSED_BLOCKING"
_NEEDS = "NEEDS_EVIDENCE"

# A change detector copied from the spec (2.5): 12 unconditional rows plus the 2 origin-conditional ones.
_BLOCKING_REASONS = {
    "BELOW_HALF_THRESHOLD", "HEAD_NONZERO_EXIT", "HEAD_TIMEOUT", "HEAD_OUTPUT_TOO_LARGE", "DIGEST_MISMATCH",
    "LINT_REJECTED", "DIGEST_MISSING", "DIGEST_UNSTABLE", "WORKLOAD_TOO_SHORT", "OVERLAY_REJECTED",
    "PROTECTED_PATH_CHANGED", "GATE_REJECTED",
    "TRACE_MISMATCH", "BASE_NONZERO_EXIT",
}
_PROPOSED_REASONS = {
    "HEAD_OUTPUT_TOO_LARGE", "BASE_OUTPUT_TOO_LARGE", "DIFF_UNCHECKABLE", "EXPORT_REJECTED", "TRACE_UNAVAILABLE",
}
_CONDITIONAL_REASONS = {"TRACE_MISMATCH", "BASE_NONZERO_EXIT"}
# Also a change detector: the rows the Builder can be asked to fix (every blocking reason but GATE_REJECTED).
_BUILDER_FIXABLE_REASONS = {
    "BELOW_HALF_THRESHOLD", "HEAD_NONZERO_EXIT", "HEAD_TIMEOUT", "HEAD_OUTPUT_TOO_LARGE", "DIGEST_MISMATCH",
    "LINT_REJECTED", "DIGEST_MISSING", "DIGEST_UNSTABLE", "WORKLOAD_TOO_SHORT", "OVERLAY_REJECTED",
    "PROTECTED_PATH_CHANGED", "TRACE_MISMATCH", "BASE_NONZERO_EXIT",
}

_BASE_GATE = {
    "command": "pytest -q --no-header benchmarks/bench_orders.py",
    "benchmark_paths": ["benchmarks/bench_orders.py"],
    "benchmark_symbol": "order_summary",
}


def _text() -> str:
    return _DOC.read_text(encoding="utf-8")


def _section(heading: str) -> str:
    lines = _text().split("\n")
    assert lines.count(heading) == 1, heading
    start = lines.index(heading) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[start:end])


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _assert_sentences(heading: str, *sentences: str) -> None:
    body = _collapse(_section(heading))
    for sentence in sentences:
        assert _collapse(sentence) in body, sentence


def _table(section: str, header: str) -> list[list[str]]:
    """L5: the header line exact (once), then rows to the first non-table line; cells stripped of backticks and
    spaces."""
    lines = section.split("\n")
    assert lines.count(header) == 1, header
    start = lines.index(header) + 1
    assert re.fullmatch(r"\|(?:\s*:?-+:?\s*\|)+", lines[start]), "separator row"
    rows = []
    for line in lines[start + 1:]:
        if not line.startswith("|"):
            break
        assert line.endswith("|"), line
        rows.append([cell.strip(" `") for cell in line[1:-1].split("|")])
    width = header.count("|") - 1
    assert all(len(row) == width for row in rows), header
    return rows


def _raw_rows(section: str, header: str) -> dict[str, str]:
    """The unstripped value cell of a two-column table, keyed by the stripped first cell."""
    lines = section.split("\n")
    rows = {}
    for line in lines[lines.index(header) + 2:]:
        if not line.startswith("|"):
            break
        key, value = line[1:-1].split("|")
        rows[key.strip(" `")] = value.strip()
    return rows


def _items_line(section: str, name: str) -> list[str]:
    """L2 and L3: exactly one line `` `NAME`: `item`, `item` `` for ``name``."""
    prefix = f"`{name}`: "
    found = [line for line in section.split("\n") if line.startswith(prefix)]
    assert len(found) == 1, name
    rest = found[0][len(prefix):]
    assert re.fullmatch(r"`[^`]+`(?:, `[^`]+`)*", rest), name
    items = re.findall(r"`([^`]+)`", rest)
    assert len(items) == len(set(items)), f"duplicate item in {name}"
    return items


def _validate(**overrides) -> str:
    return gate_module.validate_benchmark_gate({**_BASE_GATE, **overrides})[1]


def test_doc_exists_with_the_title_and_the_ten_headings():  # H01
    lines = _text().split("\n")
    assert lines[0] == _TITLE
    assert lines.count(_TITLE) == 1
    assert [line for line in lines if line.startswith("## ")] == _HEADINGS
    assert "**Normative.**" in _text()


def test_outcome_table_covers_every_compare_reason_with_the_code_result_and_retry():  # H02
    rows = _table(_section("## Gate-result outcome table"), _OUTCOME_HEADER)
    assert len(rows) == 30
    by_reason = {row[0]: row for row in rows}
    assert len(by_reason) == 30
    assert set(by_reason) == set(gate_module.COMPARE_REASONS)

    automatic = {triple[0] for triple in gate_module.COMPARE_RETRYABLE_AUTOMATIC}
    human = {triple[0] for triple in gate_module.COMPARE_RETRYABLE_WITH_HUMAN_FLAG}
    remeasure = set(gate_module.COMPARE_REMEASURABLE_REASONS)

    blocking, conditional, proposed, builder_fixable = set(), set(), set(), set()
    for reason, (_, result, authored, existing, klass, fixable, retry, basis) in by_reason.items():
        assert result == gate_module.COMPARE_RESULT_OF_REASON[reason], reason
        expected_retry = (
            "automatic" if reason in automatic
            else "human-flag" if reason in human
            else "remeasure" if reason in remeasure
            else "no"
        )
        assert retry == expected_retry, reason
        assert {authored, existing} <= {_BLOCKING, _NEEDS}, reason
        assert basis in {"PROPOSED", "parent"}, reason
        assert klass in {"a", "b", "-"}, reason
        assert fixable, reason
        is_blocking = _BLOCKING in (authored, existing)
        assert (klass != "-") == is_blocking, reason
        assert (klass == "a") == (reason == "GATE_REJECTED"), reason
        if result == "NOT_IMPROVED":
            assert authored == existing == _BLOCKING, reason
        if is_blocking:
            blocking.add(reason)
        if authored != existing:
            conditional.add(reason)
            assert (authored, existing) == (_BLOCKING, _NEEDS), reason
        if basis == "PROPOSED":
            proposed.add(reason)
        verdict = re.match(r"(yes|no|n/a)\b", fixable)
        assert verdict, reason
        if verdict.group(1) == "yes":
            builder_fixable.add(reason)
        # "yes when builder-authored, no when pre-existing" belongs to the conditional rows and to no other.
        assert (fixable == "yes when builder-authored, no when pre-existing") == (reason in _CONDITIONAL_REASONS)

    assert builder_fixable == _BUILDER_FIXABLE_REASONS
    assert proposed == _PROPOSED_REASONS
    assert conditional == _CONDITIONAL_REASONS
    assert len(_BLOCKING_REASONS) == 14
    assert blocking == _BLOCKING_REASONS


def test_gate_parameter_table_matches_the_validator_constants():  # H03
    rows = _table(_section("## Gate and symbol"), _GATE_HEADER)
    assert [row[0] for row in rows] == [
        "command", "benchmark_paths", "benchmark_symbol", "warmup_runs", "repeats", "per_run_timeout_seconds",
        "min_improvement", "max_noise", "budget_cap_seconds",
    ]
    table = {key: (default, accepted) for key, default, accepted in rows}
    assert set(gate_module._REQUIRED_KEYS) == {"command", "benchmark_paths", "benchmark_symbol"}
    for key in gate_module._REQUIRED_KEYS:
        assert table[key] == ("required", "-"), key
    for key, default in gate_module._DEFAULTS.items():
        assert float(table[key][0]) == default, key
    assert tuple(int(item) for item in table["repeats"][1].split(",")) == gate_module._REPEATS_ALLOWED
    ranges = {
        "warmup_runs": "1..2",
        "per_run_timeout_seconds": "10..300",
        "min_improvement": "0.05..0.90",
        "max_noise": "0.02..0.30",
    }
    for key, accepted in ranges.items():
        assert table[key][1] == accepted, key
    assert table["budget_cap_seconds"] == ("-", str(gate_module._BUDGET_CAP_SECONDS))
    assert "| `budget_cap_seconds` | - | 1800 |" in _section("## Gate and symbol").split("\n")
    # The parent's stale warm-up range must not survive anywhere, prose included.
    assert "0..2" not in _text()


def test_envelope_mapping_covers_exactly_the_sixteen_fields():  # H04
    registry = yaml.safe_load((_ROOT / "skills.yaml").read_text(encoding="utf-8"))
    fields = list(registry["contracts"]["composition"]["artifact_schemas"]["implementation_task"]["fields"])
    assert len(fields) == 16
    section = _section("## Envelope-population mapping")
    names = [row[0] for row in _table(section, _ENVELOPE_HEADER)]
    assert sorted(names) == sorted(fields)
    values = _raw_rows(section, _ENVELOPE_HEADER)
    assert all(values.values())
    assert values["regression_gate"].startswith("`null`")
    assert values["max_files_per_run"].startswith("`4`")


def test_classifier_section_matches_the_code_constants():  # H05
    section = _section("## classify_performance_finding")
    expected = {
        "_VERDICT": {classifier._VERDICT},
        "_AREAS": set(classifier._AREAS),
        "_INFRA_STEMS": set(classifier._INFRA_STEMS),
        "_SECURITY_SUBSTRINGS": set(classifier._SECURITY_SUBSTRINGS),
        "_SECURITY_EDGE_TERMS": set(classifier._SECURITY_EDGE_TERMS),
        "_CRYPTO_PREFIXES": set(classifier._CRYPTO_PREFIXES),
        "_SHORT_TOKEN_STEMS": set(classifier._SHORT_TOKEN_STEMS),
        "_DB_INDEX_FRAGMENTS": set(classifier._DB_INDEX_FRAGMENTS),
        "_FOLD": {f"U+{code:04X}" for code in classifier._FOLD},
        "_MAX_TEXT_CHARS": {str(int(classifier._MAX_TEXT_CHARS))},
    }
    for name, constant in expected.items():
        assert set(_items_line(section, name)) == constant, name
    stray = [match.group(1) for match in re.finditer(r"(?m)^`(_[A-Za-z0-9_]+)`:", _text())]
    assert sorted(stray) == sorted(expected)


def test_residual_labels_match_the_module_docstring_and_the_k_labels_are_k1_to_k8():  # H06
    section = _section("## Disclosed residuals")
    in_doc = re.findall(r"(?m)^- `(\[R\d+:[a-z0-9-]+\])`", section)
    in_code = set(re.findall(r"\[R\d+:[a-z0-9-]+\]", gate_module.__doc__))
    assert len(in_code) == 12
    assert len(in_doc) == len(set(in_doc))
    assert set(in_doc) == in_code
    k_labels = re.findall(r"(?m)^- `\[(K\d+)\]`", section)
    assert sorted(k_labels) == [f"K{number}" for number in range(1, 9)]


def test_retry_and_remeasure_lines_match_the_constants():  # H07
    section = _section("## Obligations on the caller of compare")
    for name in ("COMPARE_RETRYABLE_AUTOMATIC", "COMPARE_RETRYABLE_WITH_HUMAN_FLAG"):
        expected = {"/".join((reason, stage, detail or "-")) for reason, stage, detail in getattr(gate_module, name)}
        assert set(_items_line(section, name)) == expected, name
    remeasure = _items_line(section, "COMPARE_REMEASURABLE_REASONS")
    assert set(remeasure) == set(gate_module.COMPARE_REMEASURABLE_REASONS)
    # The retry budget numbers are the module docstring's.
    note = re.findall(
        r"`HOST_BUSY_START` is retried automatically on the same exports at most (\d+) times, at least (\d+) s apart",
        _collapse(_section("## Gate-result outcome table")),
    )
    owner = re.findall(
        r"at most (\d+) retries per dispatch with a wait of at least (\d+) s between them",
        _collapse(gate_module.__doc__),
    )
    assert note == owner == [("3", "60")]


def test_doc_links_resolve_and_none_points_into_docs_superpowers():  # H08
    assert _DOC.is_file()
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(_ROOT / "scripts" / "validate_references.py"), "--files", str(_DOC)],
        cwd=_ROOT, capture_output=True, text=True, timeout=30, check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    targets = re.findall(r"\]\(\s*([^)]*)\)", _text()) + re.findall(r"(?m)^\s*\[[^\]]+\]:\s*(\S+)", _text())
    assert targets
    assert not [target for target in targets if "superpowers" in target]


def test_bounds_and_budget_tables_are_executed_against_the_validator():  # H09
    section = _section("## Gate and symbol")
    rows = _table(section, _BUDGET_HEADER)
    assert [(int(w), int(r), int(t), code) for w, r, t, code in rows] == [
        (1, 6, 80, "OK"),
        (1, 8, 75, "OK"),
        (1, 8, 76, "BUDGET_REJECTED"),
        (2, 8, 69, "OK"),
        (2, 8, 70, "BUDGET_REJECTED"),
    ]
    for warmup, repeats, timeout, code in rows:
        assert _validate(warmup_runs=int(warmup), repeats=int(repeats), per_run_timeout_seconds=int(timeout)) == code
    _assert_sentences("## Gate and symbol", "The 75 and 69 second figures hold only at repeats 8.")

    outside = {
        "warmup_runs": (0, 3),
        "repeats": (7,),
        "per_run_timeout_seconds": (9, 301),
        "min_improvement": (0.04, 0.91),
        "max_noise": (0.01, 0.31),
    }
    boundary = {
        "warmup_runs": (1, 2),
        "repeats": (4, 6, 8),
        "per_run_timeout_seconds": (10, 300),
        "min_improvement": (0.05, 0.90),
        "max_noise": (0.02, 0.30),
    }
    for key, values in outside.items():
        for value in values:
            assert _validate(**{key: value}) == "BOUNDS_REJECTED", (key, value)
    for key, values in boundary.items():
        for value in values:
            assert _validate(**{key: value}) in {"OK", "BUDGET_REJECTED"}, (key, value)
    # The boundaries fed above are the ones the doc states.
    accepted = {row[0]: row[2] for row in _table(section, _GATE_HEADER)}
    for key, values in boundary.items():
        separator = "," if key == "repeats" else ".."
        assert tuple(float(item) for item in accepted[key].split(separator)) == values, key


def test_status_paragraph_states_the_wired_state_and_its_limits():  # H10
    _assert_sentences(
        "## Status",
        "The handoff is wired into the `loop-task-implementer` workflow, and the two escalation rows and the "
        "docs/README.md routing line are in place.",
        "No workflow step calls `classify_performance_finding`",
        "Gating is Orchestrator, Reviewer and Builder instruction text, not validator code.",
        "The provisioning procedure has not been run end to end against a real venv and a real project install.",
    )
    # Nothing in the doc still speaks of the wiring as future work.
    assert not re.search(r"C4[ef]", _text())


def test_doc_pins_the_finding_text_composition():  # H11
    _assert_sentences(
        "## Selection bar",
        "finding_text is the row's second cell, one space, then the Finding cell; the Location cell is not part of it.",
    )


def test_doc_carries_the_parent_envelope_lint_and_completion_requirements():  # H12
    _assert_sentences(
        "## Envelope-population mapping",
        "No raw reviewed content, profiling excerpt or finding text reaches any field of the envelope.",
        "The Location is attacker-chosen: it is capped at 64 characters, and its reach into scope, "
        "acceptance_criteria and request is a disclosed residual injection channel.",
        "performance_review_ref is a repo-relative path (the same lexical rules as a gate benchmark path, "
        "with no .py requirement) or an ID matching [A-Za-z0-9._-]{1,64}, never the report's H1.",
        "test_framework_hint is the repository's unit-test runner, not the benchmark runner.",
    )
    _assert_sentences(
        "## Gate and symbol",
        "The AST lint is a tripwire: allowlists are still evadable, the code under test is not linted, and "
        "the controls that do not depend on enumerating names are the trace, the exports and human acceptance.",
    )
    _assert_sentences(
        "## Completion rule and acceptance packet",
        "A finding rejected, or accepted as REBUTTED, satisfies the completion rule only if the gate "
        "result for the current head and merge-base is IMPROVED and the human acceptance quotes the head SHA.",
        "There is no human override inside the loop: a human may merge manually, outside the gate, with the "
        "gap visible in the completion report.",
        "A task with no gate result for the current head is blocked: the Orchestrator records an unresolved "
        "item (`orchestrator.md` §6a) and the positive rule blocks completion.",
        # The positive rule R of the C4f spec (3.3) and the one sentence that defines "gate result".
        "The **gate result** is the projection the Orchestrator reads with `read-result` from its own `compare` "
        "run (`orchestrator.md` §6a); Lens B judges it.",
        "A gated task completes only if the gate result this Orchestrator session read with `read-result` for "
        "the current head and the current merge-base is `IMPROVED`, and a human acceptance of the benchmark and "
        "the fix, quoting that `head_commit`, is recorded.",
        "A missing result counts as unresolved.",
        "Until both hold the Orchestrator keeps `security_sensitive_needs_evidence_unresolved` at 1 or more "
        "**whether or not Lens B raised an item**.",
        "A rejected or rebutted finding, or any other residual-risk acceptance, satisfies nothing",
        "`autonomous_merge_authorized` and `allowed_actions.merge` are treated as `false` for a gated task.",
        "**On resume** the stored gate result and acceptance are discarded, the pins are gone, and the gate "
        "runs again; without the caller's `expected_harness_sha256` a resumed task has no result and goes to a "
        "human.",
        "invalidates both lens approvals and the gate result and acceptance",
    )


@pytest.mark.parametrize(
    ("heading", "sentence"),
    [
        (
            "## Status",
            "Reviewer condition 9 applies to performance tasks too: its origin set includes "
            "`performance_review_origin: true` and any `benchmark_gate` key, and its path set includes "
            "`migrations/**`, `alembic/**` and `*.sql`",
        ),
        (
            "## Disclosed residuals",
            "For infrastructure the stops are condition 9, which gates performance tasks as well as "
            "incident_rca_origin ones, on the PR's real changed paths, and human acceptance.",
        ),
        (
            "## Completion rule and acceptance packet",
            "The expected `harness_sha256` is pinned from a trusted copy of the harness, never taken from a "
            "result, and a result whose `harness_sha256` differs from it never satisfies the completion rule. "
            "`orchestrator.md` §4 takes that value and `read-result` (§6a step 7) enforces it.",
        ),
        (
            "## Completion rule and acceptance packet",
            "the merge-base, the gate hash and the expected `harness_sha256`) agree with the result",
        ),
        (
            "## Gate-result outcome table",
            "A result with `trace_fault` set, or `trace_mismatch_seen` true, is also shown to a human as a "
            "review signal, whatever its row says",
        ),
        (
            "## Gate-result outcome table",
            '`reviewer.md` "Benchmark gate" and `orchestrator.md` §6a step 11 apply this signal.',
        ),
        (
            "## Gate and symbol",
            "that function rejects a `Location` whose file has a non-`.py` extension, but an extensionless file "
            "(`bin/deploy`, `Makefile`) and a bare dotted name with an extension it does not list (`orders.rake`) pass.",
        ),
        (
            "## Envelope-population mapping",
            "When the `Location` fails the validation of the `scope` row, `scope`, `request` and "
            "`acceptance_criteria` all use the area-only form",
        ),
        (
            "## Completion rule and acceptance packet",
            "The next rule is about the `benchmark_gate: ` findings of the outcome table.",
        ),
        ("## Obligations on the caller of compare", "This summary is not complete: the module docstring is authoritative."),
        ("## Obligations on the caller of compare", "Install the project editable only, with `--no-compile`"),
        ("## Obligations on the caller of compare", "remove every `__pycache__` and `.pyc` under the venv's site-packages"),
        ("## Obligations on the caller of compare", "byte-compile its stdlib before the first `snapshot-venv`"),
        ("## Obligations on the caller of compare", "Each project venv is CPython >= 3.12."),
        (
            "## Obligations on the caller of compare",
            "The Orchestrator mints and holds each side's snapshot and interpreter pins before that side's "
            "project install; the requirement set installs before them.",
        ),
        (
            "## Obligations on the caller of compare",
            "Read the outcome through `read-result`, giving it expected values the caller holds itself.",
        ),
        ("## Obligations on the caller of compare", "Dependency requirements come from the base commit only"),
        (
            "## Obligations on the caller of compare",
            "A line there that names a local path, is editable, or names a VCS or URL source fails provisioning",
        ),
        ("## Disclosed residuals", "run as the Orchestrator's user. They can read and write whatever that user can"),
        ("## Disclosed residuals", "Only a separate OS user or a disposable container without credentials closes this."),
        (
            "## Disclosed residuals",
            "Gating is not validator-enforced; stripping both keys before first selection is undetectable.",
        ),
        ("## Disclosed residuals", "The base can move after `READY`."),
        ("## Disclosed residuals", "Retry counts are lost on resume"),
        ("## Disclosed residuals", "The procedure has not been run end to end."),
        ("## Disclosed residuals", "a same-named decoy and branches inside one line"),
        ("## Disclosed residuals", "detection of the trace run itself, are not detected"),
        ("## Disclosed residuals", "Condition 9 is a set of infrastructure paths, not a control for security weakening."),
        (
            "## Disclosed residuals",
            "Condition 7 will not normally fire here: it reads only the task's own `scope` and `acceptance_criteria`, "
            "synthesized from the area and a capped `Location`, and never the diff.",
        ),
        (
            "## Disclosed residuals",
            "The stops specific to security weakening are the Lens A instruction of `reviewer.md` against a "
            "speed-up that removes or loosens validation, authorization, escaping or cryptographic-parameter "
            "code, and human review",
        ),
        ("## Disclosed residuals", "an uppercase version suffix on a short stem, `useAESV2`"),
        # the final-review fix wave
        (
            "## Completion rule and acceptance packet",
            "Any change of head commit or merge-base, a clean rebase or merge-queue integration included, invalidates both "
            "lens approvals and the gate result and acceptance.",
        ),
        ("## Completion rule and acceptance packet", "an unresolved item with evidence `benchmark_gate: latched <gate_sha256>`"),
        (
            "## Completion rule and acceptance packet",
            "is closed as `REJECTED` with a rationale quoting the accepted `head_commit` (`orchestrator.md` §9); nothing closes "
            "them before the rule holds.",
        ),
        ("## Obligations on the caller of compare", "`--no-build-isolation`, into that side's fresh venv."),
        ("## Obligations on the caller of compare", "On the base side only, run `pip check` in the same scrubbed environment"),
        ("## Obligations on the caller of compare", "test it only with `grep -q '^note: '`; a match"),
        ("## Obligations on the caller of compare", "except a `-r` or `-c` line naming a file inside the base tree"),
        ("## Disclosed residuals", "A repository with any submodule or LFS pointer gets no result."),
        ("## Disclosed residuals", "an undeclared import, or a module only an extra provides, still fails only at run"),
        ("## Disclosed residuals", "A daemon started by a head build hook can alter the base venv before its pins are taken"),
        ("## Disclosed residuals", "The result's `digest` and the trace line counts are values the child chooses"),
        ("## Completion rule and acceptance packet", "is excluded and closes only by an explicit human decision quoting it."),
        ("## Obligations on the caller of compare", "every file is mirrored under a fresh `<private>/req/` by its path in the"),
        ("## Obligations on the caller of compare", "or a `grep` exit other than 0 or 1, is no result"),
        (  # the post-run-check note (C4f spec D3)
            "## Gate-result outcome table",
            "A result of the post-run check (`ISOLATION_REJECTED` or `EXPORT_REJECTED` at stage `ran`) replaces the "
            "ending and keeps its own result, reason, detail and stage, but it carries the trace signals of what it "
            "replaces: `trace_mismatch_seen` is true for a pending count mismatch or a replaced `TRACE_MISMATCH` "
            "ending, whatever its `trace`; the replaced ending's `trace_fault` is kept; and a replaced "
            "`TRACE_MISMATCH` with a null `trace` also sets `trace_fault` to its side when that is `base` or `head`.",
        ),
        (
            "## Completion rule and acceptance packet",
            "including `host_check`, `harness_sha256`, `trace_fault`, `trace_mismatch_seen`, `order_salt`, "
            "`benchmark_origin`",
        ),
    ],
)
def test_doc_states_the_review_round_one_requirements(heading, sentence):  # H13
    _assert_sentences(heading, sentence)


def test_the_symbol_function_behaves_as_the_doc_says_for_non_python_locations():  # H13 (the claim, run)
    assert gate_module.benchmark_symbol_from_location("web/orders.ts") is None
    assert gate_module.benchmark_symbol_from_location("orders.ts") is None
    assert gate_module.benchmark_symbol_from_location("orders.rake") == "rake"
    assert gate_module.benchmark_symbol_from_location("app/orders.rake") is None
    assert gate_module.benchmark_symbol_from_location("bin/deploy") == "deploy"
    assert gate_module.benchmark_symbol_from_location("Makefile") == "Makefile"
