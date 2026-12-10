#!/usr/bin/env python3
"""Check one Kubernetes resource-request change for the k8s rightsizing -> loop-task-implementer handoff (C8a).

Implements rules 1 to 9 of section D4 of
``docs/superpowers/specs/2026-12-10-c8-infra-iac-executor-design.md`` (revision 4). Usage::

    python3 -I -B check_k8s_resource_change.py --specialist-inputs <json-file>
        --repo <path> --base <sha> --head <sha>

Exit 0 prints ``OK``. Exit 1 prints ``REJECT:<code>``, the first failing rule in order: ``OBJECT``,
``PATH``, ``FIELD``, ``VALUE``, ``RANGE``, ``DIFF``, ``TEXT``, ``MEANING``, ``LIMIT``. Exit 2 means it
could not decide (bad usage, git failure, PyYAML missing, any unexpected error).

``workflow/reviewer.md`` condition 12 tells the Reviewer to run it; no code calls it. It writes nothing.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from fractions import Fraction

try:
    import yaml
except ImportError:  # main() reports this as undecided
    yaml = None

_KEYS = {"path", "field", "current", "target", "recommendation_id"}
_FIELDS = {"resources.requests.cpu": "CPU", "resources.requests.memory": "MEMORY"}
_NUMBER = r"((?:0|[1-9][0-9]*)(?:\.[0-9]+)?)"
_QUANTITY = {
    "cpu": re.compile(_NUMBER + r"(m?)"),
    "memory": re.compile(_NUMBER + r"(Ki|Mi|Gi|Ti|k|M|G|T|)"),
}
_UNITS = {
    "": Fraction(1), "m": Fraction(1, 1000),
    "Ki": 1024, "Mi": 1024**2, "Gi": 1024**3, "Ti": 1024**4,
    "k": 1000, "M": 1000**2, "G": 1000**3, "T": 1000**4,
}  # fmt: skip
_PATH_RE = re.compile(r"[A-Za-z0-9_./-]{1,200}")
_OBJECT_ID_RE = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_MAX_BLOB_BYTES = 256 * 1024
_KINDS = ("Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob", "Rollout")
_NULLS = ("", "~", "null", "Null", "NULL")
_GIT_TIMEOUT_SECONDS = 60


def _quantity(value: object, resource: str) -> Fraction | None:
    """The value of a rule 4 quantity, or ``None`` if it is not one."""
    match = _QUANTITY[resource].fullmatch(value) if isinstance(value, str) else None
    if match is None:
        return None
    try:
        return Fraction(match.group(1)) * _UNITS[match.group(2)]
    except ValueError:  # more digits than Python converts
        return None


def _check_object(specialist_inputs: object) -> str:
    """Rules 1 to 4."""
    if not isinstance(specialist_inputs, dict):
        return "REJECT:OBJECT"
    change = specialist_inputs.get("k8s_rightsizing_change")
    if (
        specialist_inputs.get("k8s_rightsizing_origin") is not True
        or not isinstance(change, dict)
        or set(change) != _KEYS
        or not all(type(value) is str for value in change.values())
        or any(str(key).endswith("_origin") and key != "k8s_rightsizing_origin" for key in specialist_inputs)
    ):
        return "REJECT:OBJECT"

    path = change["path"]
    if (
        _PATH_RE.fullmatch(path) is None
        or not path.endswith((".yaml", ".yml"))
        or any(not part or part.startswith(".") or part.lower() == "templates" for part in path.split("/"))
    ):
        return "REJECT:PATH"

    prefix = _FIELDS.get(change["field"])
    if prefix is None or change["recommendation_id"] not in (f"REC_{prefix}_REDUCE", f"REC_{prefix}_INCREASE"):
        return "REJECT:FIELD"

    resource = prefix.lower()
    current = _quantity(change["current"], resource)
    target = _quantity(change["target"], resource)
    if current is None or target is None or current <= 0:
        return "REJECT:VALUE"
    reduce = change["recommendation_id"].endswith("_REDUCE")
    if not (target < current if reduce else target > current) or not current / 2 <= target <= current * 2:
        return "REJECT:VALUE"
    return "OK"


def _check_text(change: dict, base_blob: bytes, head_blob: bytes) -> str:
    """Rule 7."""
    if max(len(base_blob), len(head_blob)) > _MAX_BLOB_BYTES:
        return "REJECT:TEXT"
    try:
        base = base_blob.decode("utf-8").split("\n")
        head = head_blob.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return "REJECT:TEXT"
    if len(base) != len(head):
        return "REJECT:TEXT"
    differing = [(old, new) for old, new in zip(base, head) if old != new]
    if len(differing) != 1:
        return "REJECT:TEXT"
    old, new = differing[0]
    current = change["current"]
    # find == rfind also refuses overlapping occurrences, which str.count would count once
    if current not in old or old.find(current) != old.rfind(current):
        return "REJECT:TEXT"
    return "OK" if new == old.replace(current, change["target"]) else "REJECT:TEXT"


def _load(blob: bytes) -> list:
    """All documents, every scalar as its source string; aliases and duplicate keys are errors."""

    class Strict(yaml.BaseLoader):
        def compose_node(self, parent, index):
            if self.check_event(yaml.AliasEvent):
                raise yaml.YAMLError("alias")
            return super().compose_node(parent, index)

        def construct_mapping(self, node, deep=False):
            mapping = super().construct_mapping(node, deep=deep)
            if len(mapping) != len(node.value):
                raise yaml.YAMLError("duplicate key")
            return mapping

    return list(yaml.load_all(blob.decode("utf-8"), Loader=Strict))


def _find(node: object, suffix: tuple, path: tuple = ()):
    """Every key path under ``node`` ending with ``suffix``."""
    if isinstance(node, dict):
        children = node.items()
    elif isinstance(node, list):
        children = enumerate(node)
    else:
        return
    for key, value in children:
        here = (*path, key)
        if here[-len(suffix) :] == suffix:
            yield here
        yield from _find(value, suffix, here)


def _check_limit(change: dict, document: object, resources_path: tuple) -> str:
    """Rule 9. ``resources_path`` leads from the document to the ``resources`` mapping."""
    holder, resources = None, document
    for key in resources_path:
        holder, resources = resources, resources[key]
    resource = change["field"].rsplit(".", 1)[1]
    limits = resources.get("limits", "")
    if limits in _NULLS:
        limits = {}
    # A merge key can bring in a limit this check does not read, so it is not "no limit".
    if not isinstance(limits, dict) or "<<" in resources or "<<" in limits:
        return "REJECT:LIMIT"
    if resource in limits:
        limit = _quantity(limits[resource], resource)
        if limit is None or any(_quantity(change[key], resource) >= limit for key in ("current", "target")):
            return "REJECT:LIMIT"
    elif change["recommendation_id"].endswith("_INCREASE"):
        if not (isinstance(document, dict) and "kind" in document and "image" in holder):
            return "REJECT:LIMIT"
    return "OK"


def _check_meaning(change: dict, base_blob: bytes, head_blob: bytes) -> str:
    """Rules 8 and 9."""
    try:
        base, head = _load(base_blob), _load(head_blob)
        found = list(_find(base, tuple(change["field"].split("."))))
        if len(found) != 1:
            return "REJECT:MEANING"
        index, *keys = found[0]  # the first element is the document's position
        document = base[index]
        requests = document
        for key in keys[:-1]:
            requests = requests[key]
        if (
            requests[keys[-1]] != change["current"]
            or "global" in keys
            or (isinstance(document, dict) and "kind" in document and document["kind"] not in _KINDS)
        ):
            return "REJECT:MEANING"
        requests[keys[-1]] = change["target"]
        if base != head:  # anything else differs, or head does not hold the target
            return "REJECT:MEANING"
        return _check_limit(change, document, tuple(keys[:-2]))
    except (yaml.YAMLError, RecursionError):
        return "REJECT:MEANING"


def check_change(specialist_inputs: object, base_blob: bytes, head_blob: bytes) -> str:
    """Rules 1 to 4 and 7 to 9 over the file's base and head contents.

    Returns ``"OK"`` or ``"REJECT:<code>"``. Pure: no I/O. It does not look at git (rules 5 and 6).
    """
    verdict = _check_object(specialist_inputs)
    if verdict != "OK":
        return verdict
    change = specialist_inputs["k8s_rightsizing_change"]
    verdict = _check_text(change, base_blob, head_blob)
    if verdict != "OK":
        return verdict
    return _check_meaning(change, base_blob, head_blob)


def _git(repo: str, *args: str, ok: tuple = (0,)) -> subprocess.CompletedProcess:
    """Run git on ``repo`` with replace refs, grafts and inherited ``GIT_*`` variables switched off."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_GRAFT_FILE=os.devnull)
    done = subprocess.run(
        ["git", "-C", repo, *args], env=env, capture_output=True, timeout=_GIT_TIMEOUT_SECONDS, check=False
    )
    if done.returncode not in ok:
        raise RuntimeError(f"git {args[0]} exit {done.returncode}: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done


def _decide(args: argparse.Namespace) -> str:
    with open(args.specialist_inputs, encoding="utf-8") as handle:
        specialist_inputs = json.load(handle)
    verdict = _check_object(specialist_inputs)
    if verdict != "OK":
        return verdict
    path = specialist_inputs["k8s_rightsizing_change"]["path"]
    # Rule 5
    if not all(_OBJECT_ID_RE.fullmatch(sha) for sha in (args.base, args.head)):
        return "REJECT:RANGE"
    for sha in (args.base, args.head):  # a ref named like an object id, or a tag object, is not a commit id
        named = _git(args.repo, "rev-parse", "--verify", "-q", "--end-of-options", f"{sha}^{{commit}}", ok=(0, 1, 128))
        if not named.returncode and named.stdout.decode().strip() != sha:
            return "REJECT:RANGE"
    if _git(args.repo, "merge-base", "--is-ancestor", args.base, args.head, ok=(0, 1)).returncode:
        return "REJECT:RANGE"
    # Rule 6
    raw = _git(
        args.repo, "diff", "--raw", "-z", "--no-renames", "--no-relative", "--ignore-submodules=none",
        args.base, args.head, "--",
    ).stdout.split(b"\0")  # fmt: skip
    if len(raw) != 3 or raw[1] != path.encode() or raw[2]:
        return "REJECT:DIFF"
    entry = raw[0].split()  # old mode, new mode, old id, new id, status
    if (entry[0], entry[1], entry[4]) != (b":100644", b"100644", b"M"):
        return "REJECT:DIFF"
    blobs = [_git(args.repo, "cat-file", "blob", f"{sha}:{path}").stdout for sha in (args.base, args.head)]
    return check_change(specialist_inputs, *blobs)


def main(argv: list[str]) -> int:
    """CLI entry point: 0 ``OK``, 1 ``REJECT:<code>``, 2 undecided."""
    # No --help: it would exit 0 without a verdict.
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    for flag in ("--specialist-inputs", "--repo", "--base", "--head"):
        parser.add_argument(flag, required=True)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2
    if yaml is None:
        print("undecided: PyYAML is not importable", file=sys.stderr)
        return 2
    try:
        verdict = _decide(args)
    except Exception as exc:  # anything unforeseen is undecided, never OK
        print(f"undecided: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(verdict)
    return 0 if verdict == "OK" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
