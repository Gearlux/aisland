# What a release ships, how it is published, and what the shell files guarantee

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [release]

## Context

aisland is installed from a wheel into workspaces it was not written in, and its bootstrap and shell files run before
any Python does, under whatever shell and environment the person has.

## Decision

- The wheel carries every file the package reads; the source package builds the wheel and nothing else.
- A release is published by `release.yml` on a `v<version>` tag, behind guards, the gates and both test runs.
- `project.bashrc` and `setup.sh` take nothing from the environment they are sourced in that could mislead them.

## Consequences

-   - Importing never raises; outside a workspace the CLI's group (`_WorkspaceGroup.parse_args`) refuses every command but
      `workspace`, `wheels`, `tunnel`, `doctor`, `notebooks` and `--help`, before anything is written. A new
      workspace-free command joins `_WORKSPACE_FREE`; `completion` stays out
      (`tests/test_packaging.py::test_from_the_wheel_outside_a_workspace_the_doctor_checks_this_machine`).
    - From a wheel setup copies the packaged `project.bashrc` to `.aisland/` and links the root to it (`setup.py` puts it
      in the wheel; in the checkout it stays at `aisland/project.bashrc`); `MANIFEST.in` keeps it in the sdist, from
      which `python -m build` builds the wheel (`tests/test_project_bashrc.py`, `tests/test_packaging.py`).
    - The release's metadata is what PyPI shows: the README as Markdown, `license = "MIT"` (SPDX, no `License ::`
      classifier, setuptools >= 77), the author and GitHub URLs, keywords, a Development Status following the version,
      Python classifiers `requires-python` admits. The build prints no deprecation warning and `twine check --strict`
      passes (`tests/test_packaging.py`).
    - GitHub CI checks aisland out ALONE and installs only `.[dev]`, so `dev` holds everything the gates and suite need
      (the tools, `liquifai`, `setuptools`, `wheel`, `uv`). A test asserting the REAL workspace carries `needs_workspace`
      (`tests/workspace_layout.py`) and is skipped there with its reason, never failed. The runners have no git
      identity: every test commits as `conftest.git_identity`'s author. Reproduce CI in a fresh venv holding only
      `aisland[dev]` and `pip`, in a `git clone` of aisland alone, with `HOME` an empty folder, before changing either.
    - The source package builds the wheel and nothing else: `MANIFEST.in` prunes `tests/`, whose suite needs the
      repository (`tests/test_packaging.py::test_the_source_package_carries_no_part_of_the_test_suite`).
    - A release ships `LICENSE`, `CHANGELOG.md` and `aisland/py.typed`; the newest `## [<version>]` of the CHANGELOG is
      `pyproject.toml`'s version. It is published by `.github/workflows/release.yml` on a `v<version>` tag, every job's
      token `contents: read`: first the `guards` job — the tag guard, the guard that the CHANGELOG dates the version
      (`## [<version>] - YYYY-MM-DD`; until then the newest heading, the next release, reads `- Unreleased`), the
      guard that `main` holds the tagged commit —, then the quality gates and both test runs (`pytest tests -m ''`, Python
      3.12 and 3.13 on Linux, 3.13 on macOS, checkout keeping no credentials), then `python -m build --no-isolation` on
      an exact toolchain, `twine check --strict`, a smoke test of the wheel in a clean venv from `/tmp`, then Trusted
      Publishing from the `pypi` environment. Change a step and its test together (`tests/test_packaging.py`).
    - `project.bashrc` ALWAYS sets `PROJECT_ROOT` from its own place, never keeps an inherited one, and every
      `$(cd … && pwd)` of the shell files is `$(CDPATH= cd -- … && pwd)` (a `CDPATH` made `cd` print the folder too); `.env` is SOURCED
      under `set -a`, never word-split through `xargs`, and one with no settings exports nothing; each shell function it
      defines (`cdp`, `cdd`, `cdm`, `cdr`, `h`, `tm`) is `unalias`ed first; Tab after a `cd*` helper completes a folder
      under ITS root under bash 3.2 (no `compopt`), unescaping the typed word without `eval`; `tm` hands `tmux
      new-session` the current folder and every exported variable but the terminal's and tmux's own, read NUL-separated
      (`env -0`) (`tests/test_project_bashrc.py`).
  - Binaries, data and logs resolve to `<workspace>/aisland/` from the package's own location, never the cwd; nothing is
    written into the workspace root as service state. A file the package reads or runs (the workspace-file template, the
    git alias scripts) lives INSIDE `aisland/aisland/` and is named in `[tool.setuptools.package-data]`; never read one
    from the project folder beside the package
    (`tests/test_packaging.py::test_the_wheel_carries_every_file_of_the_package`).
- `setup.sh` (`tests/test_setup_sh.py`): `WORKSPACE_PYTHON` (3.13) is matched EXACTLY — raise it only when every
  installed framework ships wheels for the next version (TensorFlow first); a missing interpreter comes from `uv python
  install`, never Homebrew; a missing uv is its pinned release's archive (`UV_VERSION`), unpacked only when its
  SHA-256 is the one the release lists beside it — never `curl … | sh`; only POSIX syntax above the
  re-exec-under-bash guard; pip is seeded with `ensurepip`; setup runs as `aisland setup -y`. It names no workspace
  or project; `tasks.json`, which it links into the workspace's `.vscode/` (a link it replaces, a file of the person's
  own it keeps), holds aisland's own Jenkins only.

## Example

```text
$ git tag v0.1.2 && git push origin v0.1.2     # guards -> gates and tests -> build -> smoke test -> PyPI
```

## What you may change

A release step together with its test in `tests/test_packaging.py`; `WORKSPACE_PYTHON` once every installed framework
ships wheels for the next version. Not: a file read from the project folder beside the package, a `curl … | sh`, or a
publishing job with more than `contents: read`.

---

[The architecture and every decision](../architecture.md#the-decisions)
