# What setup installs and generates: dependency cycles together, files rewritten from discovery

[setup-files]

## Context

`aisland setup` installs every project editable and writes the files the editor, the type checker, uv and the AI
clients read. Two projects of a workspace can require each other (one through its `dev` extra), so installing either
alone fails, and every dependent then failed too, burying the first error. Each generated file sits beside files a
person owns.

## Decision

- Installs go by dependency-first groups, a cycle being one group; the dependents of a failure are skipped and named.
- A generated file is rewritten from discovery on every setup, is never committed, and leaves a person's entries alone.
- A project's MCP server is declared, never guessed; aisland's own server runs the command a person would run.

## Consequences

- **One graph.** `projects.install_groups` returns dependency-first strongly-connected components over
  `projects.internal_dependencies`, each requirement read by `projects.requirement_name` (packaging's PEP 508 parse,
  PEP 503 names through `canonicalize_name`; only the standard-library-only `wheels/unzip.py` keeps a regex of its
  own). `_run_installs` runs one `uv pip install -e A -e B` per group, skips and names a project whose dependency
  failed, and prints one failed/skipped summary. `dependency_order` (the SwiftBar menu's order) is the groups
  flattened, and `apply_selection` installs the same groups. Rejected: a per-project loop, an edit of the extras to
  hide the cycle, a string split of a requirement, a second graph (`tests/test_install_groups.py`,
  `tests/test_selection.py::test_two_projects_requiring_each_other_are_installed_together`).
- Setup re-applies each managed project's effective source, `ref` included, so a checkout switched by hand goes back;
  a branch is kept with `aisland workspace configure source set <p> local --branch <branch> --machine-only`.
- An internal dependency spec must accept the sibling's declared version, extras included; a bare name makes no claim
  (`tests/test_workspace_dependency_specs.py::test_the_real_workspace_has_no_unsatisfiable_internal_specs`).
- **Generated, git-ignored, rewritten from discovery** (never a hand list): root and per-project `pyrightconfig.json`,
  `project.bashrc`, `.gemini/settings.json`, `.mcp.json`, root `uv.toml`, `<workspace>.code-workspace`,
  `.project.bashrc.completion`. A project's own ignores (`pyrightconfig.json`, the editable install's
  `**/*.egg-info/`) go into its `.git/info/exclude`, never a `.gitignore`, so setup leaves every project's
  `git status` as it was (`git_exclude.py`, `tests/test_setup_leaves_projects_clean.py`, `tests/test_pyrightconfig.py`).
- **The root `pyrightconfig.json` excludes every project inside the workspace**: the workspace file opens each as a
  folder of its own, and the root reading them too ran Pylance out of memory. Imports still resolve through
  `extraPaths` (never committed); a project outside the workspace (`../x`) is not excluded.
- **MCP client files** keep absolute venv paths (clients launch from any cwd). A project's server is the one script it
  names in `[tool.aisland] mcp-servers` (`discovery._mcp_servers` refuses a name that is no script, a value that is no
  list and two servers in one project, naming the line). Rejected: guessing from a module's name or text — a
  class-name check went stale with the SDK 2.x rename, and a `<pkg>.server:main` check missed every server built on a
  framework. Only aisland's own entries are replaced: the names it last wrote (`aisland.mcp.claude|gemini` in this
  machine's git config) and any started through the shell init (`tests/test_mcp_config.py`).
- **aisland-mcp** (record 0003; services: 0065; limits: 0080): `mcp>=2.0,<3`, an extra, never a base dependency — it
  drops the SDK's resources and prompts handlers through a private attribute, checked first so a release that renames
  it is refused in words (`server.UNSUPPORTED_SDK`). A service or tunnel tool runs the `aisland` command with stdin
  empty: the server's stdin is the client's JSON-RPC stream. An anticipated refusal (`ToolRefusal`, aisland's own
  `click.ClickException`) is raised as the SDK's `ToolError` (`_refusals_reach_the_client`); any other exception
  reaches the client as `Error executing tool <name>` alone (`tests/test_server.py`,
  `tests/test_packaging.py::test_the_mcp_sdk_is_held_below_its_next_major_version`).
- Root `mypy.ini` is committed; setup only appends missing projects to `mypy_path` (`tests/test_mypy_path_sync.py`).
- **Root `uv.toml`** = `_ROOT_UV_BASE` + each activated project's `uv.toml`. The base drops `opencv-python` and keeps
  `opencv-python-headless>=4.12,<5` in every workspace (user ruling: no project names opencv itself, so a condition on
  a declaration would switch it off; the cost, no `cv2.imshow`, is on `docs/workspace.md`); `lightning` is dropped
  only where a project names `pytorch-lightning` (`_CONDITIONAL_OVERRIDES`). A private index lives only in its
  project's `uv.toml` (`tests/test_uv_activation.py`).
- The workspace file's header (`_CODE_WORKSPACE_HEADER`) says what to do when Pylance crashes (put
  `"python.analysis.nodeExecutable": "auto"` in the user settings). The template never holds it: Pylance declares it
  `"scope": "machine"`, which VS Code ignores in a workspace file.
- The log folder is loggair's answer, asked out of process (`python -P -m loggair --json`, `.env` over the
  environment): never a path typed into aisland, never an import of loggair.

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
