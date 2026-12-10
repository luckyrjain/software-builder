"""Tests for ``classify_docs_paths`` (docs-upkeep path classifier, C7a).

See ``docs/superpowers/specs/2026-12-10-c7-docs-upkeep-executor-design.md``, ``## Path classifier``. The property under test:
exit 0 only when every entry of the net diff and of every non-merge commit is a permitted document; anything else fails closed.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "classify_docs_paths.py"
_SPEC = importlib.util.spec_from_file_location("classify_docs_paths", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

_ENV = {
    "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/nonexistent", "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
}


def _record(path: bytes, status: str = "M", old: str | None = None, new: str | None = None) -> bytes:
    default_old, default_new = {"A": ("000000", "100644"), "D": ("100644", "000000")}.get(status, ("100644", "100644"))
    return f":{old or default_old} {new or default_new} 1111111 2222222 {status}".encode() + b"\0" + path + b"\0"


# --- the pure function: rules 1 to 8 ------------------------------------------------------------------------------


@pytest.mark.parametrize("path", [
    "README.md", "CHANGELOG.md", "pkg/README.md", "pkg/sub/CHANGELOG.md", "docs/a.md", "docs/adr/0001-x.md", "docs/with space.md",
    "skills/x/README.md", "skills/x/CHANGELOG.md", "plugins/Skills/x/README.md", "docs/workflow.md", "docs/v1.2 notes/a b.c.md",
])
@pytest.mark.parametrize("status", ["A", "M"])
def test_permitted_paths(path, status):
    assert mod.docs_path_violations(_record(path.encode(), status)) == []


@pytest.mark.parametrize(("rule", "path"), [
    (3, b"docs/a\n.md"), (3, b"docs/a\t.md"), (3, b"docs/a\x7f.md"), (3, "docs/café.md".encode()), (3, b"docs/\xff.md"),
    (3, b"docs\\a.md"), (3, b".github/README.md"), (3, b"docs/.hidden.md"), (3, b"docs/../README.md"), (3, b"docs//a.md"),
    (3, b"/README.md"), (3, b"docs/"),
    (3, b"docs/workflow./x.md"), (3, b"docs/agents /a.md"), (3, b"docs/ x/a.md"), (3, b"docs/a./README.md"),
    (3, b"agents /README.md"), (3, b"docs/ a.md"), (3, b"docs/a.md "), (3, b"docs/ /a.md"),
    (4, b"docs/a.MD"), (4, b"docs/a.mdx"), (4, b"docs/a.py"), (4, b"README"), (4, b"app.py"),
    (7, b"a.md"), (7, b"notes/a.md"), (7, b"Docs/a.md"), (7, b"readme.md"), (7, b"pkg/Changelog.md"), (7, b"src/docs/a.md"),
    (8, b"skills/README.md"), (8, b"skills/x/notes/README.md"), (8, b"docs/skills/a.md"), (8, b"docs/skills/x/a.md"),
    (8, b"Skills/x/y/CHANGELOG.md"), (8, b"skills/x/skills/y/README.md"),
])
def test_refused_paths_name_the_rule(rule, path):
    violations = mod.docs_path_violations(_record(path))
    assert len(violations) == 1 and f"rule {rule}" in violations[0] and "\n" not in violations[0]


_DIRS = (
    "workflow", "workflows", "reference", "prompts", "agents", "commands", "rules", "steering", "evals", "tests",
    "fixtures", "templates", "skill-framework", "superpowers",
)
_NAMES = ("SKILL.md", "AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md", "copilot-instructions.md")


@pytest.mark.parametrize("segment", _DIRS)
def test_rule_5_refused_directories_ignore_case(segment):
    for spelled in (segment, segment.upper()):
        assert "rule 5" in mod.docs_path_violations(_record(f"docs/{spelled}/README.md".encode()))[0]


@pytest.mark.parametrize("name", _NAMES)
def test_rule_6_refused_names_ignore_case(name):
    for spelled in (name, name[:-3].upper() + ".md", name.lower()):
        assert "rule 6" in mod.docs_path_violations(_record(f"docs/{spelled}".encode()))[0]


@pytest.mark.parametrize("status", ["D", "T", "R100", "C75", "U", "X", "B"])
def test_rule_1_net_diff_permits_only_added_and_modified(status):
    assert "rule 1" in mod.docs_path_violations(_record(b"docs/a.md", status))[0]


@pytest.mark.parametrize(("status", "old", "new"), [
    ("A", "000000", "100755"), ("A", "000000", "120000"), ("A", "000000", "160000"), ("A", "100644", "100644"),
    ("M", "100644", "100755"), ("M", "100755", "100644"), ("M", "120000", "100644"), ("M", "000000", "100644"),
])
def test_rule_2_modes(status, old, new):
    assert "rule 2" in mod.docs_path_violations(_record(b"docs/a.md", status, old, new))[0]


def test_per_commit_delete_allowance_is_narrow():
    assert mod.docs_path_violations(_record(b"docs/a.md", "D"), allow_delete=True) == []
    assert "rule 2" in mod.docs_path_violations(_record(b"docs/a.md", "D", "100755"), allow_delete=True)[0]
    assert "rule 4" in mod.docs_path_violations(_record(b"a.py", "D"), allow_delete=True)[0]
    assert "rule 1" in mod.docs_path_violations(_record(b"docs/a.md", "T"), allow_delete=True)[0]


def test_every_entry_is_reported():
    raw = _record(b"a.py") + _record(b"docs/ok.md") + _record(b"b.py", "A")
    assert len(mod.docs_path_violations(raw)) == 2
    assert mod.docs_path_violations(b"") == []


@pytest.mark.parametrize("raw", [
    b"junk", b"junk\0docs/a.md\0", _record(b"docs/a.md")[:-1], _record(b"docs/a.md") + b"extra\0", _record(b""),
    _record(b"docs/a.md").replace(b"1111111", b"1111111..."), b"\0", None,
])
def test_unreadable_records_are_violations(raw):
    assert mod.docs_path_violations(raw)


# --- the command line against real repositories -------------------------------------------------------------------


class Repo:
    def __init__(self, path: Path):
        self.path = path
        path.mkdir()
        self.git("init", "-q", "-b", "main")
        self.write("README.md")
        self.write("docs/old.md")
        self.base = self.commit()

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", str(self.path), *args], env=_ENV, check=True, capture_output=True)
        return done.stdout.decode(errors="replace").strip()

    def write(self, name: str, text: str = "x\n") -> Path:
        target = self.path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        return target

    def commit(self, *, add: bool = True) -> str:
        if add:
            self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "c")
        return self.git("rev-parse", "HEAD")

    def run(self, base=None, head=None, *, repo=None, env=None, args=None):
        if args is None:
            args = ["--repo", str(repo or self.path), "--base", base or self.base, "--head", head or self.git("rev-parse", "HEAD")]
        return subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), *args], env={**_ENV, **(env or {})},
                              capture_output=True, text=True, cwd=self.path.parent, check=False)


@pytest.fixture
def repo(tmp_path) -> Repo:
    return Repo(tmp_path / "repo")


def _assert_refused(done, *needles: str):
    assert done.returncode == 1, done.stderr
    for needle in needles:
        assert needle in done.stdout


def test_documentation_only_change_passes_and_writes_nothing(repo):
    repo.write("README.md", "changed\n")
    repo.write("docs/new.md")
    repo.commit()

    def snapshot():
        return {str(p): (p.lstat().st_mtime_ns, p.lstat().st_size) for p in repo.path.rglob("*")}

    before = snapshot()
    done = repo.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert snapshot() == before


def _symlink(repo):
    (repo.path / "docs/link.md").symlink_to("../README.md")


def _executable(repo):
    repo.write("docs/run.md").chmod(0o755)


def _rename_out_of_docs(repo):
    repo.git("mv", "docs/old.md", "old.py")


def _delete_base_document(repo):
    repo.git("rm", "-q", "docs/old.md")


def _newline_path(repo):
    repo.write("docs/a\nb.md")


@pytest.mark.parametrize(("change", "needle"), [
    (_symlink, "120000"), (_executable, "100755"), (_rename_out_of_docs, "old.py"), (_delete_base_document, "rule 1"),
    (_newline_path, "a\\nb.md"),
])
def test_refused_changes(repo, change, needle):
    change(repo)
    repo.commit()
    _assert_refused(repo.run(), needle)


def test_submodule_bump_hidden_by_ignore_all_is_seen(repo):
    repo.write(".gitmodules", '[submodule "sub"]\n\tpath = sub\n\turl = ./sub\n\tignore = all\n')
    repo.git("add", ".gitmodules")
    repo.git("update-index", "--add", "--cacheinfo", f"160000,{repo.base},sub")
    base = repo.commit(add=False)
    repo.git("update-index", "--cacheinfo", f"160000,{base},sub")
    repo.write("docs/new.md")
    repo.git("add", "docs/new.md")
    head = repo.commit(add=False)
    repo.git("config", "diff.ignoreSubmodules", "all")
    assert "sub" not in repo.git("diff", "--name-only", base, head)  # the configuration really does hide it
    _assert_refused(repo.run(base, head), "160000", "'sub'")


def test_replace_ref_cannot_swap_the_head(repo):
    repo.write("app.py")
    head = repo.commit()
    repo.git("checkout", "-q", "-b", "decoy", repo.base)
    repo.write("docs/new.md")
    repo.git("replace", head, repo.commit())
    assert repo.git("diff", "--name-only", repo.base, head) == "docs/new.md"  # the replace ref really does hide it
    _assert_refused(repo.run(head=head), "app.py")


def _add_then_remove(repo) -> tuple[str, str]:
    repo.write("app.py")
    first = repo.commit()
    (repo.path / "app.py").unlink()
    repo.write("docs/new.md")
    return first, repo.commit()


def test_file_added_then_removed_is_seen(repo):
    first, head = _add_then_remove(repo)
    _assert_refused(repo.run(), f"commit {first}", f"commit {head}", "app.py")


def test_graft_cannot_drop_a_commit_from_the_range(repo):
    first, head = _add_then_remove(repo)
    (repo.path / ".git/info").mkdir(exist_ok=True)
    (repo.path / ".git/info/grafts").write_text(f"{head} {repo.base}\n")
    assert repo.git("rev-list", f"{repo.base}..{head}") == head  # the graft really does drop it
    _assert_refused(repo.run(), f"commit {first}", "app.py")


def test_diff_relative_cannot_narrow_the_listing(repo):
    repo.write("app.py")
    repo.write("docs/new.md")
    repo.commit()
    repo.git("config", "diff.relative", "true")
    _assert_refused(repo.run(repo=repo.path / "docs"), "app.py")


def test_parentless_commit_in_the_range_is_a_violation(repo):
    repo.git("checkout", "-q", "--orphan", "other")
    repo.git("rm", "-q", "-r", "-f", ".")
    repo.write("docs/unrelated.md")
    root = repo.commit()
    repo.git("checkout", "-q", "main")
    repo.git("merge", "-q", "--no-edit", "--allow-unrelated-histories", "other")
    _assert_refused(repo.run(), f"commit {root}: has no parent")


def test_branch_updated_by_merging_the_default_branch_passes(repo):
    repo.git("checkout", "-q", "-b", "topic")
    repo.write("docs/new.md")
    repo.commit()
    repo.git("checkout", "-q", "main")
    repo.write("app.py")
    main = repo.commit()
    repo.git("checkout", "-q", "topic")
    repo.git("merge", "-q", "--no-edit", "main")
    done = repo.run(base=main)
    assert done.returncode == 0, done.stdout + done.stderr


def test_document_added_then_renamed_passes(repo):
    repo.write("docs/draft.md")
    repo.commit()
    repo.git("mv", "docs/draft.md", "docs/final.md")
    repo.commit()
    done = repo.run()
    assert done.returncode == 0, done.stdout + done.stderr


def test_inherited_environment_cannot_redirect_or_reconfigure(repo, tmp_path):
    repo.write("app.py")
    repo.commit()
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "git").write_text("#!/bin/sh\nexit 0\n")
    (fake / "git").chmod(0o755)
    head = repo.git("rev-parse", "HEAD")
    done = repo.run(head=head, env={
        "PATH": f"{fake}:{_ENV['PATH']}", "GIT_DIR": str(tmp_path / "nowhere"), "GIT_WORK_TREE": str(tmp_path),
        "GIT_OBJECT_DIRECTORY": str(tmp_path), "GIT_CONFIG_PARAMETERS": "'diff.relative=true'", "GIT_CONFIG_COUNT": "junk",
    })
    _assert_refused(done, "app.py")


def test_no_configured_program_runs(repo, tmp_path):
    ran = tmp_path / "ran"
    program = tmp_path / "program"
    program.write_text(f"#!/bin/sh\necho x >> '{ran}'\n")
    program.chmod(0o755)
    repo.write(".gitattributes", "* diff=spy\n")
    repo.write("docs/new.md")
    repo.commit()
    for key in ("diff.external", "diff.spy.textconv", "diff.spy.command", "core.fsmonitor", "core.pager"):
        repo.git("config", key, str(program))
    repo.git("config", "pager.diff", "true")
    for hook in ("post-index-change", "reference-transaction"):
        (repo.path / ".git/hooks").mkdir(exist_ok=True)
        (repo.path / ".git/hooks" / hook).symlink_to(program)
    ran.unlink(missing_ok=True)  # the setup commands above may themselves have run it
    done = repo.run(base=repo.base, head=(repo.path / ".git/refs/heads/main").read_text().strip(),
                    env={"GIT_EXTERNAL_DIFF": str(program), "GIT_PAGER": str(program)})
    assert done.returncode == 1 and ".gitattributes" in done.stdout, done.stderr
    assert not ran.exists()


def test_unusable_ranges_and_inputs_exit_2(repo, tmp_path):
    repo.write("docs/new.md")
    head = repo.commit()
    repo.git("tag", "-a", "-m", "t", "v1", head)
    repo.git("checkout", "-q", "-b", "side", repo.base)
    repo.write("docs/side.md")
    side = repo.commit()
    empty = tmp_path / "empty"
    empty.mkdir()
    cases = {
        "non-ancestor base": repo.run(side, head), "empty range": repo.run(head, head), "reversed": repo.run(head, repo.base),
        "ref name": repo.run(repo.base, "main"), "abbreviated": repo.run(repo.base, head[:12]),
        "upper case": repo.run(repo.base, head.upper()), "option-like": repo.run("--output=x", head),
        "tag object": repo.run(repo.base, repo.git("rev-parse", "v1")), "unknown object": repo.run("0" * 40, head),
        "not a repository": repo.run(repo.base, head, repo=empty), "empty repo": repo.run(args=["--repo", "", "--base", repo.base, "--head", head]),
        "no arguments": repo.run(args=[]), "help": repo.run(args=["--repo", str(repo.path), "--base", repo.base, "--head", head, "--help"]),
        "abbreviated option": repo.run(args=["--rep", str(repo.path), "--base", repo.base, "--head", head]),
    }
    assert {name: done.returncode for name, done in cases.items()} == dict.fromkeys(cases, 2)


def test_commits_that_net_to_nothing_do_not_pass(repo):
    repo.write("app.py")
    repo.commit()
    (repo.path / "app.py").unlink()
    repo.commit()
    done = repo.run()
    assert done.returncode == 2 and "empty" in done.stderr


@pytest.mark.parametrize("command", ["rev-parse", "diff", "rev-list"])
@pytest.mark.parametrize("failure", [b"junk\n", OSError("boom")])
def test_output_it_does_not_understand_exits_2(repo, monkeypatch, command, failure):
    repo.write("docs/new.md")
    head = repo.commit()
    real = mod._git

    def fake(path, *args):
        if args[0] != command:
            return real(path, *args)
        if isinstance(failure, Exception):
            raise failure
        return failure

    monkeypatch.setattr(mod, "_git", fake)
    assert mod.main(["--repo", str(repo.path), "--base", repo.base, "--head", head]) == 2
