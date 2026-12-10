#!/usr/bin/env python3
"""Does ``<base>..<head>`` touch only permitted documentation? (docs-upkeep executor, C7a).

Implements the ``## Path classifier`` section of
``docs/superpowers/specs/2026-12-10-c7-docs-upkeep-executor-design.md``, which states rules 1 to 8.

Usage: ``python3 -I -B classify_docs_paths.py --repo <path> --base <sha> --head <sha>``

* Exit 0: every entry of the net diff, and of every non-merge commit in the range, is permitted.
* Exit 1: a violation; each is printed with its reason.
* Exit 2: usage (including a base or head that is not a full lower-case commit id, a base that is not an
  ancestor of head, or an empty net diff), git failure, unreadable output, or any unexpected error.

It runs git itself, with an environment built from nothing and options that keep repository configuration,
replace refs, grafts and the commit-graph from hiding an entry or running a program. It writes nothing.

It judges paths and modes, never content, and it does not diff merge commits (the net diff still covers
what they leave behind). **Nothing calls this script yet**; the review condition that does follows.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys

_REFUSED_DIRS = frozenset({
    "workflow", "workflows", "reference", "prompts", "agents", "commands", "rules", "steering", "evals",
    "tests", "fixtures", "templates", "skill-framework", "superpowers",
})  # fmt: skip
_REFUSED_NAMES = frozenset({
    "skill.md", "agents.md", "agents.override.md", "claude.md", "claude.local.md", "gemini.md",
    "copilot-instructions.md",
})  # fmt: skip
_INDEX_NAMES = frozenset({"README.md", "CHANGELOG.md"})
_MODES = {"A": ("000000", "100644"), "M": ("100644", "100644"), "D": ("100644", "000000")}

_RECORD_RE = re.compile(rb":([0-7]{6}) ([0-7]{6}) [0-9a-f]{4,64} [0-9a-f]{4,64} ([A-Z][0-9]{0,3})")
_OID_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")

# Fixed system directories, never the inherited PATH; likewise no inherited variable of any kind.
_GIT_DIRS = "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"
_GIT_ENV = {
    "PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_ATTR_NOSYSTEM": "1",
    "GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": os.devnull, "GIT_OPTIONAL_LOCKS": "0",
    # A partial clone must not fetch: a transport can run a program named by repository configuration.
    "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "none", "GIT_TERMINAL_PROMPT": "0", "GIT_PAGER": "cat",
}  # fmt: skip
_GIT_OPTIONS = (
    "--no-pager", "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}", "-c", "core.commitGraph=false",
)  # fmt: skip
_DIFF_OPTIONS = (
    "--raw", "-z", "--no-renames", "--no-relative", "--ignore-submodules=none", "--no-ext-diff", "--no-textconv",
)  # fmt: skip
_GIT_TIMEOUT_SECONDS = 60


class _CannotClassify(Exception):
    """The run cannot reach a verdict: exit 2."""


def _records(raw: bytes) -> list[tuple[str, str, str, bytes]]:
    """Parse ``git diff --raw -z --no-renames`` output into ``(old mode, new mode, status, path)``."""
    if raw == b"":
        return []
    fields = raw.split(b"\0")
    if fields.pop() != b"" or len(fields) % 2:
        raise _CannotClassify("unreadable diff output")
    records = []
    for meta, path in zip(fields[::2], fields[1::2]):
        found = _RECORD_RE.fullmatch(meta)
        if found is None or not path:
            raise _CannotClassify("unreadable diff output")
        records.append((found[1].decode(), found[2].decode(), found[3].decode(), path))
    return records


def _refusal(old: str, new: str, status: str, path: bytes, allow_delete: bool) -> str | None:
    """The first of rules 1 to 8 that the entry breaks, or ``None``."""
    if status not in ("A", "M") and not (allow_delete and status == "D"):
        return f"status {status} is not an addition or a modification (rule 1)"
    if (old, new) != _MODES[status]:
        return f"modes {old} -> {new} are not those of an ordinary non-executable file (rule 2)"
    if any(not 0x20 <= byte <= 0x7E for byte in path) or b"\\" in path:
        return "path is not printable ASCII without backslashes (rule 3)"
    parts = path.decode("ascii").split("/")
    if any(not part or part.startswith((".", " ")) or part.endswith((".", " ")) for part in parts):
        return "path has an empty segment or one with a leading or trailing dot or space (rule 3)"
    *dirs, name = parts
    if not name.endswith(".md"):
        return "file name does not end in .md (rule 4)"
    folded = [part.casefold() for part in dirs]
    if not _REFUSED_DIRS.isdisjoint(folded):
        return "path is under a refused directory (rule 5)"
    if name.casefold() in _REFUSED_NAMES:
        return "file is an agent instruction file (rule 6)"
    if name not in _INDEX_NAMES and parts[0] != "docs":
        return "file is neither README.md or CHANGELOG.md nor under docs/ (rule 7)"
    if "skills" in folded and not (name in _INDEX_NAMES and folded.index("skills") == len(folded) - 2):
        return "only skills/<name>/README.md and CHANGELOG.md are permitted under skills (rule 8)"
    return None


def docs_path_violations(raw: bytes, *, allow_delete: bool = False) -> list[str]:
    """Violations in raw ``diff --raw -z --no-renames`` records; ``allow_delete`` is for a single commit's diff.

    An empty list means no record broke a rule (also for empty input: the caller checks for an empty net
    diff). Anything unreadable is itself a violation.
    """
    try:
        records = _records(raw)
    except Exception:  # fail closed on any input, whatever its type
        return ["unreadable diff output"]
    violations = []
    for old, new, status, path in records:
        reason = _refusal(old, new, status, path, allow_delete)
        if reason is not None:
            violations.append(f"{ascii(path)[1:]}: {reason}")  # escaped: a path is untrusted text
    return violations


def _git(repo: str, *args: str) -> bytes:
    git = shutil.which("git", path=_GIT_DIRS)
    if git is None:
        raise _CannotClassify("git is not installed in a system directory")
    done = subprocess.run(
        [git, *_GIT_OPTIONS, "-C", repo, *args], env=_GIT_ENV, stdin=subprocess.DEVNULL,
        capture_output=True, timeout=_GIT_TIMEOUT_SECONDS, check=False,
    )  # fmt: skip
    if done.returncode != 0:
        raise _CannotClassify(f"git {args[0]} exited {done.returncode}: {done.stderr[:300]!r}")
    return done.stdout


def _diff(repo: str, old: str, new: str) -> bytes:
    raw = _git(repo, "diff", *_DIFF_OPTIONS, old, new, "--")
    _records(raw)  # unreadable output is exit 2, not a violation
    return raw


def _classify(repo: str, base: str, head: str) -> list[str]:
    if not repo:
        raise _CannotClassify("--repo is empty")
    for oid in (base, head):
        if _OID_RE.fullmatch(oid) is None:
            raise _CannotClassify("--base and --head must be full lower-case object ids")
        if _git(repo, "rev-parse", "--verify", f"{oid}^{{commit}}") != f"{oid}\n".encode():
            raise _CannotClassify(f"{oid} is not a commit id")
    _git(repo, "merge-base", "--is-ancestor", base, head)  # exit 1: base is not an ancestor of head

    net = _diff(repo, base, head)
    if not net:
        raise _CannotClassify("the net diff is empty")
    violations = [f"net diff: {found}" for found in docs_path_violations(net)]

    listing = _git(repo, "rev-list", "--parents", f"{base}..{head}", "--").decode("ascii")
    rows = [line.split(" ") for line in listing.splitlines()]
    if not all(_OID_RE.fullmatch(oid) for row in rows for oid in row) or head not in (row[0] for row in rows):
        raise _CannotClassify("unreadable commit listing")
    for commit, *parents in rows:
        if not parents:
            violations.append(f"commit {commit}: has no parent (unrelated history or shallow boundary)")
        elif len(parents) == 1:
            found_in_commit = docs_path_violations(_diff(repo, parents[0], commit), allow_delete=True)
            violations += [f"commit {commit}: {found}" for found in found_in_commit]
    return violations


def main(argv: list[str] | None = None) -> int:
    # No --help and no abbreviations: exit 0 must only ever mean "classified and permitted".
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    for option in ("--repo", "--base", "--head"):
        parser.add_argument(option, required=True)
    args = parser.parse_args(argv)  # exits 2 on a usage error
    try:
        violations = _classify(args.repo, args.base, args.head)
    except Exception as exc:  # never 0, and never 1 for a run that did not finish
        print(f"classify_docs_paths: cannot classify: {ascii(str(exc))}", file=sys.stderr)
        return 2
    for violation in violations:
        print(violation)
    if violations:
        return 1
    print("classify_docs_paths: only permitted documentation changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
