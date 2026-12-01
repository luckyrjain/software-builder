"""`lint-suites` must byte-compile the runner's stdlib before any pytest target runs.

The benchmark gate's interpreter pin covers the stdlib's ``__pycache__``. The runner's
interpreter is writable and shared by every ``lint-suites`` target, so a stdlib module
imported for the first time by any of them writes a ``.pyc`` and changes the pin while a
real-pytest benchmark gate test is comparing (``INTERPRETER_CHANGED``). Compiling the
stdlib first leaves nothing for those imports to write.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _lint_suites_job() -> str:
    text = (ROOT / ".github" / "workflows" / "lint.yml").read_text(encoding="utf-8")
    after = text.split("\n  lint-suites:\n", 1)[1]
    job: list[str] = []
    for line in after.splitlines():
        if line.startswith("  ") and not line.startswith("   ") and line.rstrip().endswith(":"):
            break  # the next job
        job.append(line)
    return "\n".join(job)


def test_lint_suites_compiles_the_stdlib_after_installing_and_before_testing() -> None:
    job = _lint_suites_job()
    assert "python3 -m compileall" in job, "lint-suites does not precompile the stdlib"
    install = job.index("pip install --require-hashes")
    compile_at = job.index("python3 -m compileall")
    suites = job.index("lint-suites", job.index("- name: make lint-suites") + len("- name: make "))
    assert install < compile_at < suites
    assert 'sysconfig.get_path("stdlib")' in job
