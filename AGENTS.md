# Aisland Mandates

Rules only. The reasons, measurements and mechanism detail are in the decision records under
[`docs/decisions/`](docs/decisions/), which [`docs/architecture.md`](docs/architecture.md) maps and indexes: a `[tag]`
or a four-digit number below names a record ("Architecture decisions" resolves each tag). Usage is in the
[README](README.md) and its pages under `docs/`, open work in [`TASKS.md`](TASKS.md). The rules every aisland workspace
shares — "aisland rules", [`aisland/harness/AGENTS.md`](aisland/harness/AGENTS.md) — are not repeated here. A `tests/…`
path is the pin that holds a rule; a bare `::name` is in the test file its section names.

## What it is

The workspace's dev-infrastructure tool: one package, `aisland`, working on a workspace of projects that share one
`.venv`. Entry points: `aisland` (`aisland.cli:main`, click), `aisland-mcp` (`aisland.server:main`, the `[mcp]` extra)
and the pytest plugin `aisland_test_stats` (`aisland.pytest_stats`, entry point `pytest11`). Base dependencies: click,
jinja2, markupsafe, pyyaml, packaging, tomlkit; extras `connect` (msgpack), `mcp`, `prune` (git-filter-repo), `dev`.
Python >= 3.12, macOS and Linux only (no code branches on Windows).

## Structure

| area | modules |
|---|---|
| Front doors | `cli/` (`_base`: `main`, `Command`, `Group`, `_WorkspaceGroup`; one module per group: `workspace` with `configure`, `editor`, `worktree`; `toplevel`, `snapshot` with `run`, `files`, `parity`, `wheels`, `services`, `tunnel`), `server.py` (`aisland-mcp`) |
| The workspace and its file | `workspace/` (`model`, `file`, `check`, `local`, `root_project`, `projects`, `gitmodules`, `clones`, `discovery`, `github`, `rust`), `locations.py`, `paths.py`, `pyproject.py`, `toml_places.py` |
| What a project or machine chooses | `workspace/` (`activation`, `selection`, `sources` + `source_apply`, `mirrors` + `prune_record`, `tracking`, `recording`), `machine_config.py` |
| Setting a machine up | `setup/` (`manager` the driver; steps `provision`, `installers`, `renamed`, `bashrc`, `uv_config`, `editor_files`, `mcp_config`, `env_example`, `completion`, `playwright_browser`, `git_settings`, `harness`, `claude_hooks`; `init`, `configure`, `source_commands`, `worktrees`), `git/*.sh`, `harness/`, `setup.sh` and `project.bashrc` (project root), `userspace_tools.py`, `venv.py`, `editor.py` |
| Services | `services/` (`base`, `registry`, `plugin`, `declared`, `supervisor`, `jenkins`, `jenkins_checkout`, `jenkins_jobs`, `jenkins_settings`, `jenkins_java`, `docker`, `swiftbar`, `nightly`), `envfile.py`, `plugins.py` (the typed contract a project may name) |
| CI and tests | `ci/` (`ci_scaffold`, `ci_templates`, `jenkins_job_config`, `quality`, `stats_report`), `templates/`, `pytest_stats.py` |
| Wheels | `wheels/` (`build` the run; `projects`, `published`, `export`, `report`, `files`, `check`, `bundle`, `extra`, `agents`, `scrub`, `prune` + `filter_repo`, `install`, `unzip`) |
| A remote machine | `tunnel/` (`host`, `state`, `binary`, `store`, `connect`, `shell`) |
| Diagnosis and housekeeping | `doctor.py`, `file_status.py` (symlinks, hard links, APFS clones), `parity.py` (a Rust port against its Python), `clean.py`, `convert.py`, `committed.py` (the workspace at its last commits), `snapshots.py` (the code frozen in a copy of the venv), `backups.py`, `probe.py`, `git_exclude.py`, `notebook_utils.py`, `css_colors.py` |
| Shared plumbing | `gitcmd.py`, `downloads.py`, `pypi.py`, `errors.py`, `failures.py`, `console.py`, `atomic.py` |

Docs pages (`docs/<topic>.md`): `workspace`, `sources`, `selections`, `git`, `worktrees`, `snapshots`, `harness`, `services`,
`jenkins`, `ci`, `tests`, `doctor`, `files`, `parity`, `clean`, `wheels`, `tunnel`, `editor`, `mcp`, `completion`, `notebooks`,
`commands` (rendered from the click tree), `stability` (what a release keeps), `architecture` (the map and the index).

## Architecture decisions

Each number is a file `docs/decisions/<number>-….md`, indexed by title in `docs/architecture.md` → "The decisions".

- **Where aisland finds things:** 0027, 0076 [wheel-mode] · 0028 [folders-as-submodules] · 0030 [aliases] · 0042 (name)
- **The workspace file and its layers:** 0034 [workspace-file] · 0067 [workspace-format] · 0035, 0001 [sources] ·
  0045 [github-owner] · 0038 (active) · 0039 [frameworks] [config] · 0040, 0046 (manual extras) · 0036 (local root,
  tracking) · 0037 (clones) · 0058 (failed init) · 0083 [root-project] · 0084 [worktrees] ·
  0100 [snapshots]
- **What a project declares:** 0033 [declarations] · 0043 (system tools) · 0044 (services) · 0054 (click CLIs) ·
  0050 [env-example] · 0011 [playwright]
- **Setup and generated files:** 0066 [manager-split] · 0091 [setup-files] · 0082 [renamed-installs] ·
  0002, 0085 [folders] · 0004 [editor] · 0041 (find-links) · 0029 [harness] · 0075 [harness-sets]
- **MCP, completion, tunnel:** 0003 [mcp-server] · 0065 [mcp-services] · 0031 (server environment) ·
  0005, 0006, 0007 [completion] · 0032 [tunnel-terminal] · 0088 [tunnel-process] · 0098 [utf8-mode]
- **Services:** 0090 [supervisor] · 0052 [on-demand-tools] · 0053, 0063 [lazy-plugins] · 0009 [containers] ·
  0064 [linux-docker] · 0018 (Jenkins' Java) · 0056 (Jenkins' port) · 0057 (`.env`) · 0069 [jenkins-job-templates] ·
  0099 [local-commits]
- **CI, tests, doctor:** 0068 [ci-templates] · 0010 [closure] · 0012 [local-pipeline] · 0013 [stage-limits] ·
  0060 (off GitHub) · 0072 [node-tests] · 0085 (Rust) · 0093 [ci-harness-detail] · 0015 [test-stats] ·
  0047 [test-stats-switch] · 0061 [test-stats-workspace] · 0059 (parallel run) · 0014 [doctor] · 0092 [doctor-checks] ·
  0096 (file status) · 0097 [parity]
- **Git:** 0016, 0017 [pull-all] · 0024 [mirror] · 0095 [mirror-two-way] · 0079 [mirror-after-prune] · 0073 (network guard)
- **Wheels:** 0019–0023, 0025, 0026 [wheels] · 0048 [wheels-prune] · 0049 [wheels-off-github] ·
  0094 [wheels-completion-aliases] · 0101 [wheels-agent-skills]
- **Housekeeping and the shape of the code:** 0008 [clean] · 0051 [failures] · 0062 [errors-root] · 0071 [debug-log] ·
  0074 (warnings) · 0077 [module-split] · 0078 (imports, types) · 0070 [file-readers] · 0079 [toml-writer] ·
  0086 [gateways] · 0087 [test-isolation] · 0089 [release] · 0080, 0081 [deinit-keeps-ignored] (review fixes) ·
  0055 (docs)

## Rules

### Shape of the code

- **Layers are import-linter contracts** (`[tool.importlinter]` in `pyproject.toml`): `cli | server` > `doctor | clean |
  convert | snapshots` > `backups | services` > `committed` > `ci` > `wheels` > `setup` > `workspace | tunnel`; every other top-level module is a
  leaf that imports no layer. A new top-level module joins one of the two lists; a piece a lower layer needs moves
  down, a caller moves up; a contract never changes to let an import through (`tests/test_imports.py`).
- **Imports sit at the top; no function imports aisland**; a cycle is broken by moving the shared piece down
  (`toml_places.py`). Only a standalone script's optional library stays lazy (0078; `tests/test_imports.py`).
- **Standard library only:** `atomic`, `locations`, `plugins`, `pytest_stats`, `tunnel/shell.py`, `wheels/install.py`,
  `wheels/unzip.py`; the last three and `harness/` import nothing of aisland — they run where it is not installed.
- **A command goes into its group's module, a new group into its own** [module-split]; groups and commands are built
  with `cls=Group` / `cls=Command` (`cli._base`, never `click.Group`), or they lose the empty-word completion
  (`tests/test_cli_option_completion.py`).
- **A setup step is a module of its own under `setup/`**, never code back in `manager.py` [manager-split]; the wheels
  run is a driver over phases (`wheels.build.vendor_wheels`), every refusal before the first build. A name another
  module uses is public (no `_`).
- **Types:** the package is held to `mypy --strict` apart from `no_implicit_reexport` (root `mypy.ini`); a container
  names what it holds; a shape read by key is a `TypedDict`; `Any` only with `# Any: <why>`; no `# type: ignore` to
  make a type fit (0078).
- **State folders are functions** (`paths.state_dir()`, `data_dir()`, `bin_dir()`, `tools_dir()`), never a constant
  fixed at import (`tests/test_locations.py`).

### Gateways [gateways]

One module touches each outside thing; a new call goes through it, a module's own wrapper only adds to it.

- **git:** `gitcmd.git` / `read` / `remote_url` / `fetch`, never a bare `subprocess.run(["git", …])` (the exceptions and
  their reasons: 0086). A call that reaches a remote uses `network=True` or `gitcmd.network_options()` +
  `network_env()`: no credential prompt, given up when the remote stops sending, never by an overall limit (0073). A
  url, ref or path read from a file reaches git after `--` (`tests/test_gitcmd.py`,
  `tests/test_harness_sets.py::test_a_url_that_looks_like_an_option_is_read_as_a_repository`).
- **A project's `pyproject.toml` is read through `pyproject.py`, `.gitmodules` through `workspace/gitmodules.py`**
  [file-readers]; a new reader adds a view, never a second `tomllib.load` or `--get-regexp`. Exempt: the
  standard-library-only modules, `harness/`, `aisland/__init__.py` (`tests/test_pyproject.py`,
  `tests/test_gitmodules.py`).
- **TOML aisland writes is written by tomlkit**, edited in place, never a hand-rolled serializer [toml-writer]
  (`tests/test_workspace_file.py`, `tests/test_wheels_extra.py`, `tests/test_uv_activation.py`).
- **This machine's settings go through `machine_config`**, never a bare `git config --local`; with a root project they
  live in the root project's `.git/config` (`tests/test_machine_config.py`).
- **A state file is written through `atomic.write_text`**; a new `.env` is `atomic.PRIVATE` (`tests/test_atomic.py`).
- **`.env` has ONE reader, `envfile.read`** — what bash's `set -a; source .env` exports — and one writer,
  `envfile.write` (0057; `tests/test_workspace_env.py`).
- **A status probe goes through `probe.py`** (given up past `probe.PROBE_SECONDS`); **a download through
  `downloads.download`**, a pinned one checked with `downloads.sha256` (`tests/test_docker_service.py`,
  `tests/test_downloads.py`).
- **The venv's path has one spelling**, `venv.venv_dir(root)` / `venv_bin(root)`.
- **Library code speaks through `console.py`**; only `aisland/cli/` and `console.py` call click's
  `echo`/`confirm`/`prompt`. In an MCP tool call a question raises `NoOneToAsk`, never a guessed answer
  (`tests/test_console.py`, read from the syntax tree by `tests/code_rules.py`).

### Errors and output

- **A command that prints an `Error:` line exits 1** [failures]: a failure that ends the command is raised, one it
  goes on past is `failures.report`-ed; never `click.echo("Error…")` and return (`tests/test_errors_exit_one.py`).
- **A warning goes to stderr through `failures.warn`** and fails nothing; stdout stays what a script reads
  (`tests/test_configure.py::test_a_warning_goes_to_stderr_and_leaves_the_json_whole`).
- **One exception root** [errors-root]: library code raises `AislandError` (a class of aisland's derives from it and
  the builtin it stands for), never `click.ClickException` or `SystemExit`. An `except` names what can fail, never
  `Exception` — except around a project's own code, a completion callback (`errors.quiet_completion`), the pytest
  plugin's hooks and a doctor check (`doctor._guarded`) (`tests/test_errors_exit_one.py`).
- **A diagnostic is `logging.getLogger(__name__).debug(...)`**, shown by `aisland --debug`; results, progress,
  questions and anything a script or test parses stay `console.echo` [debug-log] (`tests/test_debug_log.py`).

### Workspace root and the workspace file

- **Never read the cwd or `AISLAND_WORKSPACE` in checkout mode, never find a path with `parents[N]`:** ask
  `locations` [wheel-mode]. A checkout is one only where a workspace lists it (`tests/test_locations.py`,
  `tests/test_workspace_root.py`).
- **Importing never raises;** outside a workspace `_WorkspaceGroup.parse_args` refuses every command not in
  `_WORKSPACE_FREE` before anything is written; `completion` stays out of that set (`tests/test_packaging.py`).
- **One test says what a project folder is** (`locations.project_folders`); a link to a folder inside the workspace is
  a short name, never a project (`locations.is_alias`) [aliases]; "the workspace's projects" is
  `projects.workspace_folders` [folders-as-submodules], never `submodule_active_map`
  (`tests/test_symlinked_folders.py`, `tests/test_folder_workspace.py`).
- **A reader needing two facts of a project asks `workspace.model.Workspace`**, a snapshot: never kept across a step
  that writes `workspace.toml` or adds a submodule (`tests/test_workspace_model.py`).
- **`workspace.toml` holds every committed setting** [workspace-file] [config]: no `config.toml`, no `aisland config`.
  Setup keeps it current (`workspace.file.refresh`); every refusal is a `FileError` naming `file:line`; a `--from`
  file is read before anything is written (`tests/test_workspace_file.py`).
- **A new setting adds its key to `workspace.check`** [workspace-format], and a new `[workspace]` key or built-in
  plugin joins `discovery.RESERVED_SELECTION_NAMES`, in the same change (`tests/test_workspace_check.py`,
  `tests/test_selection.py`). The workspace's name has one reader, `projects.get_workspace_name` (0042).
- **`init`:** a folder it made or found empty is removed when it fails half way, one that held files never (0058); a
  starting file is written over only when `--rewrite <file>` names it; an existing repository is set up in place,
  `--from` and `--local` refused there (`tests/test_workspace_init.py`).
- **Local root, tracking, clones** (0036, 0037): a local root commits only `.gitmodules` and the projects' paths;
  `track` alone changes nothing; an `ignore` value aisland does not write is the user's; an untracked project is
  switched to its branch, never `-f` (`tests/test_local_workspace.py`, `tests/test_tracking.py`).
- **Root project** [root-project]: `locations.rooted` is the ONE test every step asks. Never a root repository
  recording commits beside a root project, a clone's origin written over the file's url, or an off project's clone
  emptied; the root project is never installed (`tests/test_root_project.py`).
- **`aisland workspace convert`** refuses before anything moves and moves the old root into the backup store, never
  deletes it (`tests/test_workspace_convert.py`).
- **Worktrees** [worktrees]: never a worktree folder inside a repository, a removal that drops uncommitted work or a
  branch with commits, or a hook entry of the person's changed; `create` prints the folder as its one stdout line,
  `env --hook` prints nothing (`tests/test_worktrees.py`).
- **Snapshots** [snapshots]: never change one after `create`, start a program that is not the snapshot's, show a word
  of what `ps` says (an environment holds secrets), or remove one a program runs from; no project but aisland's own
  checkout stays editable in it (`tests/test_snapshots.py`).

### Choices: active, sources, selections, mirrors

- **Every plugin of `aisland workspace configure` is one set of keys in two layers**: committed in `workspace.toml`,
  this machine's in git config, which wins (0035). There is no `aisland source`, `aisland reconcile` or
  `--activate`/`--deactivate` (`tests/test_configure.py`).
- **`active`** (0038): a project whose table has `active` is optional, the value its default; a deinit is never `-f`;
  `setup_git.sh` writes no activation key (`tests/test_activation.py`).
- **Sources** [sources]: branch on `REF_KINDS` / `DETACHED_KINDS`, never on a kind's name; a failed or interrupted
  `set` puts `workspace.toml` back byte for byte; an override never reaches a tracked file; no CI file reads a source.
  Before a deinit a `pypi` release must name the owner of the project's remote [github-owner]; unreachable = warn.
  Never force `git switch` / `submodule deinit`: report the remedy for the actual blocker (`tests/test_sources.py`).
- **A folder is never emptied over its git-ignored files** [deinit-keeps-ignored]: every deinit first lists
  `projects.ignored_content` and refuses on anything setup does not make again (`tests/test_activation.py`).
- **aisland names no selection but its own `extras`** [frameworks]: the others are discovered. Unset ≠ empty; `set`
  takes the WHOLE list; CI reads the committed layer only; a choice is an extra of its project; a `manual-extras` name
  installs only when named (0040). Never fake an extra for a framework a project needs outright
  (`tests/test_selection.py`).
- **Mirrors** [mirror]: by default push-only, fast-forward-only, each branch at the PRIMARY's commit; never force,
  delete or overwrite a tag; the one exception is a ref `aisland wheels prune` rewrote, leased [mirror-after-prune].
  A `two-way` mirror [mirror-two-way] also carries the mirror's branches and tags to the primary and merges a branch
  both hosts moved only from the commits (`git merge-tree`, never the checkout), refusing a conflict; the primary is
  pushed first and atomically, the mirror not at all when it refuses; pre-prune history never reaches the primary.
  Only a remote marked `remote.mirror.aislandManaged` is changed; the listing contacts no remote. `/push-all` and
  `/ship` call `aisland workspace mirror sync` last, `/pull-all` calls `… sync --two-way` first: change its exit
  status or wording with them (`tests/test_mirrors.py`).

### What the projects declare [declarations]

- **A project never imports aisland** (beyond `aisland.plugins` under `TYPE_CHECKING`): `discovery.discover` reads each
  `pyproject.toml`, `load` only the declared entry points; a plugin is any object with a `kind` and that kind's
  methods. Every refusal is a `DeclarationError` naming the file and the table's line (`tests/test_discovery.py`).
- **A new plugin kind joins `PluginKind` and `_KIND_METHODS` together**; raise `plugins.PLUGIN_API` only when a release
  changes what a plugin gets or must have, with `docs/stability.md` and the CHANGELOG.
- **A declaration a project already makes is the opt-in** — never an aisland knob; its MCP server, click CLIs, system
  tools and services are declared in `[tool.aisland]`, never guessed from a name or a text (0043, 0044, 0054).

### Setup, bootstrap and generated files

- **`setup.sh`** [release]: `WORKSPACE_PYTHON` is matched exactly; a missing interpreter comes from `uv python
  install`, a missing uv from its pinned, digest-checked archive, never `curl … | sh`; POSIX syntax above the re-exec
  guard; it names no workspace or project (`tests/test_setup_sh.py`). `project.bashrc` sets `PROJECT_ROOT` from its
  own place, sources `.env` under `set -a` and runs under bash 3.2 (`tests/test_project_bashrc.py`).
- **Every Python process of the workspace runs in UTF-8 mode** [utf8-mode]: every environment aisland gives Python —
  `project.bashrc`, the `SessionStart` hook's lines, a service's process, the gates, the CI files — holds
  `venv.PYTHON_ENV` unless it sets the variable already; a new place that starts Python or writes its environment
  takes it from there
  (`tests/test_project_bashrc.py`, `tests/test_worktrees.py`, `tests/test_declared_services.py`,
  `tests/test_quality.py`, `tests/test_jenkins_scaffold.py`).
- **Setup installs a dependency cycle in ONE `uv pip install`** and skips, naming, the dependents of a failure
  (`projects.install_groups`); never a per-project loop or a second dependency graph [setup-files]
  (`tests/test_install_groups.py`).
- **A renamed project's old distribution is uninstalled BEFORE its new one**, never one from outside the workspace
  [renamed-installs]; `aisland.__version__` is never typed into `__init__.py`
  (`tests/test_renamed_project_install.py`, `tests/test_version.py`).
- **An internal dependency spec accepts the sibling's declared version**
  (`tests/test_workspace_dependency_specs.py`).
- **Generated, git-ignored, rewritten from discovery:** `pyrightconfig.json` (root and per project), `project.bashrc`,
  `.gemini/settings.json`, `.mcp.json`, root `uv.toml`, `<workspace>.code-workspace`, `.project.bashrc.completion`,
  the workspace's `env.complete` / `env.example`. Setup leaves every project's `git status` as it was: its ignores go
  into `.git/info/exclude`, never a tracked `.gitignore` (`tests/test_setup_leaves_projects_clean.py`,
  `tests/test_pyrightconfig.py`). Root `mypy.ini` is committed; setup only appends (`tests/test_mypy_path_sync.py`).
- **Root `uv.toml`** = `uv_config._ROOT_UV_BASE` + each activated project's `uv.toml` + its `wheels/` as find-links; a
  private index lives only in its project's file (0041; `tests/test_uv_activation.py`).
- **`<workspace>.code-workspace`** has one writer, `editor_files.write_code_workspace`; shared settings change in
  `aisland/code-workspace.json`; this machine's theme and colours live in git config only [folders] [editor]; never a
  `"scope": "machine"` setting in the template (`tests/test_code_workspace.py`, `tests/test_editor.py`).
- **The example environment** [env-example]: project files hold comments only; nothing edits an existing `.env`; never
  write a project's `env.example` for the user (`tests/test_workspace_env_example.py`).
- **Tools** (0043) [on-demand-tools]: setup installs the projects' declarations only; aisland's own
  (`provision.AISLAND_TOOLS`) come when a feature first needs one, after `provision.ask_to_install` — a script, CI or
  MCP call never installs software, and `setup -y` asks nothing (`tests/test_installs_on_demand.py`,
  `tests/test_workspace_provision.py`).
- **A userspace tool, the Jenkins WAR and its plugin manager are pinned by version AND sha256**, bumped together,
  checked before unpacking, moved into place whole (`tests/test_provision.py`, `tests/test_jenkins_war.py`).

### MCP [mcp-server]

- **`aisland-mcp` serves a CHOSEN set of tools** (`tests/test_server.py::test_the_tools_are_the_agreed_set`): never one
  for what prompts, runs for minutes or deletes, nor one taking an argument that installs or runs unchecked code.
- **A tool returns ONE JSON object — what its command prints with `--json`, from the same function.** A service tool
  runs `aisland services <verb> <name>` and takes any service [mcp-services]; the server imports no part of
  `aisland.cli`; `mcp` stays an extra held below its next major (`tests/test_server.py`, `tests/test_packaging.py`).
- **Client files** keep absolute venv paths, start each server with the workspace's environment (0031), never hold
  `.env` values, and replace only the servers aisland wrote (`tests/test_mcp_config.py`).

### Services [supervisor]

- **Only supervisor-started services exist:** never `Popen` one, track it by pid file or kill it by signal. Stop =
  `disabled: true` + apply; success = `supervisor.wait_for_outcome`; an HTTP service passes a readiness probe; no
  secret literal in the document (`tests/test_supervisor.py`).
- **Every service is one `Entry` of `services/registry.py`** (`tests/test_services_command.py`); a new one extends
  `BaseService` and implements `launch()`; a constructor only names paths; its state is `state()` → `ServiceState`.
- **Listing the services imports no project's code** and asks process-compose once (`supervisor.snapshot()`)
  [lazy-plugins] (`tests/test_supervisor_snapshot.py`, `tests/test_plugin_services.py`).
- **A project's service** (0044) is declared in `[tool.aisland.service.<name>]` or is a class that imports nothing of
  aisland; `ServiceContext` and the `aisland.plugins` Protocol grow together; a service named like an aisland command
  loses only its shortcut; a service never installs its backend (`tests/test_declared_services.py`).
- **Jenkins:** its port is written once (`JenkinsService.DEFAULT_PORT`; ask `port()` / `url()`) (0056); it runs on the
  Java its WAR accepts, by full path (0018); it listens on `LISTEN_ADDRESS` only, its admin password is named by
  file, never printed; never an option that turns the login or CSRF protection off; a job's `config.xml` is rendered
  by `jenkins_job_config.render_job`, never escaped by hand [jenkins-job-templates] (`tests/test_jenkins_port.py`,
  `tests/test_jenkins_java.py`, `tests/test_jenkins_security.py`, `tests/test_jenkins_job_templates.py`).
- **Docker** [containers] [linux-docker]: Colima shares change only through `aisland docker start|restart --mount`;
  `/var/run/docker.sock` changes only after a yes and `sudo` never runs unasked; on Linux the engine is the system's
  (`tests/test_docker_service.py`, `tests/test_docker_socket.py`).
- **macOS external volumes:** Full Disk Access for the resolved process-compose binary; never "fix" it by moving
  `DATA_ROOT`, editing Jenkinsfiles or loosening ownership (`docs/services.md`).

### Tunnel

- **`aisland tunnel` is one detached process with a pidfile, not a `BaseService`**; its state is per machine, never
  derived from the cwd; a pid is signalled only while its command line names the CLI aisland unpacked
  [tunnel-process] (`tests/test_tunnel_process.py`).
- **`aisland tunnel connect`** rides the same tunnel [tunnel-terminal]: `tunnel/shell.py` is standard library only; a
  taken control port is refused; `tests/fake_devtunnel.py` changes with the protocol; an error `docs/tunnel.md`
  quotes is the code's, word for word (`tests/test_tunnel_connect.py`, `tests/test_tunnel_docs.py`).

### Test-run statistics and the doctor

- **The plugin never costs a run its result** [test-stats]: standard library only, any error of its own is one printed
  line. It records only in an aisland workspace [test-stats-workspace], never a Jenkins build; recording can be turned
  off, never removed [test-stats-switch] (`tests/test_pytest_stats.py`, `tests/test_recording.py`).
- **The report proposes; nothing moves a test between legs but an edit to its `@pytest.mark.slow`** (or to a
  project's own fast sample list) — never a deselection by history (`tests/test_stats_report.py`; weighting: 0092).
- **aisland's own fast run is parallel** (`-n 4` in `addopts`); its pytest settings live in
  `[tool.pytest.ini_options]` alone, never a `pytest.ini` (0059; `tests/test_workspace_fast_run_default.py`).
- **A recurring environment skew becomes a `check_*` in `doctor.CHECKS`** [doctor]: read-only, a copy-pasteable
  remedy, imports out of process, every probe under `doctor.PROBE_SECONDS`, the run under `BUDGET_SECONDS`. A check
  never boots a VM, writes a setting or installs a certificate (`tests/test_doctor.py`; each check: 0092).

### Generated CI (pins: `tests/test_jenkins_scaffold.py` unless named)

- **Every file comes from a template set** [ci-templates]: the scaffold works out facts (`ci_templates.Facts`) and
  writes no file text of its own; a change to the output is a change to `aisland/templates/ci/`, held byte for byte;
  a set writes only inside the project; every path a generated `sh` step names is quoted
  (`tests/test_ci_templates.py`).
- **CI installs what is RELEASED** [closure] [github-owner]: the runner files ask PyPI per internal dependency
  (`pypi.released_on_pypi`), never a source or `ref`; an unreachable PyPI stops the scaffold. A project not on GitHub
  never names GitHub in its CI files (0060; `tests/test_github_owner.py`).
- **`Jenkinsfile.local` installs no package** [local-pipeline]; a long stage's limit comes from ONE table,
  `ci_scaffold.STAGE_LIMITS`, never a generated file [stage-limits] (`::TestALongStageHasATimeLimit`).
- **A project has two local jobs over one `Jenkinsfile.local`** [local-commits]: `<project>.local` builds the live
  folder, `<project>.committed` the last commit in `<workspace>-committed`; the job's name decides, never a second file,
  and only `<workspace>.committed` runs nightly. `aisland jenkins checkout` keeps that folder, which changes only while
  no build uses it; nothing in it is a link a build could write through, `.env` aside
  (`tests/test_jenkins_checkout.py`, `tests/test_jenkins_scaffold.py::TestOneLocalPipelineHasTwoJobs`,
  `tests/test_orchestrator_executor.py`).
- **A manual local build is the fast run; the nightly one adds the slow tests**; `aisland tests nightly` states what
  it found, never a guessed cause, and a manual run is never a night (`tests/test_orchestrator_executor.py`,
  `tests/test_nightly.py`).
- **Opt-ins are facts of the project:** a `slow` marker, `playwright` in `dev` [playwright], a `package.json` with a
  `test` script [node-tests], a `Cargo.toml` (0085); a project without one gets byte-identical files.
- **Every `uses:` in `ci.yml` comes from `ci_scaffold.GH_ACTIONS`**; every coverage run passes `--cov-branch`. After a
  template change, re-scaffold every project (a running Jenkins: 0093). `aisland check` runs each gate once and only
  checks unless `--write` (`tests/test_quality.py`).

### The agent harness [harness] [harness-sets]

- **`harness/` holds only what every aisland workspace shares:** no project names, private names, domain rules or
  dated rulings. A command cites a rule as `aisland rules → "<bold heading>"`, which `harness/AGENTS.md` must hold; a
  harness file reaches aisland through its commands, never its modules (`tests/test_harness.py`).
- **Two sets placing one path are refused before anything is installed**; a set's name is one plain folder name; a
  set writes nowhere near `.git` (`tests/test_harness_sets.py`).
- **A copy is replaced only while it is the copy aisland wrote** (`.agents/installed.json`); an existing workspace
  `AGENTS.md` is never edited; a set living in the workspace is linked, from a wheel too. Every installed file is
  ignored by its own path, never its folder.
- A new place an agent reads joins `harness._usual_places`; a new `harness.toml` key `_SET_KEYS` and
  `docs/stability.md`; a new file kind in `harness/` `[tool.setuptools.package-data]` (`tests/test_packaging.py`).

### Shell completion [completion]

- **`aisland completion install` writes every family into `.project.bashrc.completion`**; never name a workspace CLI
  in aisland (a project lists its click scripts in `[tool.aisland] click-commands`); liquifai is never a dependency.
  The block leaves a non-interactive shell first (`completion._INTERACTIVE_ONLY`): never a line that runs a program
  before the guard (0006; `tests/test_completion.py`).

### Clean, backups, wheels

- **Clean MOVES into the backup store, never deletes**, ONE project per run, never the workspace root; restore
  compares bytes; `clean` imports `backups`, never the reverse [clean] (`tests/test_clean.py`,
  `tests/test_backups.py`).
- **A wheel is built from `git archive HEAD` with the commit's time**; a dirty project is refused in every scope unless
  `--force`. Each flag changes only its own part — without it every file is byte-identical; `--no-check` and `--force`
  refuse `--commit`; `--commit` commits `wheels/` alone, after a passing check [wheels] (`tests/test_wheels.py`,
  `tests/test_wheels_zip.py`, `tests/test_wheels_bundle.py`, `tests/test_wheels_extra.py`).
- **"On PyPI" is `wheels.published.pypi_state`**, never `released_on_pypi` (CI's question). `install.py` names each
  wheel by its FILE, never `--find-links` alone; `wheels.install.read_wheels` is the one reader of `wheels.yaml`,
  whose `install:` values are the user's (`tests/test_wheels_install.py`).
- **Conflicts are REFUSED with the fix, never resolved**: a bundle's clashes, a hand-written extra, a setuptools
  discovery that would take `wheels/` for a package (`tests/test_wheels_folder_discovery.py`). A target not on GitHub
  gets wheels that say nothing of GitHub [wheels-off-github] (`tests/test_wheels_scrub.py`).
- **Every wheel carries its project's pages for USING it as an agent skill**, never `AGENTS.md` or the architecture
  records; `install.py` places the skills in the project's folder and replaces only a copy holding its mark; the
  empty-venv check passes `--no-skills`, so a build writes none here. A release workflow adds it with `aisland wheels
  skill`, never with code of its own [wheels-agent-skills] (`tests/test_wheels_agents.py`).
- **`wheels prune` / `reset`** [wheels-prune]: only `wheels/**.whl` blobs no kept tip holds go; the strip is a function
  of each commit (never drop emptied commits, never a rebase for `reset`); `--apply` refuses before anything changes,
  bundles every ref and pushes ONE atomic leased push; `reset` runs on a clone in any state — never add a refusal to
  it; never rewrite the user's git config (`tests/test_wheels_prune.py`).

### Workspace git aliases (`aisland/git/*.sh`)

- **Aliases live in LOCAL config, each on ONE line; the scripts run under bash 3.2**
  (`tests/test_setup_git_aliases.py`, `tests/test_folder_git_aliases.py`).
- **`git pull-all`** [pull-all]: `git fetch` + `git merge`, never `git pull`; a pointer conflict is settled only to a
  checkout containing BOTH sides; a pointer is recorded only for commits from origin, never backwards; an untracked
  submodule is pulled, never recorded; a clone on a pruned history is never merged. `/pull-all` and `/push-all` read
  its `needs you:` wording: change both together (`tests/test_git_pull_push_all.py`).
- **`git push-all`** pushes the root only when every submodule pushed. **`git safe`** pushes the branch it is on and
  no other; a refused push is an error with the commit kept.

### Docs and release

- **The README is the PyPI page** (at most `README_MAX_LINES`), linking absolutely to the release's tag; each
  CHANGELOG entry links its own release's tag; every command is on a page (`tests/test_docs.py`).
- **`docs/commands.md` is rendered from the click tree**: a changed help or option rewrites it
  (`AISLAND_WRITE_COMMANDS=1 pytest -n 0 tests/test_docs.py -k command_reference`).
- **Records:** a new mechanism is a new record with the next number and its index line in `docs/architecture.md`; a
  changed one rewrites its record. Records keep measurements, undated; user pages carry none.
- **User docs name no project of the workspace aisland is developed in, nor a company.** Pages and `--help` use
  `acme`, `models`, `tools`, `viewer`, `app`, `lib`; records, the CHANGELOG and `examples/` name a project by role —
  `planner`, `trainer`, `corelib`, `datasets`, `vision`, `compiler`, `labels`, `canvas`, `curator`, `detector`;
  liquifai and loggair keep their names. No file of the package names a private project or company; such names exist
  only as digests in `tests/private_names.py` (`tests/test_docs.py`, `tests/test_no_private_names.py`).
- **An example touches only a temporary folder**; a command that changes a workspace has none
  (`tests/test_examples.py`).
- **The wheel carries every file the package reads** (`[tool.setuptools.package-data]`), the source package no part of
  `tests/`; a release is published by `.github/workflows/release.yml` on a `v<version>` tag, every job's token
  `contents: read`; change a step and its test together [release] (`tests/test_packaging.py`).

## Standing user rulings

- Setup adds an unlisted clone without asking: do not add a prompt back
  (`tests/test_setup_adds_clones.py::test_setup_never_asks`).
- `.venv` stays the one venv aisland finds: never add a venv-name setting without asking.
- The opencv override pair in `_ROOT_UV_BASE` stays unconditional, in every workspace.
- A `--bundle` wheel is known to pip only by its `<project>-bundle` name: accepted.
- No backward compatibility for an old key, table or command spelling: it is not read, never refused or converted.
- Moving tests between the fast and slow leg stays with an agent's scheduled task; Jenkins only reports the nights.
- The `colima-tls` fix stays manual and doctor-guided: never auto-install or prompt for a network's CA.

## Working on it

- **Gates:** from this folder `../.venv/bin/isort .`, `black .`, `flake8`; mypy from the workspace root; or `aisland
  check`. Fast run `pytest` (parallel); one file `pytest -n 0 tests/<file>`; everything `pytest tests -m ''`.
- **`aisland parity` reads, and only `--accept` writes** [parity]: the Python side is parsed, never imported; the
  lock is a person's statement, never written by a check (`tests/test_parity.py`).
- **Tests never reach the real workspace or its state** [test-isolation]: point the root with
  `monkeypatch.setattr(locations, "workspace_root", lambda: tmp_path)`; a test of the real workspace carries
  `needs_workspace` or `@pytest.mark.real_workspace`. Patch the module whose code makes the call
  (`tests/test_no_real_workspace.py`).
- **GitHub CI checks aisland out ALONE and installs only `.[dev]`**, which holds everything the gates and suite need;
  reproduce it in a fresh venv, a lone clone and an empty `HOME` before changing either.
- **After touching an entry point:** `uv pip install -e ./aisland --no-deps` from the workspace root.
- **A fix to a generated or installed file** (a CI file, a harness copy, the env-example test) is made in its template
  under `aisland/`, then regenerated.
- **`aisland services …`, `jenkins init`, `setup` and `clean` change this machine:** never run them from a test or to
  try something out. `aisland/data/` is this checkout's state, git-ignored.
