"""A workflow that runs the test suites must byte-compile the runner's stdlib first.

The benchmark gate's interpreter pin covers the stdlib's ``__pycache__``. The runner's
interpreter is writable and shared by every ``lint-suites`` target, so a stdlib module
imported for the first time by any of them writes a ``.pyc`` and changes the pin while a
real-pytest benchmark gate test is comparing (``INTERPRETER_CHANGED``). With the stdlib
compiled first, an ordinary import has nothing to write.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
COMMAND = "python3 -I skills/loop-task-implementer/scripts/precompile_stdlib.py"


@pytest.mark.parametrize("workflow_file, job_name, suite_script, suite_env", [
    ("lint.yml", "lint-suites", 'make -j"$(nproc)" --output-sync=target lint-suites', {"PYTEST_XDIST_WORKERS"}),
    ("release.yml", "release", "make lint\nmake package-release", {"GH_TOKEN"}),  # `make lint` includes lint-suites
])
def test_the_stdlib_is_compiled_immediately_before_the_suites(workflow_file, job_name, suite_script, suite_env) -> None:
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / workflow_file).read_text(encoding="utf-8"))
    job = workflow["jobs"][job_name]
    # job-level switches that would skip the step, tolerate its failure or replace its shell
    assert not {"if", "continue-on-error", "defaults", "env"} & set(job)
    assert not {"defaults", "env"} & set(workflow)
    steps = job["steps"]
    found = [index for index, step in enumerate(steps) if step.get("run", "").strip() == COMMAND]
    assert len(found) == 1, f"{workflow_file} needs exactly one step whose whole script is: {COMMAND}"
    at = found[0]
    # only the release job may be conditional, and only on the script existing in the tag being released
    allowed = {"name", "run"}
    if workflow_file == "release.yml":
        assert steps[at].get("if") == f"hashFiles('{COMMAND.split()[-1]}') != ''"
        allowed |= {"if"}
    assert set(steps[at]) <= allowed
    runs = [step.get("run", "") for step in steps]
    assert next(index for index, run in enumerate(runs) if "pip install --require-hashes" in run) < at
    assert not [run for run in runs[:at] if "make " in run or "pytest" in run]
    # nothing may come between: another setup-python, or a step removing __pycache__, would undo it
    # the whole script: no extra command in the step can undo the compile or tolerate the suites' failure
    suites = [index for index, run in enumerate(runs) if run.strip() == suite_script]
    assert suites, f"no step in {workflow_file} runs the suites"
    assert suites[0] == at + 1, steps[at + 1:suites[0]]
    assert not {"if", "continue-on-error", "shell"} & set(steps[suites[0]])
    assert set(steps[suites[0]].get("env", {})) <= suite_env  # MAKEFLAGS: -i, say, would ignore failing recipes
    assert (ROOT / COMMAND.split()[-1]).is_file()
