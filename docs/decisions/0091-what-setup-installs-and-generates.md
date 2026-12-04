# What setup installs and generates: dependency cycles together, files rewritten from discovery

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [setup-files]

## Context

`aisland setup` installs every project editable and writes the files the editor, the type checker, uv and the AI
clients read. Two projects of a workspace can require each other, and each generated file sits beside files a person
owns.

## Decision

- Installs go by dependency-first groups, a cycle being one group; the dependents of a failure are skipped and named.
- A generated file is rewritten from discovery on every setup, is never committed, and leaves a person's entries alone.
- A project's MCP server is declared, never guessed; aisland's own server runs the command a person would run.

## Consequences

- `aisland setup` re-applies each managed project's effective source, `ref` included, so a checkout switched by hand
  goes back. Keep a branch with `aisland workspace configure source set <p> local --branch <branch> --machine-only`;
  after a branch switch run `uv pip install -e ./<p> --no-deps`.
- An internal dependency spec must accept the sibling's declared version, extras included; a bare name makes no claim.
  Bumping a version means every sibling spec must still accept it
  (`tests/test_workspace_dependency_specs.py::test_the_real_workspace_has_no_unsatisfiable_internal_specs`).
- **`aisland setup` installs a dependency CYCLE in one `uv pip install` and skips the dependents of a failure**
  (`projects.install_groups` / `_run_installs`; the edges are `projects.internal_dependencies`, each requirement read
  by `projects.requirement_name` — packaging's PEP 508 parse, PEP 503 names (`packaging.utils.canonicalize_name`, never
  a regex of aisland's own; only the stdlib-only `wheels/unzip.py` keeps one) — and `dependency_order`, the SwiftBar
  menu's order among them, is the groups flattened: never a string split of a requirement, never a second graph): two projects can require each other (one through its `dev` extra), so
  installing either alone fails — and every dependent then failed too, burying the first error. `install_groups`
  returns dependency-first strongly-connected components (a cycle is ONE group); `_run_installs` runs one `uv pip
  install -e A -e B` per group, SKIPS (and names) a project whose dependency failed, and prints one failed/skipped
  summary. Don't revert to a per-project loop or edit the extras to hide the cycle; `apply_selection` (`configure
  <selection> set`) installs the same groups, every group with a member offering the selection
  (`tests/test_install_groups.py`, `tests/test_selection.py::test_two_projects_requiring_each_other_are_installed_together`).
- Generated, gitignored, rewritten from discovery (never a hand list): root and per-project `pyrightconfig.json`
  (relative paths; kept out of git with the editable install's `**/*.egg-info/` through the project's own
  `.git/info/exclude`, never a `.gitignore` — setup leaves every project's `git status` as it was, `git_exclude.py`,
  `tests/test_setup_leaves_projects_clean.py`), `project.bashrc`, `.gemini/settings.json`, `.mcp.json`, root `uv.toml`,
  `<workspace>.code-workspace`, and `.project.bashrc.completion`. Never commit editor `extraPaths`
  (`tests/test_pyrightconfig.py`, `tests/test_mcp_config.py`).
  - **The root `pyrightconfig.json` excludes every project inside the workspace** (the workspace file opens each as a
    folder of its own; the root reading them too ran Pylance out of memory). Imports still resolve through
    `extraPaths`; a project outside the workspace (`../x`) is not excluded; a project's own file excludes none
    (`tests/test_pyrightconfig.py::TestWritePyrightConfig::test_the_root_excludes_every_project_inside_it`).
- `.gemini/settings.json` and `.mcp.json` keep ABSOLUTE venv paths (clients launch from any cwd). **A project's MCP
  server is DECLARED** — the one script it names in `[tool.aisland] mcp-servers`, read by discovery
  (`discovery._mcp_servers`: a name that is no script of the project, a value that is no list of names and two
  servers in one project are refused naming the line), listed under the project's name — never guessed from a
  module's name or text: a class-name check went stale with the SDK 2.x rename, and the `<pkg>.server:main` naming
  `mcp.server` check that replaced it missed every server built on a framework that imports the SDK for it
  (`tests/test_discovery.py`, `tests/test_mcp_config.py::TestDiscovery`). **Only aisland's own servers are
  replaced:** the names it last wrote into that file (`aisland.mcp.claude` / `aisland.mcp.gemini` in this machine's
  git config) and any entry started through the shell init; every other server is a person's and kept
  (`tests/test_mcp_config.py::TestTheTwoClientFiles`).
- **A service tool runs `aisland services <verb> <name>`, never the `aisland <name>` shortcut** (a project's service
  named like an aisland command has none), and the server imports no part of `aisland.cli`
  (`tests/test_server.py::test_a_service_named_like_an_aisland_command_is_still_the_service`).
- **aisland's MCP server is aisland's own, never a project's.** [mcp-server] `aisland-mcp` (`server.py`, the `[mcp]`
  extra — never a base dependency; `mcp>=2.0,<3`, since it drops the SDK's resources and prompts handlers through a
  private attribute, checked first so a release that renames it is refused in words, `server.UNSUPPORTED_SDK`)
  serves a CHOSEN set of tools, pinned by `tests/test_server.py::test_the_tools_are_the_agreed_set`:
  reading tools (`read_only_hint=True`), the changing ones that destroy nothing (`_CHANGING`: the editor's,
  `service_start`, `tunnel_start`) and the ones that end something running, marked `destructive_hint=True`
  (`_STOPPING`: `service_stop`, `service_restart`, `tunnel_stop` — stopping `docker` stops every container). A tool
  never takes an argument that installs or runs unchecked code (`tunnel start --cli` stays a command);
  `service_start|stop|restart` take
  ANY service of the workspace [mcp-services] (`name` is a string in the schema, checked when the tool runs against
  `registry.entries`; `--background` only where the entry takes it). Never a tool for what prompts, runs for minutes or
  deletes (`setup`, `clean`, `backups prune`, `* reset`, `jenkins init`, `source set`), and never every click command
  generated as tools. A tool returns ONE JSON object — the data its command prints with `--json`, from the same
  function; a service or tunnel tool runs the `aisland` command itself (`_run_aisland`: this interpreter, `-P`, the
  workspace root, stdin EMPTY — the server's is the client's JSON-RPC stream; in a session of its own, so past its
  limit — `SERVICE_TIMEOUT`, or the service's own `START_SECONDS` when longer, twice that for a restart — its whole
  process group is ended, never only the command). An anticipated refusal (a `ToolRefusal`, aisland's own `click.ClickException`) is raised as the SDK's
  `ToolError` (`_refusals_reach_the_client`): from mcp 2.1 any other exception reaches the client as `Error executing
  tool <name>` alone. Not a copy of another project's server subclass: a plain `MCPServer` with the
  resources/prompts handlers dropped (`tests/test_server.py`, `tests/test_server_tunnel.py`,
  `tests/test_packaging.py::test_the_mcp_sdk_is_held_below_its_next_major_version`).
- Root `mypy.ini` is committed; setup only APPENDS missing projects to `mypy_path` and never removes one. Never make it
  generated (`tests/test_mypy_path_sync.py`).
- Root `uv.toml` = `_ROOT_UV_BASE` (drops `opencv-python`, keeps `opencv-python-headless>=4.12,<5`, in EVERY workspace;
  `lightning` is dropped only where a project names `pytorch-lightning`, `_CONDITIONAL_OVERRIDES`) + each ACTIVATED
  project's `uv.toml`. The opencv pair stays unconditional (kept by the user): no project names opencv itself, so a
  condition on a project's declaration would switch it off; the cost, no `cv2.imshow`, is on `docs/workspace.md`. A
  private index lives only in its project's `uv.toml`; never commit the root file or put an index in the base
  (`tests/test_uv_activation.py`).
- The header (`_CODE_WORKSPACE_HEADER`) says what to do when Pylance crashes (put `"python.analysis.nodeExecutable":
  "auto"` in the USER settings, reload the window). Never write that setting into the template: Pylance declares it
  `"scope": "machine"`, which VS Code ignores in a workspace file; the header is the file's one place for a comment.
- The log folder is loggair's answer, asked out of process (`python -P -m loggair --json`, from the root, `.env` over
  the environment): never a path typed into aisland, never an import of loggair.

## Example

```toml
# models/pyproject.toml
[tool.aisland]
mcp-servers = ["models-mcp"]   # a script of this project: setup lists it in .mcp.json and .gemini/settings.json
```

## What you may change

Which files are generated, with their test. Not: a per-project install loop, an edit of a project's extras to hide a
cycle, a generated file committed, a client entry of a person's replaced, or an MCP tool for what prompts, runs for
minutes or deletes.

---

[The architecture and every decision](../architecture.md#the-decisions)
