"""Tests for `check_k8s_resource_change` (k8s rightsizing -> loop-task-implementer, C8a).

Covers rules 1 to 9 of spec D4 -- see `docs/superpowers/specs/2026-12-10-c8-infra-iac-executor-design.md`
(revision 4) -- and the plan's five Review Focus cases. The property under test: `OK` / exit 0 only when
every rule holds; everything else is `REJECT:<code>` (exit 1) or undecided (exit 2).
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_MODULE_PATH = (
    Path(__file__).resolve().parent.parent / "scripts" / "check_k8s_resource_change.py"
)
_SPEC = importlib.util.spec_from_file_location("check_k8s_resource_change", _MODULE_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_module = importlib.util.module_from_spec(_SPEC)
sys.modules.setdefault("check_k8s_resource_change", _module)
_SPEC.loader.exec_module(_module)

check_change = _module.check_change
main = _module.main

DEPLOY = """\
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment
spec:
  template:
    spec:
      containers:
        - name: app
          image: payment:1.2.3
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
"""

VALUES = """\
replicaCount: 2
resources:
  requests:
    cpu: "500m"
    memory: 512Mi
"""

PATH = "deploy/values.yaml"


def inputs(**changes):
    change = {
        "path": PATH,
        "field": "resources.requests.cpu",
        "current": "500m",
        "target": "300m",
        "recommendation_id": "REC_CPU_REDUCE",
    }
    change.update(changes)
    return {
        "k8s_rightsizing_origin": True,
        "k8s_rightsizing_change": change,
        "rightsizing_report_ref": "report-1",
    }


def memory(current="512Mi", target="768Mi", rec="REC_MEMORY_INCREASE"):
    return inputs(field="resources.requests.memory", current=current, target=target, recommendation_id=rec)


def run(spec, base, head=None):
    """check_change with head defaulting to base with the one value replaced."""
    change = spec["k8s_rightsizing_change"]
    if head is None:
        head = base.replace(str(change["current"]), str(change["target"]), 1)
    return check_change(spec, base.encode(), head.encode())


def values(current="500m", extra="", resource="cpu"):
    return f"resources:\n  requests:\n    {resource}: {current}\n{extra}"


# --- passing cases -----------------------------------------------------------------------------


@pytest.mark.parametrize("blob", [DEPLOY, VALUES], ids=["deployment", "helm_values"])
def test_cpu_reduce_passes(blob):
    assert run(inputs(), blob) == "OK"


def test_memory_increase_in_full_container_passes():
    assert run(memory(), DEPLOY) == "OK"


def test_memory_increase_in_values_with_higher_limit_passes():
    assert run(memory(), VALUES + "  limits:\n    memory: 1Gi\n") == "OK"


@pytest.mark.parametrize("kind", ["Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob", "Rollout"])
def test_workload_kinds_pass(kind):
    assert run(inputs(), DEPLOY.replace("Deployment", kind)) == "OK"


def test_other_documents_may_have_any_kind():
    assert run(inputs(), "kind: Service\nspec: {}\n---\n" + DEPLOY) == "OK"


# --- rule 1: object ----------------------------------------------------------------------------


def _with(mutate):
    spec = inputs()
    mutate(spec)
    return spec


@pytest.mark.parametrize(
    "spec",
    [
        None,
        [],
        _with(lambda s: s.pop("k8s_rightsizing_origin")),
        _with(lambda s: s.update(k8s_rightsizing_origin="true")),
        _with(lambda s: s.update(k8s_rightsizing_origin=1)),
        _with(lambda s: s.pop("k8s_rightsizing_change")),
        _with(lambda s: s.update(k8s_rightsizing_change=[])),
        _with(lambda s: s["k8s_rightsizing_change"].pop("target")),
        _with(lambda s: s["k8s_rightsizing_change"].update(extra="x")),
        _with(lambda s: s["k8s_rightsizing_change"].update(current=500)),
        _with(lambda s: s["k8s_rightsizing_change"].update(target=None)),
        _with(lambda s: s.update(security_review_origin=True)),
        _with(lambda s: s.update(other_origin=False)),
    ],
)
def test_rule1_object(spec):
    assert check_change(spec, VALUES.encode(), VALUES.encode()) == "REJECT:OBJECT"


# --- rule 2: path ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "/abs/values.yaml",
        "deploy/my values.yaml",
        "deploy/valu\u00e9s.yaml",
        "a\\b.yaml",
        "values.yaml\n",
        "a" * 196 + ".yaml",
        "deploy/values.json",
        "deploy/values.YAML",
        "deploy//values.yaml",
        "../values.yaml",
        "deploy/./values.yaml",
        ".github/values.yaml",
        "deploy/.values.yaml",
        "chart/templates/deploy.yaml",
        "chart/Templates/deploy.yaml",
        "",
    ],
)
def test_rule2_path(path):
    assert run(inputs(path=path), VALUES) == "REJECT:PATH"


@pytest.mark.parametrize("path", ["values.yml", "a" * 195 + ".yaml", "templates.d/a-b_c.yaml"])
def test_rule2_path_allowed(path):
    assert run(inputs(path=path), VALUES) == "OK"


# --- rule 3: field and recommendation ----------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {"field": "resources.limits.cpu"},
        {"field": "replicas"},
        {"recommendation_id": "REC_MEMORY_REDUCE"},
        {"recommendation_id": "REC_MANIFEST_RECONCILE"},
        {"field": "resources.requests.memory"},
    ],
)
def test_rule3_field(changes):
    assert run(inputs(**changes), VALUES) == "REJECT:FIELD"


# --- rule 4: values ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "current,target",
    [
        ("0500m", "300m"),  # leading zero
        ("500m", "0300m"),
        ("500Mi", "300Mi"),  # memory unit on cpu
        ("5e2m", "300m"),
        (".5", "300m"),
        ("500m", "-300m"),
        ("500m ", "300m"),
        ("0", "0"),  # current not above zero
        ("500m", "500m"),  # not below
        ("500m", "600m"),  # wrong direction
        ("500m", "249m"),  # below half
        ("9" * 10000, "9" * 10000),  # too large to compare
    ],
)
def test_rule4_cpu_values(current, target):
    assert run(inputs(current=current, target=target), values(), values()) == "REJECT:VALUE"


@pytest.mark.parametrize(
    "current,target",
    [
        ("512Mi", "1025Mi"),  # above double
        ("512Mi", "512Mi"),  # not above
        ("512Mi", "400Mi"),  # wrong direction
        ("512m", "768m"),  # cpu unit on memory
        ("512mi", "768Mi"),
        ("1Gi", "1000M"),  # 1000M < 1Gi
    ],
)
def test_rule4_memory_values(current, target):
    assert run(memory(current, target), values(resource="memory"), values(resource="memory")) == "REJECT:VALUE"


@pytest.mark.parametrize(
    "current,target",
    [("500m", "250m"), ("1", "500m"), ("0.5", "0.25"), ("1.0", "999m")],
)
def test_rule4_cpu_bounds_are_exact_and_inclusive(current, target):
    assert run(inputs(current=current, target=target), values(current)) == "OK"


def test_rule4_memory_double_across_units_passes():
    extra = "  limits:\n    memory: 3Gi\n"
    assert run(memory("512Mi", "1Gi"), values("512Mi", extra, "memory")) == "OK"


# --- rule 7: text ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "head",
    [
        VALUES,  # no change
        VALUES.replace('"500m"', '"300m"').replace("512Mi", "256Mi"),  # two lines
        VALUES.replace('"500m"', '"300m"') + "# note\n",  # added line
        VALUES.replace('"500m"', '"300m" # trimmed'),  # comment on the line
        VALUES.replace('"500m"', "300m"),  # quoting change
        VALUES.replace('    cpu: "500m"', '   cpu: "300m"'),  # indentation
    ],
)
def test_rule7_text(head):
    assert run(inputs(), VALUES, head) == "REJECT:TEXT"


def test_rule7_two_occurrences_on_the_line():
    base = "resources: {requests: {cpu: 500m}}  # was 500m\n"
    assert run(inputs(), base) == "REJECT:TEXT"


def test_rule7_overlapping_occurrences_on_the_line():
    spec = inputs(current="11", target="12", recommendation_id="REC_CPU_INCREASE")
    assert run(spec, values("111"), values("121")) == "REJECT:TEXT"


def test_rule7_not_utf8():
    head = VALUES.replace('"500m"', '"300m"').encode()
    assert check_change(inputs(), VALUES.encode() + b"# \xff\n", head + b"# \xff\n") == "REJECT:TEXT"


def test_rule7_size_limit():
    pad = "#" + "x" * (256 * 1024 - len(VALUES) - 2) + "\n"
    assert len(VALUES + pad) == 256 * 1024
    assert run(inputs(), VALUES + pad) == "OK"
    assert run(inputs(), VALUES + "x" + pad) == "REJECT:TEXT"


# --- rule 8: meaning ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "base",
    [
        # alias
        values(extra="a: &x 1\nb: *x\n"),
        # duplicate key
        values(extra="a: 1\na: 2\n"),
        # duplicate field key
        "resources:\n  requests:\n    cpu: 500m\n    cpu: 500m\n",
        # field occurs twice
        "a:\n  " + values().replace("\n ", "\n   ") + "b:\n  resources:\n    requests:\n      cpu: 1\n",
        # twice across documents
        values() + "---\n" + values("1"),
        # field absent
        "requests:\n  cpu: 500m\n",
        # non-workload kind
        "kind: LimitRange\n" + values(),
        "kind: List\n" + values(),
        # global segment
        "global:\n  resources:\n    requests:\n      cpu: 500m\n",
        # unparseable
        values(extra="a: [\n"),
    ],
)
def test_rule8_meaning(base):
    assert run(inputs(), base) == "REJECT:MEANING"


def test_rule8_value_is_not_current():
    base = "resources:\n  requests:\n    cpu: 400m  \nnote: x\n"
    base = base.replace("note: x", "note: 500m")
    assert run(inputs(), base) == "REJECT:MEANING"


# --- rule 9: limit -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "limits",
    [
        "  limits:\n    cpu: 500m\n",  # current equals limit
        "  limits:\n    cpu: 0.5\n",  # equal as quantities
        "  limits:\n    cpu: 400m\n",
        "  limits:\n    cpu: lots\n",
        "  limits:\n    cpu: 01\n",
        "  limits:\n    cpu:\n",
        "  limits:\n    cpu: {a: 1}\n",
        "  limits: all\n",
        "  <<: {limits: {cpu: 100m}}\n",
        "  limits:\n    <<: {cpu: 100m}\n",
    ],
)
def test_rule9_limit_on_reduce(limits):
    assert run(inputs(), values(extra=limits)) == "REJECT:LIMIT"


@pytest.mark.parametrize("target", ["800m", "900m"])
def test_rule9_increase_target_not_below_limit(target):
    spec = inputs(target=target, recommendation_id="REC_CPU_INCREASE")
    assert run(spec, values(extra="  limits:\n    cpu: 800m\n")) == "REJECT:LIMIT"


@pytest.mark.parametrize("extra", ["", "  limits:\n    memory: 1Gi\n", "  limits:\n", "  limits: {}\n"])
def test_rule9_reduce_without_cpu_limit_passes(extra):
    assert run(inputs(), values(extra=extra)) == "OK"


@pytest.mark.parametrize(
    "base",
    [
        VALUES,  # values file
        "image: x\n" + VALUES,  # image but no kind
        DEPLOY.replace("          image: payment:1.2.3\n", ""),  # patch
    ],
    ids=["no_kind_no_image", "no_kind", "no_image"],
)
def test_rule9_increase_without_limit_needs_full_container(base):
    spec = inputs(target="600m", recommendation_id="REC_CPU_INCREASE")
    assert run(spec, base) == "REJECT:LIMIT"


# --- review focus ------------------------------------------------------------------------------


def test_focus1_line_inside_block_string_is_refused():
    base = 'note: |\n    cpu: 500m\nresources:\n  requests:\n    cpu: "500m"\n'
    assert run(inputs(), base) == "REJECT:MEANING"


@pytest.mark.parametrize("written", ["1", '"1"', "'1'"])
def test_focus2_unquoted_number_matches_quoted_current(written):
    assert run(inputs(current="1", target="500m"), values(written)) == "OK"


def test_focus3_crlf_and_missing_final_newline():
    crlf = VALUES.replace("\n", "\r\n")
    assert run(inputs(), crlf) == "OK"
    assert run(inputs(), VALUES.rstrip("\n")) == "OK"
    changed = VALUES.replace('"500m"', '"300m"')
    assert run(inputs(), crlf, changed) == "REJECT:TEXT"
    assert run(inputs(), crlf, crlf.replace('"500m"\r', '"300m"')) == "REJECT:TEXT"
    assert run(inputs(), VALUES, changed.rstrip("\n")) == "REJECT:TEXT"


@pytest.mark.parametrize(
    "extra",
    ["a: " + "[" * 5000 + "]" * 5000 + "\n", "a: &a [x, x]\nb: &b [*a, *a]\nc: [*b, *b]\n"],
    ids=["deep_nesting", "alias_bomb"],
)
def test_focus5_yaml_bombs_are_refused(extra):
    assert run(inputs(), values(extra=extra)) == "REJECT:MEANING"


@pytest.mark.parametrize("key", ["path", "field", "current", "target", "recommendation_id"])
def test_focus5_huge_strings_are_refused(key):
    assert run(inputs(**{key: "1" * 100_000}), VALUES, VALUES).startswith("REJECT:")


# --- main with real git repositories (rules 5, 6 and the CLI) ----------------------------------

_GIT_ENV = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.test",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.test",
}
HEAD_VALUES = VALUES.replace('"500m"', '"300m"')


class Repo:
    def __init__(self, root: Path):
        self.root = root / "repo"
        self.root.mkdir()
        self.inputs_file = root / "inputs.json"
        self.inputs_file.write_text(json.dumps(inputs()))
        self.git("init", "-q")
        self.write(PATH, VALUES)
        self.write("other.txt", "a\n")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args], env=_GIT_ENV, check=True, capture_output=True, text=True
        ).stdout.strip()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "c")
        return self.git("rev-parse", "HEAD")

    def argv(self, base=None, head=None, repo=None):
        return [
            "--specialist-inputs", str(self.inputs_file),
            "--repo", str(repo or self.root),
            "--base", base or self.base,
            "--head", head or self.git("rev-parse", "HEAD"),
        ]  # fmt: skip


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


def verdict(capsys, argv):
    code = main(argv)
    return code, capsys.readouterr().out.strip()


def good_head(repo):
    repo.write(PATH, HEAD_VALUES)
    return repo.commit()


def test_main_ok(repo, capsys):
    good_head(repo)
    assert verdict(capsys, repo.argv()) == (0, "OK")


def test_main_runs_isolated(repo):
    good_head(repo)
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(_MODULE_PATH), *repo.argv()], capture_output=True, text=True
    )
    assert (done.returncode, done.stdout) == (0, "OK\n")


def test_main_object_rule_comes_before_git_rules(repo, capsys):
    repo.inputs_file.write_text("{}")
    assert verdict(capsys, repo.argv(base="abc", head="def")) == (1, "REJECT:OBJECT")


def test_main_content_rules_apply(repo, capsys):
    repo.write(PATH, HEAD_VALUES + "# x\n")
    repo.commit()
    assert verdict(capsys, repo.argv()) == (1, "REJECT:TEXT")


@pytest.mark.parametrize("bad", ["short", "ref", "upper"])
def test_main_range_needs_full_object_ids(repo, capsys, bad):
    head = good_head(repo)
    value = {"short": repo.base[:12], "ref": "HEAD~1", "upper": repo.base.upper()}[bad]
    assert verdict(capsys, repo.argv(base=value)) == (1, "REJECT:RANGE")
    value = {"short": head[:12], "ref": "HEAD", "upper": head.upper()}[bad]
    assert verdict(capsys, repo.argv(head=value)) == (1, "REJECT:RANGE")


def unrelated_commit(repo):
    return repo.git("commit-tree", f"{repo.base}^{{tree}}", "-m", "orphan")


def test_main_base_not_an_ancestor(repo, capsys):
    good_head(repo)
    assert verdict(capsys, repo.argv(base=unrelated_commit(repo))) == (1, "REJECT:RANGE")


def test_main_two_changed_files(repo, capsys):
    repo.write("other.txt", "b\n")
    good_head(repo)
    assert verdict(capsys, repo.argv()) == (1, "REJECT:DIFF")


def test_main_no_change(repo, capsys):
    assert verdict(capsys, repo.argv()) == (1, "REJECT:DIFF")


def _mode_change(repo):
    repo.write(PATH, HEAD_VALUES)
    (repo.root / PATH).chmod(0o755)


def _rename(repo):
    repo.git("mv", PATH, "deploy/other.yaml")


def _symlink(repo):
    (repo.root / PATH).unlink()
    (repo.root / PATH).symlink_to("../other.txt")


@pytest.mark.parametrize("change", [_mode_change, _rename, _symlink])
def test_main_not_a_plain_modification(repo, capsys, change):
    change(repo)
    repo.commit()
    assert verdict(capsys, repo.argv()) == (1, "REJECT:DIFF")


def test_main_old_mode_must_be_a_plain_file(repo, capsys):
    (repo.root / PATH).chmod(0o755)
    base = repo.commit()
    (repo.root / PATH).chmod(0o644)
    repo.write(PATH, HEAD_VALUES)
    repo.commit()
    assert verdict(capsys, repo.argv(base=base)) == (1, "REJECT:DIFF")


def test_main_ignored_submodule_change_is_still_seen(repo, capsys):
    repo.write(PATH, HEAD_VALUES)
    repo.git("add", PATH)
    repo.git("update-index", "--add", "--cacheinfo", f"160000,{repo.base},vendor/sub")
    repo.git("commit", "-qm", "gitlink")
    repo.git("config", "diff.ignoreSubmodules", "all")
    assert verdict(capsys, repo.argv(head=repo.git("rev-parse", "HEAD"))) == (1, "REJECT:DIFF")


def test_main_tag_object_is_not_a_commit_id(repo, capsys):
    good_head(repo)
    repo.git("tag", "-a", "-m", "t", "v1", repo.base)
    assert verdict(capsys, repo.argv(base=repo.git("rev-parse", "v1"))) == (1, "REJECT:RANGE")


def test_main_added_file_and_wrong_path(repo, capsys):
    repo.write("deploy/new.yaml", HEAD_VALUES)
    repo.commit()
    repo.inputs_file.write_text(json.dumps(inputs(path="deploy/new.yaml")))
    assert verdict(capsys, repo.argv()) == (1, "REJECT:DIFF")
    repo.inputs_file.write_text(json.dumps(inputs()))
    assert verdict(capsys, repo.argv()) == (1, "REJECT:DIFF")


def test_focus4_diff_relative_does_not_hide_files(repo, capsys):
    repo.write("other.txt", "b\n")
    good_head(repo)
    repo.git("config", "diff.relative", "true")
    # the name a relative diff run from deploy/ would print, with other.txt hidden
    repo.inputs_file.write_text(json.dumps(inputs(path="values.yaml")))
    assert verdict(capsys, repo.argv(repo=repo.root / "deploy")) == (1, "REJECT:DIFF")


def test_focus4_replace_ref_is_ignored(repo, capsys):
    good_head(repo)
    clean = repo.git("rev-parse", "HEAD^{tree}")
    repo.write("other.txt", "b\n")
    head = repo.commit()
    fake = repo.git("commit-tree", clean, "-p", repo.base, "-m", "fake")
    repo.git("replace", head, fake)
    assert verdict(capsys, repo.argv()) == (1, "REJECT:DIFF")


def test_focus4_graft_is_ignored(repo, capsys):
    head = good_head(repo)
    orphan = unrelated_commit(repo)
    grafts = repo.root / ".git" / "info" / "grafts"
    grafts.parent.mkdir(exist_ok=True)
    grafts.write_text(f"{head} {orphan}\n")
    assert verdict(capsys, repo.argv(base=orphan)) == (1, "REJECT:RANGE")


def test_inherited_git_dir_does_not_redirect(repo, capsys, monkeypatch):
    good_head(repo)
    argv = repo.argv()
    monkeypatch.setenv("GIT_DIR", str(repo.root.parent / "nowhere"))
    assert verdict(capsys, argv) == (0, "OK")


@pytest.mark.parametrize("argv", [[], ["--help"], ["-h"], ["--nope"]])
def test_main_bad_usage_is_undecided(argv, capsys):
    assert main(argv) == 2


@pytest.mark.parametrize("content", ["not json", "[" * 100_000, None], ids=["bad", "deep", "missing"])
def test_main_unreadable_inputs_is_undecided(repo, capsys, content):
    good_head(repo)
    argv = repo.argv()
    if content is None:
        repo.inputs_file.unlink()
    else:
        repo.inputs_file.write_text(content)
    assert verdict(capsys, argv) == (2, "")


def test_main_git_failure_is_undecided(repo, capsys, tmp_path):
    good_head(repo)
    assert verdict(capsys, repo.argv(base="0" * 40)) == (2, "")
    argv = repo.argv()
    argv[3] = str(tmp_path / "not-a-repo")
    assert verdict(capsys, argv) == (2, "")


def test_main_without_pyyaml_is_undecided(repo):
    good_head(repo)
    code = (
        "import runpy, sys; sys.modules['yaml'] = None; sys.argv = sys.argv[1:]; "
        "runpy.run_path(sys.argv[0], run_name='__main__')"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code, str(_MODULE_PATH), *repo.argv()],
        capture_output=True,
        text=True,
    )
    assert (done.returncode, done.stdout) == (2, "")
    assert "PyYAML" in done.stderr
