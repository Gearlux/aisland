# From a checkout aisland finds everything from its own place; from a wheel, from where it runs

## Context

Finding every path from the package's own file — the workspace by walking up from a module, the state as
`aisland/data/` beside the package, the git scripts as `<root>/aisland/…`, the CI scaffolder as `parents[3]` — is
right for the checkout it was written in, and meaningless for a wheel. Measured with such paths in an empty venv,
run from another project's folder:

```text
workspace root: …/venv/lib/python3.13
DATA_DIR      : …/venv/lib/python3.13/site-packages/data
template      : …/site-packages/code-workspace.json False
```

The workspace that owns a checkout must keep working exactly as it does (user ruling), and a wheel must find a workspace of the user's choosing.

## Decision

One standard-library module, `aisland.locations`, decides, and every path asks it:

- **Which installation is this?** `FROM_CHECKOUT`: aisland's `pyproject.toml` beside the package (a wheel never
  carries one) and a workspace that lists the checkout (record 0076). No setting, no environment variable: the answer
  is a fact about the files.
- **From a checkout**, the workspace is the one above it (`checkout_workspace_root`) and the state lives in the
  checkout's own folder. The cwd and `AISLAND_WORKSPACE` are not read.
- **From a wheel**, `AISLAND_WORKSPACE` when set, else `find_workspace` (record 0028); the state in
  `<root>/.aisland/` (`STATE_FOLDER`).
- **Nothing raises at import, and no path is fixed then.** The state's folders are functions (`paths.data_dir()`,
  `supervisor.config_file()`, the pytest plugin's `stats_folder()`) asked through `locations.state_dir()`; outside a
  workspace the CLI refuses every command that works on one before it writes anything. As module constants they went
  wrong: a test that pointed the root elsewhere kept the folders found at import, and read the real workspace's
  recording switch. `aisland workspace init` and installing wheels run anywhere.
- **What a wheel cannot find beside itself, it carries.** The editor template, the git scripts and `init`'s templates
  are package data; `project.bashrc` stays at the checkout's root (its place makes the workspace root its parent),
  `setup.py` copies it into a wheel, and `aisland setup` writes it to `.aisland/`, where its parent is again the root.
  `MANIFEST.in` keeps it in the source package: `python -m build` builds the wheel from that.
- **The scripts take the root from outside.** `setup_git.sh [root]`; from a wheel it writes a `pull-all` alias that
  names `git_pull_all.sh` by its path and passes the root in `GIT_PULL_ALL_ROOT`.

Rejected: resolving every path from the cwd in both modes (a checkout run from `/tmp` would act on that folder,
which the ruling forbids); a marker file (`aisland.toml`) a workspace must hold (one more file to know about, when a
git repository already marks one).

## Consequences

- A checkout's behaviour is pinned path by path (`tests/test_locations.py`), so a change that lets
  the cwd leak into checkout mode fails there.
- From a wheel, the aliases point into the venv: recreating it needs `aisland setup` again, which installs them.
- aisland's own system tools are `provision.AISLAND_TOOLS`, in the package (record 0043), not its
  `pyproject.toml`'s `sys-dependencies`, which a wheel workspace does not discover.
- The editor template names the workspace only as `${workspaceFolder:WORKSPACE}` and `WORKSPACE-bash`; the
  name is replaced by the workspace's.

## Example

```text
$ aisland workspace init acme            # aisland from a wheel
==> Created workspace acme in /Users/you/acme
$ cd acme/models && python -c 'from aisland import paths; print(paths.data_dir())'
/Users/you/acme/.aisland/data
$ git config alias.pull-all
!GIT_PULL_ALL_ROOT="$(git rev-parse --show-superproject-working-tree --show-toplevel | head -n 1)" bash "/Users/you/acme/.venv/lib/python3.13/site-packages/aisland/git/git_pull_all.sh"
```

## What you may change

- The wheel-mode rule (`find_workspace`) and the state folder's name (`STATE_FOLDER`), with their
  tests.
- Which commands run outside a workspace (`cli._base._WORKSPACE_FREE`).
- Never: the checkout's rule, or anything that makes a checkout read the cwd or `AISLAND_WORKSPACE`.

---

[The architecture and every decision](../architecture.md#the-decisions)
