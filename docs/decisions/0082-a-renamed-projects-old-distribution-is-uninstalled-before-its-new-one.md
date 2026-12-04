# A renamed project's old distribution is uninstalled before its new one

[renamed-installs]

## Context

`aisland setup` runs `uv pip install -e <folder>[extras]`, which installs the name the folder's `pyproject.toml`
has and leaves every other distribution alone. Measured on two renames, one in place (`aisland-manager` to `aisland`)
and one with its folder: the venv held both names of the first — two editable distributions owning one package and
one `bin/aisland`, and uninstalling the old one afterwards deleted the script both had written — and the second's old
name, installed from a folder that was gone. The local Jenkins check then found aisland "not installed", and
`aisland.__version__` fell back to `0.0.0.dev0`, which setup wrote into `workspace.toml`'s how-to.

## Decision

The install step (`setup/manager.py`'s `_run_installs`) asks the venv's editable distributions once — `uv pip list
--editable --format json`, the same uv from the same folder as the installs — and uninstalls (`setup/renamed.py`):

- a distribution installed from a project's folder under another name than its `pyproject.toml` has (PEP 503
  normalised), just before that project's group installs; a failed uninstall is that group's failed install, since
  installing beside the old name is what it prevents;
- a distribution installed from a folder directly in the workspace root that does not exist, before any group
  installs; a failed uninstall is reported and the installs go on.

Each one is said in one line, with where it was installed from. A distribution installed from anywhere else is never
touched: outside the workspace, deeper in it (a session's worktree), or from a folder still there — a deactivated
project's, which `git submodule deinit` leaves empty. A uv that cannot list the distributions gives none: the install
right after runs the same uv and reports the failure itself.

## Consequences

- A rename, in place or with its folder, fixes itself on the next `aisland setup`. A venv that holds both names is
  fixed too: uv reinstalls a local editable on every `uv pip install -e`, so the shared script the uninstall deletes
  is written again. A group skipped because its dependency failed keeps its old install. The cost: one `uv pip list`.
- The first setup after a rename runs with no `aisland` record (`refresh` writes the how-to before the installs, and
  `__version__` is read once, at import), so `aisland/__init__.py` reads the version from the `pyproject.toml` beside
  the package when the record is missing — with `tomllib`, nothing that raises, and not through `pyproject.py`, which
  imports click: every `import aisland` runs this. `0.0.0.dev0` is left only to a wheel without its record (a
  `--bundle`). Moving the how-to after the installs was rejected: the file is written first so the installs read the
  current projects.

## Example

```text
$ .venv/bin/aisland setup
==> Uninstalling oldlib: installed from /w/oldlib, which no longer exists.
==> Installing lib (/w/lib[dev])...
==> Uninstalling tools-manager: installed from /w/tools, whose project is now tools.
==> Installing tools (/w/tools[dev])...
```

## What you may change

What else counts as left over by a rename; never a distribution installed from outside the workspace or from a folder
that is still there. Pinned by `tests/test_renamed_project_install.py` (the real uv, offline); the version without a
record by `tests/test_version.py`.

---

[The architecture and every decision](../architecture.md#the-decisions)
