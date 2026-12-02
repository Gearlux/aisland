"""The system tools a workspace needs: ``aisland workspace provision [install]``, and the step of ``aisland setup``.

A project declares the tools it needs from outside Python in its own ``pyproject.toml``, read by
:mod:`aisland.workspace.discovery` (which refuses a declaration it cannot use, naming the file and the line)::

    [tool.aisland.sys-dependencies]
    brew = ["node"]          # macOS, installed through Homebrew
    userspace = ["node"]     # Linux, from aisland's own download list (installers.USERSPACE_TOOLS)

aisland's own tools are :data:`AISLAND_TOOLS`, in the package rather than in aisland's ``pyproject.toml``: a workspace
whose aisland came from a wheel has no such file to read, and would get no service supervisor.

On macOS ``install`` runs Homebrew for every ``brew`` tool, then installs the Java the Jenkins WAR accepts; on Linux it
downloads every ``userspace`` tool into aisland's ``bin/``; elsewhere it installs nothing and says so.

``aisland setup`` installs only what the PROJECTS declare (``install(root, aislands_own=False)``). aisland's own tools
are installed when a feature first needs one (:func:`ask_to_install`): in a terminal the user is asked, and without
one — or on a "no" — the command refuses with the line that installs it, having installed nothing.
``aisland workspace provision install``, which the user asks for by name, still installs everything.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from aisland import console, failures, paths, probe
from aisland.errors import AislandError
from aisland.setup import installers
from aisland.userspace_tools import USERSPACE_TOOLS
from aisland.workspace import discovery
from aisland.workspace import rust as workspace_rust
from aisland.workspace.discovery import ToolKind

#: aisland's own tools, by how they are installed:
#:
#: - ``f1bonacc1/tap/process-compose``: the service supervisor (``aisland/services/supervisor.py``), tap-qualified because
#:   homebrew-core has no process-compose formula; Linux gets it from :data:`aisland.setup.installers.USERSPACE_TOOLS`.
#: - ``docker`` and ``colima``: the container engine the Docker-run services use; ``act``: running GitHub's CI locally;
#:   ``swiftbar``: the menu-bar status of the services.
#: - No ``openjdk``: that formula follows the newest Java, which Jenkins refuses — the Java the Jenkins WAR names is
#:   installed instead (``aisland/services/jenkins_java.py``).
AISLAND_TOOLS: Dict[ToolKind, Tuple[str, ...]] = {
    "brew": ("swiftbar", "act", "docker", "colima", "f1bonacc1/tap/process-compose"),
    "userspace": ("process-compose",),
}


#: Who needs each of aisland's own tools, the subject of the question :func:`ask_to_install` asks.
NEEDED_BY: Dict[str, str] = {
    "process-compose": "aisland's services need",
    "colima": "aisland docker needs",
    "docker": "aisland docker needs",
    "swiftbar": "aisland swiftbar needs",
    "act": "aisland check's act gate needs",
}


@dataclass(frozen=True)
class Tool:
    """One tool this machine needs: its name, how it is installed and the projects needing it (``aisland`` first)."""

    name: str
    kind: ToolKind
    projects: Tuple[str, ...]


def this_platform() -> Optional[ToolKind]:
    """How this machine installs system tools: ``brew`` on macOS, ``userspace`` on Linux, ``None`` elsewhere."""
    system = platform.system()
    if system == "Darwin":
        return "brew"
    if system == "Linux":
        return "userspace"
    return None


def tools(root: Path, aislands_own: bool = True) -> List[Tool]:
    """The tools this machine needs, by name — aisland's own (unless ``aislands_own`` is False) and every
    checked-out project's, each once.

    Raises :class:`aisland.workspace.discovery.DeclarationError` for a declaration aisland cannot use."""
    kind = this_platform()
    if kind is None:
        return []
    needed: Dict[str, List[str]] = {name: ["aisland"] for name in AISLAND_TOOLS[kind]} if aislands_own else {}
    for tool in discovery.discover(root).system_tools:
        if tool.kind == kind and tool.project not in needed.setdefault(tool.name, []):
            needed[tool.name].append(tool.project)
    return [Tool(name, kind, tuple(projects)) for name, projects in sorted(needed.items())]


def _brew_installed() -> Set[str]:
    """The formulae and casks Homebrew has installed (empty without Homebrew)."""
    names: Set[str] = set()
    for kind in ("--formula", "--cask"):
        listed = probe.run(["brew", "list", kind, "-1"])
        if listed is None:
            return set()
        names.update(listed.stdout.split())
    return names


def _installed(tool: Tool, brewed: Set[str]) -> bool:
    if tool.kind == "brew":
        return tool.name.rsplit("/", 1)[-1] in brewed  # a tap-qualified formula is listed by its own name
    return all((paths.bin_dir() / binary).exists() for binary in USERSPACE_TOOLS[tool.name]["binaries"])


def rows(root: Path) -> List[Dict[str, str]]:
    """``aisland workspace provision``: one row per tool — how it is installed, who needs it, whether it is there."""
    needed = tools(root)
    brewed = _brew_installed() if any(tool.kind == "brew" for tool in needed) else set()
    return [
        {
            "tool": tool.name,
            "how": tool.kind,
            "projects": ", ".join(tool.projects),
            "installed": "yes" if _installed(tool, brewed) else "no",
        }
        for tool in needed
    ]


def nothing_here() -> str:
    """What a machine aisland installs nothing on is told."""
    return f"aisland installs no system tools on {platform.system()}."


def install(root: Path, aislands_own: bool = True, ask: bool = True) -> None:
    """Install every tool this machine needs: ``aisland workspace provision install`` (everything) and ``aisland
    setup`` (``aislands_own=False``: the projects' declarations only — aisland's own come when a feature needs one).
    Jenkins' Java is no tool of this list (its WAR names the Java it runs on): the provision command installs it after
    this, through :meth:`aisland.services.jenkins.JenkinsService.provision_java`. ``ask=False`` (``setup -y``) asks
    nothing: the login-shell switch is only described."""
    console.echo(f"==> Installing the system tools the workspace needs ({root})...")
    needed = tools(root, aislands_own)
    kind = this_platform()
    if kind is None:
        console.echo(f"  - {nothing_here()}")
        return
    names = {tool.name for tool in needed}
    if not names:
        console.echo("  - none: no project declares a system tool")
        return
    if kind == "brew":
        console.echo(f"  - Homebrew: {', '.join(sorted(names))}")
        installers.install_brew_packages(names)
        installers.offer_shell_switch(names, ask=ask)
        return
    console.echo(f"  - aisland's downloads: {', '.join(sorted(names))}")
    for name in sorted(names):
        installers.install_userspace_tool(name)


def _can_ask() -> bool:
    """Whether a person is there to answer (:func:`aisland.console.can_ask`)."""
    return console.can_ask()


def agree(question: str, default: bool = True) -> bool:
    """``question`` asked in a terminal (``default`` the answer a bare Enter gives); False, without asking, when no
    one is there to answer."""
    return _can_ask() and console.confirm(question, default=default)


def _formula(name: str) -> str:
    """The Homebrew formula of aisland's tool ``name`` (``process-compose`` -> ``f1bonacc1/tap/process-compose``)."""
    return next((formula for formula in AISLAND_TOOLS["brew"] if formula.rsplit("/", 1)[-1] == name), name)


def install_command(name: str) -> str:
    """The line that installs aisland's tool ``name`` on this machine."""
    kind = this_platform()
    if kind == "brew":
        return f"brew install {_formula(name)}"
    if kind == "userspace" and name in AISLAND_TOOLS["userspace"]:
        return "aisland workspace provision install"
    return f"install {name} with this system's package manager"


def ask_to_install(name: str) -> None:
    """A feature found aisland's tool ``name`` missing: install it once the user agrees, else refuse.

    The refusal names the line that installs it, and nothing is installed — without a terminal no one is asked (a
    script or CI never installs software as a side effect). A tool aisland cannot install here is refused at once.
    """
    kind = this_platform()
    missing = f"{NEEDED_BY[name]} {name}, which is not installed."
    if kind == "brew":
        how: Optional[str] = install_command(name)
    elif kind == "userspace" and name in AISLAND_TOOLS["userspace"]:
        how = "aisland downloads it into its bin folder"
    else:
        how = None
    if how is None or not agree(f"{missing} Install it ({how})?"):
        raise AislandError(f"{missing} Install it: {install_command(name)}")
    if kind == "brew":
        installers.install_brew_packages({_formula(name)})
    else:
        installers.install_userspace_tool(name)


RUSTUP_INSTALL = "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y"


def _cargo_bin_dir() -> Path:
    return workspace_rust.cargo_bin_dir()


def rust_install_remedy(platform_name: Optional[str] = None) -> str:
    """Copy-pasteable command to install a working Rust toolchain on this platform."""
    is_macos = (platform_name == "darwin") if platform_name is not None else (platform.system() == "Darwin")
    if is_macos:
        return f"brew install rust   # or: {RUSTUP_INSTALL}"
    return RUSTUP_INSTALL


def _run_rust_cmd(argv: List[str], env: Dict[str, str], timeout: float) -> Tuple[bool, str]:
    try:
        completed = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, f"did not finish within {timeout:g} s"
    except OSError as exc:
        return False, str(exc)
    if completed.returncode == 0:
        lines = [ln.strip() for ln in completed.stdout.splitlines() if ln.strip()]
        return True, lines[0] if lines else argv[0]
    err_lines = [ln.strip() for ln in (completed.stderr or completed.stdout).splitlines() if ln.strip()]
    return False, err_lines[0] if err_lines else f"exit code {completed.returncode}"


def probe_rust_toolchain(
    projects: Sequence[str],
    *,
    cargo_bin: Optional[Path] = None,
    timeout: float = 30.0,
    platform_name: Optional[str] = None,
) -> Tuple[bool, str, str]:
    """Check ``rustc``, ``cargo``, ``rustfmt`` and ``clippy`` for ``projects``; returns ``(ok, detail, remedy)``."""
    projects_str = ", ".join(projects)
    path_parts = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    extra_bin = cargo_bin if cargo_bin is not None else _cargo_bin_dir()
    if extra_bin.is_dir() and str(extra_bin) not in path_parts:
        path_parts.append(str(extra_bin))
    effective_path = os.pathsep.join(path_parts)
    env = {**os.environ, "PATH": effective_path}
    install_remedy = rust_install_remedy(platform_name)

    cargo_path = shutil.which("cargo", path=effective_path)
    rustc_path = shutil.which("rustc", path=effective_path)
    if cargo_path is None or rustc_path is None:
        missing = "cargo" if cargo_path is None else "rustc"
        return False, f"{missing} is not on PATH (needed by {projects_str})", install_remedy

    rustup_path = shutil.which("rustup", path=effective_path)
    ok_rustc, out_rustc = _run_rust_cmd([rustc_path, "--version"], env, timeout)
    if not ok_rustc:
        remedy = "rustup default stable && rustup component add rustfmt clippy" if rustup_path else install_remedy
        return False, f"`rustc --version` failed (needed by {projects_str}): {out_rustc}", remedy

    ok_cargo, out_cargo = _run_rust_cmd([cargo_path, "--version"], env, timeout)
    if not ok_cargo:
        remedy = "rustup default stable && rustup component add rustfmt clippy" if rustup_path else install_remedy
        return False, f"`cargo --version` failed (needed by {projects_str}): {out_cargo}", remedy

    missing_components: List[str] = []
    first_err = ""
    for comp_name, subcmd in (("rustfmt", "fmt"), ("clippy", "clippy")):
        ok_comp, out_comp = _run_rust_cmd([cargo_path, subcmd, "--version"], env, timeout)
        if not ok_comp:
            missing_components.append(comp_name)
            if not first_err:
                first_err = out_comp
    if missing_components:
        remedy = "rustup component add rustfmt clippy" if rustup_path else install_remedy
        return (
            False,
            f"missing {', '.join(missing_components)} component(s) (needed by {projects_str}): {first_err}",
            remedy,
        )

    return True, f"{out_rustc}; {out_cargo}; rustfmt and clippy ready ({projects_str})", ""


def check_rust_projects(root: Path) -> None:
    """During ``aisland setup``, verify that active Rust projects have a working toolchain without installing a second
    conflicting toolchain over an existing ``rustup`` or Homebrew install."""
    projects = workspace_rust.active_rust_projects(root)
    if not projects:
        return
    ok, detail, remedy = probe_rust_toolchain(projects, cargo_bin=_cargo_bin_dir())
    if ok:
        summary = detail.rsplit(" (", 1)[0]
        console.echo(f"==> Rust toolchain ready for {', '.join(projects)} ({summary})")
    else:
        failures.warn(f"  - Warning: {detail}. Install before running Rust checks or local Jenkins: {remedy}")
