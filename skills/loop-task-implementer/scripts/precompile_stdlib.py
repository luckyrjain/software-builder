#!/usr/bin/env python3
"""Byte-compile this interpreter's standard library, and check that it worked.

Run it with the interpreter the benchmark gate will pin, in isolated mode, before the first
``snapshot-venv``::

    <that interpreter> -I precompile_stdlib.py

The interpreter pin covers the stdlib's ``__pycache__``, so in a writable interpreter the first
import of a not-yet-compiled module changes the pin and ends a later ``compare`` with
``INTERPRETER_CHANGED``. With every module compiled first, an ordinary import has nothing to
write. This does not cover bytecode at another optimization level (``-O``, ``PYTHONOPTIMIZE``)
or a stdlib source that changes afterwards.

``-I`` makes the interpreter ignore the ``PYTHON*`` variables (``PYTHONPYCACHEPREFIX`` and
``PYTHONOPTIMIZE`` would send the bytecode elsewhere) and keeps the current directory off
``sys.path``. Exit status: 0, every module outside ``test``/``tests`` directories and the
top-level ``site-packages`` has current bytecode; 1, some do not (the first ones are named on
stderr; an unwritable stdlib ends here); 2, wrong invocation. Files under ``test``/``tests``
directories may be broken on purpose, so they are compiled where possible and not checked.
"""

from __future__ import annotations

import compileall
import importlib.util
import os
import py_compile
import re
import sys
import sysconfig
from collections.abc import Iterator

_SHOWN = 10
_UNCHECKED = frozenset({"test", "tests"})


def _optimize_level() -> int:
    return sys.flags.optimize


def _sources(stdlib: str) -> Iterator[str]:
    """Every ``.py`` the check covers; directory links are not followed (the pin does not follow them either)."""
    for directory, subdirs, names in os.walk(stdlib):
        top = directory == stdlib
        subdirs[:] = [d for d in subdirs if d not in _UNCHECKED and d != "__pycache__" and not (top and d == "site-packages")]
        for name in names:
            path = os.path.join(directory, name)
            if name.endswith(".py") and os.path.isfile(path):
                yield path


def _is_current(source: str) -> bool:
    """Whether an import of ``source`` would use the cached bytecode instead of rewriting it."""
    try:
        with open(importlib.util.cache_from_source(source), "rb") as handle:
            header = handle.read(16)
        info = os.stat(source)
    except OSError:
        return False
    if len(header) != 16 or header[:4] != importlib.util.MAGIC_NUMBER:
        return False
    if int.from_bytes(header[4:8], "little"):
        return True  # hash-based: made on purpose by whoever built the interpreter; left as it is
    return (int.from_bytes(header[8:12], "little") == int(info.st_mtime) & 0xFFFFFFFF
            and int.from_bytes(header[12:16], "little") == info.st_size & 0xFFFFFFFF)


def main(stdlib: str | None = None) -> int:
    if sys.pycache_prefix is not None or _optimize_level():
        print("error: run with -I and without -O or -X pycache_prefix: the bytecode would not be the files an import reads",
              file=sys.stderr)
        return 2
    root = os.path.abspath(stdlib or sysconfig.get_path("stdlib"))
    skip = re.compile(re.escape(os.path.join(root, "site-packages")) + r"([/\\]|$)")
    # the result is ignored: broken test fixtures make it false on a full CPython. The check below decides.
    compileall.compile_dir(root, maxlevels=100, quiet=2, rx=skip, workers=1)
    stale = []
    for source in _sources(root):
        if _is_current(source):
            continue
        try:  # compileall compares only the mtime, so a size-only mismatch is left for this
            py_compile.compile(source, doraise=True)
        except (py_compile.PyCompileError, OSError):
            pass
        if not _is_current(source):
            stale.append(source)
    if stale:
        print(f"error: {len(stale)} standard-library modules under {root} have no current bytecode, for example:", file=sys.stderr)
        for source in sorted(stale)[:_SHOWN]:
            print(f"  {os.path.relpath(source, root)}", file=sys.stderr)
        return 1
    print(f"the standard library under {root} is byte-compiled")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
