"""The local Jenkins builds the last commits: `aisland jenkins checkout` keeps them in a folder beside the workspace.

`<workspace>-committed` holds a repository per project at the live clone's last commit — pushed or not —, the
workspace's own files, and a small Python environment holding the projects alone, the other packages read from the
workspace's `.venv`. What is not committed stays out, and is counted. While a build that uses the folder still runs,
another checkout changes nothing: a build tests one state from its start to its end.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List

import pytest
from click.testing import CliRunner

from aisland import cli, committed, locations, machine_config
from aisland.errors import AislandError
from aisland.services import jenkins_checkout
from aisland.workspace import activation
from tests.test_root_project import Rooted, _git, _set_up, builtin_set, isolated_git, rooted

__all__ = ["builtin_set", "isolated_git", "rooted"]  # the fixtures this module takes from the root project's tests

NO_BUILD: Dict[str, str] = {}


@pytest.fixture
def workspace(rooted: Rooted, builtin_set: None, monkeypatch: pytest.MonkeyPatch) -> Rooted:
    """After setup: `acme` (the root project) and `models` cloned, `tools` switched off, a `.env` at the root; the
    Python environment left out (`TestTheEnvironment` makes a real one)."""
    _set_up(rooted)
    if _git(rooted.project, "status", "--porcelain"):  # what setup wrote into `workspace.toml`
        _git(rooted.project, "commit", "-q", "-a", "-m", "setup")
    (rooted.root / ".env").write_text("DATA_ROOT=/data\n")
    (rooted.root / ".venv" / "bin").mkdir(parents=True)
    monkeypatch.setattr(committed, "make_environment", lambda root, folder: None)
    return rooted


def _folder(workspace: Rooted) -> Path:
    return workspace.root.parent / "work-committed"


def _commit(repo: Path, files: Dict[str, str], message: str = "more") -> str:
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


# --- what the folder holds ------------------------------------------------------------------------------------------


def test_each_project_is_there_at_its_last_commit_pushed_or_not(workspace: Rooted) -> None:
    models = workspace.root / "models"
    last = _commit(models, {"models.py": "ANSWER = 42\n"})  # never pushed
    taken = jenkins_checkout.checkout(workspace.root, NO_BUILD)
    assert taken.folder == _folder(workspace) == jenkins_checkout.location(workspace.root)
    assert sorted(taken.commits) == ["acme", "models"]
    assert taken.commits["models"] == last == _git(taken.folder / "models", "rev-parse", "HEAD")
    assert (taken.folder / "models" / "models.py").read_text() == "ANSWER = 42\n"
    assert _git(taken.folder / "models", "branch", "--show-current") == ""  # no branch: nobody commits there
    assert _git(models, "branch", "--show-current") == "dev/main"  # the live clone is left as it was
    assert _git(models, "worktree", "list").count("\n") == 0


def test_what_is_not_committed_stays_out_and_is_counted(workspace: Rooted) -> None:
    models = workspace.root / "models"
    _commit(models, {"models.py": "ANSWER = 42\n"})
    (models / "models.py").write_text("ANSWER = \n")  # half a line, as an editor saves it
    (models / "new.py").write_text("")
    _git(models, "add", "new.py")
    taken = jenkins_checkout.checkout(workspace.root, NO_BUILD)
    assert taken.left_out == {"models": 2}
    assert (taken.folder / "models" / "models.py").read_text() == "ANSWER = 42\n"
    assert not (taken.folder / "models" / "new.py").exists()
    assert (models / "models.py").read_text() == "ANSWER = \n"


def test_the_next_checkout_brings_the_new_commits_and_takes_away_what_a_build_left(workspace: Rooted) -> None:
    """A build's caches (ignored files) stay: the next build starts from them. A package a commit deletes goes whole —
    its `__pycache__` alone would keep it importable, as a namespace package."""
    models = workspace.root / "models"
    _commit(models, {".gitignore": "target/\n__pycache__/\n", "old/__init__.py": "", "models.py": "A = 1\n"})
    copy = jenkins_checkout.checkout(workspace.root, NO_BUILD).folder / "models"
    (copy / "old" / "__pycache__").mkdir()
    (copy / "old" / "__pycache__" / "x.pyc").write_text("")
    (copy / "target").mkdir()
    (copy / "target" / "built").write_text("")
    (copy / "models.py").write_text("a test rewrote me\n")
    (copy / "left.txt").write_text("")
    (models / "old" / "__init__.py").unlink()
    last = _commit(models, {"models.py": "A = 2\n"})
    assert jenkins_checkout.checkout(workspace.root, NO_BUILD).commits["models"] == last
    assert (copy / "models.py").read_text() == "A = 2\n"
    assert not (copy / "left.txt").exists() and not (copy / "old").exists()
    assert (copy / "target" / "built").exists()


def test_a_project_switched_off_since_is_taken_away_again(workspace: Rooted) -> None:
    machine_config.put(workspace.root, "aisland.active.tools.active", True)
    activation.reconcile(workspace.root)
    assert "tools" in jenkins_checkout.checkout(workspace.root, NO_BUILD).commits
    machine_config.put(workspace.root, "aisland.active.tools.active", False)
    assert "tools" not in jenkins_checkout.checkout(workspace.root, NO_BUILD).commits
    assert not (_folder(workspace) / "tools").exists()
    assert (workspace.root / "tools" / ".git").exists()  # the live clone is nobody's to delete


def test_a_project_without_a_commit_is_left_out_with_a_warning(
    workspace: Rooted, capsys: pytest.CaptureFixture[str]
) -> None:
    models = workspace.root / "models"
    _git(models, "checkout", "-q", "--orphan", "fresh")
    assert sorted(jenkins_checkout.checkout(workspace.root, NO_BUILD).commits) == ["acme"]
    assert "models has no commit" in capsys.readouterr().err


def test_the_folder_holds_the_workspaces_own_files(workspace: Rooted) -> None:
    """The root project's files come from its COMMIT; `.env` is this machine's, and is never in a commit."""
    (workspace.root / "Cargo.lock").write_text("# made by cargo at the root\n")
    (workspace.project / "TASKS.md").write_text("half written")
    folder = jenkins_checkout.checkout(workspace.root, NO_BUILD).folder
    assert os.readlink(folder / "workspace.toml") == "acme/workspace.toml"
    assert (folder / "TASKS.md").resolve() == (folder / "acme" / "TASKS.md").resolve()
    assert (folder / "TASKS.md").read_text() == "# tasks\n"
    assert (folder / ".env").resolve() == (workspace.root / ".env").resolve()
    assert (folder / "Cargo.lock").read_text() == "# made by cargo at the root\n"
    assert not (folder / "Cargo.lock").is_symlink()  # cargo writes it


def test_this_machines_settings_of_the_workspace_count_in_the_folder_too(workspace: Rooted) -> None:
    """They live in the root project's `.git/config`, which no commit carries: without them a project this machine
    switched on is off there, and the projects' own checks of the workspace see another one."""
    machine_config.put(workspace.root, "aisland.active.tools.active", True)
    activation.reconcile(workspace.root)
    folder = jenkins_checkout.checkout(workspace.root, NO_BUILD).folder
    assert machine_config.get_bool(folder, "aisland.active.tools.active") is True
    machine_config.put(workspace.root, "aisland.active.tools.active", None)
    jenkins_checkout.checkout(workspace.root, NO_BUILD)
    assert machine_config.get(folder, "aisland.active.tools.active") is None


def test_a_workspace_of_submodules_is_taken_too_its_root_repository_included(
    tmp_path: Path, isolated_git: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(committed, "make_environment", lambda root, folder: None)
    remote = tmp_path / "remote" / "models"
    remote.mkdir(parents=True)
    _git(remote, "init", "-q", "-b", "main")
    _commit(remote, {"pyproject.toml": '[project]\nname = "models"\nversion = "0.1.0"\n'})
    root = tmp_path / "work"
    (root / ".venv" / "bin").mkdir(parents=True)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "submodule", "add", "-q", str(remote), "models")
    _commit(root, {"mypy.ini": "[mypy]\n", ".gitignore": ".venv\n"})
    last = _commit(root / "models", {"models.py": ""})  # the root does not record it yet
    folder = jenkins_checkout.checkout(root, NO_BUILD).folder
    assert (folder / "mypy.ini").read_text() == "[mypy]\n"
    assert _git(folder / "models", "rev-parse", "HEAD") == last
    again = _commit(root / "models", {"models.py": "A = 1\n"})
    assert jenkins_checkout.checkout(root, NO_BUILD).commits["models"] == again


def test_node_packages_are_copied_never_linked_and_only_when_they_changed(workspace: Rooted) -> None:
    """`npm ci` in the folder — a test that builds a page may run one — would empty the live folder through a link."""
    models = workspace.root / "models"
    _commit(models, {"page/package.json": '{"scripts": {"test": "node --test"}}', ".gitignore": "node_modules/\n"})
    packages = models / "page" / "node_modules"
    (packages / "left").mkdir(parents=True)
    (packages / "left" / "index.js").write_text("1")
    (packages / ".package-lock.json").write_text("one")
    copy = jenkins_checkout.checkout(workspace.root, NO_BUILD).folder / "models" / "page" / "node_modules"
    assert not copy.is_symlink() and (copy / "left" / "index.js").read_text() == "1"
    (packages / "left" / "index.js").write_text("2")
    jenkins_checkout.checkout(workspace.root, NO_BUILD)
    assert (copy / "left" / "index.js").read_text() == "1"  # npm's record says the same packages
    (packages / ".package-lock.json").write_text("two")
    jenkins_checkout.checkout(workspace.root, NO_BUILD)
    assert (copy / "left" / "index.js").read_text() == "2"


def test_a_folder_aisland_did_not_make_is_refused_and_left_as_it_is(workspace: Rooted) -> None:
    mine = _folder(workspace) / "models" / "work.py"
    mine.parent.mkdir(parents=True)
    mine.write_text("mine")
    with pytest.raises(AislandError) as refusal:
        jenkins_checkout.checkout(workspace.root, NO_BUILD)
    assert refusal.value.format_message() == (
        f"{_folder(workspace)} is not aisland's: it holds no .aisland-committed.json, and models in it is not empty. "
        "Move it away: the local Jenkins builds there"
    )
    assert mine.read_text() == "mine"


def test_the_empty_folders_jenkins_makes_before_the_first_stage_are_no_ones(workspace: Rooted) -> None:
    (_folder(workspace) / "models").mkdir(parents=True)
    (_folder(workspace) / "models@tmp" / "durable-1").mkdir(parents=True)
    assert "models" in jenkins_checkout.checkout(workspace.root, NO_BUILD).commits


# --- one state per build --------------------------------------------------------------------------------------------


class _Jenkins:
    """A Jenkins home holding the record of each build, as Jenkins writes it: its `build.xml` says when it is over."""

    def __init__(self, home: Path) -> None:
        self.home = home

    def build(self, job: str, number: int, *, over: bool = False) -> Dict[str, str]:
        folder = self.home / "jobs" / job / "builds" / str(number)
        folder.mkdir(parents=True, exist_ok=True)
        state = "true" if over else "false"
        (folder / "build.xml").write_text(f"<flow-build>\n  <completed>{state}</completed>\n</flow-build>\n")
        return {"JENKINS_HOME": str(self.home), "JOB_NAME": job, "BUILD_NUMBER": str(number)}


@pytest.fixture
def jenkins(tmp_path: Path) -> _Jenkins:
    return _Jenkins(tmp_path / "jenkins")


def test_a_build_that_runs_keeps_its_commits(workspace: Rooted, jenkins: _Jenkins) -> None:
    models = workspace.root / "models"
    first = jenkins_checkout.checkout(workspace.root, jenkins.build("work.committed", 7))
    assert first.kept_for is None
    last = _commit(models, {"models.py": ""})
    second = jenkins_checkout.checkout(workspace.root, jenkins.build("models.committed", 3))
    assert second.kept_for == jenkins_checkout.Build("work.committed", 7)
    assert second.commits == first.commits and second.commits["models"] != last
    jenkins.build("work.committed", 7, over=True)
    # The build started meanwhile uses those commits too: it keeps them until it is over as well.
    third = jenkins_checkout.checkout(workspace.root, jenkins.build("app.committed", 1))
    assert third.kept_for == jenkins_checkout.Build("models.committed", 3)
    jenkins.build("models.committed", 3, over=True)
    jenkins.build("app.committed", 1, over=True)
    assert jenkins_checkout.checkout(workspace.root, jenkins.build("work.committed", 8)).commits["models"] == last


def test_a_checkout_by_hand_keeps_a_running_builds_commits_too(workspace: Rooted, jenkins: _Jenkins) -> None:
    jenkins_checkout.checkout(workspace.root, jenkins.build("work.committed", 7))
    by_hand = {"JENKINS_HOME": str(jenkins.home)}
    assert jenkins_checkout.checkout(workspace.root, by_hand).kept_for == jenkins_checkout.Build("work.committed", 7)
    jenkins.build("work.committed", 7, over=True)
    assert jenkins_checkout.checkout(workspace.root, by_hand).kept_for is None


def test_a_build_jenkins_forgot_holds_nothing(workspace: Rooted, jenkins: _Jenkins, tmp_path: Path) -> None:
    jenkins_checkout.checkout(workspace.root, jenkins.build("work.committed", 7))
    other = {"JENKINS_HOME": str(tmp_path / "a-new-home")}
    assert jenkins_checkout.checkout(workspace.root, other).kept_for is None


def test_a_checkout_that_failed_half_way_is_done_again_by_the_next_build(
    workspace: Rooted, jenkins: _Jenkins, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The failed build is no user of the folder: the next one takes the commits, though the first still runs."""

    def fails(root: Path, folder: Path) -> None:
        raise AislandError("no environment")

    with monkeypatch.context() as broken:
        broken.setattr(committed, "make_environment", fails)
        with pytest.raises(AislandError, match="no environment"):
            jenkins_checkout.checkout(workspace.root, jenkins.build("work.committed", 7))
    assert jenkins_checkout.checkout(workspace.root, jenkins.build("models.committed", 3)).kept_for is None


# --- the environment ------------------------------------------------------------------------------------------------

#: A build backend in the project itself, so the install needs no package from anywhere.
_BACKEND = """
import zipfile

NAME = "{name}"


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    import os

    info = f"{{NAME}}-0.1.0.dist-info"
    wheel = f"{{NAME}}-0.1.0-py3-none-any.whl"
    with zipfile.ZipFile(os.path.join(wheel_directory, wheel), "w") as out:
        out.writestr(f"{{NAME}}.pth", os.getcwd() + "\\n")
        out.writestr(f"{{info}}/METADATA", f"Metadata-Version: 2.1\\nName: {{NAME}}\\nVersion: 0.1.0\\n")
        out.writestr(f"{{info}}/WHEEL", "Wheel-Version: 1.0\\nGenerator: t\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n")
        out.writestr(f"{{info}}/entry_points.txt", f"[console_scripts]\\n{{NAME}} = {{NAME}}:main\\n")
        out.writestr(f"{{info}}/RECORD", "")
    return wheel
"""

_PYPROJECT = """\
[build-system]
requires = []
build-backend = "backend"
backend-path = ["."]

[project]
name = "{name}"
version = "0.1.0"
"""


def _uv() -> str:
    return str(Path(sys.executable).with_name("uv"))


def _run(command: List[str], **kwargs: object) -> str:
    done = subprocess.run(command, capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, **kwargs)  # type: ignore[call-overload]
    assert done.returncode == 0, done.stdout + done.stderr
    return str(done.stdout).strip()


class TestTheEnvironment:
    """The folder's `.venv` holds the projects alone, installed from the folder; everything else is the workspace's."""

    @pytest.fixture
    def folder(self, rooted: Rooted, builtin_set: None) -> Path:
        """`models` installed in the workspace's venv, beside a package and a tool that are no project's; its commit
        says 1, the file people work on says 2."""
        _set_up(rooted)
        models, live = rooted.root / "models", rooted.root / ".venv"
        _commit(
            models,
            {
                "pyproject.toml": _PYPROJECT.format(name="models"),
                "backend.py": _BACKEND.format(name="models"),
                "models.py": "VALUE = 1\n\n\ndef main():\n    import other\n\n    print(VALUE, other.__file__)\n",
            },
        )
        _run([_uv(), "venv", "-q", str(live)])
        python = live / "bin" / "python"
        _run([_uv(), "pip", "install", "-q", "--offline", "--no-deps", "--python", str(python), "-e", str(models)])
        site = Path(_run([str(python), "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"]))
        (site / "other.py").write_text("")
        tool = live / "bin" / "tool"
        tool.write_text(f"#!{live}/bin/python\nimport models, other, sys\nprint(models.VALUE, sys.prefix)\n")
        spaced = live / "bin" / "spaced"
        spaced.write_text(
            f"#!/bin/sh\n'''exec' '{live}/bin/python' \"$0\" \"$@\"\n' '''\nimport models\nprint(models.VALUE)\n"
        )
        for script in (tool, spaced):
            script.chmod(0o755)
        (live / "bin" / "uv").symlink_to(_uv())
        (live / "share").mkdir()
        (models / "models.py").write_text("VALUE = 2\n")
        assert _run([str(tool)]) == f"2 {live}"
        return jenkins_checkout.checkout(rooted.root, NO_BUILD).folder

    def test_the_projects_come_from_the_folder_and_the_packages_from_the_workspace(self, folder: Path) -> None:
        live = folder.parent / "work" / ".venv"
        value, other = _run([str(folder / ".venv" / "bin" / "models")]).split(" ", 1)
        assert value == "1" and other.startswith(str(live))
        said = "import importlib.metadata as m; print(m.distribution('models').read_text('direct_url.json'))"
        record = json.loads(_run([str(folder / ".venv" / "bin" / "python"), "-c", said]))
        assert record["url"] == (folder / "models").as_uri()

    def test_every_program_of_the_workspace_runs_with_the_folders_python(self, folder: Path) -> None:
        programs = folder / ".venv" / "bin"
        assert _run([str(programs / "tool")]) == f"1 {folder / '.venv'}"
        assert _run([str(programs / "spaced")]) == "1"
        assert os.readlink(programs / "uv").endswith("work/.venv/bin/uv")  # no script: the program itself
        assert (folder / ".venv" / "share").is_dir()

    def test_the_workspaces_own_environment_is_left_as_it_was(self, folder: Path) -> None:
        assert _run([str(folder.parent / "work" / ".venv" / "bin" / "tool")]).startswith("2 ")

    def test_the_next_checkout_makes_it_again(self, folder: Path) -> None:
        models = folder.parent / "work" / "models"
        _commit(models, {"models.py": "VALUE = 3\n"})
        jenkins_checkout.checkout(folder.parent / "work", NO_BUILD)
        assert _run([str(folder / ".venv" / "bin" / "tool")]).startswith("3 ")


def test_a_workspace_without_a_venv_is_refused_before_anything_is_made(rooted: Rooted, builtin_set: None) -> None:
    _set_up(rooted)
    with pytest.raises(AislandError, match="Virtual environment not found"):
        jenkins_checkout.checkout(rooted.root, NO_BUILD)
    assert not jenkins_checkout.location(rooted.root).exists()


# --- the command ----------------------------------------------------------------------------------------------------


@pytest.fixture
def run(workspace: Rooted, monkeypatch: pytest.MonkeyPatch) -> Callable[..., str]:
    monkeypatch.setattr(locations, "workspace_root", lambda: workspace.root)

    def command(**environ: str) -> str:
        unset = {name: None for name in ("JENKINS_HOME", "JOB_NAME", "BUILD_NUMBER")}
        result = CliRunner(env={**unset, **environ}).invoke(cli.main, ["jenkins", "checkout"])
        assert result.exit_code == 0, result.output
        return result.output

    return command


def test_the_command_names_each_projects_commit_and_what_it_left_out(
    workspace: Rooted, run: Callable[..., str], jenkins: _Jenkins
) -> None:
    models = workspace.root / "models"
    (models / "new.py").write_text("")
    short = {name: _git(workspace.root / name, "rev-parse", "--short=7", "HEAD") for name in ("acme", "models")}
    assert run(**jenkins.build("work.committed", 7)).splitlines() == [
        f"==> The last commits of work, in {_folder(workspace)}:",
        f"  - acme    {short['acme']}",
        f"  - models  {short['models']}  1 uncommitted file left out",
    ]


def test_a_projects_build_names_whose_commits_it_keeps_and_its_own_projects(
    workspace: Rooted, run: Callable[..., str], jenkins: _Jenkins
) -> None:
    run(**jenkins.build("work.committed", 7))
    short = _git(workspace.root / "models", "rev-parse", "--short=7", "HEAD")
    _commit(workspace.root / "models", {"models.py": ""})
    assert run(**jenkins.build("models.committed", 3)).splitlines() == [
        "==> The commits stay as they are: work.committed #7 is building them.",
        f"  - models  {short}",
    ]
