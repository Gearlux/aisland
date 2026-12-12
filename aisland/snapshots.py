"""A snapshot of the workspace's code: what each project last committed, installed into a copy of the workspace's venv.

The workspace's ``.venv`` installs its projects editable, so a program started from it reads the checkouts for as long
as it runs: a file edited under a running server, or a package a merge renames, breaks it. :func:`create` copies the
venv into ``<workspace>-snapshots/<name>`` beside the workspace and installs each project there from its last commit,
no longer editable. A snapshot never changes; newer code is a new snapshot, and the programs running from the old one
keep theirs.

``aisland run`` starts a program of a snapshot, in the folder the user is in (:func:`program`, :func:`environment`).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Mapping

from aisland import atomic, console, failures, gitcmd, locations, probe, venv
from aisland.errors import AislandError
from aisland.setup import renamed
from aisland.wheels import export

#: The folder of the snapshots, beside the workspace: ``<workspace folder>-snapshots``.
SUFFIX = "-snapshots"
#: The file that makes a folder a snapshot, written last: a copy that was cut off has none.
MARKER = "snapshot.json"
#: The version of :data:`MARKER`'s shape.
FORMAT = 1
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


@dataclass(frozen=True)
class Snapshot:
    """A snapshot: its ``name``, its ``folder``, when it was ``created`` (ISO, with the zone), and the commit of each
    project in it, by the project's folder (relative to the workspace, or absolute for one elsewhere)."""

    name: str
    folder: Path
    created: str
    projects: Dict[str, str]


def location(root: Path) -> Path:
    """The folder holding the snapshots of the workspace at ``root``: beside it."""
    return root.parent / f"{root.name}{SUFFIX}"


# --- making one ---


def create(root: Path, name: str) -> Snapshot:
    """Make the snapshot ``name`` of the workspace at ``root``; its progress goes to stderr. A failure leaves nothing
    of it behind."""
    if not _NAME.fullmatch(name):
        raise AislandError(
            f"{name!r} is no snapshot name: letters, digits, '.', '_' and '-', starting with a letter or digit"
        )
    folder = location(root) / name
    if os.path.lexists(folder):
        raise AislandError(
            f"{folder} exists already: pick another name, or remove it with aisland snapshot remove {name}"
        )
    live_bin = venv.require_venv_bin(root)
    uv = venv.ensure_uv_in_venv(live_bin)
    installed = _installed_from_folders(root, uv, live_bin / "python")
    commits = {project: _last_commit(project, path) for project, path in installed.items()}
    _say_what_stays_out(root, installed)
    made = Snapshot(
        name,
        folder,
        datetime.now().astimezone().isoformat(),
        {_key(root, installed[project]): commit for project, commit in commits.items()},
    )
    folder.mkdir(parents=True)
    try:
        console.echo(f"==> Copying {venv.venv_dir(root)}", err=True)
        _copy_venv(root, folder)
        count = f"{len(installed)} project{'s' if len(installed) != 1 else ''}"
        console.echo(f"==> Installing {count} at the last commit", err=True)
        _install(root, uv, folder, installed)
    except (AislandError, OSError) as error:
        shutil.rmtree(folder, ignore_errors=True)
        raise AislandError(f"no snapshot made: {getattr(error, 'message', error)}") from error
    except BaseException:  # interrupted: the copy is no use to anyone
        shutil.rmtree(folder, ignore_errors=True)
        raise
    data = {"format": FORMAT, "created": made.created, "workspace": str(root), "projects": made.projects}
    atomic.write_text(folder / MARKER, json.dumps(data, indent=2) + "\n")
    return made


def _installed_from_folders(root: Path, uv: str, python: Path) -> Dict[str, Path]:
    """Every project the workspace's venv reads from a folder, and that folder: what a copy of the venv would go on
    reading. aisland's own checkout is left out, its programs stay the workspace's: the state of the services they
    start and stop lies in that checkout, and a copy of aisland would find none of them running."""
    out = renamed.editable_installs(root, uv, python)
    if locations.FROM_CHECKOUT:
        own = locations.CHECKOUT_DIR.resolve()
        out = {name: folder for name, folder in out.items() if folder.resolve() != own}
    if not out:
        raise AislandError(f"no project of {root} is installed in its venv: run aisland setup first")
    return out


def _last_commit(project: str, folder: Path) -> str:
    commit = gitcmd.read(folder, "rev-parse", "--verify", "-q", "HEAD")
    if commit is None:
        raise AislandError(
            f"{project} is installed from {folder}, which holds no commit to take: commit it, or uninstall {project}"
        )
    return commit


def _say_what_stays_out(root: Path, installed: Dict[str, Path]) -> None:
    """Name the projects with uncommitted work: a person who just edited one expects to find it in the snapshot."""
    changed: List[str] = []
    for folder in installed.values():
        count = len(gitcmd.git(folder, "status", "--porcelain", "--", ".").stdout.splitlines())
        if count:
            changed.append(f"{_key(root, folder)} ({count} file{'s' if count > 1 else ''})")
    if changed:
        failures.warn(f"Warning: uncommitted work is not in the snapshot: {', '.join(sorted(changed))}")


def _key(root: Path, folder: Path) -> str:
    """``folder`` relative to the workspace, or absolute when it lies elsewhere."""
    resolved, inside = folder.resolve(), root.resolve()
    return str(resolved.relative_to(inside)) if resolved.is_relative_to(inside) else str(resolved)


def _copy_venv(root: Path, folder: Path) -> None:
    """The workspace's venv copied into ``folder``, its programs run by the copy's Python. The copy shares the disk
    space of the files that stay the same where the file system can (APFS, Btrfs, XFS)."""
    live, copy = venv.venv_dir(root), venv.venv_dir(folder)
    cp = ["cp", "-Rpc"] if sys.platform == "darwin" else ["cp", "-a", "--reflink=auto"]
    _run([*cp, str(live.resolve()), str(copy)], root)
    names = sorted({str(live).encode(), str(live.resolve()).encode()}, key=len, reverse=True)
    spelled = re.compile(b"(?:%s)(?![^/'\"\\s;:])" % b"|".join(map(re.escape, names)))
    for program in venv.venv_bin(folder).iterdir():
        if program.is_symlink() or not program.is_file():
            continue
        data = program.read_bytes()
        if b"\0" in data:  # a compiled program
            continue
        ours = spelled.sub(lambda _: str(copy).encode(), data)
        if ours != data:
            program.write_bytes(ours)


def _install(root: Path, uv: str, folder: Path, installed: Dict[str, Path]) -> None:
    """Install each project of ``installed`` from its last commit over the editable install the venv's copy holds."""
    sources = folder / "sources"
    targets = []
    for project, path in installed.items():
        export.export_head(path, sources / project)
        targets.append(str(sources / project))
    python = venv.venv_bin(folder) / "python"
    # From the workspace's root, so uv reads the workspace's uv.toml, as aisland setup does.
    _run([uv, "pip", "install", "--quiet", "--no-deps", "--reinstall", "--python", str(python), *targets], root)
    shutil.rmtree(sources)


def _run(command: List[str], cwd: Path) -> None:
    """Run ``command``; an :class:`AislandError` with its last words when it fails."""
    done = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, env=venv.with_python_env(os.environ), stdin=subprocess.DEVNULL
    )
    if done.returncode != 0:
        said = "\n".join((done.stderr.strip() or done.stdout.strip()).splitlines()[-20:])
        raise AislandError(f"{Path(command[0]).name} failed (exit {done.returncode}): {said}")


# --- the snapshots there are ---


def listed(root: Path) -> List[Snapshot]:
    """The workspace's snapshots, the oldest first."""
    found = [_read(marker.parent) for marker in location(root).glob(f"*/{MARKER}")]
    return sorted(found, key=lambda one: datetime.fromisoformat(one.created))


def find(root: Path, name: str = "") -> Snapshot:
    """The snapshot ``name``, or the newest without one."""
    found = listed(root)
    if not found:
        raise AislandError(f"{root.name} has no snapshot: make one with aisland snapshot create")
    if not name:
        return found[-1]
    for one in found:
        if one.name == name:
            return one
    raise AislandError(f"no snapshot {name!r}: there is {', '.join(one.name for one in found)}")


def _read(folder: Path) -> Snapshot:
    try:
        data = json.loads((folder / MARKER).read_text(encoding="utf-8"))
        return Snapshot(
            folder.name, folder, str(data["created"]), {str(k): str(v) for k, v in data["projects"].items()}
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise AislandError(f"{folder / MARKER} is not what aisland wrote: {error!r}") from error


def commits_since(root: Path, snapshot: Snapshot) -> Dict[str, int]:
    """Each project that got commits after ``snapshot`` took it, with how many."""
    out: Dict[str, int] = {}
    for path, commit in snapshot.projects.items():
        count = int(gitcmd.read(root / path, "rev-list", "--count", f"{commit}..HEAD", "--", ".") or 0)
        if count:
            out[path] = count
    return out


def running(snapshot: Snapshot) -> List[int]:
    """The processes that run from ``snapshot``: those whose command line or environment names its folder — a server's
    worker processes have the environment alone."""
    # Never a word of what `ps` says is shown: an environment holds secrets.
    shown = ["ps", "-axww", "-E"] if sys.platform == "darwin" else ["ps", "axeww"]
    answer = probe.run([*shown, "-o", "pid=,command="])
    if answer is None or answer.returncode != 0:
        raise AislandError(f"cannot tell whether a program runs from {snapshot.folder}: ps gave no answer")
    names = {f"{snapshot.folder}/", f"{snapshot.folder.resolve()}/"}
    pids = [int(line.split(None, 1)[0]) for line in answer.stdout.splitlines() if any(name in line for name in names)]
    return [pid for pid in pids if pid != os.getpid()]


def remove(root: Path, name: str) -> None:
    """Take the snapshot ``name`` away; refused while a program runs from it."""
    folder = location(root) / name
    if _NAME.fullmatch(name) and folder.is_dir() and not (folder / MARKER).exists():  # a copy that was cut off
        shutil.rmtree(folder)
        return
    snapshot = find(root, name)
    pids = running(snapshot)
    if pids:
        raise AislandError(
            f"{snapshot.folder} is kept: a program runs from it (process {', '.join(map(str, pids))}). Stop it, or "
            "restart it from another snapshot, then remove this one again"
        )
    (snapshot.folder / MARKER).unlink()  # first: a removal cut off half way leaves no snapshot to run from
    shutil.rmtree(snapshot.folder)


# --- running a program of one ---


def program(snapshot: Snapshot, command: str) -> Path:
    """The program ``command`` of ``snapshot``, never another one of that name on PATH: the workspace's own would read
    the checkouts."""
    found = venv.venv_bin(snapshot.folder) / command
    if Path(command).name != command or not os.access(found, os.X_OK) or not found.is_file():
        raise AislandError(f"the snapshot {snapshot.name} holds no program {command!r}")
    return found


def environment(root: Path, snapshot: Snapshot, environ: Mapping[str, str]) -> Dict[str, str]:
    """``environ`` for a program of ``snapshot``: what it starts is the snapshot's too, and nothing puts the
    workspace's checkouts in front (a session in a worktree has its projects on ``PYTHONPATH``)."""
    out = {name: value for name, value in environ.items() if name not in {"PYTHONPATH", "PYTHONHOME"}}
    bin_dir = str(venv.venv_bin(snapshot.folder))
    out["PATH"] = os.pathsep.join(filter(None, [bin_dir, environ.get("PATH", "")]))
    out["VIRTUAL_ENV"] = str(venv.venv_dir(snapshot.folder))
    out[locations.WORKSPACE_ENV] = str(root)
    return venv.with_python_env(out)
