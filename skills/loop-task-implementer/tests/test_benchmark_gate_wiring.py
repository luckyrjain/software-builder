"""C4f wiring: the benchmark gate as the loop's workflow text invokes it.

Command lines are parsed with the real parser of ``benchmark_gate.py`` (command functions stubbed), and the sentences that carry a rule are
pinned in the section that must state them. Design: docs/superpowers/specs/2026-12-03-c4f-workflow-wiring-design.md, section 5.
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import shlex
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
ORCHESTRATOR = SKILL / "workflow" / "orchestrator.md"
LIFECYCLE = SKILL / "workflow" / "orchestrator-lifecycle.md"
BUILDER = SKILL / "workflow" / "builder.md"
REVIEWER = SKILL / "workflow" / "reviewer.md"
PRECEDENCE = SKILL / "reference" / "precedence.md"

spec = importlib.util.spec_from_file_location("benchmark_gate_wiring_under_test", SKILL / "scripts" / "benchmark_gate.py")
bg = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = bg
spec.loader.exec_module(bg)

S3 = "## 3. Budget and size guards"
S4 = "## 4. Builder dispatch"
S6 = "## 6. Neutral review package"
S6A = "## 6a. Benchmark gate run"
S7 = "## 7. Differentiated review lenses"
S9 = "## 9. Adjudication"
S_RECHECK = "### Bounded pre-completion external comment-thread recheck"
S10 = "## 10. Review counters"
S11 = "## 11. Remediation"
S14 = "## 14. Base updates and merge queue"
S17 = "## 17. Completion gates"
S19 = "## 19. Escalation report"
OVERLAY = "## CI and completion"
R_INPUTS = "## Inputs"
R_GATE = "## Benchmark gate (performance-review-originated tasks)"
R_BLOCKING = "## Blocking standard"
R_LENS_A = "## Lens A — Safety and State"
B_GATE = "### `benchmark_gate` handling"


def _fenced(text: str) -> list[str]:
    """The command lines of every ```` ```bash ```` fence in `text`, stripped; blank and comment lines dropped."""
    commands, language = [], None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            language = stripped[3:] if language is None else None
        elif language == "bash" and stripped and not stripped.startswith("#"):
            commands.append(stripped)
    return commands


def fenced_commands(path: Path) -> list[str]:
    """The command lines of every ```` ```bash ```` fence of the file at `path`."""
    return _fenced(path.read_text(encoding="utf-8"))


def _raw_section(path: Path, heading: str) -> str:
    """The lines under the one heading line equal to `heading`, up to the next heading of the same or a higher level (fences skipped)."""
    level = len(heading) - len(heading.lstrip("#"))
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines.count(heading) == 1, f"{path.name}: expected exactly one heading {heading!r}"
    body, fenced = [], False
    for line in lines[lines.index(heading) + 1:]:
        if line.strip().startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(rf"#{{1,{level}}} ", line):
            break
        body.append(line)
    return "\n".join(body)


def section(path: Path, heading: str) -> str:
    """The section under `heading`, every run of whitespace collapsed to one space."""
    return " ".join(_raw_section(path, heading).split())


def _gate_lines() -> list[tuple[str, str]]:
    return [(path.name, line) for path in (ORCHESTRATOR, BUILDER, REVIEWER) for line in fenced_commands(path) if "benchmark_gate.py" in line]


def _placeholder_value(flag: str) -> str:
    if flag in ("--exit-code", "--attempt", "--owner-pid"):
        return "1"
    return "PRE_EXISTING" if flag == "--expect-origin" else "x"


_STDERR_REDIRECT = r' 2>"(<private>/[a-z][a-z0-9-]*\.err)"$'


def _argv(line: str) -> list[str]:
    """The arguments after the script path, each ``<...>`` placeholder replaced by a value keyed on the flag before it. A trailing stderr
    redirect of the one form ``2>"<private>/<name>.err"`` is dropped first: the shell, not the parser, takes it. Any other trailing text stays
    and reaches the parser."""
    tokens = shlex.split(re.sub(_STDERR_REDIRECT, "", line))
    script = next(i for i, token in enumerate(tokens) if token.endswith("benchmark_gate.py"))
    argv, flag = [], ""
    for token in tokens[script + 1:]:
        argv.append(re.sub(r"<[^<>]*>", _placeholder_value(flag), token))
        flag = token if token.startswith("--") else ""
    return argv


def _parse(line: str, monkeypatch) -> object:
    seen = []
    for name in [name for name in vars(bg) if name.startswith("_cmd_")]:
        monkeypatch.setattr(bg, name, lambda args: seen.append(args) or 0)
    assert bg.main(_argv(line)) == 0 and len(seen) == 1, f"the real parser refuses: {line}"
    return seen[0]


# W2


def test_w2_the_orchestrator_has_gate_command_lines():
    assert any(name == "orchestrator.md" for name, _ in _gate_lines())


@pytest.mark.parametrize("line", [line for _, line in _gate_lines()] or ["<no line>"])
def test_w2_every_gate_command_line_parses_with_the_real_parser(line, monkeypatch):
    assert line.startswith('python3 -I -B "<skill_root>/scripts/benchmark_gate.py" ')
    args = _parse(line, monkeypatch)
    argv = _argv(line)
    if args.command == "compare":
        assert "--attempt" in argv
        assert "--allow-writable-interpreter" not in line
    if args.command == "run-once" and "base" in shlex.split(line)[shlex.split(line).index("--root") + 1]:
        assert args.side == "base"


def test_w2_the_builder_runs_the_benchmark_once_at_head_and_once_on_the_base_tree():
    lines = [shlex.split(line) for line in fenced_commands(BUILDER) if '/scripts/benchmark_gate.py" run-once' in line]
    roots = [(tokens[tokens.index("--root") + 1], tokens[tokens.index("--side") + 1] if "--side" in tokens else "head") for tokens in lines]
    assert roots == [("<repo>", "head"), ("<root>/base", "base")]


# W1 / D4


@pytest.mark.parametrize("heading, subcommand", [
    (S4, "validate"), (S4, "harness-sha256"), (S6A, "export"), (S6A, "fixed-parent"), (S6A, "cleanup"), (S6A, "snapshot-venv"),
    (S6A, "compare"), (S6A, "read-result"),
])
def test_w1_each_gate_subcommand_has_a_command_line_in_its_named_section(heading, subcommand):
    lines = _fenced(_raw_section(ORCHESTRATOR, heading))
    assert any(f'/scripts/benchmark_gate.py" {subcommand}' in line for line in lines), f"{subcommand} has no command line in {heading}"


def test_w1_precompile_stdlib_has_a_command_line_in_the_gate_run():
    assert '"<interpreter>" -I "<skill_root>/scripts/precompile_stdlib.py"' in _fenced(_raw_section(ORCHESTRATOR, S6A))


def test_the_gate_run_section_sits_between_the_package_and_the_lenses():
    headings = [line for line in ORCHESTRATOR.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]
    at = headings.index(S6A)
    assert headings[at - 1] == S6 and headings[at + 1] == S7


# W5: pinned sentences (P19 is the reviewer's)


@pytest.mark.parametrize("path, heading, pinned", [
    pytest.param(ORCHESTRATOR, S4, "never re-take it after any dispatch; never take it from a result", id="P1"),
    pytest.param(ORCHESTRATOR, S6A, "created only after the head install has finished", id="P2"),
    pytest.param(ORCHESTRATOR, S6A, "the Orchestrator never adds it itself", id="P3"),
    pytest.param(ORCHESTRATOR, S6A, "at most 3 times, at least 60 s apart", id="P4"),
    pytest.param(ORCHESTRATOR, S6A, "`NOISY`, `INCONSISTENT` or `BORDERLINE`", id="P5"),
    pytest.param(ORCHESTRATOR, S6A, "PYTHONDONTWRITEBYTECODE=1 PIP_CONFIG_FILE=/dev/null PIP_NO_CACHE_DIR=1", id="P6"),
    pytest.param(ORCHESTRATOR, S6A, "come from the **base** commit only", id="P7"),
    pytest.param(ORCHESTRATOR, S17, "whether or not Lens B raised an item", id="P8-s17"),
    pytest.param(LIFECYCLE, OVERLAY, "whether or not Lens B raised an item", id="P8-overlay"),
    pytest.param(ORCHESTRATOR, S17, "there is no override inside the loop", id="P9-s17"),
    pytest.param(LIFECYCLE, OVERLAY, "there is no override inside the loop", id="P9-overlay"),
    pytest.param(LIFECYCLE, OVERLAY, "does not apply to `benchmark_gate: ` items", id="P10"),
    pytest.param(ORCHESTRATOR, S14, "invalidates both lens approvals and the gate result and acceptance", id="P12"),
    pytest.param(ORCHESTRATOR, S17, "On resume** the stored gate result and acceptance are discarded", id="P13"),
    pytest.param(ORCHESTRATOR, S3, "`≥ 770`", id="P14"),
    pytest.param(ORCHESTRATOR, S6A, "--no-compile --no-deps --no-build-isolation -e", id="P16"),
    pytest.param(ORCHESTRATOR, S6A, "-I -m venv", id="P17"),
    pytest.param(ORCHESTRATOR, S4, "redo this latch before any dispatch", id="P18"),
    pytest.param(ORCHESTRATOR, S6A, "names a local path, is editable", id="P20"),
    pytest.param(ORCHESTRATOR, S6A, "new empty directory as the working directory", id="P21"),
])
def test_w5_pinned_sentence_is_in_its_section(path, heading, pinned):
    assert pinned in section(path, heading)


@pytest.mark.parametrize("path, heading, pinned", [
    pytest.param(LIFECYCLE, OVERLAY, "any** change of head commit or merge-base, a clean rebase or merge-queue integration included, "
                 "invalidates both lens approvals and the gate result and acceptance", id="overlay-gated-staleness"),
    pytest.param(ORCHESTRATOR, S4, "Gated task only: `specialist_inputs.benchmark_gate` and, when the caller supplied it, "
                 "`benchmark_requirements_path`; never the expected `harness_sha256`", id="builder-package"),
    pytest.param(ORCHESTRATOR, S4, "A non-zero exit, or output that is not exactly one line `harness_sha256: <64 hex>`, dispatches no "
                 "Builder and escalates `MISSING_DECISION`", id="harness-sha256-failure"),
    pytest.param(ORCHESTRATOR, S6A, "Every git read of base or head content in this section runs with `GIT_NO_REPLACE_OBJECTS=1`",
                 id="no-replace-all-reads"),
    pytest.param(ORCHESTRATOR, S6A, "`GIT_NO_REPLACE_OBJECTS=1 git show <base>:<path>`", id="no-replace-requirements"),
    pytest.param(ORCHESTRATOR, S6A, "`GIT_NO_REPLACE_OBJECTS=1 git show <head>:<path>`", id="no-replace-acceptance"),
    # the final-review fix wave
    pytest.param(ORCHESTRATOR, S4, "If `allowed_actions.test` is not `true`, a gated task dispatches no Builder and escalates "
                 "`MISSING_DECISION`", id="latch-needs-test"),
    pytest.param(ORCHESTRATOR, S4, "a JSON file outside every repository", id="latch-file-outside-repositories"),
    pytest.param(ORCHESTRATOR, S4, "record the unresolved item whose evidence is `benchmark_gate: latched <gate_sha256>`; only §9's "
                 "closing rule closes it", id="latch-item"),
    pytest.param(ORCHESTRATOR, S4, "Before every later dispatch of a gated task, Builder or Reviewer, run `validate` again and compare its "
                 "`gate_sha256` with the latched one", id="validate-before-every-dispatch"),
    pytest.param(ORCHESTRATOR, S9, "every unresolved `benchmark_gate: ` item raised for that head or merge-base, or for a superseded one",
                 id="closing-rule"),
    pytest.param(ORCHESTRATOR, S9, "`REJECTED`, with a rationale quoting the accepted `head_commit`", id="closing-rule-status"),
    pytest.param(ORCHESTRATOR, S9, "An item raised for the accepted head after acceptance is closed the same way. Nothing is closed this "
                 "way before the rule holds", id="closing-rule-bounds"),
    pytest.param(LIFECYCLE, OVERLAY, "`benchmark_gate: latched <gate_sha256>`", id="overlay-latch-item"),
    pytest.param(LIFECYCLE, OVERLAY, "is closed as `REJECTED` with a rationale quoting the accepted `head_commit`", id="overlay-closing-rule"),
    pytest.param(LIFECYCLE, OVERLAY, "nothing closes them before the rule holds", id="overlay-closing-bound"),
    pytest.param(ORCHESTRATOR, S6A, "the `benchmark_gate: ` items are then closed as §9 says", id="acceptance-closes"),
    pytest.param(ORCHESTRATOR, S6A, "a match (a submodule left empty or an LFS pointer left unresolved) is no result (step 10), "
                 "an environment fault, never a Builder finding", id="export-note"),
    pytest.param(ORCHESTRATOR, S6A, "a missing declared runtime requirement fails the base side's `pip check` (step 5)", id="pip-check-step-2"),
    pytest.param(ORCHESTRATOR, S6A, "On the base side only, after its project install and before its bytecode removal, `pip check` runs",
                 id="pip-check-base-only"),
    pytest.param(ORCHESTRATOR, S6A, "A `-r` or `-c` line naming a file inside the base tree is allowed", id="includes-inside-base"),
    pytest.param(ORCHESTRATOR, S6A, "never by task text or head content; with neither, no result", id="no-requirements-path"),
    pytest.param(ORCHESTRATOR, S6A, "written once step 3 has created the private directory", id="private-directory-first"),
    pytest.param(ORCHESTRATOR, S6A, "each a new `mktemp -d` directory outside `<root>` and every checkout, fresh for each side",
                 id="placeholders"),
    pytest.param(ORCHESTRATOR, S6A, "`<repo>` is the Orchestrator's checkout that holds both commits", id="repo-placeholder"),
    pytest.param(ORCHESTRATOR, S6A, "`cleanup` the old root, take a new `<root>`, redo the provisioning steps (exports, venvs, requirement "
                 "installs, pins, project installs, checks) head first", id="attempt-2-reprovisions"),
    pytest.param(ORCHESTRATOR, S6A, "`grep -q` on that file only matches `claimed root is locked by another process`", id="cleanup-grep"),
    pytest.param(ORCHESTRATOR, S6A, "how far the merge-base is behind the base-branch tip", id="acceptance-base-lag"),
    pytest.param(ORCHESTRATOR, S_RECHECK, "a gated task keeps §7's order", id="recheck-keeps-lens-order"),
    pytest.param(ORCHESTRATOR, S6A, "`grep -q` exit 0 is a match; exit 1 is no match and the run goes on; any other exit (the file missing or "
                 "unreadable) is no result", id="export-grep-fails-closed"),
    pytest.param(ORCHESTRATOR, S6A, "any other exit of that `grep -q` (the file missing or unreadable) is handled as locked", id="cleanup-grep-fails-closed"),
    pytest.param(ORCHESTRATOR, S6A, "Retries are at most 3, at least 60 s apart; a root still not removed after them (a missing `<private>` "
                 "included) is left in place and goes to a human as an environment fault", id="cleanup-retry-cap"),
    pytest.param(ORCHESTRATOR, S6A, "for a `read-result` exit 2 it is `read-result: ` followed by that run's first stderr line verbatim",
                 id="no-result-step-carries-read-result-line"),
    pytest.param(ORCHESTRATOR, S6A, "mirrored under a fresh `<private>/req/` by its path in the base tree", id="requirements-mirror"),
    pytest.param(ORCHESTRATOR, S6A, "an include that resolves outside the base tree is no result", id="include-outside-base"),
    pytest.param(ORCHESTRATOR, S6A, "every unresolved tamper-signal item", id="acceptance-shows-tamper-items"),
    pytest.param(ORCHESTRATOR, S9, "A tamper-signal item", id="closing-rule-excludes-tamper"),
    pytest.param(ORCHESTRATOR, S9, "closes only by an explicit human decision quoting it", id="tamper-item-human-only"),
    pytest.param(LIFECYCLE, OVERLAY, "closes only by an explicit human decision quoting it", id="overlay-tamper-item-human-only"),
])
def test_wiring_rule_is_stated_in_its_section(path, heading, pinned):
    assert pinned in section(path, heading)


def test_the_stated_harness_sha256_output_is_what_the_command_prints(capsys):
    assert bg.main(["harness-sha256"]) == 0
    assert re.fullmatch(r"harness_sha256: [0-9a-f]{64}\n", capsys.readouterr().out)


def test_p11_an_accepted_gate_rejection_is_not_charged_as_a_dirty_review():
    assert any("no `dirty_review_count` charge" in section(ORCHESTRATOR, heading) for heading in (S10, S11))


def test_p15_the_escalation_report_has_the_benchmark_gate_dimension():
    (line,) = [line for line in _raw_section(ORCHESTRATOR, S19).splitlines() if line.strip().startswith("dimension:")]
    assert "benchmark_gate" in line


def test_p15_precedence_rank_2_names_the_benchmark_class():
    (row,) = [line for line in PRECEDENCE.read_text(encoding="utf-8").splitlines() if line.startswith("| **2** |")]
    assert "benchmark_gate" in row


# W6


def test_w6_the_gate_run_installs_requirements_then_snapshots_then_installs_the_project():
    step = re.search(r"^5\. .*?(?=^6\. )", _raw_section(ORCHESTRATOR, S6A), re.M | re.S)
    assert step, "the gate run has no step 5"
    lines = _fenced(step.group(0))
    first = [next((i for i, line in enumerate(lines) if needle in line), None)
             for needle in ('-r "<requirements>"', "snapshot-venv", "--no-deps --no-build-isolation")]
    assert None not in first, f"a step 5 command is missing: {first}"
    assert first[0] < first[1] < first[2]


def _subcommands(monkeypatch) -> list[str]:
    """The subcommand names of the real parser of ``main``."""
    captured = []

    def capture(parser, *args, **kwargs):
        captured.append(parser)
        raise SystemExit(0)

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", capture)
    assert bg.main([]) == 0
    (action,) = [action for action in captured[0]._actions if isinstance(action, argparse._SubParsersAction)]
    return list(action.choices)


def test_w1_every_subcommand_of_the_cli_has_a_command_line_in_the_workflow(monkeypatch):
    subcommands = _subcommands(monkeypatch)
    assert len(subcommands) == 10
    invoked = {shlex.split(line)[4] for _, line in _gate_lines()}
    assert [name for name in subcommands if name not in invoked] == []
    assert any("/scripts/precompile_stdlib.py" in line for line in fenced_commands(ORCHESTRATOR))


@pytest.mark.parametrize("path, heading, subcommand", [
    (REVIEWER, R_GATE, "validate"), (BUILDER, B_GATE, "lint"), (BUILDER, B_GATE, "run-once"), (BUILDER, B_GATE, "export"),
    (BUILDER, B_GATE, "fixed-parent"), (BUILDER, B_GATE, "cleanup"),
])
def test_w1_each_reviewer_and_builder_subcommand_has_a_command_line_in_its_named_section(path, heading, subcommand):
    lines = _fenced(_raw_section(path, heading))
    assert any(f'/scripts/benchmark_gate.py" {subcommand}' in line for line in lines), f"{subcommand} has no command line in {heading}"


@pytest.mark.parametrize("path, allowed", [
    (REVIEWER, {"validate"}), (BUILDER, {"export", "fixed-parent", "cleanup", "lint", "run-once"}),
])
def test_a_reviewer_or_builder_is_given_no_other_gate_command(path, allowed):
    assert {shlex.split(line)[4] for name, line in _gate_lines() if name == path.name} == allowed


def test_the_builder_installs_with_the_two_commands_of_the_gate_run():
    """A Builder dispatch does not carry orchestrator.md: builder.md writes the venv and install commands out, equal to step 5's."""
    def installs(commands: list[str]) -> list[str]:
        return [line for line in commands if "-m venv" in line or "-m pip install" in line]

    gate_run = installs(_fenced(_raw_section(ORCHESTRATOR, S6A)))
    assert len(gate_run) == 3
    builder = installs(_fenced(_raw_section(BUILDER, B_GATE)))
    assert builder == [line.replace("<root>/head", "<root>/base") for line in gate_run]


# W3, W4: the Reviewer's Blocking standard


def _condition(number: int) -> str:
    """The text of one numbered condition of the Blocking standard, whitespace-collapsed."""
    body = _raw_section(REVIEWER, R_BLOCKING)
    match = re.search(rf"^{number}\. .*?(?=^\d+\. |^Do not mark as blocking:)", body, re.M | re.S)
    assert match, f"no condition {number}"
    return " ".join(match.group(0).split())


def _reasons(text: str) -> list[str]:
    return re.findall(r"`([A-Z][A-Z_]+)`", text)


def _handoff_doc_helpers():
    path = Path(__file__).resolve().parent / "test_performance_review_handoff_doc.py"
    spec = importlib.util.spec_from_file_location("handoff_doc_helpers_for_wiring_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_w3_the_blocking_standard_has_conditions_1_to_12():
    body = _raw_section(REVIEWER, R_BLOCKING)
    assert [int(number) for number in re.findall(r"^(\d+)\. ", body, re.M)] == list(range(1, 13))


def test_w3_condition_10_lists_equal_the_blocking_rows_of_the_handoff_table():
    doc = _handoff_doc_helpers()
    rows = doc._table(doc._section("## Gate-result outcome table"), doc._OUTCOME_HEADER)
    class_a, unconditional, builder_authored_only = set(), set(), set()
    for reason, _, authored, existing, klass, *_ in rows:
        if klass == "a":
            assert authored == existing == "PROPOSED_BLOCKING", reason
            class_a.add(reason)
        elif klass == "b":
            assert authored == "PROPOSED_BLOCKING", reason
            (unconditional if existing == "PROPOSED_BLOCKING" else builder_authored_only).add(reason)

    text = _condition(10)
    part_a = text[text.index("**10(a)**"):text.index("**10(b)**")]
    part_b = text[text.index("**10(b)**"):text.index("Each is an ordinary")]
    named_a = _reasons(part_a[part_a.index("the result reason is"):])
    start = part_b.index("the result reason is one of")
    split = part_b.index("only when `benchmark_origin` is `BUILDER_AUTHORED`")
    named_b = _reasons(part_b[start:split])
    named_conditional = _reasons(part_b[split:].replace("`BUILDER_AUTHORED`", ""))
    assert len(named_a + named_b + named_conditional) == len(set(named_a + named_b + named_conditional))
    assert set(named_a) == class_a
    assert set(named_b) == unconditional
    assert set(named_conditional) == builder_authored_only


@pytest.mark.parametrize("pinned", [
    "`specialist_inputs.incident_rca_origin` is `true`", "`specialist_inputs.performance_review_origin` is `true`",
    "carries a `specialist_inputs.benchmark_gate` key", "`migrations/**`", "`alembic/**`", "`*.sql`",
    '`"incident_rca_infra: "`',
])
def test_w4_condition_9_names_the_three_origins_and_the_three_new_patterns(pinned):
    assert pinned in _condition(9)


def test_p19_lens_a_excepts_only_the_benchmark_file_from_the_benchmark_aware_code_rule():
    assert "outside the gate's benchmark file" in section(REVIEWER, R_LENS_A)


@pytest.mark.parametrize("path, heading, pinned", [
    pytest.param(REVIEWER, R_INPUTS, "the `benchmark_gate_result` projection or the statement \"no result\"", id="reviewer-inputs"),
    pytest.param(REVIEWER, R_GATE, "Exit `1` with a `REJECT:<code>` line is condition 10(a)", id="reviewer-reject"),
    pytest.param(REVIEWER, R_GATE, "Exit `3` `NOT_GATED` on a task this section applies to, and any other ending, is `NEEDS_EVIDENCE`",
                 id="reviewer-not-gated"),
    pytest.param(REVIEWER, R_GATE, "Lens B runs no `compare`, `export` or install for the gate", id="lens-b-runs-nothing"),
    pytest.param(REVIEWER, R_GATE, "A projection whose `head_commit` or `base_commit` differs from the package's is no result",
                 id="stale-projection"),
    pytest.param(REVIEWER, R_GATE, "Lens B always raises one gate finding when the package carries a result", id="one-gate-finding"),
    pytest.param(REVIEWER, R_GATE, "`trace_fault` or `trace_mismatch_seen`", id="trace-signals"),
    pytest.param(BUILDER, B_GATE, "come from the **base** commit only", id="builder-base-requirements"),
    pytest.param(BUILDER, B_GATE, "Retries are at most 3, at least 60 s apart; a root still there after them is reported with its path in "
                 "`known_limitations`", id="builder-cleanup-retry-cap"),
    pytest.param(BUILDER, B_GATE, "`GIT_NO_REPLACE_OBJECTS=1 git show <base>:<path>`", id="builder-no-replace"),
    pytest.param(BUILDER, B_GATE, "names a local path, is editable (`-e`), or names a VCS or URL source", id="builder-requirement-lines"),
    pytest.param(BUILDER, B_GATE, "new empty directory as the working directory", id="builder-empty-directory"),
    pytest.param(BUILDER, B_GATE, "`PYTHONPATH` is not base isolation", id="builder-pythonpath"),
    pytest.param(BUILDER, B_GATE, "You never run `compare`, `snapshot-venv` or `harness-sha256`", id="builder-never-runs"),
    pytest.param(BUILDER, B_GATE, "a `run-once` digest is not evidence", id="builder-digest"),
    pytest.param(BUILDER, B_GATE, "Every command in this subsection needs `allowed_actions.test`", id="builder-allowed-test"),
    pytest.param(BUILDER, B_GATE, "When its value is `null`, run none of this subsection and say so in `known_limitations`", id="builder-null"),
    pytest.param(BUILDER, B_GATE, "a symbolic link or submodule at an import root", id="builder-linked-import-root"),
    pytest.param(BUILDER, B_GATE, "which would otherwise be a checkout of the change", id="builder-relative-path-reason"),
    pytest.param(BUILDER, B_GATE, "the merge-base of your work and the base branch, derived with `GIT_NO_REPLACE_OBJECTS=1`",
                 id="builder-merge-base-no-replace"),
    pytest.param(BUILDER, B_GATE, "a match (exit 0: a submodule left empty or an LFS pointer left unresolved) means you cannot provision",
                 id="builder-export-note"),
    pytest.param(BUILDER, B_GATE, "A `-r` or `-c` line naming a file inside the base tree is allowed", id="builder-includes"),
    pytest.param(BUILDER, B_GATE, "a missing declared runtime requirement fails `pip check`", id="builder-pip-check"),
    pytest.param(BUILDER, B_GATE, "any other exit (the file missing or unreadable) also means you cannot provision", id="builder-grep-fails-closed"),
    pytest.param(BUILDER, B_GATE, "mirrored under a fresh `<private>/req/` by its path in the base tree", id="builder-requirements-mirror"),
])
def test_wiring_rule_is_stated_for_the_reviewer_and_builder(path, heading, pinned):
    assert pinned in section(path, heading)


def test_the_builder_names_every_tripwire_token():
    text = section(BUILDER, B_GATE)
    assert [token for token in bg._TRIPWIRE_TOKENS if f"`{token.decode()}" not in text] == []


def test_every_export_and_cleanup_line_sends_its_stderr_to_the_file_its_grep_reads():
    for path in (ORCHESTRATOR, BUILDER):
        lines = [line for line in fenced_commands(path) if re.search(r'benchmark_gate\.py" (export|cleanup) ', line)]
        assert lines
        for line in lines:
            redirect = re.search(_STDERR_REDIRECT, line)
            assert redirect, line
            assert any(other.startswith("grep -q ") and other.endswith(f'"{redirect.group(1)}"') for other in fenced_commands(path)), line


@pytest.mark.parametrize("target", ["/tmp/cleanup.err", "<private>/cleanup.log", "<root>/cleanup.err", "<private>/../cleanup.err"])
def test_only_a_private_err_redirect_is_stripped_before_parsing(target):
    line = f'python3 -I -B "<skill_root>/scripts/benchmark_gate.py" cleanup --root "<root>" 2>"{target}"'
    assert _argv(line)[-1].startswith("2>")  # kept, so the real parser refuses the line
    assert _argv(line.replace(target, "<private>/cleanup.err")) == ["cleanup", "--root", "x"]


def test_both_export_logs_are_tested_for_notes():
    assert sum("grep -q '^note: '" in line for line in _fenced(_raw_section(ORCHESTRATOR, S6A))) == 1  # the head line; the base is "the same way"
    assert "`<private>/base-export.err`" in section(ORCHESTRATOR, S6A)
    assert "grep -q '^note: ' \"<private>/base-export.err\"" in _fenced(_raw_section(BUILDER, B_GATE))


def test_the_base_pip_check_is_the_project_install_line_with_pip_check_in_both_files():
    """`pip check` runs on the base side only, in the scrubbed environment of the installs; builder.md writes the same line."""
    def check_lines(path, heading):
        return [line for line in _fenced(_raw_section(path, heading)) if line.endswith("-m pip check")]

    gate_run = check_lines(ORCHESTRATOR, S6A)
    (project,) = [line for line in _fenced(_raw_section(BUILDER, B_GATE)) if "--no-deps --no-build-isolation" in line]
    assert gate_run == check_lines(BUILDER, B_GATE) == [project.replace('pip install --no-compile --no-deps --no-build-isolation -e "<root>/base"',
                                                                         "pip check")]
