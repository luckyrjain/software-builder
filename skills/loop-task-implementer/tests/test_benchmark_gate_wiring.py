"""C4f wiring: the benchmark gate as the loop's workflow text invokes it.

Command lines are parsed with the real parser of ``benchmark_gate.py`` (command functions stubbed), and the sentences that carry a rule are
pinned in the section that must state them. Design: docs/superpowers/specs/2026-12-03-c4f-workflow-wiring-design.md, section 5.
"""

from __future__ import annotations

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
S10 = "## 10. Review counters"
S11 = "## 11. Remediation"
S14 = "## 14. Base updates and merge queue"
S17 = "## 17. Completion gates"
S19 = "## 19. Escalation report"
OVERLAY = "## CI and completion"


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


def _argv(line: str) -> list[str]:
    """The arguments after the script path, each ``<...>`` placeholder replaced by a value keyed on the flag before it."""
    tokens = shlex.split(line)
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


# W1 / D4: the orchestrator rows (the reviewer and builder rows complete W1)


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
             for needle in ("-r <requirements>", "snapshot-venv", "--no-deps --no-build-isolation")]
    assert None not in first, f"a step 5 command is missing: {first}"
    assert first[0] < first[1] < first[2]
