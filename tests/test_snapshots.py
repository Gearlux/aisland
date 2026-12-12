"""`aisland snapshot` freezes the workspace's committed code, and `aisland run` starts a program from it.

The workspace's venv installs its projects editable, so a program started from it reads the checkouts for as long as it
runs. Measured on a web application served that way: a file edited under it, then a package folder renamed by a merge,
each broke a function of the running server. A snapshot is a copy of the venv with every project installed from its last
commit: what is edited, committed, renamed or uninstalled in the workspace afterwards never reaches it. The real uv
makes each one here, offline.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

import pytest
from click.testing import CliRunner

from aisland import cli, locations, snapshots, venv
from aisland.errors import AislandError

from .test_wheels import _repackaged_wheel

UV = str(Path(sys.executable).with_name("uv"))


def _git(folder: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _says(project: Path, word: str) -> None:
    """The project's program prints ``word``, where its package lies, and the arguments it was given."""
    (project / "models" / "cli.py").write_text(
        "import os\nimport sys\n\nimport models\n\n\n"
        "def main() -> int:\n"
        f"    print({word!r}, os.path.dirname(models.__file__), os.getcwd(), *sys.argv[1:])\n"
        "    return 3 if 'fail' in sys.argv else 0\n"
    )


def _commit(project: Path, message: str) -> str:
    _git(project, "add", "-A")
    _git(project, "commit", "-q", "-m", message)
    return _git(project, "rev-parse", "HEAD")


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The workspace `acme`: its project `models`, committed, and installed editable into its `.venv` by the real uv,
    offline."""
    pypi = tmp_path / "pypi"
    pypi.mkdir()
    _repackaged_wheel(pypi, "setuptools")
    root = tmp_path / "acme"
    project = root / "models"
    (project / "models").mkdir(parents=True)
    (project / "models" / "__init__.py").write_text("")
    _says(project, "first")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["setuptools>=64"]\nbuild-backend = "setuptools.build_meta"\n\n'
        '[project]\nname = "models"\nversion = "0.1.0"\n\n[project.scripts]\nmodels = "models.cli:main"\n\n'
        '[tool.setuptools]\npackages = ["models"]\n'
    )
    (project / ".gitignore").write_text("*.egg-info/\n__pycache__/\nbuild/\n")
    for name, value in {
        "UV_OFFLINE": "1",
        "UV_NO_CONFIG": "1",
        "UV_NO_INDEX": "1",
        "UV_FIND_LINKS": str(pypi),
        "UV_CACHE_DIR": str(tmp_path / "uv-cache"),
        "VIRTUAL_ENV": str(root / ".venv"),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "a",
        "GIT_AUTHOR_EMAIL": "a@example.com",
        "GIT_COMMITTER_NAME": "a",
        "GIT_COMMITTER_EMAIL": "a@example.com",
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("CONDA_PREFIX", raising=False)
    _git(project.parent, "init", "-q", str(project))
    _commit(project, "first")
    subprocess.run([UV, "venv", "--quiet", "--python", sys.executable, str(root / ".venv")], check=True)
    subprocess.run([UV, "pip", "install", "--quiet", "-e", str(project)], cwd=root, check=True)
    monkeypatch.setattr(locations, "workspace_root", lambda: root)
    monkeypatch.setattr(venv, "ensure_uv_in_venv", lambda folder: UV)
    return root


def _run(folder: Path, *argv: str) -> List[str]:
    """What the program `models` of the environment in ``folder`` prints, run from that folder."""
    program = folder / ".venv" / "bin" / "models"
    done = subprocess.run([str(program), *argv], cwd=folder, capture_output=True, text=True, check=True)
    return done.stdout.split()


# --- create ---------------------------------------------------------------------------------------------------------


def test_what_changes_in_the_workspace_never_reaches_a_snapshot(root: Path) -> None:
    """Edited, committed, renamed or uninstalled: the workspace's program follows, the snapshot's stays."""
    made = snapshots.create(root, "demo")
    assert made.folder == root.parent / "acme-snapshots" / "demo"
    _says(root / "models", "second")
    assert _run(root)[0] == "second"
    word, package = _run(made.folder)[:2]
    assert word == "first" and Path(package).is_relative_to(made.folder.resolve() / ".venv")
    _commit(root / "models", "second")
    subprocess.run([UV, "pip", "uninstall", "--quiet", "models"], cwd=root, check=True)
    (root / "models").rename(root / "renamed")
    assert _run(made.folder)[0] == "first"


def test_it_holds_the_last_commit_and_names_the_work_it_leaves_out(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commit = _git(root / "models", "rev-parse", "HEAD")
    _says(root / "models", "unfinished")
    made = snapshots.create(root, "demo")
    assert _run(made.folder)[0] == "first" and made.projects == {"models": commit}
    said = capsys.readouterr()
    assert "models (1 file)" in said.err and said.out == ""


def test_every_program_in_it_runs_its_own_python(root: Path) -> None:
    """A program of another package is copied with the venv, its first line naming the workspace's Python — which
    would import the checkouts."""
    live = root / ".venv" / "bin"
    (live / "viewer").write_text(f"#!{live}/python\nimport sys\nprint(sys.prefix)\n")
    (live / "viewer").chmod(0o755)
    (live / "compiled").write_bytes(b"\x7fELF\0" + str(live).encode())
    made = snapshots.create(root, "demo")
    copied = made.folder / ".venv" / "bin"
    prefix = subprocess.run([str(copied / "viewer")], capture_output=True, text=True, check=True).stdout.strip()
    assert Path(prefix).resolve() == (made.folder / ".venv").resolve()
    assert str(live) not in (copied / "activate").read_text()
    assert (copied / "compiled").read_bytes() == (live / "compiled").read_bytes()


def test_aislands_own_checkout_stays_the_workspaces(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A program of a snapshot asks `aisland` beside it for the workspace's services, and aisland's checkout is where
    their state lives: a copy of aisland would find none of them running."""
    monkeypatch.setattr(locations, "FROM_CHECKOUT", True)
    monkeypatch.setattr(locations, "CHECKOUT_DIR", root / "models")
    with pytest.raises(AislandError, match="no project"):
        snapshots.create(root, "demo")


def test_a_snapshot_that_fails_leaves_nothing(root: Path) -> None:
    (root / "models" / "pyproject.toml").write_text("[project]\nname = 'models'\n")  # no version: it cannot be built
    _commit(root / "models", "broken")
    with pytest.raises(AislandError, match="no snapshot made"):
        snapshots.create(root, "demo")
    assert not (root.parent / "acme-snapshots" / "demo").exists()
    assert snapshots.listed(root) == []


@pytest.mark.parametrize("name", ["", "../out", "a b", "-x"])
def test_a_name_that_is_no_folder_name_is_refused(root: Path, name: str) -> None:
    with pytest.raises(AislandError, match="no snapshot name"):
        snapshots.create(root, name)


def test_a_name_in_use_is_refused(root: Path) -> None:
    snapshots.create(root, "demo")
    with pytest.raises(AislandError, match="exists already"):
        snapshots.create(root, "demo")


# --- the commands ---------------------------------------------------------------------------------------------------


@pytest.fixture
def two(root: Path) -> Path:
    """The workspace with the snapshots `old`, which prints `first`, and `new`, which prints `second`."""
    snapshots.create(root, "old")
    _says(root / "models", "second")
    _commit(root / "models", "second")
    snapshots.create(root, "new")
    return root


def _aisland(root: Path, *argv: str, cwd: Path) -> "subprocess.CompletedProcess[str]":
    """`aisland …` as a person runs it, in a process of its own: `aisland run` becomes the program it starts."""
    code = (
        "import pathlib, sys\nfrom aisland import cli, locations\n"
        f"locations.workspace_root = lambda: pathlib.Path({str(root)!r})\ncli.main()\n"
    )
    # A lone clone of aisland (CI's) belongs to no workspace, and asks this variable first.
    environ = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path)), locations.WORKSPACE_ENV: str(root)}
    return subprocess.run([sys.executable, "-c", code, *argv], cwd=cwd, env=environ, capture_output=True, text=True)


def test_run_starts_the_newest_snapshots_program_in_this_folder(two: Path, tmp_path: Path) -> None:
    """Its arguments and its exit code pass through as they are, and its output holds nothing of aisland's: the line
    naming the snapshot is on stderr."""
    done = _aisland(two, "run", "models", "open", "--port", "1", "--help", cwd=tmp_path)
    word, package, cwd, *argv = done.stdout.split()
    assert (word, argv) == ("second", ["open", "--port", "1", "--help"]), done.stderr
    assert Path(cwd).resolve() == tmp_path.resolve() and "/acme-snapshots/new/" in package
    assert done.stderr.splitlines() == ["models from snapshot new"]
    assert _aisland(two, "run", "models", "fail", cwd=tmp_path).returncode == 3


def test_run_takes_another_snapshot_by_name(two: Path, tmp_path: Path) -> None:
    assert _aisland(two, "run", "--snapshot", "old", "models", cwd=tmp_path).stdout.startswith("first ")


def test_the_program_never_reads_the_checkouts_through_the_environment(two: Path, tmp_path: Path) -> None:
    """A session in a worktree has its projects first on PYTHONPATH; what the program starts finds the snapshot's
    programs first."""
    found = snapshots.find(two, "old")
    environ = snapshots.environment(two, found, {"PYTHONPATH": str(two / "models"), "PATH": "/usr/bin", "KEPT": "1"})
    assert "PYTHONPATH" not in environ and environ["KEPT"] == "1"
    assert environ["PATH"] == f"{found.folder / '.venv' / 'bin'}{os.pathsep}/usr/bin"
    assert environ["VIRTUAL_ENV"] == str(found.folder / ".venv")
    assert environ[locations.WORKSPACE_ENV] == str(two)


def _refused(*argv: str) -> str:
    result = CliRunner().invoke(cli.main, list(argv))
    assert result.exit_code != 0, result.output
    return result.output


def test_run_refuses_what_no_snapshot_holds(root: Path) -> None:
    """Never the workspace's own program instead: it would read the checkouts."""
    assert "aisland snapshot create" in _refused("run", "models")
    snapshots.create(root, "demo")
    assert "demo holds no program 'ls'" in _refused("run", "ls")
    assert "no snapshot 'gone'" in _refused("run", "--snapshot", "gone", "models")


def test_create_prints_the_folder_alone_and_names_it_by_the_time(root: Path) -> None:
    result = CliRunner().invoke(cli.main, ["snapshot", "create"])
    assert result.exit_code == 0, result.output
    [made] = snapshots.listed(root)
    assert result.stdout == f"{made.folder}\n"
    assert made.name == made.created[:16].replace("T", "-").replace(":", "")


def _rows(root: Path) -> Dict[str, Dict[str, object]]:
    result = CliRunner().invoke(cli.main, ["snapshot", "list", "--json"])
    assert result.exit_code == 0, result.output
    return {row["name"]: row for row in json.loads(result.stdout)["snapshots"]}


def test_list_says_which_one_run_uses_and_what_was_committed_since(two: Path) -> None:
    rows = _rows(two)
    assert [(name, row["newest"], row["since"]) for name, row in rows.items()] == [
        ("old", False, {"models": 1}),
        ("new", True, {}),
    ]
    text = CliRunner().invoke(cli.main, ["snapshot", "list"]).output
    assert "commits since: models (1)" in text and "aisland run uses it" in text


def test_remove_keeps_a_snapshot_a_program_runs_from(two: Path) -> None:
    folder = snapshots.find(two, "old").folder
    running = subprocess.Popen(
        [str(folder / ".venv" / "bin" / "python"), "-c", "print('up', flush=True); input()"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert running.stdout is not None and running.stdout.readline() == "up\n"
        assert _rows(two)["old"]["running"] == [running.pid]
        assert str(running.pid) in _refused("snapshot", "remove", "old") and folder.is_dir()
    finally:
        running.communicate("\n", timeout=30)
    result = CliRunner().invoke(cli.main, ["snapshot", "remove", "old"])
    assert result.exit_code == 0, result.output
    assert not folder.exists() and [one.name for one in snapshots.listed(two)] == ["new"]
    assert "no snapshot 'old'" in _refused("snapshot", "remove", "old")
