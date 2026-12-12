"""The folder the local Jenkins builds the last commits in: every project of the workspace as it is committed
(``aisland jenkins checkout``).

A ``<project>.local`` job builds in the folder people work in, what is not committed included: a file saved half way
fails it, and a long build ends on other code than it started with. A ``<project>.committed`` job builds in
``<workspace>-committed``, beside the workspace: a copy of the workspace as its projects are committed on this machine,
pushed or not, with an environment of its own (:mod:`aisland.committed`).

:func:`checkout` brings it to the last commits; the caches a build left there stay for the next one. A build tests one
state from its start to its end:
:data:`MARKER` lists the builds that use the folder, and a checkout changes nothing while one of them still runs —
so a project's build started by the orchestrator keeps the orchestrator's commits.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Mapping, Optional

from aisland import atomic, committed, venv
from aisland.errors import AislandError
from aisland.services.jenkins import JenkinsService

#: The folder beside the workspace: ``<workspace folder>-committed``. ``Jenkinsfile.local`` spells it too.
SUFFIX = "-committed"
#: The file that makes a folder :func:`checkout`'s, and says what it holds and which builds use it.
MARKER = ".aisland-committed.json"
#: The version of :data:`MARKER`'s shape.
FORMAT = 1


@dataclass(frozen=True)
class Build:
    """A Jenkins build: its ``job`` and its ``number``."""

    job: str
    number: int

    def __str__(self) -> str:
        return f"{self.job} #{self.number}"


@dataclass(frozen=True)
class Taken:
    """What :func:`checkout` did: the ``folder``, each project's commit in it, how many uncommitted files of a project
    were left out, and the running build whose commits were kept (``kept_for``; None: they are the newest)."""

    folder: Path
    commits: Dict[str, str]
    left_out: Dict[str, int] = field(default_factory=dict)
    kept_for: Optional[Build] = None


def location(root: Path) -> Path:
    """The folder the local Jenkins builds the last commits of the workspace at ``root`` in: beside it."""
    return root.parent / f"{root.name}{SUFFIX}"


def checkout(root: Path, environ: Mapping[str, str] = os.environ) -> Taken:
    """Bring :func:`location` to each project's last commit, unless a build that uses it still runs.

    ``environ`` is the process's: inside a Jenkins build (``JOB_NAME``, ``BUILD_NUMBER``) that build is noted as a
    user of the folder."""
    venv.require_venv_bin(root)
    folder = location(root)
    _refuse_another_folder(folder)
    this = _this_build(environ)
    home = Path(environ.get("JENKINS_HOME") or JenkinsService().service_data_dir)
    with atomic.locked(folder / MARKER):
        commits, builds = _read_marker(folder)
        running = [build for build in builds if build != this and _is_running(home, build)]
        if running:
            _write_marker(folder, commits, running + ([this] if this is not None else []))
            return Taken(folder, commits, kept_for=running[0])
        _write_marker(folder, commits, [])  # nobody's until it is whole: a failure here is done again
        taken, left_out = committed.take(root, folder, commits)
        _write_marker(folder, taken, [])
        committed.make_environment(root, folder)
        _write_marker(folder, taken, [this] if this is not None else [])
    return Taken(folder, taken, left_out)


# --- whose folder it is, and which builds use it ---


def _refuse_another_folder(folder: Path) -> None:
    """A folder of that name with somebody's files in it is left alone: what a checkout finds there it throws away.
    Jenkins makes the project folder a build runs in, empty, and a ``<project>@tmp`` beside it, before any stage."""
    if not folder.is_dir() or (folder / MARKER).is_file():
        return
    for child in sorted(folder.iterdir()):
        ours = child.name.startswith(MARKER) or child.name.endswith("@tmp")
        if not ours and not (child.is_dir() and not any(child.iterdir())):
            raise AislandError(
                f"{folder} is not aisland's: it holds no {MARKER}, and {child.name} in it is not empty. "
                "Move it away: the local Jenkins builds there"
            )


def _read_marker(folder: Path) -> "tuple[Dict[str, str], List[Build]]":
    """The commits the folder holds and the builds that use it; nothing of either before the first checkout."""
    try:
        data: object = json.loads((folder / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, []
    if not isinstance(data, dict):
        return {}, []
    projects, builds = data.get("projects"), data.get("builds")
    commits = {str(path): str(commit) for path, commit in projects.items()} if isinstance(projects, dict) else {}
    found = [
        Build(str(build["job"]), int(build["number"]))
        for build in (builds if isinstance(builds, list) else [])
        if isinstance(build, dict) and {"job", "number"} <= build.keys()
    ]
    return commits, found


def _write_marker(folder: Path, commits: Dict[str, str], builds: List[Build]) -> None:
    data = {"format": FORMAT, "projects": commits, "builds": [asdict(build) for build in builds]}
    atomic.write_text(folder / MARKER, json.dumps(data, indent=2) + "\n")


def _this_build(environ: Mapping[str, str]) -> Optional[Build]:
    """The Jenkins build this process runs in, or None outside one."""
    job, number = environ.get("JOB_NAME", ""), environ.get("BUILD_NUMBER", "")
    return Build(job, int(number)) if job and number.isdigit() else None


def _is_running(home: Path, build: Build) -> bool:
    """Whether ``build`` is not over, as its record in the Jenkins home says: read from the disk, since a Jenkins that
    asks for a login answers no question. A build whose record is gone is over."""
    record = home / "jobs" / build.job.replace("/", "/jobs/") / "builds" / str(build.number) / "build.xml"
    try:
        return "<completed>true</completed>" not in record.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
