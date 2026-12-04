# The detail of the wheels check, the completion families and the folder git aliases

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [wheels-completion-aliases]

## Context

Three mechanisms whose rules carry detail a reader of the code needs once: who is blamed when the wheels check breaks,
which program each completion family asks, and how the git aliases work in a workspace without submodules.

## Decision

- A break of the wheels check is blamed on the project whose code raised it; an optional extra's missing module is a
  warning.
- The completion file holds three families and its block leaves a non-interactive shell first.
- Every alias is stored on one line and runs under bash 3.2.

## Consequences

- Every module is imported, not only the packages (`__main__` skipped). A package that fails, or a module missing a workspace project's
  module, is a break; a deeper module missing what no workspace project ships (an optional extra's) is a warning, never
  an exit 1 — only a `ModuleNotFoundError` of such a module; any other error of a deeper module is a break when a
  published project is behind, blamed by `attribute_failure` (the innermost traceback frame in a behind project's code,
  else the behind projects whose checkout-only code uses a name the message quotes, else every behind project;
  nothing behind, nobody blamed) (`TestTheRunWithFakedBuilds`, `TestEndToEnd`).
- What is built is a scope (`WheelsScope`): the default ships what PyPI lacks, `--include-published` every needed
- **A project whose setuptools discovery would take `wheels/` for a package is refused before anything is built
  (refuse with the fix, never hide the folder or edit the project).** `wheels_folder_problem`: a setuptools project (or
  no `build-backend`) without `setup.py`, with no `packages` list or `py-modules`, and either automatic discovery in a
  flat layout (no `src/`) or a `packages.find` reaching `wheels`. The message names the project's own package folders in
  the `include` setuptools recommends (`tests/test_wheels_folder_discovery.py`).
- TAB after `wheels build` / `wheels zip` / the short form `wheels` offers the projects (`cli.wheels._complete_projects`:
  checked out here; `zip` only those with a `wheels.yaml`). It reads folders and `pyproject.toml` only and an
  unreadable workspace offers nothing (`tests/test_wheels.py::TestShellCompletion`).
- liquifai apps: `install_for_apps`, in-process. click apps: `_<PROG>_COMPLETE`, bash guarded on `BASH_VERSINFO >=
  4.4` — `aisland` (`NON_LIQUIFAI_CLIS`, its only row) and every script a project lists in `[tool.aisland]
  click-commands` (`completion.workspace_click_clis`, read by discovery: never import a script to tell). Never name a
  workspace CLI in aisland. argcomplete: no member; never add a row for a project's argparse CLI.
- liquifai is never a dependency of aisland, not even behind an extra: a venv without it has no liquifai app, so the
  install writes the other families; the default shell is the one that reads the file (`completion.shell_of`: bash
  for a `*bashrc*` file — the workspace file `project.bashrc` sources included —, zsh for `*zshrc`, fish for
  `.fish`), else `completion.login_shell` (`$SHELL`'s name, else bash).
  `--target-rc` appends marked blocks only; program lookup is venv-first.
- **The generated block LEAVES a non-interactive shell at once** (`_INTERACTIVE_ONLY`, the block's first line after
  its provenance header): every line below it RUNS its CLI to get the script, so a non-interactive shell that reads
  the file executes them — and with `BASH_ENV` pointing at the file that sources this one, click's own `bash --norc
  -c 'echo "${BASH_VERSION}"'` probe reads it and runs the CLI again, which probes again. Unguarded it filled a
  machine's process table and is SELF-SUSTAINING: a clear is `while` over `pkill -9 -f BASH_VERSION; pkill -9 -f
  'venv/bin/aisland$'` (anchored: the bare, argument-less invocations are the bomb's; `aisland tunnel …` is a
  person's). Never add a line to the block that runs a program before the guard
- **Every alias is stored on ONE line.** `set_alias` turns a body's newlines into spaces: git-filter-repo (which
  `aisland wheels prune` runs) reads `git config --list` line by line as `key=value` and crashed on the multi-line
  `tag-all`, `status-all` and `safe`. A body may be written over several lines in the script; each statement ends with
  `;` (`::test_every_alias_is_one_line_so_git_config_list_reads_as_key_value_pairs`).
- Without `.gitmodules`, `setup_git.sh` gives every subfolder that is its own clone (and the root when it is a
  repository) every workspace alias with the root baked in (`GIT_PULL_ALL_ROOT`): `git_pull_all.sh`'s `folder_main`
  merges each clone on ITS OWN branch, the root last, and records no pointer; `git_push_all.sh` pushes each clone's
  branch and the root only when all pushed; `git_folder_all.sh <verb>` loops `status-all` (root first), `switch-all`,
  `merge-all`, `tag-all` and runs `safe` in the clone typed in. No clone and no root repository: no aliases. The
  scripts run under bash 3.2 (`/bin/bash`): brace a variable before a non-ASCII character (`${noun}…`)
  (`tests/test_folder_git_aliases.py`, run under `/bin/bash`). `setup_git.sh [root]`: from the checkout the `pull-all`
  alias keeps its root-relative form; installed elsewhere it names the script by its path and passes the root in
  `GIT_PULL_ALL_ROOT`.

## Example

```text
$ git config --local --get alias.status-all     # one line, whatever the layout of its body in setup_git.sh
```

## What you may change

The wording of a report line. Not: a line of the completion block that runs a program before the guard, an alias
stored over several lines, or a project's folder hidden or edited to make its wheel build.

---

[The architecture and every decision](../architecture.md#the-decisions)
