# A project installed outside the workspace gets its unpublished dependencies as wheels

## Context

A project not on PyPI (planner, say) has to be installable on a machine that has neither the workspace nor access to
its GitHub repositories. Its dependencies are workspace projects of two kinds: some on PyPI (corelib, datasets), some
not (a sibling not yet released). The second kind has to travel with the project. And because those wheels are built
from this checkout, they can use code the PyPI releases of the first kind lack — measured: a sibling imported
`datasets.draws`, which datasets 0.1.0a2 on PyPI lacks, so an install that resolves fine fails at `import`.

## Decision

`aisland wheels <project>` (`aisland wheels build`, `aisland/wheels/build.py`; user choice: an aisland command, not a
root script; only what the project needs; both checks below):

- **What it needs** is the closure of its `[project] dependencies` over the workspace's projects: base dependencies,
  plus an extra only when a requirement names it. Every marker is followed: the target's platform is not this one.
- **On PyPI** (`wheels.published.pypi_state`) means a non-yanked version, pre-releases included, whose metadata
  points at the owner of the project's own remote. It differs on purpose from `pypi.released_on_pypi` (final
  releases, what CI installs): this asks what pip on another machine will find, and pip takes a pre-release when no
  final release exists.
- **Each wheel is built from `git archive HEAD`** with `SOURCE_DATE_EPOCH` at the commit's time. Building from the
  folder put a file that lived only in a stale `build/lib` into the wheel, and without the timestamp an unchanged
  project rebuilt into a different file (both measured). A dirty project is refused: its wheel would silently lack
  the change (`--force`: record 0025).
- **The PyPI half is checked twice.** Each PyPI wheel is compared with the wheel its checkout builds, file by file
  plus `Requires-Dist`; a difference is *behind*. Then the project is installed in an empty venv from its wheels plus
  PyPI and every module of it and its wheels is imported (`__main__` excepted); a failed import names the project to
  *release first*. Only the second check decides the exit status: being behind is normal between releases, a failed
  import means the project cannot be used. Its detail: record 0094.

Rejected:

- **Direct `file:` references** in the dependencies: PEP 508 has no relative path, so a committed file would carry
  this machine's absolute path.
- **A local version label per build** (`0.1.0+<n>.g<sha>`): a second version in the files, against the version living
  once in `pyproject.toml`. A reinstall is one documented command instead.
- **Every workspace project by default**: wheels the project never imports would be shipped and committed on every
  rebuild. `--all` builds them on request (record 0020).

## Consequences

- A run needs PyPI (unreachable, it stops before building: a guess ships a wheel too many or too few) and takes about
  35 s with uv's cache warm.
- Every module is imported, because a module no package imports is otherwise never checked (measured: importing only
  the outermost packages found 2 modules missing `datasets.draws`, every module found 9). An optional extra's module
  whose dependency the empty venv lacks breaks nothing: a module missing what no workspace project ships is listed
  under "Not imported"; one missing a workspace project's module is a break. The cost: a module missing an
  undeclared third-party dependency is only listed.
- A child project shipped inside its parent package (the `extend_path` shim) is imported by its dotted name.
- The editable install in the empty venv writes the target's own git-ignored `*.egg-info`.

## Example

```text
$ aisland wheels planner            # exit 0
Installed planner in an empty venv (its wheels + PyPI) and imported every module of its 1 package:
  17 modules imported

Not imported, missing what no workspace project ships (an optional extra's?):
  planner.visualisation  ModuleNotFoundError: No module named 'matplotlib'

Behind, nothing breaks: corelib, liquifai, datasets
```

## What you may change

- The report's wording and layout, with `tests/test_wheels.py::TestReport`; how the modules to import are found
  (`wheel_modules`), keeping the rule that a module missing what no workspace project ships breaks nothing.
- What must not change: wheels are built from the commit, with its time; a dirty project is refused; the empty venv
  never reads the workspace's root `uv.toml`; the exit status follows the install and the imports, not *behind*.

---

[The architecture and every decision](../architecture.md#the-decisions)
