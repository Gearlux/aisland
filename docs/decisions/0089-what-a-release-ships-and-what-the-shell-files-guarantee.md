# What a release ships, how it is published, and what the shell files guarantee

[release]

## Context

aisland is installed from a wheel into workspaces it was not written in, and its bootstrap and shell files run before
any Python does, under whatever shell and environment the person has.

## Decision

- The wheel carries every file the package reads; the source package builds the wheel and nothing else.
- A release is published by `release.yml` on a `v<version>` tag, behind guards, the gates and both test runs.
- `project.bashrc` and `setup.sh` take nothing from the environment they are sourced in that could mislead them.

## Consequences

- **The wheel carries every file the package reads** — the workspace-file template, the git alias scripts, the
  templates — inside the package and named in `[tool.setuptools.package-data]`; nothing is read from the project folder
  beside the package (`tests/test_packaging.py::test_the_wheel_carries_every_file_of_the_package`). `project.bashrc`
  travels as record 0027 says. `MANIFEST.in` prunes `tests/`, whose suite needs the repository
  (`::test_the_source_package_carries_no_part_of_the_test_suite`). Outside a workspace the CLI refuses every command not
  in `_WORKSPACE_FREE` before anything is written (`::test_from_the_wheel_outside_a_workspace_the_doctor_checks_this_machine`).
- **The metadata is what PyPI shows**: the README as Markdown, `license = "MIT"` (SPDX, no `License ::` classifier), the
  author and GitHub URLs, a Development Status following the version, the Python classifiers `requires-python` admits;
  the build prints no deprecation warning and `twine check --strict` passes. A release ships `LICENSE`,
  `CHANGELOG.md` and `aisland/py.typed`; the newest `## [<version>]` of the CHANGELOG is `pyproject.toml`'s version.
- **`release.yml`**, every job's token `contents: read`: a `guards` job first (the tag is the version; the CHANGELOG
  dates it — `## [<version>] - YYYY-MM-DD`, the next release reading `- Unreleased`; `main` holds the tagged commit),
  then the gates and both test runs (`pytest tests -m ''`, Python 3.12 and 3.13 on Linux, 3.13 on macOS, a checkout
  keeping no credentials), then `python -m build --no-isolation` on an exact toolchain, `twine check --strict`, a smoke
  test of the wheel in a clean venv, and Trusted Publishing from the `pypi` environment. CI's own setup: record 0087.
- **`project.bashrc`** sets `PROJECT_ROOT` from its own place, never an inherited one; every `$(cd … && pwd)` of the
  shell files is `$(CDPATH= cd -- … && pwd)` (a `CDPATH` made `cd` print the folder too); `.env` is sourced under
  `set -a`, never word-split through `xargs`; each function it defines (`cdp`, `cdd`, `cdm`, `cdr`, `h`, `tm`) is
  `unalias`ed first; Tab after a `cd*` helper completes a folder under its root under bash 3.2 (no `compopt`) without
  `eval`; `tm` hands `tmux new-session` the current folder and every exported variable but the terminal's and tmux's
  own, read NUL-separated (`tests/test_project_bashrc.py`).
- **`setup.sh`** (`tests/test_setup_sh.py`): `WORKSPACE_PYTHON` (3.13) is matched exactly — raised only when every
  installed framework ships wheels for the next version; a missing interpreter comes from `uv python install`, never
  Homebrew; a missing uv is its pinned release's archive (`UV_VERSION`), unpacked only when its SHA-256 is the one the
  release lists — never `curl … | sh`; only POSIX syntax above the re-exec-under-bash guard; pip is seeded with
  `ensurepip`; setup runs as `aisland setup -y`. It names no workspace or project; the `.vscode/tasks.json` it links
  (a link it replaces, a person's own file it keeps) holds aisland's own Jenkins only.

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
