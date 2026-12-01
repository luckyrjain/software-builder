"""`precompile_stdlib.py`: it must leave every importable stdlib module with current bytecode, or say that it did not."""

from __future__ import annotations

import importlib.util
import os
import py_compile
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "precompile_stdlib.py"


def _load():
    spec = importlib.util.spec_from_file_location("precompile_stdlib_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def tool(monkeypatch):
    # the skill's make target exports PYTHONPYCACHEPREFIX; the tool refuses to run with one, as it must
    monkeypatch.setattr(sys, "pycache_prefix", None)
    return _load()


def _tree(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def _cached(path: Path) -> Path:
    return Path(importlib.util.cache_from_source(str(path)))


def test_compiles_every_module_including_nested_site_packages_but_not_the_top_level_one(tool, tmp_path):
    root = _tree(tmp_path, {"a.py": "x = 1\n", "pkg/b.py": "y = 2\n", "pkg/site-packages/c.py": "z = 3\n",
                            "site-packages/d.py": "w = 4\n"})
    assert tool.main(str(root)) == 0
    assert all(_cached(root / name).is_file() for name in ("a.py", "pkg/b.py", "pkg/site-packages/c.py"))
    assert not _cached(root / "site-packages" / "d.py").exists()


@pytest.mark.parametrize("directory", ["test", "pkg/tests"])
def test_a_file_that_cannot_compile_in_a_test_directory_is_tolerated(tool, tmp_path, directory):
    root = _tree(tmp_path, {"a.py": "x = 1\n", f"{directory}/bad.py": "def (:\n", f"{directory}/good.py": "y = 1\n"})
    assert tool.main(str(root)) == 0
    assert _cached(root / "a.py").is_file() and _cached(root / directory / "good.py").is_file()


def test_a_module_left_without_bytecode_fails_and_is_named(tool, tmp_path, capsys):
    root = _tree(tmp_path, {"a.py": "x = 1\n", "pkg/bad.py": "def (:\n"})
    assert tool.main(str(root)) == 1
    assert os.path.join("pkg", "bad.py") in capsys.readouterr().err


@pytest.mark.skipif(getattr(os, "geteuid", lambda: 0)() == 0, reason="needs a user who cannot write a read-only directory")
def test_an_unwritable_stdlib_fails(tool, tmp_path):
    root = _tree(tmp_path / "lib", {"a.py": "x = 1\n"})
    root.chmod(0o555)
    try:
        assert tool.main(str(root)) == 1
    finally:
        root.chmod(0o755)


def test_bytecode_whose_source_changed_size_but_not_mtime_is_rewritten(tool, tmp_path):
    # compileall compares only the mtime; an import also compares the size, and would rewrite the .pyc after the pin
    root = _tree(tmp_path, {"a.py": "x = 1\n"})
    source = root / "a.py"
    stamp = source.stat().st_mtime_ns
    py_compile.compile(str(source), doraise=True)
    source.write_text("x = 100000\n")
    os.utime(source, ns=(stamp, stamp))
    assert tool.main(str(root)) == 0
    header = _cached(source).read_bytes()[:16]
    assert int.from_bytes(header[12:16], "little") == source.stat().st_size


@pytest.mark.parametrize("attribute, value", [("pycache_prefix", "/nonexistent-prefix"), ("flags", "optimized")])
def test_refuses_settings_that_would_write_the_wrong_files(tool, tmp_path, monkeypatch, attribute, value):
    root = _tree(tmp_path, {"a.py": "x = 1\n"})
    if attribute == "flags":
        monkeypatch.setattr(tool, "_optimize_level", lambda: 1)
    else:
        monkeypatch.setattr(sys, attribute, value)
    assert tool.main(str(root)) == 2
    assert not (root / "__pycache__").exists()


def test_isolated_mode_ignores_the_environment_and_the_current_directory(tmp_path):
    root = _tree(tmp_path / "lib", {"a.py": "x = 1\n"})
    hostile = _tree(tmp_path / "cwd", {"compileall.py": "raise SystemExit('shadowed')\n"})
    env = {**os.environ, "PYTHONPYCACHEPREFIX": str(tmp_path / "prefix"), "PYTHONOPTIMIZE": "1"}
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), str(root)], cwd=hostile, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert (root / "__pycache__" / f"a.{sys.implementation.cache_tag}.pyc").is_file()
