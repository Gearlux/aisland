# What each doctor check reads, and how the test report weighs a run

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [doctor-checks]

## Context

The doctor must answer on any machine, also when one probe hangs, and the test report proposes which tests leave the
fast run from records made on machines of different speed.

## Decision

- Every probe has a limit and the whole run one budget; a check reads only and never repairs.
- The report proposes; a test changes legs only by an edit to its marker.
- A run's overrun is weighed in test time, against the median of the latest whole fast runs.

## Consequences

- A recurring environment skew becomes a `check_*` in `doctor.py`, listed in `CHECKS`, not just a note. Checks:
  `opencv`, `huggingface_hub`, `mcp`, `docker-creds`, `colima-tls`, `jenkins-java`, `torch-ext-lock`, `tunnel-relay`,
  `tunnel-connect`, `pylance-memory`, `rust-toolchain` (rules for project authors: aisland rules → "Known Environment Skews — Run `aisland doctor` First").
  [doctor]
  - Cheap, read-only, specific; a failure carries a copy-pasteable remedy (`tests/test_doctor.py`).
  - Imports run out-of-process (`_import_probe`); `run_doctor()` exits 0/1. Every probe in a process of its own has a
    limit, `PROBE_SECONDS` (120): an import past it fails saying so, the VM's TLS probe is inconclusive; the MCP
    `doctor` tool must answer (`TestAProbeThatHangsIsGivenUp`). The checks run side by side (`run_checks`: a daemon
    thread each, in a copy of the caller's context) within ONE budget for the run, `BUDGET_SECONDS`
    (`PROBE_SECONDS` + 30): a check still running past it is `not checked: time budget spent`, a failed line
    (`TestReporting`). A check reads only, so it may run beside the others.
  - Each check names the invariant it mirrors (`opencv` ↔ `uv_config._ROOT_UV_BASE`). A probe that cannot run passes
    with a note. Never boot a VM (state from `DockerService.is_running()`). Not a venv linter: `pip check`'s nominal
    lines are not breakage.
- `torch-ext-lock` judges THIS venv's torch, read from its metadata (`_torch_version`, never an import): torch >=
  `_TORCH_OS_LOCK_SINCE` (2.14.1) builds under an OS lock a killed process releases, so the check passes saying so; an
  older torch fails on a lock older than two minutes, only in this Python's own folder (`py<ver>_*`)
  (`tests/test_doctor_torch_extension_lock.py`).
- **`pylance-memory` reads the newest language-server log of a VS Code window opened on the workspace** (`Python
  Language Server.log` under `_vscode_logs_root()`, the window picked by the workspace root in its `Starting service
  instance … for workspace "<root>"` line; an unreadable log is passed over). A `JavaScript heap out of memory` line
  with no `Client: Running with node:` after it fails with the user-settings line `"python.analysis.nodeExecutable":
  "auto"`; after one, a crash fails with `"python.analysis.nodeArguments"` (16 GB); a start on its own Node.js after
  the last crash passes saying when. Both settings are `"scope": "machine"`: the remedy names the USER settings, never
  the workspace file, and aisland never writes the user's VS Code settings. No log (a remote machine) passes with a
  note (`tests/test_doctor_pylance_memory.py`).
- The `colima-tls` fix stays manual and doctor-guided. Never auto-install the network's CA or prompt for it: that would
  silently trust whoever intercepts TLS on any network.

- **The plugin records only in an aisland workspace.** [test-stats-workspace] `locations.is_workspace`: from a checkout
  always; from a wheel a folder holding `workspace.toml` or `.gitmodules` (`WORKSPACE_MARKERS`), or the one
  `AISLAND_WORKSPACE` names. A lone repository gets nothing written beside it, and `aisland workspace test-stats
  on|off` refuses there; `--machine-only` refuses where the workspace is no git repository.
- It records a run only when pytest's rootdir is `<workspace>/<project>` (a submodule, or a project folder of a
  workspace without `.gitmodules`); never a `pytester` tmp project, and never a Jenkins build (`JENKINS_URL` set:
  Jenkins' own JUnit record is the CI half the report reads).
- It never costs a run its result: standard library only (no `aisland.paths` import — it loads in every pytest start),
  one append per run, a failed write is one printed line, and so is any other error of its own — `pytest_configure` and
  the recorder's hooks catch `Exception` and print `aisland test stats: this run was not recorded (<error>)`.
- **Recording can be turned off, never removed.** `aisland workspace test-stats on|off [PROJECT…] [--machine-only]`
  (`recording.py`): committed `[workspace] test-stats = false` (no project named: every project, those added later
  included) or a project's own `test-stats` where it differs; this machine `aisland.test-stats.default` /
  `aisland.test-stats.<project>.record`, which wins; a committed switch drops this machine's choice for what it names.
  The plugin reads it with the standard library (`pytest_stats.recording`; a file it cannot read = recorded) and the
  report says a project is off with the command that turns it on [test-stats-switch] (`tests/test_recording.py`).
- The data folder is resolved like `paths.data_dir()`; after touching the entry point, `uv pip install -e ./aisland
  --no-deps`. A nodeid and CI's JUnit `classname::name` meet through `junit_address`, pytest's own mapping.
- The report proposes moves; nothing moves a test between legs but an edit to its `@pytest.mark.slow` (or a
  `FAST_SAMPLE`). Never deselect by history at collection time. It proposes only tests the project still has
  (`stats_report._Present` reads the nodeid's file with `ast`, never an import or a collection; anything it cannot tell
  counts as present; `failed` keeps every test), and a test its file marks `slow` now counts as slow whatever its last
  run recorded. The overrun is weighed in test time (`_parallel`: the median over the latest `PARALLEL_RUNS` (5) whole
  fast runs of each run's test seconds over its wall time, at least 1), and the fast run's time is the median of the
  latest `BASELINE_RUNS` (5) whole fast runs, never the window's; a test the project still has that an earlier fast
  run ran and the latest whole fast run did not counts as slow (`_left_the_fast_run`).
- **aisland's own fast run is PARALLEL — `-n 4` in `addopts`, `pytest-xdist` in `dev`** (four is a GitHub runner's
  cores). The plugin records an xdist run as ONE whole run. A test file still passes alone (`-n 0` runs it in one
  process) (`tests/test_workspace_fast_run_default.py::test_aislands_own_fast_run_is_parallel`).
- A project that registers `slow` sets `addopts = "-m 'not slow'"`. aisland's own pytest settings live in
  `[tool.pytest.ini_options]` alone, never a `pytest.ini` (pytest reads a `pytest.ini` INSTEAD of the table, while the

## Example

```text
$ aisland doctor                  # every check, side by side; exit 1 when one fails, its line carrying the remedy
$ aisland tests report models     # what the fast run costs, and the tests it proposes to mark slow
```

## What you may change

The limits (`PROBE_SECONDS`, `BUDGET_SECONDS`, `PARALLEL_RUNS`, `BASELINE_RUNS`) with a measurement. Not: a check that
writes, boots a VM or installs a certificate, or a test deselected by its history at collection time.

---

[The architecture and every decision](../architecture.md#the-decisions)
