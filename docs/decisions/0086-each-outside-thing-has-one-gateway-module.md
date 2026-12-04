# Each outside thing aisland touches has one gateway module

[gateways]

## Context

git, a project's files, this machine's settings, a state file, a download, a status probe and the terminal were each
reached from many modules, and each caller handled the hard cases (a missing folder, a credential prompt, a remote
that stops sending, a half-written file, a command that hangs) its own way or not at all.

## Decision

- One leaf module per outside thing, and every caller goes through it; the table in
  [the architecture page](../architecture.md#the-gateways) says what each guarantees. A caller that needs more extends
  the gateway; a module's own wrapper only adds to it.
- The places that still run the thing themselves are listed here, each with its reason.

## Consequences

- **git** (`gitcmd`): `git(repo, *args, network=, timeout=, check=, input=, env=)` runs `git -C <repo>` (a missing
  folder is git's exit code, never an exception), stdin empty unless `input`; `network=True`: no credential prompt, a
  60 s default limit, `NO_LIMIT` for a long transfer, and the stall guard (record 0073); `check=True` raises an
  `AislandError` naming the command. `read` is what git prints or `None`; `remote_url` an origin's address. Wrappers
  that only add: `mirrors._git`, `wheels.prune._run`. Running git themselves, each for a reason:
  `wheels.export.export_head` (`git archive`'s bytes), `source_apply._run` and `setup.init._add_submodule` (output
  reaches the terminal; both with `network_options()` and `network_env()`), `wheels/filter_repo.py`, `pytest_stats.py`
  and the harness's `stage_hunks.py` (they run where aisland is not).
- **A url, ref or path read from a file reaches git after `--`** (`clone`, `submodule add`, `ls-remote`, `remote
  add|set-url`): `workspace.toml` and a harness set are another person's files once a workspace is cloned, and
  `--upload-pack=…` must name a repository, never an option.
- **This machine's settings** (`machine_config`): `get`, `get_bool`, `get_all`, `put` (`None` forgets a key) are the
  one way to read or write `aisland.*`, `submodule.<name>.active` or `pull.rebase`; a read answers "nothing" outside a
  repository, a write there is silent. In a workspace with a root project they read and write the root project's
  `.git/config` (`settings_repository`, record 0083); `pytest_stats.py` reads its own keys with the standard library.
- **A project's `pyproject.toml` and `.gitmodules`**: record 0070. Its exceptions: the standard-library-only modules
  and `harness/`, which run where aisland is not installed, and `aisland/__init__.py`'s version (record 0082); other
  TOML files (`workspace.toml`, `uv.toml`, a template set's `template.toml`) keep their own readers.
- **`.env`** (`envfile`): record 0057. **A state file** (`atomic.write_text`): a scratch file beside it, then
  `os.replace`; it keeps an existing file's mode and a link's target, and a new `.env` is `atomic.PRIVATE` (0600).
- **A status probe** (`probe`: `run`, `succeeds`, `port_answers`, `listener`): past `PROBE_SECONDS` (30) it is given up
  like a missing program, so a stuck `colima status` reads as not running and never hangs an MCP tool.
- **A download** (`downloads.download`): a time limit, no part file left; `sha256(path)` checks a pinned file.
- **The venv's path** (`venv.venv_dir`, `venv_bin`, `require_venv_bin`, `no_venv`): never `root / ".venv" / "bin"`
  written out. **The state's folders** (`paths.state_dir()`, `data_dir()`, …): functions, record 0027.
- **What aisland says and asks** (`console.echo`, `confirm`, `prompt`): click's terminal for a command, a `Collector`
  for each MCP tool call — its stderr lines come back as the tool's `warnings`, and a question raises `NoOneToAsk`,
  never a guessed answer. Only `aisland/cli/` and `console.py` call click's speech; `tests/test_console.py` reads every
  use from the syntax tree (`tests/code_rules.py`) — never a flake8 plugin, which would run in every project of the
  shared venv. A warning goes through `failures.warn` (record 0074).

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
