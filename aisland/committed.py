"""A copy of the workspace as its projects are committed on this machine, with an environment of its own.

:func:`take` brings a folder to each project's last commit — the live clone's ``HEAD``, pushed or not — and
:func:`make_environment` gives it a small virtual environment. The folder then is a workspace like any other, that
nobody works in: code is read, tested or run there while the live folders change. It holds:

* a repository per project this machine installs, the root project's (or the root repository) included, fetched from
  the live clone and on no branch;
* the workspace's own files, from that root project's commit, and this machine's settings of the workspace; ``.env``
  linked, since no commit holds it;
* a copy of each ``node_modules`` a project's tests run on;
* a ``.venv`` that holds the projects alone, installed from this folder; every other package is the workspace's
  ``.venv``'s, so ``aisland setup`` stays the only one that installs.

Whose folder it is, where it lies and who uses it are the caller's (:mod:`aisland.services.jenkins_checkout`).
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from aisland import atomic, failures, gitcmd, locations, machine_config, venv
from aisland.ci import ci_scaffold
from aisland.errors import AislandError
from aisland.setup import worktrees
from aisland.setup.harness import install_harness
from aisland.workspace import root_project
from aisland.workspace.model import Workspace

logger = logging.getLogger(__name__)

#: The ref each repository of the folder keeps its project's commit under.
_REF = "refs/aisland/commit"
#: This machine's settings the folder takes over: aisland's own, and which submodules are active.
_SETTINGS = r"^(aisland\.|submodule\..*\.active$)"
#: The ``.pth`` file naming the workspace's packages: the last of its folder, so a project of the folder comes first.
_PACKAGES = "zzz-workspace-packages.pth"
#: npm's own record of what a ``node_modules`` holds.
_NPM_RECORD = ".package-lock.json"


# --- the commits ---


def _projects(root: Path) -> List[str]:
    """The project folders taken: each clone this machine installs, the root project's included."""
    if locations.rooted(root):
        return worktrees.clones(root)
    return sorted(project.folder for project in Workspace(root).projects if project.checked_out)


def take(root: Path, folder: Path, before: Dict[str, str]) -> "tuple[Dict[str, str], Dict[str, int]]":
    """Every repository of ``folder`` at its live clone's last commit, the workspace's own files beside them. The
    commits taken, and the number of uncommitted files left out of each project that has some. ``before`` is what an
    earlier take left there: a project in it that this machine installs no more is taken away."""
    commits: Dict[str, str] = {}
    left_out: Dict[str, int] = {}
    rooted = locations.rooted(root)
    if not rooted and (root / ".git").exists():  # the workspace's own files are the root repository's
        _take_commit(root, folder)
    for path in _projects(root):
        live = root / path
        if gitcmd.read(live, "rev-parse", "--verify", "-q", "HEAD") is None:
            failures.warn(f"  - Warning: {path} has no commit: {folder} does not hold it")
            continue
        commits[path] = _take_commit(live, folder / path)
        gitcmd.git(folder / path, "clean", "-ffdq", check=True)  # what a build left; ignored files, its caches, stay
        _copy_node_packages(live, folder / path)
        changed = gitcmd.git(live, "status", "--porcelain").stdout.splitlines()
        if changed:
            left_out[path] = len(changed)
    for path in before.keys() - commits.keys():  # switched off, or taken out of the workspace, since
        shutil.rmtree(folder / path, ignore_errors=True)
    if rooted:
        root_project.link(folder)
    _take_settings(root, folder)
    if rooted:
        for line in install_harness(folder):
            logger.debug("%s: %s", folder, line)
        if (root / "Cargo.lock").is_file():  # cargo writes it at the root, where no project holds it
            shutil.copyfile(root / "Cargo.lock", folder / "Cargo.lock")
    if (root / ".env").exists() and not os.path.lexists(folder / ".env"):
        (folder / ".env").symlink_to(root / ".env")
    return commits, left_out


def _take_commit(live: Path, copy: Path) -> str:
    """The repository ``copy`` at ``live``'s last commit, whatever a build changed in it; the commit."""
    copy.mkdir(parents=True, exist_ok=True)
    if not (copy / ".git").exists():
        gitcmd.git(copy, "init", "-q", check=True)
    before = gitcmd.read(copy, "rev-parse", "--verify", "-q", "HEAD")
    # From the clone's own folder: what it fetches needs no remote, and no push.
    gitcmd.git(copy, "fetch", "-q", str(live), f"+HEAD:{_REF}", "+refs/tags/*:refs/tags/*", check=True)
    gitcmd.git(copy, "checkout", "-q", "--force", "--detach", _REF, check=True)
    if before is not None:
        _forget_bytecode(copy, before)
    origin = gitcmd.remote_url(live)
    if origin is not None and origin != gitcmd.remote_url(copy):
        gitcmd.git(copy, "config", "remote.origin.url", origin, check=True)
    return gitcmd.git(copy, "rev-parse", "HEAD", check=True).stdout.strip()


def _forget_bytecode(copy: Path, before: str) -> None:
    """Take away the ``__pycache__`` beside each file deleted since the commit ``before``: ignored, it would keep the
    folder of a deleted package, which Python then imports as a namespace package. Asked of git file by file: ``git
    clean -X`` with a pathspec also takes every ignored folder that could hold a match, a build's caches among them."""
    gone = gitcmd.git(copy, "diff", "--name-only", "--no-renames", "--diff-filter=D", "-z", before, "HEAD").stdout
    for folder in {(copy / name).parent for name in gone.split("\0") if name}:
        shutil.rmtree(folder / "__pycache__", ignore_errors=True)


def _take_settings(root: Path, folder: Path) -> None:
    """This machine's settings of the workspace, which no commit holds: which projects it uses, its selections."""
    wanted, held = (machine_config.get_all(place, _SETTINGS) for place in (root, folder))
    for key in held.keys() - wanted.keys():
        machine_config.put(folder, key, None)
    for key, value in wanted.items():
        if held.get(key) != value:
            machine_config.put(folder, key, value, check=True)


def _copy_node_packages(live: Path, copy: Path) -> None:
    """Each ``node_modules`` the project's Node tests run on, copied when npm's record of the live one differs. Never
    a link: an ``npm ci`` in the copy, which a test may run, would empty the folder people work in."""
    for name in ci_scaffold.node_test_folders(copy):
        source, target = live / name / "node_modules", copy / name / "node_modules"
        if not source.is_dir() or (target.is_dir() and _npm_record(source) == _npm_record(target)):
            continue
        part = target.with_name("node_modules.part")
        shutil.rmtree(part, ignore_errors=True)
        shutil.copytree(source, part, symlinks=True)
        shutil.rmtree(target, ignore_errors=True)
        part.rename(target)


def _npm_record(packages: Path) -> Optional[bytes]:
    try:
        return (packages / _NPM_RECORD).read_bytes()
    except OSError:
        return None


# --- the environment ---


def make_environment(root: Path, folder: Path) -> None:
    """``folder``'s ``.venv``, made anew: the projects of ``folder`` installed editable and nothing else, the
    workspace's packages behind them, and the workspace's programs run by this Python.

    Made on every checkout — it takes seconds — so a project's programs are always its commit's. The workspace's
    packages are named by a ``.pth`` file: Python reads no ``.pth`` file inside a folder named by one, so the
    workspace's own editable installs, which name the live folders, stay out."""
    live_bin, copy = venv.venv_bin(root), venv.venv_dir(folder)
    uv = venv.ensure_uv_in_venv(live_bin)
    python = venv.venv_bin(folder) / "python"
    shutil.rmtree(copy, ignore_errors=True)
    _run([uv, "venv", "--quiet", "--python", str(live_bin / "python"), str(copy)], root)
    targets = [arg for entry in Workspace(folder).metadata for arg in ("-e", str(entry["path"]))]
    if targets:
        install = [uv, "pip", "install", "--quiet", "--no-deps", "--python", str(python), *targets]
        try:
            _run([*install, "--offline"], root)
        except AislandError:  # a build backend uv has not kept: fetched once
            _run(install, root)
    packages = "".join(f"{place}\n" for place in _site_packages(live_bin / "python", root))
    atomic.write_text(_site_packages(python, root)[0] / _PACKAGES, packages)
    _take_programs(live_bin, venv.venv_bin(folder))
    for name in ("etc", "share"):  # Jupyter's kernels and settings
        if (venv.venv_dir(root) / name).is_dir():
            (copy / name).symlink_to(venv.venv_dir(root) / name)


def _run(command: List[str], cwd: Path) -> str:
    """What ``command`` prints; an :class:`AislandError` with its last words when it fails."""
    logger.debug("running %s (in %s)", " ".join(command), cwd)
    done = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, env=venv.with_python_env(os.environ), stdin=subprocess.DEVNULL
    )
    if done.returncode != 0:
        said = "\n".join((done.stderr.strip() or done.stdout.strip()).splitlines()[-20:])
        raise AislandError(f"{' '.join(command[:3])} failed (exit {done.returncode}): {said}")
    return done.stdout


def _site_packages(python: Path, cwd: Path) -> List[Path]:
    """The folders ``python`` keeps its packages in: one, or two where a system parts the compiled ones."""
    asked = "import sysconfig; print(sysconfig.get_path('purelib')); print(sysconfig.get_path('platlib'))"
    return [Path(line) for line in dict.fromkeys(_run([str(python), "-c", asked], cwd).splitlines())]


def _take_programs(live_bin: Path, copy_bin: Path) -> None:
    """Every program of the workspace's venv the folder's lacks: a Python script copied with this venv's Python in its
    first lines, any other — ``uv``, ``ruff`` — linked."""
    live_paths = [path.encode() for path in dict.fromkeys((str(live_bin), os.path.realpath(live_bin)))]
    for program in sorted(live_bin.iterdir()):
        target = copy_bin / program.name
        if program.name.startswith("python") or os.path.lexists(target) or not program.is_file():
            continue
        data = program.read_bytes()
        head = b"".join(data.splitlines(keepends=True)[:3]) if data.startswith(b"#!") else b""
        wanted = head
        for path in live_paths:  # `#!<python>`, or a shell line naming it where the path holds a space or is long
            wanted = wanted.replace(path + b"/", str(copy_bin).encode() + b"/")
        if wanted == head:
            target.symlink_to(program)
            continue
        target.write_bytes(wanted + data[len(head) :])
        target.chmod(program.stat().st_mode)
