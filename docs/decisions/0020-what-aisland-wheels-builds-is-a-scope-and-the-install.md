# What `aisland wheels` builds is a scope, and the install is one generic script naming each wheel by its file

## Context

Shipping only what PyPI lacks leaves the other machine at the mercy of the PyPI releases (record 0019), so the
maintainer asked for an option shipping the published dependencies as wheels too, and one shipping every project. A
wheel built from a checkout ahead of its release carries the SAME version as the release, and an install that names
only the folder takes PyPI's: measured in an empty venv, `pip install --find-links wheels datasets` installed PyPI's
0.1.0a2 (`datasets.draws` missing), while naming the file (`pip install --find-links wheels
wheels/datasets-0.1.0a2-py3-none-any.whl`) installed the folder's.

## Decision

- **A run has a scope** (`WheelsScope`, user choice): `unpublished` (default), `needed` (`--include-published`:
  every project the target needs that has a checkout here) and `all` (`--all`). A covered project without a checkout
  is not built and is said so; a needed one then comes from PyPI (user choice: report and go on). A dirty project is
  refused in every scope, even one `--all` builds that the target does not need.
- **`wheels.yaml` lists the wheels; its `install:` values are the user's.** Each entry carries the wheel, the commit,
  `needed`, the version PyPI has and `install:` (default: `needed`). A rerun keeps every `install:` the user set; a
  file it cannot read stops the run at its line before anything is built.
- **`install.py` is one generic script** (`aisland/wheels/install.py`, copied under a generated header): it reads
  `wheels.yaml`, chooses (`install: true` by default, `--all`, `--needed`, `--only`) and runs ONE `pip install
  --find-links wheels -e <project> <each chosen wheel's file>` — the file names make the folder's wheels win. It
  installs PyYAML first when missing and passes everything after `--` to pip or uv.
- **The empty-venv check runs that script** (`--installer uv --needed`), so what is checked is what the other machine
  runs, and the target's private index (`uv.toml`) still reaches the install.

Rejected: `pip install wheels/*.whl` — under `--all` it installs every project with its dependencies (torch and
Lightning among them); a local version label per build (record 0019).

## Consequences

- The check installs through uv, the user's default is pip; the two differ only between a found and an indexed wheel
  of one version, and named files win in both: `tests/test_wheels_install.py` pins pip's side with an offline
  install against a local PEP 503 index.
- A `--include-published` folder holds the workspace's commit of every needed project, so the project no longer
  depends on the PyPI releases being current.
- The user's pip configuration reaches every pip run (an `extra-index-url` in `~/.pip/pip.conf` once answered a
  test's `libx` with a stranger's package): the pip tests run with `PIP_CONFIG_FILE=/dev/null` and a name nobody
  publishes.

## Example

```bash
aisland wheels planner --include-published
python wheels/install.py --dry-run      # on the other machine, from planner/
# $ python -m pip install --find-links …/wheels -e …/planner …/wheels/corelib-0.4.1-py3-none-any.whl …
```

## What you may change

- The script's flags and the YAML's fields, together with `wheels.install.read_wheels` (the one reader both sides
  use) and both test files.
- What must not change: the install names each chosen wheel by its file; the check runs the shipped script; a rerun
  keeps the user's `install:` values; a dirty project is refused in every scope unless `--force` (record 0025).

---

[The architecture and every decision](../architecture.md#the-decisions)
