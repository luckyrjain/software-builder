#!/usr/bin/env python3
"""Classification gate for the performance-review -> loop-task-implementer handoff (Epic C, C4e).

Spec: ``docs/superpowers/specs/2026-12-02-c4e-classifier-and-handoff-docs-design.md`` (section 2.2, rules
a to o). No workflow step calls this function: it is the authoring-time selection function, run by whoever
authors a handoff from a report (the loop receives no report). The doc ``docs/skill-framework/shared/
performance-review-handoff.md`` states the caller conventions.

``classify_performance_finding`` returns ``"QUALIFYING"`` only when all five hold, and ``"NOT_QUALIFYING"``
for everything else, on any argument value and any failure of the sibling load. It never fails open.

1. ``verdict`` equals the verdict literal (U+2014) or the rendered ``**Verdict: ...**`` line. Equality of
   two literals, no regex, no trimming (a trailing newline or a second space is a miss, the safe side).
2. ``area`` is exactly one of ``Algorithmic complexity``, ``N+1``, ``DB behavior``.
3. ``finding_text`` is an exact ``str`` of at most 1000 characters (before and after NFKC), ASCII after
   NFKC and a six-character fold, free of control characters, with at least one token, not ``none found``,
   and no token of any token view (contiguous lowercase, camelCase-split, suffixed acronym) hits an exclusion
   group (infrastructure/capacity, security-weakening). The groups deliberately over-match and are only a
   first gate. Reviewer condition 9 gates incident_rca_origin and performance-review tasks (the latter by
   performance_review_origin or a benchmark_gate key) on a set of infrastructure and migration paths: it is
   not a control for security weakening. Condition 7 will not normally fire here (it reads only the task's own
   scope and acceptance_criteria, synthesized for this handoff, never the diff), so the stops specific to
   security weakening are the Lens A instruction against it (``workflow/reviewer.md``) and human review.
4. ``validate_benchmark_gate`` of the sibling ``benchmark_gate.py`` accepts a plain snapshot of the gate
   (the gate must be made of exact built-in types within size caps).
5. ``reviewed_content_is_in_flight_task is False`` (identity check).

Residuals are disclosed in the spec (K1 to K8): the keyword lists are a first gate on untrusted text, not a
complete denylist; the verdict is report-level; the caller supplies area and verdict; the decision is a
label only.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import re
import sys
import threading
import unicodedata
from pathlib import Path
from typing import Literal

Classification = Literal["QUALIFYING", "NOT_QUALIFYING"]

_VERDICT = "Fail — regression risk"
_RENDERED_VERDICT = "**Verdict: " + _VERDICT + "**"

_AREAS = frozenset({"Algorithmic complexity", "N+1", "DB behavior"})

_MAX_TEXT_CHARS = 1000

# NFKC does not map these; the skill's own canonical Fail finding carries an em dash. Each maps to an ASCII
# separator the tokenizers already discard, so the fold can neither hide nor create a stem.
_FOLD = {
    0x2014: "-",
    0x2013: "-",
    0x2018: "'",
    0x2019: "'",
    0x201C: '"',
    0x201D: '"',
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")  # findall on the lowercased text
_CAMEL_RE = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+")  # findall on the text before lowercasing
# An acronym followed by a plural "s" or a version "v<digits>": _CAMEL_RE gives its last capital to the suffix
# ("ACLs" splits into "AC", "Ls"; "TLSv1" into "TL", "Sv", "1"). findall on the text before lowercasing.
_ACRONYM_RE = re.compile(r"[A-Z]{2,}(?=(?:s|v[0-9]+)(?![a-z]))")
_SHORT_TOKEN_RE = re.compile(r"(acl|cert|aes|sha)s?(sums?)?")  # fullmatch on one token

# Token PREFIX: infra stays a prefix so that "overwhelm" (helm) still qualifies.
_INFRA_STEMS = (
    "autoscal", "capacit", "provision", "hardware", "terraform", "helm", "kube", "k8s", "ingress", "dns",
    "partition", "shard", "replica", "vacuum", "migrat", "schema", "pool",
)
# SUBSTRING of a token: each has no unexplained hit in the dictionary or the identifier corpus (spec 2.2 g).
_SECURITY_SUBSTRINGS = (
    "crypt", "auth", "argon", "credential", "password", "passwd", "secret", "sanitiz", "permission",
    "token", "verif", "certif", "hmac", "kerberos", "cipher", "nonce", "ecdsa", "x509", "pkcs", "bearer",
    "secur", "privileg", "jwt", "saml", "openssl", "libssl", "boringssl", "certbot", "certmanager",
    "aesgcm", "aesni", "aescbc",
)
# The token STARTS or ENDS with the term; a substring would reject ItemFactory (mfa), avoidCache (oidc), ...
_SECURITY_EDGE_TERMS = (
    "mfa", "tls", "jwe", "jws", "jwk", "oidc", "ldap", "totp", "2fa", "md5", "kdf", "csrf", "xsrf",
)
# Token PREFIX.
_CRYPTO_PREFIXES = ("ssl", "rbac", "rsa", "sso", "salt", "otp")
# WHOLE token, optional plural and optional sum(s) suffix (see _SHORT_TOKEN_RE).
_SHORT_TOKEN_STEMS = ("acl", "cert", "aes", "sha")

# "index" is not a global stem (every real N+1 finding says "scales"/"index"); in DB behavior it is a
# substring so that "unindexed" is caught too.
_DB_INDEX_FRAGMENTS = ("index", "indice")

_GATE_KEYS = frozenset(
    {
        "command", "benchmark_paths", "benchmark_symbol", "warmup_runs", "repeats",
        "per_run_timeout_seconds", "min_improvement", "max_noise",
    }
)
_MAX_GATE_STRING_CHARS = 4096
_MAX_GATE_LIST_ITEMS = 4
_MAX_GATE_INT_ABS = 2**63

_SIBLING_MODULE_NAME = "_classify_performance_finding_benchmark_gate"

_gate_module = None

# Reentrant so that a signal handler (or the sibling's own module body) calling the classifier on the thread
# that holds it cannot deadlock; `_loading` turns that re-entry into a refusal instead of a second load.
# Not fork-safe: a child forked while another thread holds the lock inherits it locked (disclosed, K7).
_load_lock = threading.RLock()
_loading = False


def _sibling_path() -> Path:
    # resolve() so that a symlinked install finds the sibling next to the real file.
    return Path(__file__).resolve().with_name("benchmark_gate.py")


class _SourceOnlyLoader(importlib.machinery.SourceFileLoader):
    """Compile the source just read; consult no bytecode cache and write none.

    The default loader reads a cached .pyc before the source (an unchecked-hash pyc ignores the source
    entirely), so ``-B`` alone does not stop a planted cache from replacing the validator.
    """

    def get_code(self, fullname):
        path = self.get_filename(fullname)
        return self.source_to_code(self.get_data(path), path)

    def set_data(self, path, data, *, _mode=0o666):
        # Defence in depth: get_code never reaches the base class's cache writer.
        return None


def _load_gate():
    """Load the sibling ``benchmark_gate.py`` by path, source-only, once; return the cached module.

    A failed load is never cached (the next call retries) and leaves nothing in ``sys.modules``.
    """
    global _gate_module, _loading
    module = _gate_module
    if module is not None:
        return module
    with _load_lock:
        module = _gate_module  # re-check: a thread that waited for the lock finds the work done
        if module is not None:
            return module
        if _loading:
            # Same-thread re-entry; raised before the try so the outer load is left untouched.
            raise RuntimeError("re-entrant load of the sibling benchmark_gate.py")
        try:
            # First statement of the try: an interrupt between an assignment above it and the try
            # could leave the flag stuck true and fail every later call closed.
            _loading = True
            path = _sibling_path()
            loader = _SourceOnlyLoader(_SIBLING_MODULE_NAME, str(path))
            spec = importlib.util.spec_from_file_location(_SIBLING_MODULE_NAME, path, loader=loader)
            if spec is None:
                raise ImportError("cannot build a spec for the sibling benchmark_gate.py")
            module = importlib.util.module_from_spec(spec)
            # Registered before exec_module: the sibling defines NamedTuple classes that need it.
            sys.modules[_SIBLING_MODULE_NAME] = module
            loader.exec_module(module)
            if not callable(getattr(module, "validate_benchmark_gate", None)):
                raise ImportError("the sibling benchmark_gate.py has no callable validate_benchmark_gate")
            _gate_module = module  # only a fully loaded module is cached
            return module
        except BaseException:
            sys.modules.pop(_SIBLING_MODULE_NAME, None)
            raise
        finally:
            _loading = False


def _token_hit(token: str) -> bool:
    """True iff one token hits any exclusion group, each by its own matching mode."""
    if token.startswith(_INFRA_STEMS):
        return True
    if any(stem in token for stem in _SECURITY_SUBSTRINGS):
        return True
    if token.startswith(_SECURITY_EDGE_TERMS) or token.endswith(_SECURITY_EDGE_TERMS):
        return True
    if token.startswith(_CRYPTO_PREFIXES):
        return True
    return _SHORT_TOKEN_RE.fullmatch(token) is not None


def _text_ok(finding_text: object, area: str) -> bool:
    """Rule d, g, h, i, o: the preconditions, then the three token views against the exclusion groups."""
    if type(finding_text) is not str:
        return False
    if len(finding_text) > _MAX_TEXT_CHARS:  # bounds the cost of NFKC
        return False
    normalized = unicodedata.normalize("NFKC", finding_text).translate(_FOLD)
    if len(normalized) > _MAX_TEXT_CHARS:
        return False
    if not normalized.isascii():
        return False
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in normalized):
        return False

    contiguous = _TOKEN_RE.findall(normalized.lower())
    if not contiguous:
        return False
    if any(a == "none" and b == "found" for a, b in zip(contiguous, contiguous[1:])):
        return False
    if area == "DB behavior" and any(frag in tok for tok in contiguous for frag in _DB_INDEX_FRAGMENTS):
        return False

    cased = _CAMEL_RE.findall(normalized) + _ACRONYM_RE.findall(normalized)
    return not any(_token_hit(tok) for tok in contiguous + [tok.lower() for tok in cased])


def _snapshot_value(value: object):
    """Return ``(True, copy)`` for an accepted value of exact built-in type, else ``(False, None)``."""
    kind = type(value)
    if kind is str:
        return (len(value) <= _MAX_GATE_STRING_CHARS), value
    if kind is list:
        # Copy first (bounded, one over the cap): what is checked is what is returned, whatever the caller does next.
        items = value[: _MAX_GATE_LIST_ITEMS + 1]
        if len(items) > _MAX_GATE_LIST_ITEMS:
            return False, None
        for item in items:
            if type(item) is not str or len(item) > _MAX_GATE_STRING_CHARS:
                return False, None
        return True, items
    if kind is int:
        return (-_MAX_GATE_INT_ABS < value < _MAX_GATE_INT_ABS), value
    if kind is float:
        return True, value
    return False, None


def _gate_snapshot(benchmark_gate: object) -> dict | None:
    """Rule m: a fresh plain dict of exact built-in values, or None; no method of the argument is called."""
    if type(benchmark_gate) is not dict or len(benchmark_gate) > len(_GATE_KEYS):
        return None
    snapshot = {}
    for key, value in benchmark_gate.items():
        if type(key) is not str or key not in _GATE_KEYS:
            return None
        ok, copied = _snapshot_value(value)
        if not ok:
            return None
        snapshot[key] = copied
    return snapshot


def classify_performance_finding(
    verdict: str,
    area: str,
    finding_text: str,
    benchmark_gate: dict,
    reviewed_content_is_in_flight_task: bool,
) -> Classification:
    """Classify one performance-review finding row for the handoff to loop-task-implementer.

    Returns ``"QUALIFYING"`` only when all five conditions of the module docstring hold; otherwise
    ``"NOT_QUALIFYING"``. Never raises, except ``KeyboardInterrupt`` and ``GeneratorExit``.
    """
    try:
        if reviewed_content_is_in_flight_task is not False:
            return "NOT_QUALIFYING"
        if type(verdict) is not str or not (verdict == _VERDICT or verdict == _RENDERED_VERDICT):
            return "NOT_QUALIFYING"
        if type(area) is not str or area not in _AREAS:
            return "NOT_QUALIFYING"
        if not _text_ok(finding_text, area):
            return "NOT_QUALIFYING"
        snapshot = _gate_snapshot(benchmark_gate)
        if snapshot is None:
            return "NOT_QUALIFYING"
        normalized, code = _load_gate().validate_benchmark_gate(snapshot)
        if normalized is not None and code == "OK":
            return "QUALIFYING"
        return "NOT_QUALIFYING"
    except BaseException as exc:  # fail closed on anything; an operator interrupt is not a verdict
        if isinstance(exc, (KeyboardInterrupt, GeneratorExit)):
            raise
        return "NOT_QUALIFYING"
