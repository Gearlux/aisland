"""What the workspace's projects declare to aisland, found in two stages.

STAGE 1 (:func:`discover`) reads every project's ``pyproject.toml`` and needs nothing installed — a fresh machine
asks "which frameworks?" before the project that defines that question is installed::

    [tool.aisland.selection.framework]       # the table with `question` DEFINES the selection
    question = "Which ML frameworks should this machine install?"
    choices = ["torch", "keras"]             # every project's `choices` are its menu: extras of its own

    [tool.aisland]
    manual-extras = ["remote"]               # extras setup installs only when named: never by blank, -y or --all
    click-commands = ["acme"]                # scripts of [project.scripts] that are click commands: completed
    mcp-servers = ["acme-mcp"]               # the script of [project.scripts] an MCP client starts: listed

    [tool.aisland.service.aim]               # a service the project needs, run by aisland's supervisor
    command = ["aim", "up", "--repo", "{data}", "--port", "{port}"]
    port = 43800
    ready = "/"

    [project.entry-points."aisland.plugins"] # code, for what a declaration cannot say
    acme-db = "acme_plugin:Database"

STAGE 2 (:func:`load`) loads those entry points once their project is installed, and checks each against the
methods its kind needs. A project never imports aisland: a plugin is any object with a ``kind`` and those methods,
and an ``aisland_api`` (:data:`aisland.plugins.PLUGIN_API`) when it is written for a later contract than the first.

Everything refused names the file and the line of the table it is about (:class:`DeclarationError`).
"""

from __future__ import annotations

import importlib.metadata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Literal, Mapping, Optional, Sequence, Tuple, cast, get_args

from packaging.utils import canonicalize_name

from aisland import pyproject as pyproject_toml
from aisland.errors import AislandError
from aisland.plugins import PLUGIN_API, PLUGIN_API_ATTRIBUTE
from aisland.toml_places import Where, key_line, table_line
from aisland.userspace_tools import USERSPACE_TOOLS
from aisland.workspace.projects import workspace_folders

#: The entry-point group a project's code plugins are declared in.
ENTRY_POINT_GROUP = "aisland.plugins"

#: The kinds a code plugin can be, and the methods each needs (each taking one argument, the context aisland passes).
#: A service needs only ``start``: ``stop``, ``status``, ``info`` and ``reset`` are aisland's own unless it has them
#: (:mod:`aisland.services.plugin`).
PluginKind = Literal["service"]
PLUGIN_KINDS: Tuple[str, ...] = get_args(PluginKind)
_KIND_METHODS: Dict[str, Tuple[str, ...]] = {"service": ("start",)}

#: The names no selection may take, each with why. A selection's choice is committed under its own name in
#: ``workspace.toml``'s ``[workspace]`` table, so it may not be one of that table's own keys (``workspace_file``,
#: ``tracking`` and ``pytest_stats`` define them and import this module, so they are spelled here; a test holds the two
#: in step), and it becomes ``aisland workspace configure <name>``, so it may not be a built-in plugin's name either.
RESERVED_SELECTION_NAMES: Dict[str, str] = {
    "name": "workspace.toml's [workspace] name is the workspace's name",
    "format": "workspace.toml's [workspace] format is the file's format version",
    "root": "workspace.toml's [workspace] root names the workspace's root project",
    "track": "workspace.toml's [workspace] track says whether the root records its projects",
    "test-stats": "workspace.toml's [workspace] test-stats turns the test-run record on or off",
    "extras": "aisland's own selection of each project's extras has that name",
    "active": "`aisland workspace configure active` is aisland's own",
    "mirror": "`aisland workspace configure mirror` is aisland's own",
    "source": "`aisland workspace configure source` is aisland's own",
}

#: The settings a declared selection and a declared service take.
_SELECTION_KEYS = ("question", "choices")
_SERVICE_KEYS = ("command", "port", "ready", "needs")

#: How a system tool is installed: ``brew`` on macOS (Homebrew), ``userspace`` on Linux (aisland's download list).
ToolKind = Literal["brew", "userspace"]
TOOL_KINDS: Tuple[str, ...] = get_args(ToolKind)

#: Whether an installed plugin could be loaded yet.
PluginState = Literal["installed", "not installed"]


class DeclarationError(AislandError, ValueError):
    """A declaration aisland cannot use; the message names the file and the line."""


@dataclass(frozen=True)
class Declared:
    """Which project declared something, and where."""

    project: str
    where: Where


@dataclass(frozen=True)
class Selection:
    """A selection one project defines (its question) and every project offers choices for."""

    name: str
    question: str
    defined_by: Declared
    choices: Dict[str, List[str]]


@dataclass(frozen=True)
class Service:
    """A service a project declares: the command the supervisor runs, its port and readiness path.

    ``needs`` maps a selection to the choice that must be selected for the service to be offered."""

    name: str
    project: str
    where: Where
    command: Tuple[str, ...]
    port: Optional[int] = None
    ready: Optional[str] = None
    needs: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SystemTool:
    """A tool from outside Python a project needs (``[tool.aisland.sys-dependencies]``), and how it is installed."""

    project: str
    kind: ToolKind
    name: str
    where: Where


@dataclass(frozen=True)
class Plugin:
    """A code plugin a project declares as an entry point; ``distribution`` is the project's package name."""

    name: str
    project: str
    distribution: str
    target: str
    where: Where


@dataclass(frozen=True)
class Loaded:
    """A declared plugin after stage 2: loaded (``obj``, its ``kind``) or not installed yet."""

    plugin: Plugin
    state: PluginState
    kind: Optional[str] = None
    # The plugin object is whatever the project's code defines — aisland only checks its kind's methods.
    obj: Any = None  # Any: the project's object, called by its kind's methods (_KIND_METHODS)


@dataclass
class Discovery:
    """Everything stage 1 found; ``undefined`` maps a selection no project defines to the projects offering it."""

    selections: Dict[str, Selection] = field(default_factory=dict)
    services: Dict[str, Service] = field(default_factory=dict)
    plugins: Dict[str, Plugin] = field(default_factory=dict)
    undefined: Dict[str, List[str]] = field(default_factory=dict)
    system_tools: List[SystemTool] = field(default_factory=list)
    #: The programs the projects declare as click commands (``[tool.aisland] click-commands``), each once.
    click_commands: List[str] = field(default_factory=list)
    #: Each project's MCP server, by the project's name: the script it declares (``[tool.aisland] mcp-servers``).
    mcp_servers: Dict[str, str] = field(default_factory=dict)


# --- stage 1 --------------------------------------------------------------------------------------------------------


def _read(path: Path) -> Tuple[str, pyproject_toml.Table]:
    text = path.read_text()
    try:
        return text, pyproject_toml.parse(text, path)
    except pyproject_toml.PyprojectError as exc:  # the same words, as the refusal discovery's callers catch
        raise DeclarationError(exc.message) from exc.__cause__


def _strings(value: object) -> Optional[List[str]]:
    """``value`` as a list of strings, or None when it is not one."""
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return list(value)
    return None


#: ``(project, pyproject path, text, data)`` of one project.
_ProjectTable = Tuple[str, Path, str, pyproject_toml.Table]


def _project_tables(root: Path) -> List[_ProjectTable]:
    """``(project, pyproject path, text, data)`` for every project of the workspace with a ``pyproject.toml``."""
    found = []
    for name, path, _active in workspace_folders(root):
        pyproject = root / path / "pyproject.toml"
        if pyproject.is_file():
            text, data = _read(pyproject)
            found.append((name, pyproject, text, data))
    return found


def _selections(projects: List[_ProjectTable], found: Discovery) -> None:
    defined: Dict[str, Tuple[str, Declared]] = {}
    offered: Dict[str, Dict[str, List[str]]] = {}
    for project, path, text, data in projects:
        tables = data.get("tool", {}).get("aisland", {}).get("selection", {})
        extras = set(data.get("project", {}).get("optional-dependencies", {}))
        for name, table in tables.items():
            where = Where(path, table_line(text, "tool", "aisland", "selection", name))
            if not isinstance(table, dict):
                raise DeclarationError(f"{where}: selection {name!r} is not a table")
            if name in RESERVED_SELECTION_NAMES:
                raise DeclarationError(
                    f"{where}: a selection cannot be called {name!r}: {RESERVED_SELECTION_NAMES[name]}"
                )
            unknown = [key for key in table if key not in _SELECTION_KEYS]
            if unknown:
                raise DeclarationError(
                    f"{where}: selection {name!r} has the unknown setting {unknown[0]!r} "
                    f"(a selection takes {' and '.join(_SELECTION_KEYS)})"
                )
            choices = _strings(table.get("choices", []))
            if choices is None:
                raise DeclarationError(f'{where}: selection {name!r}: choices must be a list of names, as ["a", "b"]')
            for choice in choices:
                if choice not in extras:
                    raise DeclarationError(
                        f"{where}: {project} offers {choice!r} for selection {name!r}, "
                        "but defines no extra of that name"
                    )
            offered.setdefault(name, {})[project] = choices
            if "question" in table:
                if not isinstance(table["question"], str):
                    raise DeclarationError(f'{where}: selection {name!r}: question must be text, as question = "…?"')
                if name in defined:
                    first = defined[name][1].where
                    raise DeclarationError(
                        f"selection {name!r} is defined twice: {first} and {where} both ask its question "
                        "— keep it in one project"
                    )
                defined[name] = (table["question"], Declared(project, where))
    for name, offers in offered.items():
        if name in defined:
            question, declared = defined[name]
            found.selections[name] = Selection(name, question, declared, offers)
        else:
            found.undefined[name] = list(offers)


def _manual_extras(projects: List[_ProjectTable]) -> None:
    """Check each ``[tool.aisland] manual-extras``: a list of the project's own extras, which setup installs only when
    they are named (:func:`aisland.workspace.selection.manual`)."""
    for project, path, text, data in projects:
        tool = data.get("tool", {}).get("aisland", {})
        if "manual-extras" not in tool:
            continue
        header = table_line(text, "tool", "aisland")
        where = Where(path, key_line(text, header, "manual-extras") if header else None)
        names = _strings(tool["manual-extras"])
        if names is None:
            raise DeclarationError(f'{where}: manual-extras must be a list of extras, as ["a", "b"]')
        extras = set(data.get("project", {}).get("optional-dependencies", {}))
        for name in names:
            if name not in extras:
                raise DeclarationError(
                    f"{where}: {project} marks {name!r} as installed only when named, but defines no extra of that name"
                )


def _click_commands(projects: List[_ProjectTable], found: Discovery) -> None:
    """Each ``[tool.aisland] click-commands``: scripts of the project's own ``[project.scripts]`` whose program is a
    click command, which ``aisland completion install`` gives click's completion. Declared, never guessed: whether a
    script is click cannot be read without importing its module, and click's protocol runs the program."""
    for project, path, text, data in projects:
        tool = data.get("tool", {}).get("aisland", {})
        if "click-commands" not in tool:
            continue
        header = table_line(text, "tool", "aisland")
        where = Where(path, key_line(text, header, "click-commands") if header else None)
        names = _strings(tool["click-commands"])
        if names is None:
            raise DeclarationError(f'{where}: click-commands must be a list of script names, as ["acme"]')
        scripts = data.get("project", {}).get("scripts", {})
        for name in names:
            if name not in scripts:
                raise DeclarationError(f"{where}: {project} declares no script {name!r} in [project.scripts]")
            if name not in found.click_commands:
                found.click_commands.append(name)


def _mcp_servers(projects: List[_ProjectTable], found: Discovery) -> None:
    """Each ``[tool.aisland] mcp-servers``: the one script of the project's own ``[project.scripts]`` an MCP client
    starts, which setup lists in the clients' files under the project's name. Declared, never guessed: a server's
    module may be named anything, and may reach the SDK through a framework of its own."""
    for project, path, text, data in projects:
        tool = data.get("tool", {}).get("aisland", {})
        if "mcp-servers" not in tool:
            continue
        header = table_line(text, "tool", "aisland")
        where = Where(path, key_line(text, header, "mcp-servers") if header else None)
        names = _strings(tool["mcp-servers"])
        if names is None:
            raise DeclarationError(f'{where}: mcp-servers must be a list of script names, as ["acme-mcp"]')
        scripts = data.get("project", {}).get("scripts", {})
        for name in names:
            if name not in scripts:
                raise DeclarationError(f"{where}: {project} declares no script {name!r} in [project.scripts]")
        if len(names) > 1:
            raise DeclarationError(
                f"{where}: {project} declares {len(names)} MCP servers, and an MCP client knows a project's server by "
                "the project's name: declare one"
            )
        if names:
            found.mcp_servers[project] = names[0]


def _system_tools(projects: List[_ProjectTable], found: Discovery) -> None:
    """Each project's ``[tool.aisland.sys-dependencies]``: ``brew`` and ``userspace`` lists of tool names, a userspace
    tool one aisland can download. Refused here, before anything is installed — the installer would otherwise skip a
    wrong key silently, or name an unknown tool only on Linux, in the middle of setup."""
    for project, path, text, data in projects:
        table = data.get("tool", {}).get("aisland", {}).get("sys-dependencies")
        if table is None:
            continue
        where = Where(path, table_line(text, "tool", "aisland", "sys-dependencies"))
        if not isinstance(table, dict):
            raise DeclarationError(f"{where}: sys-dependencies is not a table")
        unknown = [key for key in table if key not in TOOL_KINDS]
        if unknown:
            raise DeclarationError(f"{where}: sys-dependencies takes {' and '.join(TOOL_KINDS)}, not {unknown[0]!r}")
        for kind in TOOL_KINDS:
            if kind not in table:
                continue
            names = _strings(table[kind])
            if names is None:
                raise DeclarationError(
                    f'{where}: sys-dependencies: {kind} must be a list of names, as {kind} = ["node"]'
                )
            for name in names:
                if kind == "userspace" and name not in USERSPACE_TOOLS:
                    raise DeclarationError(
                        f"{where}: userspace tool {name!r} is none aisland can install "
                        f"(it can: {', '.join(sorted(USERSPACE_TOOLS))})"
                    )
                found.system_tools.append(SystemTool(project, cast(ToolKind, kind), name, where))


def _services(projects: List[_ProjectTable], found: Discovery) -> None:
    for project, path, text, data in projects:
        for name, table in data.get("tool", {}).get("aisland", {}).get("service", {}).items():
            where = Where(path, table_line(text, "tool", "aisland", "service", name))
            if not isinstance(table, dict):
                raise DeclarationError(f"{where}: service {name!r} is not a table")
            unknown = [key for key in table if key not in _SERVICE_KEYS]
            if unknown:
                raise DeclarationError(
                    f"{where}: service {name!r} has the unknown setting {unknown[0]!r} "
                    f"(a service takes {', '.join(_SERVICE_KEYS[:-1])} and {_SERVICE_KEYS[-1]})"
                )
            command = _strings(table.get("command"))
            if not command:
                raise DeclarationError(
                    f"{where}: service {name!r} has no command — "
                    'write it as  command = ["<program>", "<argument>", …]'
                )
            port = table.get("port")
            if port is not None and (isinstance(port, bool) or not isinstance(port, int)):
                raise DeclarationError(f"{where}: service {name!r}: port must be a number, as port = 8080")
            ready = table.get("ready")
            if ready is not None and not isinstance(ready, str):
                raise DeclarationError(f'{where}: service {name!r}: ready must be a path, as ready = "/health"')
            needs = table.get("needs", {})
            if not isinstance(needs, dict) or not all(isinstance(v, str) for v in needs.values()):
                raise DeclarationError(
                    f'{where}: service {name!r}: needs must name a choice per selection, as needs = {{ tracker = "aim" }}'
                )
            if name in found.services:
                raise DeclarationError(
                    f"service {name!r} is declared twice: {found.services[name].where} and {where} "
                    "— keep it in one project"
                )
            found.services[name] = Service(name, project, where, tuple(command), port, ready, dict(needs))


def _plugins(projects: List[_ProjectTable], found: Discovery) -> None:
    for project, path, text, data in projects:
        declared = data.get("project", {}).get("entry-points", {}).get(ENTRY_POINT_GROUP, {})
        distribution = str(data.get("project", {}).get("name") or project)
        header = table_line(text, "project", "entry-points", ENTRY_POINT_GROUP)
        for name, target in declared.items():
            where = Where(path, key_line(text, header, name) if header else None)
            if name in found.plugins:
                raise DeclarationError(
                    f"plugin {name!r} is declared twice: {found.plugins[name].where} and {where} "
                    "— keep it in one project"
                )
            found.plugins[name] = Plugin(name, project, distribution, str(target), where)


def discover(root: Path) -> Discovery:
    """Stage 1: what the projects of the workspace at ``root`` declare. Raises :class:`DeclarationError`."""
    projects = _project_tables(root)
    found = Discovery()
    _selections(projects, found)
    _manual_extras(projects)
    _click_commands(projects, found)
    _mcp_servers(projects, found)
    _services(projects, found)
    _plugins(projects, found)
    _system_tools(projects, found)
    return found


# --- stage 2 --------------------------------------------------------------------------------------------------------


def _entry_point(
    plugin: Plugin, installed: Sequence[importlib.metadata.EntryPoint]
) -> Optional[importlib.metadata.EntryPoint]:
    """The installed entry point of ``plugin``: its name, in the group, from the declaring project's distribution."""
    for entry in installed:
        if (
            entry.name == plugin.name
            and entry.dist is not None
            and canonicalize_name(entry.dist.name) == canonicalize_name(plugin.distribution)
        ):
            return entry
    return None


def _check_api(plugin: Plugin, what: str, api: object) -> None:
    """A plugin's ``aisland_api``: a whole number this aisland serves, in the words of a file's ``format`` refusal
    (:func:`aisland.toml_places.format_refusal`)."""
    shape = f"{what}: {PLUGIN_API_ATTRIBUTE} must be a whole number, as {PLUGIN_API_ATTRIBUTE} = {PLUGIN_API}"
    if not isinstance(api, int) or isinstance(api, bool) or api < 1:
        raise DeclarationError(shape)
    if api > PLUGIN_API:
        raise DeclarationError(
            f"{what} of project {plugin.project} asks for {PLUGIN_API_ATTRIBUTE} {api}, written for a newer aisland; "
            f"this one serves {PLUGIN_API_ATTRIBUTE} {PLUGIN_API}. Upgrade it: pip install --upgrade aisland"
        )


def _check(plugin: Plugin, obj: object) -> str:
    """The plugin's kind, after checking it asks for a contract this aisland serves and has the methods that kind
    needs. The version comes first: a plugin for a newer aisland may be of a kind this one does not know."""
    what = f"{plugin.where}: plugin {plugin.name!r} ({plugin.target})"
    _check_api(plugin, what, getattr(obj, PLUGIN_API_ATTRIBUTE, 1))
    kind = getattr(obj, "kind", None)
    if kind not in PLUGIN_KINDS:
        raise DeclarationError(f"{what} has kind {kind!r} (a plugin's kind is {', '.join(PLUGIN_KINDS)})")
    for method in _KIND_METHODS[kind]:
        if not callable(getattr(obj, method, None)):
            raise DeclarationError(f"{what} is a {kind} but has no {method}(ctx)")
    if kind == "service":
        _check_options(what, getattr(obj, "options", {}))
    return str(kind)


#: The options every project service already has, which a class may not declare again.
_OWN_OPTIONS = ("port", "background")


def _check_options(what: str, options: object) -> None:
    """A service class's ``options``: each option's name mapped to its help, none of aisland's own."""
    if not isinstance(options, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in options.items()):
        raise DeclarationError(
            f'{what}: options must map each option\'s name to its help, as options = {{"repo": "…"}}'
        )
    for name in options:
        if name in _OWN_OPTIONS:
            raise DeclarationError(f"{what}: option {name!r} is aisland's own")


def installed(found: Discovery) -> Dict[str, Optional[importlib.metadata.EntryPoint]]:
    """Each declared plugin's installed entry point, or None while its project is not installed — read from the
    installed distributions' metadata only, nothing imported. One scan for every plugin: each scan reads every
    distribution's metadata."""
    entries = list(importlib.metadata.entry_points(group=ENTRY_POINT_GROUP)) if found.plugins else []
    return {name: _entry_point(plugin, entries) for name, plugin in found.plugins.items()}


def load_one(plugin: Plugin, entry: Optional[importlib.metadata.EntryPoint]) -> Loaded:
    """Stage 2 for one plugin: its code imported and checked (``entry`` from :func:`installed`). A class is
    instantiated with no arguments. Raises :class:`DeclarationError`."""
    if entry is None:
        return Loaded(plugin, "not installed")
    try:
        target = entry.load()
        obj = target() if isinstance(target, type) else target
    except Exception as exc:  # the project's own code: any failure of it is reported, never aisland's crash
        raise DeclarationError(
            f"{plugin.where}: plugin {plugin.name!r} ({plugin.target}) cannot be loaded: {exc}"
        ) from exc
    return Loaded(plugin, "installed", _check(plugin, obj), obj)


def load(found: Discovery) -> Dict[str, Loaded]:
    """Stage 2: each declared plugin, loaded when its project is installed. Raises :class:`DeclarationError`.

    Only what a workspace project declares is loaded — an installed package of the same group that no project of
    this workspace declares is not a plugin of this workspace."""
    return {name: load_one(found.plugins[name], entry) for name, entry in installed(found).items()}


# --- reporting ------------------------------------------------------------------------------------------------------


def _place(declared_project: str, where: Where) -> Dict[str, object]:
    return {"project": declared_project, "file": str(where.file), "line": where.line}


def as_json(found: Discovery, loaded: Mapping[str, Loaded]) -> Dict[str, object]:
    """Everything found, as one JSON-shaped object (what ``aisland workspace show --json`` prints)."""
    return {
        "selections": {
            name: {
                "question": selection.question,
                "defined_by": _place(selection.defined_by.project, selection.defined_by.where),
                "choices": selection.choices,
            }
            for name, selection in found.selections.items()
        },
        "services": {
            name: {
                **_place(service.project, service.where),
                "command": list(service.command),
                "port": service.port,
                "ready": service.ready,
                "needs": service.needs,
            }
            for name, service in found.services.items()
        },
        "plugins": {
            name: {
                "project": plugin.project,
                "target": plugin.target,
                "state": loaded[name].state,
                "file": str(plugin.where.file),
                "line": plugin.where.line,
            }
            for name, plugin in found.plugins.items()
        },
        "undefined": found.undefined,
        "system_tools": [
            {
                "project": tool.project,
                "kind": tool.kind,
                "name": tool.name,
                "file": str(tool.where.file),
                "line": tool.where.line,
            }
            for tool in found.system_tools
        ],
    }


def report_lines(found: Discovery, loaded: Mapping[str, Loaded]) -> List[str]:
    """What ``aisland workspace show`` prints: one aligned row per declaration."""
    rows: List[Tuple[str, str, str, str]] = []
    for name, selection in found.selections.items():
        offered = ", ".join(f"{', '.join(choices)} ({project})" for project, choices in selection.choices.items())
        rows.append(("selection", name, selection.defined_by.project, f"choices: {offered}"))
    for name, service in found.services.items():
        rows.append(("service", name, service.project, f"port {service.port}" if service.port else "no port"))
    for name, plugin in found.plugins.items():
        state = loaded[name]
        detail = f"{plugin.target} — {state.kind}" if state.state == "installed" else f"{plugin.target} — not installed"
        rows.append(("plugin", name, plugin.project, detail))
    for tool in found.system_tools:
        rows.append(("tool", tool.name, tool.project, tool.kind))
    if not rows:
        lines = ["Declared by the projects: nothing"]
    else:
        widths = [max(len(row[column]) for row in rows) for column in range(3)]
        lines = ["Declared by the projects:"] + [
            "  " + "  ".join(cell.ljust(width) for cell, width in zip(row[:3], widths)) + "  " + row[3] for row in rows
        ]
    for name, projects in found.undefined.items():
        lines.append(f"Choices for a selection no project defines: {name} ({', '.join(projects)})")
    return lines
