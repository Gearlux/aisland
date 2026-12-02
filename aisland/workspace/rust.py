"""Rust Cargo workspace and crate discovery across workspace projects."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import List, Set

from aisland import gitcmd, locations
from aisland.workspace import root_project
from aisland.workspace.model import Workspace

#: Folders a Rust crate's manifest never lives in: Cargo build artifacts, Node packages, and hidden folders.
_NOT_RUST_SOURCES = ("target", "node_modules")


def cargo_bin_dir() -> Path:
    """``$CARGO_HOME/bin`` (default ``~/.cargo/bin``), where ``rustup`` installs ``cargo`` and ``rustc``."""
    cargo_home = os.environ.get("CARGO_HOME")
    return (Path(cargo_home).expanduser() if cargo_home else Path.home() / ".cargo") / "bin"


def rust_folders(project_dir: Path) -> List[str]:
    """The folders of ``project_dir`` holding a Cargo workspace or standalone package root (``Cargo.toml``), relative to
    the project, POSIX, sorted (``"."`` when at the project root).

    Reads the ``Cargo.toml`` files git sees in the project (tracked, or untracked and not ignored), or walks the
    project skipping ``target``, ``node_modules`` and hidden folders outside git. Member crates listed in a parent
    Cargo ``[workspace] members`` inside ``project_dir`` collapse into that workspace root, so Cargo runs once per
    workspace rather than repeating per member crate.
    """
    if not project_dir.is_dir():
        return []
    try:
        listed = gitcmd.git(project_dir, "ls-files", "--cached", "--others", "--exclude-standard", "--", "*Cargo.toml")
        has_git = listed.returncode == 0
    except FileNotFoundError:
        listed = None
        has_git = False
    if has_git and listed is not None:
        candidates = [project_dir / line for line in listed.stdout.splitlines() if Path(line).name == "Cargo.toml"]
    else:
        candidates = []
        for walked, subfolders, files in os.walk(project_dir):
            subfolders[:] = [d for d in subfolders if d not in _NOT_RUST_SOURCES and not d.startswith(".")]
            if "Cargo.toml" in files:
                candidates.append(Path(walked) / "Cargo.toml")

    valid_dirs: List[Path] = []
    member_dirs: Set[Path] = set()
    root_resolved = project_dir.resolve()
    for manifest in candidates:
        rel_parts = manifest.parent.relative_to(project_dir).parts
        if set(_NOT_RUST_SOURCES) & set(rel_parts) or any(part.startswith(".") for part in rel_parts):
            continue
        try:
            data = tomllib.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            continue
        if not isinstance(data, dict) or ("workspace" not in data and "package" not in data):
            continue
        manifest_dir = manifest.parent.resolve()
        valid_dirs.append(manifest_dir)
        ws_table = data.get("workspace")
        members = ws_table.get("members", []) if isinstance(ws_table, dict) else []
        if isinstance(members, list):
            for pattern in members:
                if not isinstance(pattern, str) or not pattern:
                    continue
                for matched in manifest.parent.glob(pattern):
                    resolved = matched.resolve()
                    if resolved != manifest_dir and (resolved == root_resolved or root_resolved in resolved.parents):
                        member_dirs.add(resolved)

    roots = [d.relative_to(root_resolved).as_posix() for d in valid_dirs if d not in member_dirs]
    return sorted(set(roots))


def scaffolder_folders(workspace_root: Path) -> List[Path]:
    """Every project folder ``scaffold(None, …)`` and Jenkins seeding inspect: Python project folders
    (:func:`aisland.locations.project_folders`) plus pure-Rust sibling folders holding a ``Cargo.toml``, excluding the
    workspace's root project (:func:`aisland.workspace.root_project.find`)."""
    python_dirs = {folder.resolve(): folder for folder in locations.project_folders(workspace_root)}
    own = root_project.find(workspace_root)
    own_resolved = own.resolve() if own is not None else None
    try:
        children = sorted(workspace_root.iterdir(), key=lambda child: child.name)
    except OSError:
        children = []
    for child in children:
        if child.name.startswith(".") or not child.is_dir() or locations.is_alias(child, workspace_root):
            continue
        resolved = child.resolve()
        if own_resolved is not None and resolved == own_resolved:
            continue
        if resolved not in python_dirs and (child / "Cargo.toml").is_file():
            python_dirs[resolved] = child
    return sorted(python_dirs.values(), key=lambda folder: folder.name)


def active_rust_projects(workspace_root: Path) -> List[str]:
    """Sorted names of active workspace projects in ``workspace_root`` that hold at least one Cargo root."""
    if not workspace_root.is_dir():
        return []
    left_out = {folder.resolve() for folder in Workspace(workspace_root).left_out}
    own = root_project.find(workspace_root)
    if own is not None:
        left_out.add(own.resolve())
    names: List[str] = []
    for folder in scaffolder_folders(workspace_root):
        if folder.resolve() in left_out:
            continue
        if rust_folders(folder):
            names.append(folder.name)
    return sorted(names)
