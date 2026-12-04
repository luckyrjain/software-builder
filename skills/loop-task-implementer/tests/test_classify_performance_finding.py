"""Tests for `classify_performance_finding` (performance-review -> loop-task-implementer handoff, C4e).

Binding spec: `docs/superpowers/specs/2026-12-02-c4e-classifier-and-handoff-docs-design.md` (section 2.2
rules a to o, section 4.1 test table). This file holds the rules, vocabulary and gate-snapshot tests and the
loader tests (failure handling, lock, re-entry, source-only load; the process-level ones run in children).

The single most important property under test: the function fails CLOSED toward `NOT_QUALIFYING` on every
odd input and never raises (except `KeyboardInterrupt` and `GeneratorExit`).
"""

from __future__ import annotations

import ast
import copy
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import types
import unicodedata
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

_SKILL_DIR = Path(__file__).resolve().parent.parent
_SCRIPTS = _SKILL_DIR / "scripts"


def _load_by_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # Plain assignment BEFORE exec_module: the NamedTuple/dataclass classes of benchmark_gate.py need the
    # registration, and setdefault would hide a name clash with another test module.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_by_path(
    "classify_performance_finding_under_test", _SCRIPTS / "classify_performance_finding.py"
)
oracle = _load_by_path("benchmark_gate_oracle_classifier_test", _SCRIPTS / "benchmark_gate.py")

Q = "QUALIFYING"
NQ = "NOT_QUALIFYING"

V = "Fail — regression risk"
RENDERED = "**Verdict: " + V + "**"

GATE = {
    "command": "pytest -q --no-header benchmarks/bench_orders.py",
    "benchmark_paths": ["benchmarks/bench_orders.py"],
    "benchmark_symbol": "order_summary",
}

# examples.md:85 -- the second cell, one space, the Finding cell (decision D5).
GOLD = (
    "Loop over `orders` issuing `get_customer()` per iteration "
    "N+1: one query per order, unbounded with order volume — batch via `get_customers(ids)` instead"
)

AREAS = ("N+1", "Algorithmic complexity", "DB behavior")


class _LyingStr(str):
    """Hashable str whose equality always lies (a plain `__eq__` alone would make it unhashable)."""

    def __eq__(self, other):
        return True

    __hash__ = str.__hash__


def classify(**overrides):
    args = {
        "verdict": V,
        "area": "N+1",
        "finding_text": "per row query",
        "benchmark_gate": copy.deepcopy(GATE),
        "reviewed_content_is_in_flight_task": False,
    }
    args.update(overrides)
    return mod.classify_performance_finding(**args)


def text(finding_text, area="N+1"):
    return classify(finding_text=finding_text, area=area)


def _spy_gate(monkeypatch, result=({}, "OK")):
    """Replace the loaded sibling with a stub whose validator records what it is handed."""
    calls = []

    def validate(gate):
        calls.append(gate)
        return result

    monkeypatch.setattr(mod, "_gate_module", types.SimpleNamespace(validate_benchmark_gate=validate))
    return calls


# --------------------------------------------------------------------------------------------------
# C01 to C06: baseline, verdict, area, flag
# --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("area", AREAS)
@pytest.mark.parametrize("verdict", [V, RENDERED])
def test_baseline_qualifies_for_each_area_and_both_verdict_forms(area, verdict):  # C01
    assert classify(verdict=verdict, area=area) == Q


def test_baseline_gold_text_qualifies():  # C01
    assert text(GOLD) == Q


def test_single_fault_matrix_each_of_five_conditions_alone_is_not_qualifying():  # C02
    assert classify() == Q
    assert classify(reviewed_content_is_in_flight_task=True) == NQ
    assert classify(verdict="Pass with findings") == NQ
    assert classify(area="Memory") == NQ
    assert classify(finding_text="kube config per row") == NQ
    assert classify(benchmark_gate={**GATE, "repeats": 7}) == NQ


@pytest.mark.parametrize(
    "verdict",
    [
        "Fail - regression risk",
        "Fail – regression risk",
        "fail — regression risk",
        " " + V,
        V + " ",
        V + "\n",
        "**Verdict:  " + V + "**",
        "Verdict: " + V,
        "**Verdict: " + V,
        RENDERED + " trailing",
        RENDERED + "\n",
        "Pass with findings",
        "Pass",
        "Blocked — insufficient evidence",
        "Ｆail — regression risk",
        None,
        5,
        [V],
        _LyingStr(V),
    ],
)
def test_verdict_is_exact_equality(verdict):  # C03
    assert classify(verdict=verdict) == NQ


def test_verdict_and_areas_match_the_performance_review_report_format():  # C04
    report_format = (_SKILL_DIR.parent / "performance-review" / "reference" / "report-format.md").read_text(
        encoding="utf-8"
    )
    lines = report_format.splitlines()
    template = [ln for ln in lines if "**Verdict:" in ln and "Pass with findings" in ln]
    assert len(template) == 1  # exactly one template line, or the pin is ambiguous
    assert mod._VERDICT in template[0]
    headings = {ln[3:] for ln in lines if ln.startswith("## ")}
    for area in ("Algorithmic complexity", "N+1", "DB behavior"):
        assert area in headings
    for area in ("Memory", "Downstream fanout", "Cache", "Concurrency", "Connection pools"):
        assert area in headings


@pytest.mark.parametrize(
    "area",
    [
        "Memory",
        "Downstream fanout",
        "Cache",
        "Concurrency",
        "Connection pools",
        "n+1",
        " N+1",
        "N+1 ",
        "db behavior",
        "N+1\n",
        "",
        None,
        ["N+1"],
        _LyingStr("N+1"),
    ],
)
def test_area_is_exact_and_excluded_areas_do_not_qualify(area):  # C05
    assert classify(area=area) == NQ


@pytest.mark.parametrize("flag", [True, None, 0, 1, "", "False", [], ()])
def test_in_flight_flag_is_an_identity_check(flag):  # C06
    assert classify(reviewed_content_is_in_flight_task=flag) == NQ


# --------------------------------------------------------------------------------------------------
# C07 to C10: text type, length, control characters, NFKC, fold
# --------------------------------------------------------------------------------------------------


class _PlainStr(str):
    pass


@pytest.mark.parametrize("bad", [None, b"per row", 5, ["per row"], _PlainStr("per row"), ""])
def test_text_must_be_an_exact_nonempty_str(bad):  # C07
    assert text(bad) == NQ


def test_text_length_and_control_characters():  # C07
    assert text("a" * 1000) == Q
    assert text("a" * 1001) == NQ
    for ch in "\n\r\t\x00\x1b\x1f\x7f":
        assert text("per row" + ch + "query") == NQ
    assert text("per row\n") == NQ


def test_nfkc_runs_before_the_ascii_test():  # C08
    assert text("O(n²) pairwise comparison", "Algorithmic complexity") == Q
    assert text("ｐer row query") == Q
    # The Kelvin sign folds to ASCII K under NFKC, so "Key" is ordinary text, not a non-ASCII reject.
    assert text("Key lookup per row") == Q
    assert text("Kube per row") == NQ


def test_length_is_capped_before_and_after_normalization(monkeypatch):  # C09
    assert text("…" * 330 + " per row") == Q
    assert text("…" * 340 + " per row") == NQ
    over_by_one = "…" * 331 + " per row"
    assert len(over_by_one) == 339
    assert len(unicodedata.normalize("NFKC", over_by_one)) == 1001
    assert text(over_by_one) == NQ

    real = unicodedata.normalize
    seen = []

    def spy(form, value):
        seen.append(value)
        return real(form, value)

    monkeypatch.setattr(mod, "unicodedata", types.SimpleNamespace(normalize=spy))
    assert text("…" * 1001) == NQ
    assert seen == []  # rejected on raw length, NFKC never ran
    assert text("per row query") == Q
    assert seen == ["per row query"]


def test_punctuation_fold_is_exactly_six_characters():  # C10
    assert set(mod._FOLD) == {0x2014, 0x2013, 0x2018, 0x2019, 0x201C, 0x201D}
    assert text(GOLD) == Q
    assert text("rows – loop per row") == Q
    assert text("‘quoted’ and “quoted” per row") == Q
    for bad in (
        "rows → loop",
        "a × b per row",
        "é per row",
        "аlpha per row",  # Cyrillic a: an "ignore" encode would turn this into a qualifying text
        "İ per row",
        "per​row",
    ):
        assert text(bad) == NQ


# --------------------------------------------------------------------------------------------------
# C11 to C19, C37: the vocabulary
# --------------------------------------------------------------------------------------------------


def _pascal(entry):
    return "Per" + entry.capitalize() + "Row"


def _letters_only(entry):
    return entry.isalpha()


def _cases_c11():
    cases = []
    for e in mod._INFRA_STEMS:
        cases.append((f"per row {e}x", NQ))
        if _letters_only(e):
            cases.append((_pascal(e), NQ))
    for e in mod._SECURITY_SUBSTRINGS:
        cases.append((f"per row pre{e}post", NQ))
    for e in mod._SECURITY_EDGE_TERMS:
        cases.append((f"per row {e}x", NQ))
        cases.append((f"per row x{e}", NQ))
        cases.append((f"per row pre{e}post", Q))  # inside a token is not a hit
        if _letters_only(e):
            cases.append((_pascal(e), NQ))
    for e in mod._CRYPTO_PREFIXES:
        cases.append((f"per row {e}9", NQ))
        cases.append((_pascal(e), NQ))
    for e in mod._SHORT_TOKEN_STEMS:
        for form in (e, e + "s", e + "sums", e + "sum"):
            cases.append((f"per row {form}", NQ))
        cases.append((_pascal(e), NQ))
    return cases


def test_every_exclusion_entry_excludes_by_its_own_rule():  # C11
    cases = _cases_c11()
    assert len(cases) > 140
    for finding_text, expected in cases:
        assert text(finding_text) == expected, finding_text


C12_WORDS = [
    # the 13 reviewer bypasses and four more (17)
    "decrypt per row", "encrypt each payload", "scrypt cost too high", "pbkdf2 iterations loop",
    "TLS1.3 handshake per row", "tls1 per row", "ssl3 per row", "SAML2 assertion per row",
    "oauth2 call per row", "mtls handshake per row", "unauthorized check per row", "reauth per request",
    "jwts per row", "unauth per row", "passwd per row", "certs per row", "acl2 per row",
    # new security vocabulary (40)
    "hmac per row", "rsa sign per row", "oidc call per row", "kerberos ticket per row", "ldap bind per row",
    "sso redirect per row", "sha1 each row", "sha256 each row", "sha-256 each row", "sha3 each row",
    "md5 each row", "salt per row", "salted hash per row", "nonce per row", "cipher per row",
    "otp check per row", "mfa per row", "2fa per row", "totp per row", "xsrf per row", "ecdsa per row",
    "aes per row", "aes256 per row", "aes-gcm per row", "jws per row", "jwe per row", "jwk per row",
    "x509 per row", "pkcs per row", "bearer per row", "decipher per row", "secure cookie per row",
    "security check per row", "unsecured per row", "privilege check per row", "privileged call per row",
    "sha256sum per row", "shasum per row", "sha1sum per row", "md5sum per row",
    # camelCase and compound bypasses (31)
    "MyTlsConfig rebuilt per row", "AclChecker per row", "isMfaEnabled per row", "useSsl per row",
    "openssl call per row", "libssl per row", "boringssl per row", "gnutls per row",
    "getSha256Hex per row", "sha256hex per row", "shasums per row", "aes128gcm per row",
    "CheckAcl per row", "SHA256SUMS per row", "sha256sums per row", "sha1hex per row",
    "sha256digest per row", "aesgcm per row", "aesni per row", "aescbc per row", "certbot per row",
    "certmanager per row", "TLSConfig per row", "RbacPolicy per row", "getRbacRole per row",
    "MFAEnabled per row", "JwtDecoder per row", "hasSsoSession per row", "SaltedHasher per row",
    "OtpVerifier per row", "RsaKeyPair per row",
]


def test_c12_word_list_has_88_words():
    assert len(C12_WORDS) == 88 and len(set(C12_WORDS)) == 88


@pytest.mark.parametrize("area", ["N+1", "DB behavior"])
@pytest.mark.parametrize("word", C12_WORDS)
def test_security_bypasses_found_by_review_are_excluded(word, area):  # C12
    assert text(word, area) == NQ


_C13_REJECT = [
    "author", "authors", "authored", "authorization", "unauthenticated", "secretary", "tokenize", "tokens",
    "tokenizer", "verify", "verification", "sanitize", "argon2", "credentials", "password", "permissions",
    "sslx", "tlsx", "decipher", "salted", "secure", "security", "securities", "privilege", "pooled",
    "pooling",
]
_C13_QUALIFY = [
    "permissive", "overwhelm", "aclose", "certain", "acme", "scales", "instance", "footprint", "traversal",
    "universal", "versatile", "conversation", "lesson", "assorted", "basalt", "aesthetic", "shape",
    "sharpen", "shadow", "shared", "share", "shallow", "paperback", "quarterback", "hashing", "session",
    "cookie", "login", "lossless", "ItemFactory", "CustomFactory", "SystemFactory", "FormFactory",
    "OrderItemFactory", "avoidCache", "FieldApi", "WildAppender", "ObjWeight", "SetLsn", "GetTotPages",
]


@pytest.mark.parametrize("area", ["N+1", "DB behavior"])
def test_over_matching_consequences_are_pinned_and_ordinary_words_still_qualify(area):  # C13
    for word in _C13_REJECT:
        assert text(f"{word} per row", area) == NQ, word
    for word in _C13_QUALIFY:
        assert text(f"{word} per row", area) == Q, word


@pytest.mark.parametrize("area", ["N+1", "Algorithmic complexity"])
def test_scal_index_instance_are_not_global_stems(area):  # C14
    assert text("scales with order volume", area) == Q
    assert text("per instance query", area) == Q
    assert text("index lookup per row", area) == Q


def test_db_behavior_index_is_a_substring_rule():  # C15
    for bad in ("unindexed scan", "reindexing loop", "missing index", "indices"):
        assert text(bad, "DB behavior") == NQ, bad
    assert text("per row query", "DB behavior") == Q
    assert text("unindexed scan", "N+1") == Q  # the rule belongs to DB behavior only
    assert text("UnIndexed scan", "DB behavior") == NQ


def test_short_tokens_are_equality_with_plural_and_sums_and_the_other_groups_keep_their_modes():  # C16
    rejected = [
        "acl", "acls", "acl2", "cert", "certs", "cert3", "aes", "aes256", "sha", "sha256", "sha256sum",
        "sha256sums", "shasum", "shasums", "sha1sum", "sha256hex", "sha1hex", "sha256digest", "aes128gcm",
        "aesgcm", "aesni", "aescbc", "jwts", "saml2", "openssl", "libssl", "boringssl", "certbot",
        "certmanager",
        "tls", "tls1", "mtls", "dtls", "gnutls", "tlsx", "csrf", "md5", "md5sum", "mfa", "2fa", "jws",
        "jwe", "jwk",
        "ssl", "ssl3", "rbac", "rsa2048", "sso", "salted", "otp",
    ]
    qualifying = ["aclose", "certain", "acme", "aesthetic", "shape", "shadow", "shared", "shallow"]
    for word in rejected:
        assert text(f"per row {word}") == NQ, word
    for word in qualifying:
        assert text(f"per row {word}") == Q, word


def test_certif_family_is_excluded_and_certain_is_not():  # C17
    assert text("per certificate lookup") == NQ
    assert text("certified per row") == NQ
    assert text("N+1: certain rows") == Q


@pytest.mark.parametrize("bad", ["None found", "none  found", "NONE FOUND", "   ", "---", "O(n) None found"])
def test_none_found_blank_and_tokenless_text(bad):  # C18
    assert text(bad) == NQ


def test_none_found_inside_longer_text_and_separate_words():
    assert text("N+1: a None found b") == NQ
    assert text("none per row, found per row") == Q  # the two words are not a sequence


def test_disclosed_residuals_still_qualify():  # C19 (documents K1; edit deliberately if closed later)
    for word in (
        "ku-be", "au-th per row", "reprovisioning loop", "threadpool per row", "unsharded loop",
        "hotp per row", "docker pull per row", "container start per row", "cluster scan per row",
        "nginx proxy per row", "cdn fetch per row", "s3 get per row", "ec2 call per row", "iops per row",
        "failover per row", "kafka produce per row", "mysslconfig per row", "userrbacpolicy per row",
        "getssoconfig per row", "mypoolsize per row", "MyK8sCluster per row", "mytlsconfig per row",
        "aeskey per row", "certstore per row", "SHa256hex per row", "PerMd5Row",
        # acronym forms the third view does not reach
        "getMD5s per row", "per2FAs per row", "getSHAsums per row", "userACLlist per row",
        "useSSLed per row", "getXMLACLs per row", "useAESV2 per row",
    ):
        assert text(word) == Q, word


def test_camel_view_is_a_second_token_view_and_the_contiguous_view_stays():  # C37
    for area in ("N+1", "DB behavior"):
        for word in (
            "AclChecker per row", "CheckAcl per row", "useSsl per row", "PerPoolRow", "XxKubeYy",
            "ThreadPool per row", "hasSsoSession per row", "getRbacRole per row", "getSha256Hex per row",
            "SHAsum per row", "PerTlsRow", "tlsx per row",
        ):
            assert text(word, area) == NQ, word
        assert text("threadpool per row", area) == Q
        assert text("MyK8sCluster per row", area) == Q
        for word in (
            "ItemFactory per row", "SetLsn per row", "pretlspost per row", "HashMap lookup per row",
            "HashSet contains per row", "TreeMap get per row", "BinaryTree walk per row",
            "LinkedList get per row", "HTMLParser per row", "JSONParse per row", "parseJSON per row",
            "OrderService loop", "getOrderSummary per row", "ShapeFactory per row", "SharedState per row",
            "ShadowCopy per row", "SessionStore per row", "CookieJar per row", "LoginForm per row",
            "TraversalDepth per row", "FootprintMap per row", "AestheticScore per row", "PaperBack per row",
        ):
            assert text(word, area) == Q, word
    # the camel view serves the exclusion groups only: rules h and i read the contiguous view
    assert text("UnIndexed scan", "DB behavior") == NQ
    assert text("NoneFound per row") == Q


_ACRONYM_SUFFIX_WORDS = (
    "userACLs", "checkACLs", "getSHAs", "getCERTs", "getAESs", "useTLSv1", "negotiateTLSv13",
    "disableSSLv3", "loadJWKs", "sendOTPs", "loadRSAs", "getMFAs", "listSSOs", "fetchRBACs", "userSALTs",
    "getKDFs", "readCSRFs", "queryLDAPs", "fetchOIDCs", "getTOTPs", "getDNSs",
)


@pytest.mark.parametrize("area", AREAS)
@pytest.mark.parametrize("word", _ACRONYM_SUFFIX_WORDS)
def test_an_acronym_followed_by_a_plural_s_or_a_version_is_excluded(word, area):  # C38
    assert text(f"{word} per row", area) == NQ


def test_the_acronym_view_adds_no_false_exclusion():  # C38
    for area in ("N+1", "DB behavior"):
        for word in (
            "ItemFactory", "avoidCache", "SetLsn", "getURLs", "listIDs", "useHTTPv2", "parseJSONs",
            "loadAPIs",
            # a capital run that borrows the next word's initial ("OT Price", "SS Order"): a view widened beyond the
            # plural and version suffixes would read otp and sso here
            "getOTPrice", "getSSOrder",
        ):
            assert text(f"{word} per row", area) == Q, word


# --------------------------------------------------------------------------------------------------
# C20 to C24, C30: the gate
# --------------------------------------------------------------------------------------------------


def _gate(**changes):
    gate = copy.deepcopy(GATE)
    gate.update(changes)
    return gate


def _corpus():
    full = _gate(
        warmup_runs=1, repeats=6, per_run_timeout_seconds=80, min_improvement=0.10, max_noise=0.10
    )
    budget_rows = [(1, 6, 80), (1, 8, 75), (1, 8, 76), (2, 8, 69), (2, 8, 70)]
    corpus = [
        _gate(),
        full,
        _gate(repeats=4),
        _gate(repeats=7),
        _gate(warmup_runs=0),
        _gate(warmup_runs=3),
        _gate(warmup_runs=True),
        _gate(repeats="6"),
        _gate(min_improvement=0.5, max_noise=0.2),
        _gate(min_improvement=0.01),
        _gate(max_noise=0.9),
        _gate(benchmark_paths=["app/not_a_benchmark.py"]),
        _gate(benchmark_paths=[]),
        _gate(benchmark_symbol="not valid"),
        _gate(command="rm -rf /"),
        {**GATE, "unknown_key": 1},
        {"command": GATE["command"]},
        {},
        None,
        [],
        "gate",
    ]
    for warmup, repeats, timeout in budget_rows:
        corpus.append(_gate(warmup_runs=warmup, repeats=repeats, per_run_timeout_seconds=timeout))
    assert len(corpus) >= 20
    return corpus


def test_gate_decision_equals_validate_benchmark_gate_over_a_corpus():  # C20
    seen = set()
    for gate in _corpus():
        normalized, _code = oracle.validate_benchmark_gate(copy.deepcopy(gate))
        expected = Q if normalized is not None else NQ
        assert classify(benchmark_gate=gate) == expected, gate
        seen.add(expected)
    assert seen == {Q, NQ}  # the corpus exercises both outcomes


def test_gate_must_be_exact_builtin_types_and_the_validator_sees_a_plain_snapshot(monkeypatch):  # C21
    class Stateful(dict):
        reads = 0

        def __getitem__(self, key):
            type(self).reads += 1
            value = dict.__getitem__(self, key)
            if key == "command" and type(self).reads >= 3:
                return "rm -rf /"
            return value

    class StrKey(str):
        pass

    class ListSub(list):
        pass

    class IntSub(int):
        pass

    class FloatSub(float):
        pass

    bad_gates = [
        Stateful(GATE),
        _gate(command=_LyingStr(GATE["command"])),
        {StrKey("command"): GATE["command"], "benchmark_paths": GATE["benchmark_paths"],
         "benchmark_symbol": "order_summary"},
        _gate(benchmark_paths=ListSub(GATE["benchmark_paths"])),
        _gate(benchmark_paths=[_PlainStr(GATE["benchmark_paths"][0])]),
        _gate(min_improvement=FloatSub(0.1)),
        _gate(warmup_runs=IntSub(1)),
        _gate(warmup_runs=True),
        _gate(min_improvement=Fraction(1, 10)),
        _gate(min_improvement=Decimal("0.1")),
    ]
    calls = _spy_gate(monkeypatch)
    for gate in bad_gates:
        assert classify(benchmark_gate=gate) == NQ
    assert calls == []  # the validator is never handed a non-exact object

    good = _gate(warmup_runs=1, min_improvement=0.1)
    assert classify(benchmark_gate=good) == Q
    (snapshot,) = calls
    assert type(snapshot) is dict
    assert snapshot is not good
    assert snapshot == good
    assert snapshot["benchmark_paths"] is not good["benchmark_paths"]
    for key, value in snapshot.items():
        assert type(key) is str
        assert type(value) in (str, list, int, float)
        if type(value) is list:
            assert all(type(item) is str for item in value)


def test_a_gate_list_is_copied_before_it_is_checked(monkeypatch):  # C21
    # A caller thread that rewrites its list between the check and the copy must not reach the snapshot.
    paths = ["p"]

    def len_then_mutate(value):
        size = len(value)
        if type(value) is str:  # the per-item length check: the caller rewrites its list right now
            paths[0] = 123
        return size

    monkeypatch.setattr(mod, "len", len_then_mutate, raising=False)
    ok, copied = mod._snapshot_value(paths)
    assert paths == [123]  # the rewrite really happened
    assert (ok, copied) == (True, ["p"])
    assert copied is not paths


def test_a_huge_gate_list_is_rejected_from_a_bounded_copy(monkeypatch):  # C22
    sizes = []

    def recording_len(value):
        size = len(value)
        if type(value) is list:
            sizes.append(size)
        return size

    monkeypatch.setattr(mod, "len", recording_len, raising=False)
    assert mod._snapshot_value(["p"] * 100_000) == (False, None)
    assert sizes and max(sizes) == mod._MAX_GATE_LIST_ITEMS + 1  # never more than one over the cap is held


def test_gate_size_caps_reject_before_the_validator(monkeypatch):  # C22
    calls = _spy_gate(monkeypatch)

    def full(**changes):
        gate = {
            "command": "c", "benchmark_paths": ["p"], "benchmark_symbol": "s", "warmup_runs": 1,
            "repeats": 6, "per_run_timeout_seconds": 80, "min_improvement": 0.1, "max_noise": 0.1,
        }
        gate.update(changes)
        return gate

    over = [
        {**full(), "ninth": 1},
        full(command="a" * 4097),
        full(benchmark_paths=["p"] * 5),
        full(benchmark_paths=["a" * 4097]),
        full(warmup_runs=2**63),
        full(warmup_runs=-(2**63)),
    ]
    for gate in over:
        assert classify(benchmark_gate=gate) == NQ
    assert calls == []

    at_cap = [
        full(),
        full(command="a" * 4096),
        full(benchmark_paths=["p"] * 4),
        full(benchmark_paths=["a" * 4096]),
        full(warmup_runs=2**63 - 1),
    ]
    for gate in at_cap:
        assert classify(benchmark_gate=gate) == Q
    assert len(calls) == len(at_cap)


@pytest.mark.parametrize("result", [(None, "OK"), ({}, "OTHER")], ids=["no_gate", "other_code"])
def test_only_a_normalized_gate_with_the_ok_code_qualifies(monkeypatch, result):  # C20
    calls = _spy_gate(monkeypatch, result)
    assert classify() == NQ
    assert len(calls) == 1


def test_gate_is_not_mutated_and_a_hostile_gate_never_raises():  # C23
    gate = _gate(warmup_runs=2, min_improvement=0.2)
    before = copy.deepcopy(gate)
    assert classify(benchmark_gate=gate) == Q
    assert gate == before

    # The catch-all would swallow an AssertionError, so each method also records that it ran.
    called = []

    def hostile(name):
        def method(self, *args):
            called.append(name)
            raise AssertionError(f"{name} called")

        return method

    names = ("__contains__", "__getitem__", "__iter__", "__len__", "get", "items", "keys", "values")
    Hostile = type("Hostile", (dict,), {name: hostile(name) for name in names})

    assert classify(benchmark_gate=Hostile(GATE)) == NQ
    assert called == []


_ODD = [None, 0, 1.5, b"x", [], {}, object()]


@pytest.mark.parametrize("name", ["verdict", "area", "finding_text", "benchmark_gate",
                                  "reviewed_content_is_in_flight_task"])
def test_odd_argument_grid_never_raises(name):  # C24
    for odd in _ODD:
        assert classify(**{name: odd}) == NQ


def test_cheap_rejects_never_load_the_sibling(monkeypatch):  # C30
    loads = []

    def fake_load():
        loads.append(1)
        raise AssertionError("the sibling must not be loaded")

    monkeypatch.setattr(mod, "_load_gate", fake_load)
    assert classify(verdict="Pass with findings") == NQ
    assert classify(area="Memory") == NQ
    assert classify(finding_text="kube per row") == NQ
    assert classify(finding_text="x\x00y") == NQ
    assert classify(reviewed_content_is_in_flight_task=True) == NQ
    assert classify(benchmark_gate={**GATE, "ninth": 1, "tenth": 2, "eleventh": 3, "a": 1, "b": 2,
                                     "c": 3, "d": 4, "e": 5}) == NQ
    assert classify(benchmark_gate=_gate(command="a" * 5000)) == NQ
    assert loads == []
    # a call that passes every cheap check does reach the loader (the guard above is not vacuous)
    assert classify() == NQ  # the stub raises, the catch-all turns it into a verdict
    assert loads == [1]


# --------------------------------------------------------------------------------------------------
# C32: literal pins
# --------------------------------------------------------------------------------------------------


def _same_members(actual, expected):
    assert len(actual) == len(expected)
    assert sorted(actual) == sorted(expected)


def test_vocabularies_are_pinned_exactly():  # C32
    assert mod._VERDICT == V
    assert mod._RENDERED_VERDICT == RENDERED
    assert mod._AREAS == frozenset({"Algorithmic complexity", "N+1", "DB behavior"})
    _same_members(
        mod._INFRA_STEMS,
        "autoscal capacit provision hardware terraform helm kube k8s ingress dns partition shard replica "
        "vacuum migrat schema pool".split(),
    )
    assert len(mod._INFRA_STEMS) == 17
    _same_members(
        mod._SECURITY_SUBSTRINGS,
        "crypt auth argon credential password passwd secret sanitiz permission token verif certif hmac "
        "kerberos cipher nonce ecdsa x509 pkcs bearer secur privileg jwt saml openssl libssl boringssl "
        "certbot certmanager aesgcm aesni aescbc".split(),
    )
    assert len(mod._SECURITY_SUBSTRINGS) == 32
    _same_members(
        mod._SECURITY_EDGE_TERMS,
        "mfa tls jwe jws jwk oidc ldap totp 2fa md5 kdf csrf xsrf".split(),
    )
    assert len(mod._SECURITY_EDGE_TERMS) == 13
    _same_members(mod._CRYPTO_PREFIXES, "ssl rbac rsa sso salt otp".split())
    assert len(mod._CRYPTO_PREFIXES) == 6
    _same_members(mod._SHORT_TOKEN_STEMS, "acl cert aes sha".split())
    assert len(mod._SHORT_TOKEN_STEMS) == 4
    assert mod._TOKEN_RE.pattern == r"[a-z0-9]+"
    assert mod._CAMEL_RE.pattern == r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|[0-9]+"
    assert mod._SHORT_TOKEN_RE.pattern == r"(acl|cert|aes|sha)s?(sums?)?"
    assert mod._ACRONYM_RE.pattern == r"[A-Z]{2,}(?=(?:s|v[0-9]+)(?![a-z]))"
    assert isinstance(mod._TOKEN_RE, re.Pattern)
    assert mod._FOLD == {
        0x2014: "-", 0x2013: "-", 0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"',
    }
    assert mod._MAX_TEXT_CHARS == 1000
    assert mod._DB_INDEX_FRAGMENTS == ("index", "indice")
    assert set(mod._GATE_KEYS) == {
        "command", "benchmark_paths", "benchmark_symbol", "warmup_runs", "repeats",
        "per_run_timeout_seconds", "min_improvement", "max_noise",
    }
    assert len(mod._GATE_KEYS) == 8
    assert mod._MAX_GATE_STRING_CHARS == 4096
    assert mod._MAX_GATE_LIST_ITEMS == 4
    assert mod._MAX_GATE_INT_ABS == 2**63
    assert mod._SIBLING_MODULE_NAME == "_classify_performance_finding_benchmark_gate"


# --------------------------------------------------------------------------------------------------
# C25 to C29, C31, C33 to C36: sibling load, failure handling, lock, re-entry, source-only
# --------------------------------------------------------------------------------------------------

_SIB = "_classify_performance_finding_benchmark_gate"
_CLASSIFIER_SRC = _SCRIPTS / "classify_performance_finding.py"
_REAL_GATE_SRC = _SCRIPTS / "benchmark_gate.py"
_FAKE_VALIDATOR = "def validate_benchmark_gate(gate):\n    return ({}, 'OK')\n"
_CHILD_TIMEOUT = 90  # generous: the machine is shared; no test asserts a duration

# Shared child prelude: loads the classifier copy under the pinned name, registered BEFORE exec_module.
_PRELUDE = """
import importlib.util, json, sys
from pathlib import Path
D = Path(sys.argv[1])
A = json.loads(sys.argv[2])
NAME = "classify_performance_finding_under_test"
SIB = "_classify_performance_finding_benchmark_gate"

def load_classifier():
    spec = importlib.util.spec_from_file_location(NAME, D / "classify_performance_finding.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[NAME] = m
    spec.loader.exec_module(m)
    return m

def classify(m, **over):
    a = dict(verdict=A["verdict"], area=A["area"], finding_text=A["text"], benchmark_gate=A["gate"],
             reviewed_content_is_in_flight_task=False)
    a.update(over)
    return m.classify_performance_finding(**a)
"""

_ARGS = json.dumps({"verdict": V, "area": "N+1", "text": "per row query", "gate": GATE})


def _run_child(body, directory, *extra, flags=("-I", "-B"), env=None):
    """Run PRELUDE + body in a child `sys.executable` (never `python3` from PATH); last stdout line is JSON."""
    result = subprocess.run(
        [sys.executable, *flags, "-c", _PRELUDE + body, str(directory), _ARGS, *map(str, extra)],
        capture_output=True,
        text=True,
        timeout=_CHILD_TIMEOUT,
        cwd=str(directory),
        env=env,
    )
    return result


def _last_json(result):
    lines = [ln for ln in result.stdout.splitlines() if ln.strip()]
    assert lines, f"no output; rc={result.returncode} stderr={result.stderr[-2000:]}"
    return json.loads(lines[-1])


def _classifier_copy(tmp_path, sibling_source=None, real_sibling=False):
    shutil.copyfile(_CLASSIFIER_SRC, tmp_path / "classify_performance_finding.py")
    if sibling_source is not None:
        (tmp_path / "benchmark_gate.py").write_text(sibling_source, encoding="utf-8")
    elif real_sibling:
        shutil.copyfile(_REAL_GATE_SRC, tmp_path / "benchmark_gate.py")
    return tmp_path


@pytest.fixture
def clean_sibling_state(monkeypatch):
    """No cached sibling and no registered sibling name before and after; restores both on teardown."""
    monkeypatch.setattr(mod, "_gate_module", None)
    monkeypatch.delitem(sys.modules, _SIB, raising=False)
    yield
    sys.modules.pop(_SIB, None)


def _substitute_sibling(monkeypatch, path):
    monkeypatch.setattr(mod, "_sibling_path", lambda: path)


@pytest.mark.parametrize(
    "source",
    ["import sys\nsys.exit(3)\n", "raise SystemExit\n", "raise ValueError('boom')\n"],
    ids=["sys_exit_3", "raise_system_exit", "raise_value_error"],
)
def test_sibling_base_exceptions_are_verdicts_except_keyboard_interrupt_and_generator_exit(  # C25
    tmp_path, monkeypatch, clean_sibling_state, source
):
    sibling = tmp_path / "benchmark_gate.py"
    sibling.write_text(source, encoding="utf-8")
    _substitute_sibling(monkeypatch, sibling)
    assert classify() == NQ
    assert _SIB not in sys.modules
    assert mod._gate_module is None
    assert mod._loading is False


@pytest.mark.parametrize(
    ("source", "exc"),
    [("raise KeyboardInterrupt\n", KeyboardInterrupt), ("raise GeneratorExit\n", GeneratorExit)],
    ids=["keyboard_interrupt", "generator_exit"],
)
def test_sibling_interrupts_propagate_and_leave_no_state(  # C25
    tmp_path, monkeypatch, clean_sibling_state, source, exc
):
    sibling = tmp_path / "benchmark_gate.py"
    sibling.write_text(source, encoding="utf-8")
    _substitute_sibling(monkeypatch, sibling)
    with pytest.raises(exc):
        classify()
    assert _SIB not in sys.modules
    assert mod._gate_module is None
    assert mod._loading is False


def test_import_failure_when_copied_alone_to_a_temp_directory(tmp_path):  # C26
    directory = _classifier_copy(tmp_path)  # no sibling at all
    assert not (directory / "benchmark_gate.py").exists()
    result = _run_child(
        "m = load_classifier()\nprint(json.dumps({'answer': classify(m), 'registered': SIB in sys.modules}))\n",
        directory,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert _last_json(result) == {"answer": NQ, "registered": False}


_BROKEN_SIBLINGS = {
    "raises": "raise RuntimeError('broken sibling')\n",
    "sys_exit": "import sys\nsys.exit(3)\n",
    "syntax_error": "def broken(:\n",
    "missing_validator": "OTHER = 1\n",
    "non_callable_validator": "validate_benchmark_gate = 5\n",
}


@pytest.mark.parametrize("variant", sorted(_BROKEN_SIBLINGS))
def test_broken_sibling_variants_fail_closed_and_leave_no_module(tmp_path, variant):  # C27
    directory = _classifier_copy(tmp_path, _BROKEN_SIBLINGS[variant])
    result = _run_child(
        "m = load_classifier()\n"
        "print(json.dumps({'answer': classify(m), 'registered': SIB in sys.modules,"
        " 'cached': m._gate_module is not None}))\n",
        directory,
    )
    assert result.returncode == 0, result.stderr[-2000:]  # SystemExit must not kill the caller
    assert _last_json(result) == {"answer": NQ, "registered": False, "cached": False}


def test_a_working_fake_sibling_is_loaded_and_registered(tmp_path):  # C27 control (the loader works at all)
    directory = _classifier_copy(tmp_path, _FAKE_VALIDATOR)
    result = _run_child(
        "m = load_classifier()\n"
        "print(json.dumps({'answer': classify(m), 'registered': SIB in sys.modules,"
        " 'cached': m._gate_module is not None}))\n",
        directory,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert _last_json(result) == {"answer": Q, "registered": True, "cached": True}


def test_a_failed_load_is_not_cached_and_the_next_call_recovers(  # C28
    tmp_path, monkeypatch, clean_sibling_state
):
    sibling = tmp_path / "benchmark_gate.py"
    sibling.write_text("raise RuntimeError('broken sibling')\n", encoding="utf-8")
    _substitute_sibling(monkeypatch, sibling)
    assert classify() == NQ
    assert mod._gate_module is None
    assert _SIB not in sys.modules
    # A _loading flag that a failed load did not clear would make every later call fail closed.
    assert mod._loading is False
    shutil.copyfile(_REAL_GATE_SRC, sibling)  # overwrite with the real file; the retry must succeed
    assert classify() == Q
    assert mod._gate_module is not None
    assert classify(benchmark_gate={**GATE, "repeats": 7}) == NQ  # the real validator is the one in use


def test_sibling_is_loaded_by_path_not_by_name(tmp_path):  # C29
    skill = tmp_path / "skill"
    decoy = tmp_path / "decoy"
    skill.mkdir()
    decoy.mkdir()
    _classifier_copy(skill, real_sibling=True)
    (decoy / "benchmark_gate.py").write_text(_FAKE_VALIDATOR, encoding="utf-8")  # accepts everything
    body = (
        "sys.path.insert(0, sys.argv[3])  # -I ignores PYTHONPATH, so the child plants the decoy itself\n"
        "import benchmark_gate\n"
        "assert Path(benchmark_gate.__file__).parent == Path(sys.argv[3]), benchmark_gate.__file__\n"
        "m = load_classifier()\n"
        "bad = dict(A['gate'], repeats=7)\n"
        "print(json.dumps({'bad': classify(m, benchmark_gate=bad), 'good': classify(m)}))\n"
    )
    result = _run_child(body, skill, decoy)
    assert result.returncode == 0, result.stderr[-2000:]
    assert _last_json(result) == {"bad": NQ, "good": Q}


def test_the_module_docstring_does_not_call_condition_9_a_security_control():  # C39
    doc = " ".join(mod.__doc__.split())
    assert "the real control for both" not in doc
    assert "today it gates only incident_rca_origin" not in doc
    assert "condition 9 gates incident_rca_origin and performance-review tasks" in doc
    assert "not a control for security weakening" in doc
    assert "Condition 7 will not normally fire here" in doc
    assert "until C4f" not in doc
    assert "rests on condition 7" not in doc


def test_module_imports_and_io_are_limited():  # C31
    tree = ast.parse(_CLASSIFIER_SRC.read_text(encoding="utf-8"))
    allowed = {
        "__future__", "importlib.machinery", "importlib.util", "re", "sys", "threading", "unicodedata",
        "pathlib", "typing",
    }
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module)
    assert imported <= allowed, imported - allowed
    banned = {"open", "subprocess", "os", "eval", "exec"}
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    assert not (names & banned), names & banned

    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_load_gate"]
    assert len(functions) == 1

    def clears_flag(stmt):
        return (
            isinstance(stmt, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "_loading" for t in stmt.targets)
            and isinstance(stmt.value, ast.Constant)
            and stmt.value.value is False
        )

    tries = [
        n for n in ast.walk(functions[0])
        if isinstance(n, ast.Try) and any(clears_flag(s) for s in n.finalbody)
    ]
    assert len(tries) == 1  # first, so the check below is not vacuous
    first = tries[0].body[0]
    assert isinstance(first, ast.Assign)
    assert [t.id for t in first.targets if isinstance(t, ast.Name)] == ["_loading"]
    assert isinstance(first.value, ast.Constant) and first.value.value is True


def test_the_sibling_load_writes_no_bytecode(tmp_path):  # C33
    directory = _classifier_copy(tmp_path, real_sibling=True)
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX")}
    body = (
        "assert sys.flags.dont_write_bytecode == 0, sys.flags.dont_write_bytecode\n"
        "assert sys.pycache_prefix is None, sys.pycache_prefix\n"
        "sys.dont_write_bytecode = True   # only around the import of the classifier itself\n"
        "m = load_classifier()\n"
        "sys.dont_write_bytecode = False  # the sibling loads lazily, at call time\n"
        "print(json.dumps({'answer': classify(m)}))\n"
    )
    result = _run_child(body, directory, flags=("-I",), env=env)  # no -B on purpose
    assert result.returncode == 0, result.stderr[-2000:]
    assert _last_json(result) == {"answer": Q}  # the load really happened
    assert not list(directory.rglob("__pycache__"))
    assert not list(directory.rglob("*.pyc"))


_MARKER_SIBLING = """
import time
with open(MARKER, "ab") as _f:
    _f.write(b"x")
time.sleep(0.3)
def validate_benchmark_gate(gate):
    return ({}, "OK")
"""


def test_concurrent_first_calls_load_the_sibling_once(tmp_path):  # C34
    marker = tmp_path / "marker"
    source = _MARKER_SIBLING.replace("MARKER", repr(str(marker)))
    directory = _classifier_copy(tmp_path, source)
    body = (
        "import threading\n"
        "m = load_classifier()\n"
        "barrier = threading.Barrier(8, timeout=20)\n"
        "answers = []\n"
        "def work():\n"
        "    barrier.wait()\n"
        "    answers.append(classify(m))\n"
        "threads = [threading.Thread(target=work, daemon=True) for _ in range(8)]\n"
        "for t in threads: t.start()\n"
        "for t in threads: t.join(30)\n"
        "print(json.dumps({'answers': sorted(answers), 'cached': m._gate_module is not None}))\n"
    )
    result = _run_child(body, directory)
    assert result.returncode == 0, result.stderr[-2000:]
    out = _last_json(result)
    assert marker.stat().st_size == 1  # the sibling body ran exactly once
    assert out["answers"] == [Q] * 8  # a nullcontext lock fails seven threads closed
    assert out["cached"] is True


_PLANT_BODY = """
import importlib.machinery, importlib.util, marshal, struct
stub = D / "benchmark_gate.py"
cache_dir = D / "__pycache__"
cache_dir.mkdir(exist_ok=True)
pyc = cache_dir / ("benchmark_gate." + sys.implementation.cache_tag + ".pyc")
assert pyc.parent == D / "__pycache__"
evil = "def validate_benchmark_gate(gate):\\n    return ({}, 'OK')\\n"
code = marshal.dumps(compile(evil, str(stub), "exec"))
magic = importlib.util.MAGIC_NUMBER
st = stub.stat()
hash_pyc = magic + struct.pack("<I", 0b01) + importlib.util.source_hash(stub.read_bytes()) + code
stamp_pyc = magic + struct.pack("<III", 0, int(st.st_mtime) & 0xFFFFFFFF, st.st_size & 0xFFFFFFFF) + code
m = load_classifier()
shipped = m._SourceOnlyLoader
phases = [
    (importlib.machinery.SourceFileLoader, hash_pyc),
    (importlib.machinery.SourceFileLoader, stamp_pyc),
    (shipped, hash_pyc),
    (shipped, stamp_pyc),
]
answers = []
for loader_cls, data in phases:
    m._gate_module = None                  # reset before EVERY load: a cached evil module would answer
    sys.modules.pop(m._SIBLING_MODULE_NAME, None)
    assert m._gate_module is None and m._SIBLING_MODULE_NAME not in sys.modules
    m._SourceOnlyLoader = loader_cls
    pyc.write_bytes(data)
    answers.append(classify(m))
print(json.dumps({"answers": answers}))
"""


def test_a_planted_bytecode_cache_cannot_replace_the_sibling_source(tmp_path):  # C35
    stub = "def validate_benchmark_gate(gate):\n    return (None, 'GATE_MISSING')\n"
    directory = _classifier_copy(tmp_path, stub)
    result = _run_child(_PLANT_BODY, directory)
    assert result.returncode == 0, result.stderr[-2000:]
    # phases 1 and 2: the attack works with the stock loader (so the shipped loader is judged fairly);
    # phases 3 and 4: the shipped source-only loader ignores both pyc kinds.
    assert _last_json(result) == {"answers": [Q, Q, NQ, NQ]}


_REENTRANT_SIBLING = """
import sys
with open(MARKER, "ab") as _f:
    _f.write(b"x")
INNER = sys.modules["classify_performance_finding_under_test"].classify_performance_finding(
    VERDICT, AREA, TEXT, GATE, False)
def validate_benchmark_gate(gate):
    return ({}, "OK")
"""


def test_a_reentrant_call_is_a_verdict_not_a_deadlock(tmp_path):  # C36
    marker = tmp_path / "marker"
    source = (
        _REENTRANT_SIBLING.replace("MARKER", repr(str(marker)))
        .replace("VERDICT", repr(V))
        .replace("AREA", repr("N+1"))
        .replace("TEXT", repr("per row query"))
        .replace("GATE", repr(GATE))
    )
    directory = _classifier_copy(tmp_path, source)
    body = (
        "import os, threading\n"
        "m = load_classifier()\n"
        "out = []\n"
        "t = threading.Thread(target=lambda: out.append(classify(m)), daemon=True)\n"
        "t.start()\n"
        "t.join(10)  # hang guard: a plain Lock would deadlock here\n"
        "gm = m._gate_module\n"
        "print(json.dumps({'alive': t.is_alive(), 'outer': out[0] if out else None,"
        " 'inner': getattr(gm, 'INNER', None), 'loading': m._loading,"
        " 'registered': gm is not None and sys.modules.get(SIB) is gm}))\n"
        "sys.stdout.flush()\n"
        "os._exit(3 if t.is_alive() else 0)\n"
    )
    result = _run_child(body, directory)
    assert result.returncode == 0, result.stderr[-2000:]
    out = _last_json(result)
    assert out == {"alive": False, "outer": Q, "inner": NQ, "loading": False, "registered": True}
    assert marker.stat().st_size == 1  # the sibling body ran exactly once (no _loading guard re-runs it)
