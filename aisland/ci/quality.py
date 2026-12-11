"""``aisland check``: the quality gates (isort, black, flake8, mypy, pytest, cargo, act) of every project or one."""

import os
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import click

from aisland import console, venv
from aisland.ci import ci_scaffold
from aisland.errors import AislandError
from aisland.setup import provision
from aisland.venv import require_venv_bin
from aisland.workspace.model import Workspace
from aisland.workspace.projects import get_workspace_root

#: The gates, in the order they run. ``isort``, ``black`` and ``cargo``'s ``rustfmt`` step are formatters: they only
#: check (as the CI jobs do) unless ``aisland check --write`` lets them rewrite the files they find.
SUPPORTED_TOOLS = ["isort", "black", "flake8", "mypy", "pytest", "cargo", "act"]

#: One gate: its tool name and the ``(argv, cwd)`` invocations it runs in sequence.
_Step = Tuple[List[str], Path]
_Gate = Tuple[str, List[_Step]]


def _targets(arg1: Optional[str], arg2: Optional[str], project_names: Set[str]) -> Tuple[Optional[str], Optional[str]]:
    """``(project, tool)`` the two optional arguments name — each is a tool or a project, in either order."""
    if arg1 in SUPPORTED_TOOLS:
        return arg2, arg1
    if arg1 in project_names:
        return arg1, arg2
    if arg1:
        raise AislandError(
            f"Argument '{arg1}' is neither a project nor a supported tool ({', '.join(SUPPORTED_TOOLS)})."
        )
    return None, None


def _gates(project_dir: Path, workspace_root: Path, write: bool, *, has_python: bool = True) -> List[_Gate]:
    gates: List[_Gate] = []
    if has_python:
        gates.extend(
            [
                ("isort", [(["isort", "."] if write else ["isort", "--check-only", "--diff", "."], project_dir)]),
                ("black", [(["black", "."] if write else ["black", "--check", "--diff", "."], project_dir)]),
                ("flake8", [(["flake8", "."], project_dir)]),
                ("mypy", [(["mypy", str(project_dir.relative_to(workspace_root))], workspace_root)]),
                ("pytest", [(["pytest"], project_dir)]),
            ]
        )
    rust = ci_scaffold.rust_folders(project_dir)
    if rust:
        cargo_steps: List[_Step] = []
        for folder in rust:
            rust_cwd = project_dir if folder == "." else project_dir / folder
            cargo_steps.append(
                (["cargo", "fmt", "--all"] if write else ["cargo", "fmt", "--all", "--", "--check"], rust_cwd)
            )
            cargo_steps.append(
                (["cargo", "clippy", "--all-targets", "--all-features", "--", "-D", "warnings"], rust_cwd)
            )
            cargo_steps.append((["cargo", "test", "--all-features"], rust_cwd))
        gates.append(("cargo", cargo_steps))
    if (project_dir / ".github" / "workflows").exists():
        gates.append(("act", [(["act", "--list"], project_dir)]))
    return gates


def _run_gate(tool: str, steps: List[_Step], env: Dict[str, str], venv_bin: Path) -> bool:
    """Run one gate ONCE and say PASS or FAIL; a failed gate's output follows its line, as it was produced."""
    for cmd, cwd in steps:
        try:
            run = subprocess.run(
                cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace"
            )
        except FileNotFoundError:
            if cmd[0] == "act":  # a system tool, not the project's dev extra
                missing = f"act is not installed — {provision.install_command('act')}"
            elif cmd[0] == "cargo":
                missing = "cargo is not installed — install a Rust toolchain (https://rustup.rs)"
            else:
                missing = (
                    f"{cmd[0]} is not installed in {venv_bin.parent} (install the project's dev extra: aisland setup)"
                )
            console.echo(f"  [{click.style('FAIL', fg='red')}] {tool} — {missing}")
            return False
        if run.returncode != 0:
            console.echo(f"  [{click.style('FAIL', fg='red')}] {tool}")
            console.echo(f"--- {tool} Output ---")
            console.echo(run.stdout.rstrip("\n"))
            console.echo("-----------------------")
            return False
    console.echo(f"  [{click.style('PASS', fg='green')}] {tool}")
    return True


def _discover_check_targets(workspace_root: Path) -> List[Tuple[str, Path, bool]]:
    """``(name, path, has_python)`` for every active Python/mixed project plus pure-Rust sibling projects."""
    ws = Workspace(workspace_root)
    targets: List[Tuple[str, Path, bool]] = [(p["name"], p["path"], True) for p in ws.metadata]
    seen = {p["path"].resolve() for p in ws.metadata} | {folder.resolve() for folder in ws.left_out}
    for folder in ci_scaffold.scaffolder_folders(workspace_root):
        resolved = folder.resolve()
        if resolved not in seen and not (folder / "pyproject.toml").is_file() and (folder / "Cargo.toml").is_file():
            targets.append((folder.name, folder, False))
            seen.add(resolved)
    return targets


def run_quality_gates(arg1: Optional[str] = None, arg2: Optional[str] = None, write: bool = False) -> None:
    """
    Execute quality gates.
    aisland check                 -> All projects, all tools
    aisland check models          -> All tools for models
    aisland check pytest          -> pytest for all projects
    aisland check pytest models   -> pytest for models

    ``isort``, ``black`` and ``cargo fmt`` only check; ``write`` lets them rewrite the files instead. Each gate runs
    once; a failed one shows what it printed.
    """
    workspace_root = get_workspace_root()
    venv_bin = require_venv_bin(workspace_root)

    env = venv.with_python_env(os.environ)
    env["PATH"] = f"{venv_bin}:{env.get('PATH', '')}"
    env["PYTHONPATH"] = str(workspace_root)

    all_projects = _discover_check_targets(workspace_root)
    target_project, target_tool = _targets(arg1, arg2, {name for name, _path, _py in all_projects})

    if target_project:
        projects = [entry for entry in all_projects if entry[0] == target_project]
        if not projects:
            raise AislandError(f"Project '{target_project}' not found.")
    else:
        projects = all_projects

    results: List[Tuple[str, bool]] = []
    for name, project_dir, has_python in projects:
        console.echo(f"==> Checking {name} at {project_dir}...")
        passed = True
        for tool, steps in _gates(project_dir, workspace_root, write, has_python=has_python):
            if target_tool and tool != target_tool:
                continue
            passed = _run_gate(tool, steps, env, venv_bin) and passed
        results.append((name, passed))

    # Summary table
    if len(results) > 1:
        console.echo("\nQuality Gate Summary:")
        for name, success in results:
            status = click.style("SUCCESS", fg="green") if success else click.style("FAILURE", fg="red")
            console.echo(f"  {name:<25} : {status}")

    failed = [name for name, success in results if not success]
    if failed:
        raise AislandError(f"the quality gates failed: {', '.join(failed)}")
