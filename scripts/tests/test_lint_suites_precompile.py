"""`lint-suites` must byte-compile the runner's stdlib before any test target runs.

The benchmark gate's interpreter pin covers the stdlib's ``__pycache__``. The runner's
interpreter is writable and shared by every ``lint-suites`` target, so a stdlib module
imported for the first time by any of them writes a ``.pyc`` and changes the pin while a
real-pytest benchmark gate test is comparing (``INTERPRETER_CHANGED``). With the stdlib
compiled first, an ordinary import has nothing to write.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
COMMAND = "python3 -I skills/loop-task-implementer/scripts/precompile_stdlib.py"


def test_lint_suites_compiles_the_stdlib_after_installing_and_before_testing() -> None:
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "lint.yml").read_text(encoding="utf-8"))
    job = workflow["jobs"]["lint-suites"]
    steps = job["steps"]
    found = [index for index, step in enumerate(steps) if step.get("run", "").strip() == COMMAND]
    assert len(found) == 1, f"lint-suites needs exactly one step whose whole script is: {COMMAND}"
    at = found[0]
    # a skipped, tolerated or redirected step would leave the stdlib uncompiled without failing the job
    assert set(steps[at]) <= {"name", "run"}
    runs = [step.get("run", "") for step in steps]
    install = next(index for index, run in enumerate(runs) if "pip install --require-hashes" in run)
    assert install < at
    assert not [run for run in runs[:at] if "make " in run or "pytest" in run]
    assert any("lint-suites" in run for run in runs[at + 1:])
    assert (ROOT / COMMAND.split()[-1]).is_file()
