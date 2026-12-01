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
    """A small stdlib: ``files`` plus the ``os.py`` that marks a directory as one."""
    for name, text in {"os.py": "", **files}.items():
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


@pytest.mark.parametrize("directory", ["test", "pkg/tests", "test/sub", "pkg/tests/data/deeper"])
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


def test_refuses_a_pycache_prefix(tool, tmp_path, monkeypatch):
    root = _tree(tmp_path, {"a.py": "x = 1\n"})
    monkeypatch.setattr(sys, "pycache_prefix", "/nonexistent-prefix")
    assert tool.main(str(root)) == 2
    assert not (root / "__pycache__").exists()


def test_refuses_a_real_optimized_interpreter(tmp_path):
    root = _tree(tmp_path, {"a.py": "x = 1\n"})
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTHON")}
    done = subprocess.run([sys.executable, "-O", "-B", str(SCRIPT), str(root)], env=env, capture_output=True, text=True)
    assert done.returncode == 2, done.stderr
    assert not (root / "__pycache__").exists()


def test_without_an_argument_it_compiles_this_interpreters_stdlib(tool, tmp_path, monkeypatch):
    # how CI and operators run it
    root = _tree(tmp_path / "lib", {"a.py": "x = 1\n"})
    asked = []
    monkeypatch.setattr(tool.sysconfig, "get_path", lambda name: asked.append(name) or str(root))
    monkeypatch.chdir(tmp_path)
    assert tool.run([]) == 0
    assert asked == ["stdlib"] and _cached(root / "a.py").is_file()


@pytest.mark.parametrize("arguments", [["--help"], ["--check"], [""], ["a", "b"], ["{root}", "{root}"], ["{missing}"], ["{empty}"],
                                       ["{file}"]])
def test_a_wrong_invocation_is_not_a_success(tool, tmp_path, monkeypatch, arguments, capsys):
    root = _tree(tmp_path / "lib", {"a.py": "x = 1\n"})
    (tmp_path / "empty").mkdir()
    names = {"root": root, "missing": tmp_path / "pytohn3.12", "empty": tmp_path / "empty", "file": root / "a.py"}
    monkeypatch.chdir(root)  # a stdlib-looking current directory must not rescue a bad argument
    assert tool.run([argument.format(**names) for argument in arguments]) == 2
    assert "byte-compiled" not in capsys.readouterr().out
    assert not (root / "__pycache__").exists()


@pytest.mark.skipif(getattr(os, "geteuid", lambda: 0)() == 0, reason="needs a user who cannot list a closed directory")
def test_a_directory_that_cannot_be_listed_fails(tool, tmp_path):
    root = _tree(tmp_path / "lib", {"closed/b.py": "y = 2\n"})
    (root / "closed").chmod(0)
    try:
        assert tool.main(str(root)) == 1
    finally:
        (root / "closed").chmod(0o755)


@pytest.mark.skipif(getattr(os, "geteuid", lambda: 0)() == 0, reason="needs a user who cannot enter a closed directory")
def test_a_directory_that_can_be_listed_but_not_entered_fails(tool, tmp_path, capsys):
    root = _tree(tmp_path / "lib", {"closed/b.py": "y = 2\n"})
    (root / "closed").chmod(0o444)
    try:
        assert tool.main(str(root)) == 1
        assert os.path.join("closed", "b.py") in capsys.readouterr().err
    finally:
        (root / "closed").chmod(0o755)


def test_a_dangling_link_is_not_a_module(tool, tmp_path):
    root = _tree(tmp_path, {})
    (root / "gone.py").symlink_to(root / "nowhere")
    assert tool.main(str(root)) == 0


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs FIFOs")
def test_a_special_file_named_like_a_module_is_left_alone(tool, tmp_path):
    root = _tree(tmp_path, {})
    os.mkfifo(root / "pipe.py")
    assert tool.main(str(root)) == 0


def _cannot_write(tool, monkeypatch):
    """What the check sees when nothing can be written (an unwritable stdlib), for root too."""
    monkeypatch.setattr(tool.compileall, "compile_dir", lambda *a, **k: False)
    monkeypatch.setattr(tool.py_compile, "compile", lambda *a, **k: None)


def _compiled(root: Path, mode=py_compile.PycInvalidationMode.TIMESTAMP) -> Path:
    for source in root.rglob("*.py"):
        py_compile.compile(str(source), doraise=True, invalidation_mode=mode)
    return root


@pytest.mark.parametrize("mode", list(py_compile.PycInvalidationMode))
def test_current_bytecode_that_cannot_be_rewritten_passes(tool, tmp_path, monkeypatch, mode):
    root = _compiled(_tree(tmp_path, {"a.py": "x = 1\n"}), mode)
    _cannot_write(tool, monkeypatch)
    assert tool.main(str(root)) == 0


def _older_mtime(source: Path, pyc: Path):
    stamp = source.stat().st_mtime_ns + 5_000_000_000
    os.utime(source, ns=(stamp, stamp))


def _other_size(source: Path, pyc: Path):
    stamp = source.stat().st_mtime_ns
    source.write_text("x = 100000\n")
    os.utime(source, ns=(stamp, stamp))


def _other_magic(source: Path, pyc: Path):
    pyc.write_bytes(b"\0\0\r\n" + pyc.read_bytes()[4:])


def _unknown_flags(source: Path, pyc: Path):
    data = pyc.read_bytes()
    pyc.write_bytes(data[:4] + (8).to_bytes(4, "little") + data[8:])


def _truncated(source: Path, pyc: Path):
    # eight bytes with the unchecked-hash flag word: only the length shows it is not a whole header
    data = pyc.read_bytes()
    pyc.write_bytes(data[:4] + (1).to_bytes(4, "little"))


@pytest.mark.parametrize("spoil", [_older_mtime, _other_size, _other_magic, _unknown_flags, _truncated])
def test_bytecode_an_import_would_rewrite_fails_when_it_cannot_be_rewritten(tool, tmp_path, monkeypatch, spoil):
    root = _compiled(_tree(tmp_path, {"a.py": "x = 1\n"}))
    spoil(root / "a.py", _cached(root / "a.py"))
    _cannot_write(tool, monkeypatch)
    assert tool.main(str(root)) == 1


@pytest.mark.parametrize("mode, expected", [(py_compile.PycInvalidationMode.CHECKED_HASH, 1),
                                            (py_compile.PycInvalidationMode.UNCHECKED_HASH, 0)])
def test_a_hash_pyc_is_stale_only_if_an_import_checks_it(tool, tmp_path, monkeypatch, mode, expected):
    root = _compiled(_tree(tmp_path, {"a.py": "x = 1\n"}), mode)
    (root / "a.py").write_text("x = 2\n")
    _cannot_write(tool, monkeypatch)
    assert tool.main(str(root)) == expected


def test_a_missing_module_in_a_nested_site_packages_fails(tool, tmp_path, monkeypatch):
    root = _compiled(_tree(tmp_path, {"pkg/a.py": "x = 1\n"}))
    (root / "pkg" / "site-packages").mkdir()
    (root / "pkg" / "site-packages" / "c.py").write_text("z = 3\n")
    _cannot_write(tool, monkeypatch)
    assert tool.main(str(root)) == 1


def test_a_size_only_mismatch_is_rewritten_in_a_test_directory_too(tool, tmp_path):
    root = _compiled(_tree(tmp_path, {"test/a.py": "x = 1\n"}))
    source = root / "test" / "a.py"
    _other_size(source, _cached(source))
    assert tool.main(str(root)) == 0
    assert int.from_bytes(_cached(source).read_bytes()[12:16], "little") == source.stat().st_size


def test_isolated_mode_ignores_the_environment_and_the_current_directory(tmp_path):
    root = _tree(tmp_path / "lib", {"a.py": "x = 1\n"})
    hostile = _tree(tmp_path / "cwd", {"compileall.py": "raise SystemExit('shadowed')\n"})
    env = {**os.environ, "PYTHONPYCACHEPREFIX": str(tmp_path / "prefix"), "PYTHONOPTIMIZE": "1"}
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), str(root)], cwd=hostile, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert (root / "__pycache__" / f"a.{sys.implementation.cache_tag}.pyc").is_file()
