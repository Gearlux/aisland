# Each outside thing aisland touches has one gateway module

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [gateways]

## Context

git, a project's files, this machine's settings, a state file, a download, a status probe and the terminal were each
reached from many modules, and each caller handled the hard cases (a missing folder, a credential prompt, a remote
that stops sending, a half-written file, a command that hangs) its own way or not at all.

## Decision

- One leaf module per outside thing (`gitcmd`, `pyproject`, `workspace/gitmodules`, `machine_config`, `atomic`,
  `envfile`, `probe`, `downloads`, `pypi`, `venv`, `paths`, `console`, `failures`), and every caller goes through it.
- A caller that needs more extends the gateway; a module's own wrapper only adds to it.
- The few places that still run the thing themselves are listed below, each with its reason.

## Consequences

- **`errors.py`** [errors-root]: `AislandError`, the root of every exception aisland defines. **`downloads.py`**:
  `download(url, target)` (a time limit, no part file left) is how every file aisland fetches arrives; `sha256(path)`
  checks one pinned by a digest.
- **`pypi.py`**: PyPI's JSON document (`pypi_json`) and the CI scaffolder's question of it (`released_on_pypi`);
  **`workspace/github.py`**: a project's GitHub repository from its remote (`github_repository`,
  `project_repositories`). Both were split out of `sources.py`, which keeps the source choice itself [module-split].
- **`venv.py`**: the workspace's `.venv` — `venv_dir(root)` and `venv_bin(root)`, the one spelling of its path (never
  `root / ".venv" / "bin"` written out), `require_venv_bin(root)` for a command that needs it, `no_venv(root)`, the
  refusal naming how to make one, and `ensure_uv_in_venv(venv_bin)`; **`userspace_tools.py`**: `USERSPACE_TOOLS`, the pinned Linux downloads (the table
  alone; `setup/installers.py` installs them). Leaves, so every layer asks them, never another layer's module.
- **`gitcmd.py`**: `git(repo, *args, network=, timeout=, check=, input=, env=)` is the one helper that runs `git` and
  captures its text — `git -C <repo>` (a missing folder is git's exit code, never an exception), stdin empty unless
  `input`, `env` laid over the environment; `network=True`: no credential prompt, 60 s default limit, `NO_LIMIT` for a
  long transfer (a mirror's push, a prune's); `check=True`: an `AislandError` naming the command. `read(repo, *args)`
  is what git prints, or `None` when it cannot answer, and `remote_url(repo)` an origin's address. A new git call uses
  these, never a bare `subprocess.run(["git", …])`; a module's own wrapper only adds to them (`mirrors._git`,
  `wheels.prune._run`: `core.quotePath=false`, a `PruneError`). Only these run git themselves, each for a reason:
  `wheels.export.export_head` (`git archive`'s bytes), `source_apply._run` (git's output reaches the terminal),
  `setup.init._add_submodule` (clone progress) — both with `gitcmd.network_options()` and `network_env()`, as below —, `wheels/filter_repo.py`, `pytest_stats.py` and the harness's
  `stage_hunks.py` (they run where aisland is not) (`tests/test_gitcmd.py`). **Every git command that reaches a remote gives up on one that stops sending**:
  `gitcmd.network_options()` (`http.lowSpeedLimit=1`, `http.lowSpeedTime=STALL_SECONDS`) and `network_env()`, through
  `git(network=True)`, the helpers above or `gitcmd.fetch` (best-effort, no overall limit). A transfer may be long, so
  the guard is never an overall limit (ssh's `ServerAliveInterval` bounds SSH). Never a bare
  `subprocess.run(["git", "fetch", …])` (`tests/test_gitcmd.py`). **A url, ref or path read from a file reaches git
  after `--`** (`clone`, `submodule add`, `ls-remote`, `remote add|set-url`): `workspace.toml` and a harness set are
  another person's files once a workspace is cloned, and `--upload-pack=…` must name a repository, never an option
  (`tests/test_harness_sets.py::test_a_url_that_looks_like_an_option_is_read_as_a_repository`).
- **`envfile.py`**: the workspace's `.env` — `read(workspace_root=None)`, what bash's `set -a; source .env` exports, and
  `write(values)`, through `atomic` (a new file `atomic.PRIVATE`); a leaf, so every reader imports it, never
  `supervisor` (rule below: "`.env` is read as the shell reads it").
- **`probe.py`**: a state probe — a short, read-only command a status line, the doctor or an MCP tool waits for
  (`run`, `succeeds`; `port_answers`, `listener` for who holds a port). Past `PROBE_SECONDS` (30) it is given up like a
  missing program, so a stuck `colima status` reads as not running and never hangs a tool. A new `state()`,
  `is_running()` or status probe goes through it (`tests/test_docker_service.py`).
- **`atomic.py`**: `write_text(path, text, new_mode=)` writes a state file whole or not at all (a scratch file beside
  it, then `os.replace`), keeps an existing file's mode and a link's target; `workspace.toml`, `.env`, the
  supervisor's document, the completion file and the harness's record go through it, and a new `.env` is
  `atomic.PRIVATE` (0600). Standard library only (`tests/test_atomic.py`).
- **`machine_config.py`**: this machine's settings — a repository's own `git config --local`, never committed.
  `get`, `get_bool`, `get_all(pattern)` and `put(key, value)` (`None` forgets the key; a bool is written
  `true`/`false`; `check=True` raises when git refuses) are the one way a module reads or writes
  `aisland.<plugin>.<project>.<key>`, `submodule.<name>.active` or `pull.rebase`; never a bare `git config --local`.
  A read answers "nothing" for an unset key or a folder that is no repository, and a write there is silent
  (`tests/test_machine_config.py`). Given the folder of a workspace with a root project (`locations.rooted`), whether or
  not it is a repository too, every one of them reads and writes the ROOT PROJECT's `.git/config`
  (`settings_repository`; `pytest_stats` asks `locations.rooted` the same); a workspace of submodules still to convert
  keeps its root repository's (`tests/test_root_project.py`). `.gitmodules` keeps `gitmodules.py`; `pytest_stats.py` reads its own keys with the
  standard library.
- **`locations.py`**: where the workspace and the state are (standard library only: the pytest plugin imports it), and
  what a project folder is — `is_project_folder(folder, workspace)` (a folder holding a `pyproject.toml`, not hidden
  by its own name, no alias) and `project_folders(folder)`, the one test every reader of the folders makes.
  **`paths.py`**: the state's folders as functions — `state_dir()`, `bin_dir()`, `data_dir()`, `tools_dir()` — asked
  each time, never a module constant fixed at import (a long-running process or a test may point the workspace
  elsewhere); a module calls them as `paths.data_dir()`, so `locations.state_dir` moves them all, and a module's own
  file under them is a function too (`supervisor.config_file()`, `nightly.report_dir()`,
  `pytest_stats.stats_folder()`) (`tests/test_locations.py`).
- **A project's `pyproject.toml` is read through `pyproject.py`, `.gitmodules` through `gitmodules.py` — never a reader
  of a module's own.** [file-readers] `pyproject.py`: `read(path)` (`{}` for a missing, unreadable or broken file —
  lists and probes), `parse(text, path)` (a `PyprojectError(AislandError, ValueError)` naming the file and the line;
  discovery re-raises its words as a `DeclarationError`), `load(path)` (a file already found and checked; tomllib's own
  errors), `name(path)`. `gitmodules.py`: `read(root)`, a frozen `Submodule` (`name`, `path`, `url`, `branch`,
  `active`) per submodule with a `path`, from ONE `git config -f .gitmodules --get-regexp` process (a key written twice
  is read as git reads it, the last value); `projects.submodule_active_map`, `workspace.file.submodules` and
  `workspace.local.submodule_names` are views over it; single-key `--get` reads and writes (`tracking`,
  `mirrors.primary_url`, `sources.remote_url`, `activation`) stay where they are. A new reader adds a view, never a
  second `tomllib.load` of a `pyproject.toml` or a second `--get-regexp`. Exceptions: the standard-library-only modules
  (`wheels/install.py`, `wheels/unzip.py`, `tunnel/shell.py`, `pytest_stats.py`, `locations.py`) and `harness/`, which
  run where aisland is not installed, and `aisland/__init__.py`'s version without an install record, which every
  `import aisland` runs [renamed-installs]; other TOML files (`workspace.toml`, `uv.toml`, a template set's `template.toml`)
  keep their readers (`tests/test_pyproject.py`, `tests/test_gitmodules.py`).
- **Library code speaks through `console.py`, never click itself.** `console.echo(…, err=)`, `console.confirm`,
  `console.prompt` go to the console in charge: click's terminal (`Terminal`) for a command, a `Collector` inside
  `console.collecting()` for each MCP tool call — its stderr lines come back as the tool object's `warnings`, the rest
  is dropped, and a question raises `NoOneToAsk` (an `AislandError`), never a guessed answer. Only `aisland/cli/` and
  `console.py` call `click.echo`/`confirm`/`prompt`; `click.style` stays anywhere. A test answers a question by
  patching `console.confirm`. `tests/test_console.py` reads every use of click's speech from the syntax tree, any
  import or alias (`tests/code_rules.py`) — never a flake8 plugin, which would run in every project of the shared venv
  (`tests/test_server.py`).
- **A warning goes to stderr through `failures.warn`**, never `console.echo("  - Warning: …")`: it fails nothing and
  stays off stdout, which a script reads (`--json`)
  (`tests/test_configure.py::test_a_warning_goes_to_stderr_and_leaves_the_json_whole`).

## Example

```python
from aisland import atomic, gitcmd, machine_config

branch = gitcmd.read(repo, "rev-parse", "--abbrev-ref", "HEAD")      # None when git cannot answer
gitcmd.git(repo, "fetch", "origin", network=True)                    # no prompt, gives up on a silent remote
machine_config.put(root, "aisland.active.models.active", True)       # this machine's .git/config
atomic.write_text(root / "workspace.toml", text)                     # the old file or the new one
```

## What you may change

What a gateway offers, by extending it and its test in the same change. Not: a second reader, writer or runner of the
same thing beside it, or a new exception to the lists above without the reason on its line.

---

[The architecture and every decision](../architecture.md#the-decisions)
