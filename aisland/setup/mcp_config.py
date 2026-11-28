"""The MCP client files: ``.mcp.json`` (Claude Code) and ``.gemini/settings.json``, listing every MCP server
the workspace's projects ship, each started with the workspace's environment."""

import json
import shutil
from pathlib import Path
from typing import Dict, List, Required, TypedDict

from aisland import atomic, console, failures, machine_config
from aisland.venv import require_venv_bin
from aisland.workspace import discovery
from aisland.workspace.projects import get_workspace_root


class McpServer(TypedDict, total=False):
    """One server of a client file: the command that starts it, and its arguments when bash starts it."""

    command: Required[str]
    args: List[str]


def discover_mcp_servers(workspace_root: Path, venv_bin: Path) -> Dict[str, McpServer]:
    """Discover workspace MCP servers and how to launch them.

    A project's MCP server is the script it DECLARES in ``[tool.aisland] mcp-servers``
    (:func:`aisland.workspace.discovery.discover`), never one guessed from its module:
    a class-name check went stale with the SDK 2.x rename (a regeneration listed
    navigaitor alone, 2026-09-05), and the check that replaced it — a
    ``<pkg>.server:main`` whose module names ``mcp.server`` — missed every server
    built on a framework that imports the SDK for it (2026-11-28). The script name is
    the console command installed into the venv; the server is keyed by the project
    name. Declarations, not a hand-maintained list, keep the output tracking the live
    set — a project that declares one appears at the next setup.

    Returns ``{server_name: {"command": "<venv_bin>/<script>"}}`` with ABSOLUTE
    commands resolved against the LOCAL venv. Every client launches each server as a
    subprocess from an arbitrary cwd, so the command must be absolute — which is
    exactly why the client files (``.gemini/settings.json``, ``.mcp.json``) are
    gitignored and regenerated per machine instead of committed.
    """
    declared = discovery.discover(workspace_root).mcp_servers
    return {name: {"command": str(venv_bin / script)} for name, script in declared.items()}


def _warn_missing_commands(servers: Dict[str, McpServer]) -> None:
    """Name every discovered server whose console script is NOT in the venv — the tell of an
    editable install that predates the project's ``[project.scripts]`` entry (measured
    2026-09-05: annotaide's ``annotaide-mcp`` was discovered and written, and did not exist,
    so the client would have spawned a missing binary). The map is still written — the
    reinstall is the fix, and the next ``aisland setup`` performs it."""
    for name, entry in sorted(servers.items()):
        command = Path(entry["command"])
        if not command.exists():
            failures.warn(
                f"  - Warning: {name}'s MCP command {command} is not installed — refresh the editable install"
                f" (`uv pip install -e ./{name}`) so the console script exists."
            )


#: The bash program a client runs to start a server: source the workspace shell init (its file is ``$0``) with its
#: output discarded — the server's stdout is its JSON-RPC stream — then become the server (``"$@"``).
_WITH_WORKSPACE_ENV = 'source "$0" >/dev/null; exec "$@"'


def _with_workspace_env(workspace_root: Path, servers: Dict[str, McpServer]) -> Dict[str, McpServer]:
    """Each server started through bash sourcing ``<workspace>/project.bashrc`` first.

    A client starts a server with ITS OWN environment, never the workspace's ``.env`` (measured
    2026-10-21: a desktop app's MCP server ran with ``DATA_ROOT`` unset, so a download that names
    no folder landed where the server happened to start). The shell init exports ``.env`` and sets
    ``PROJECT_ROOT`` the way a terminal gets them, so a server sees what a run from a shell sees;
    ``.env``'s values are never copied into the client file, which would put its secrets there.
    Without the shell init or without bash the server is started directly, as before.
    """
    bashrc = workspace_root / "project.bashrc"
    bash = shutil.which("bash")
    if bash is None or not bashrc.exists():
        return servers
    return {
        name: {"command": bash, "args": ["-c", _WITH_WORKSPACE_ENV, str(bashrc), entry["command"]]}
        for name, entry in servers.items()
    }


#: The key of a client file aisland writes; every other key is the client's or the person's.
_SERVERS_KEY = "mcpServers"


def _written_key(out: Path) -> str:
    """This machine's setting naming the servers aisland last wrote into the client file ``out``."""
    return f"aisland.mcp.{'gemini' if out.parent.name == '.gemini' else 'claude'}"


def _started_through_the_shell_init(entry: object) -> bool:
    """Whether a client file's server entry is started through :data:`_WITH_WORKSPACE_ENV`, a program only aisland
    writes."""
    args = entry.get("args") if isinstance(entry, dict) else None
    return isinstance(args, list) and len(args) == 4 and args[:2] == ["-c", _WITH_WORKSPACE_ENV]


def _write_servers(out: Path, servers: Dict[str, McpServer], workspace_root: Path) -> None:
    """Put ``servers`` under the file's ``mcpServers`` and keep every other setting it holds (Gemini CLI keeps a
    person's whole settings in ``.gemini/settings.json``), the servers a person added among them (``claude mcp add
    --scope project``, the ``aisland-mcp`` entry docs/mcp.md has a person write). aisland's own entries — the names it
    last wrote here (:func:`_written_key`, this machine's git config) and any started through the shell init — are
    replaced, and one whose project no longer ships a server goes. A file that is no JSON object is reported and left
    as it is, never written over: setup goes on and exits 1."""
    settings: Dict[str, object] = {}
    if out.is_file():
        try:
            read = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            failures.report(
                f"Error: {out} is no JSON aisland can read ({error}); fix or remove it, then run setup again"
            )
            return
        if not isinstance(read, dict):
            failures.report(f"Error: {out} holds no JSON object; fix or remove it, then run setup again")
            return
        settings = read
    before = settings.get(_SERVERS_KEY)
    ours = set((machine_config.get(workspace_root, _written_key(out)) or "").split())
    theirs = {
        name: entry
        for name, entry in (before.items() if isinstance(before, dict) else ())
        if name not in servers and name not in ours and not _started_through_the_shell_init(entry)
    }
    settings[_SERVERS_KEY] = {**theirs, **servers}
    atomic.write_text(out, json.dumps(settings, indent=2) + "\n")
    machine_config.put(workspace_root, _written_key(out), " ".join(sorted(servers)) or None)
    listed = ", ".join(sorted(servers)) or "none"
    kept = f"; kept {len(theirs)} of yours: {', '.join(sorted(theirs))}" if theirs else ""
    console.echo(f"==> Wrote {out} ({len(servers)} MCP server(s): {listed}{kept})")


def write_gemini_settings(workspace_root: Path, venv_bin: Path) -> None:
    """Generate ``<workspace>/.gemini/settings.json`` registering workspace MCP servers.

    Unlike ``pyrightconfig.json`` (relative paths), Gemini CLI launches each
    server as a subprocess, so ``command`` must be an ABSOLUTE venv path. That
    machine-specific absolute is why this file is gitignored and regenerated on
    every ``aisland setup`` (and via ``aisland mcp gemini``) rather than
    committed. The server set is discovered, never hand-maintained.
    """
    servers = discover_mcp_servers(workspace_root, venv_bin)
    _warn_missing_commands(servers)
    gemini_dir = workspace_root / ".gemini"
    gemini_dir.mkdir(exist_ok=True)
    _write_servers(gemini_dir / "settings.json", _with_workspace_env(workspace_root, servers), workspace_root)


def write_mcp_json(workspace_root: Path, venv_bin: Path) -> None:
    """Generate ``<workspace>/.mcp.json`` — Claude Code's PROJECT-scoped MCP servers.

    Same discovered server map as the Gemini settings, same absolute venv commands,
    same reason to stay gitignored. Claude Code reads the file when a session starts in
    the workspace and asks once whether to use the project's servers; until this file
    existed no workspace server reached a Claude Code session (``claude mcp list`` showed
    only the user's own servers, measured 2026-09-05).
    """
    servers = discover_mcp_servers(workspace_root, venv_bin)
    _warn_missing_commands(servers)
    _write_servers(workspace_root / ".mcp.json", _with_workspace_env(workspace_root, servers), workspace_root)


def generate_gemini_settings() -> None:
    """Regenerate ``.gemini/settings.json`` for the local workspace + venv (standalone command)."""
    workspace_root = get_workspace_root()
    write_gemini_settings(workspace_root, require_venv_bin(workspace_root))


def generate_mcp_json() -> None:
    """Regenerate ``.mcp.json`` (Claude Code) for the local workspace + venv (standalone command)."""
    workspace_root = get_workspace_root()
    write_mcp_json(workspace_root, require_venv_bin(workspace_root))
