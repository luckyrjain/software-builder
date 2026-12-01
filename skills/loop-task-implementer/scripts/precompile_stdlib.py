#!/usr/bin/env python3
"""Byte-compile this interpreter's standard library, and check that it worked.

Run it with the interpreter the benchmark gate will pin, in isolated mode, before the first
``snapshot-venv``::

    <that interpreter> -I precompile_stdlib.py

The interpreter pin covers the stdlib's ``__pycache__``, so in a writable interpreter the first
import of a not-yet-compiled module changes the pin and ends a later ``compare`` with
``INTERPRETER_CHANGED``. Compiling first leaves an ordinary import of a checked module with
nothing to write. Not covered: bytecode at another optimization level (``-O``,
``PYTHONOPTIMIZE``); a stdlib source that changes afterwards; and files an import generates
besides bytecode (on 3.12 and earlier, ``lib2to3`` writes its grammar pickles if the install
lacks them).

``-I`` makes the interpreter ignore the ``PYTHON*`` variables (``PYTHONPYCACHEPREFIX`` and
``PYTHONOPTIMIZE`` would send the bytecode elsewhere) and keeps the current directory off
``sys.path``. An optional argument names another stdlib directory (one holding ``os.py``).
Exit status: 0, every module outside ``test``/``tests`` directories and the top-level
``site-packages`` has bytecode an import would use as it is; 1, some do not and could not be
written, or a directory could not be listed or a ``.py`` entry could not be examined, anywhere in
the walk (all named on stderr); 2, wrong invocation. Files under ``test``/``tests`` directories
may be broken on purpose: they are compiled where possible, and one that does not compile never
fails the run.
"""

from __future__ import annotations

import compileall
import importlib.util
import os
import py_compile
import re
import stat
import sys
import sysconfig
from collections.abc import Iterator

_SHOWN = 10
_UNCHECKED = frozenset({"test", "tests"})
_UNCHECKED_HASH = 1  # the pyc flag word (PEP 552): a hash pyc whose source is not checked
_CHECKED_HASH = 3


def _sources(stdlib: str, unreadable: list[str]) -> Iterator[tuple[str, bool]]:
    """``(path, checked)`` for every ``.py``; ``checked`` is false under ``test``/``tests``. Directory links are not followed (the pin does
    not follow them either). A directory that cannot be listed, and a file that cannot be examined (a directory without search
    permission), is added to ``unreadable``."""
    unchecked: set[str] = set()
    for directory, subdirs, names in os.walk(stdlib, onerror=lambda exc: unreadable.append(str(exc.filename))):
        top = directory == stdlib
        subdirs[:] = [d for d in subdirs if d != "__pycache__" and not (top and d == "site-packages")]
        for name in subdirs:
            if directory in unchecked or name in _UNCHECKED:
                unchecked.add(os.path.join(directory, name))
        for name in names:
            if not name.endswith(".py"):
                continue
            path = os.path.join(directory, name)
            try:
                mode = os.stat(path).st_mode
            except FileNotFoundError:  # a dangling link: nothing to import
                continue
            except OSError:
                unreadable.append(path)
                continue
            if stat.S_ISREG(mode):
                yield path, directory not in unchecked


def _is_current(source: str) -> bool:
    """Whether an import of ``source`` would use the cached bytecode instead of rewriting it."""
    try:
        with open(importlib.util.cache_from_source(source), "rb") as handle:
            header = handle.read(16)
        if len(header) != 16 or header[:4] != importlib.util.MAGIC_NUMBER:
            return False
        flags = int.from_bytes(header[4:8], "little")
        if flags == _UNCHECKED_HASH:
            return True  # an import never compares it with the source
        if flags == _CHECKED_HASH:
            with open(source, "rb") as handle:
                return header[8:] == importlib.util.source_hash(handle.read())
        info = os.stat(source)
    except OSError:
        return False
    return (flags == 0 and int.from_bytes(header[8:12], "little") == int(info.st_mtime) & 0xFFFFFFFF
            and int.from_bytes(header[12:16], "little") == info.st_size & 0xFFFFFFFF)


def _usage(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return 2


def main(stdlib: str | None = None) -> int:
    if sys.pycache_prefix is not None or sys.flags.optimize:
        return _usage("run with -I and without -O or -X pycache_prefix: the bytecode would not be the files an import reads")
    root = os.path.abspath(sysconfig.get_path("stdlib") if stdlib is None else stdlib)
    if stdlib == "" or not os.path.isfile(os.path.join(root, "os.py")):
        return _usage(f"not a standard-library directory (no os.py): {stdlib if stdlib is not None else root!r}")
    skip = re.compile(re.escape(os.path.join(root, "site-packages")) + r"([/\\]|$)")
    # the result is ignored: broken test fixtures make it false on a full CPython. The check below decides.
    compileall.compile_dir(root, maxlevels=100, quiet=2, rx=skip, workers=1)
    stale: list[str] = []
    unreadable: list[str] = []
    for source, checked in _sources(root, unreadable):
        if _is_current(source):
            continue
        # compileall compares only the mtime, so a size-only mismatch is left for this; a test fixture without bytecode stays as it is
        if checked or os.path.exists(importlib.util.cache_from_source(source)):
            try:
                py_compile.compile(source, doraise=True)
            except (py_compile.PyCompileError, OSError):
                pass
        if checked and not _is_current(source):
            stale.append(source)
    if stale or unreadable:
        print(f"error: under {root}, {len(stale)} modules have no current bytecode and {len(unreadable)} paths cannot be read, "
              "for example:", file=sys.stderr)
        for path in (sorted(unreadable) + sorted(stale))[:_SHOWN]:
            print(f"  {os.path.relpath(path, root)}", file=sys.stderr)
        return 1
    print(f"the standard library under {root} is byte-compiled")
    return 0


def run(arguments: list[str]) -> int:
    if len(arguments) > 1 or any(argument.startswith("-") for argument in arguments):
        return _usage("usage: precompile_stdlib.py [stdlib directory]")
    return main(arguments[0] if arguments else None)


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
