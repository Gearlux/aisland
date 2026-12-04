# What each doctor check reads, and how the test report weighs a run

[doctor-checks]

## Context

The doctor must answer on any machine, also when one probe hangs, and the test report proposes which tests leave the
fast run from records made on machines of different speed.

## Decision

- Every probe has a limit and the whole run one budget; a check reads only and never repairs.
- The report proposes; a test changes legs only by an edit to its marker.
- A run's overrun is weighed in test time, against the median of the latest whole fast runs.

## Consequences

- **The checks** (`doctor.CHECKS`, why each exists: record 0014): `opencv`, `huggingface_hub`, `mcp`, `docker-creds`,
  `colima-tls`, `jenkins-java`, `torch-ext-lock`, `tunnel-relay`, `tunnel-connect`, `pylance-memory`,
  `rust-toolchain`. Rules for project authors: aisland rules → "Known Environment Skews — Run `aisland doctor` First".
- **Limits.** Every probe in a process of its own has `PROBE_SECONDS` (120): an import past it fails saying so, the
  VM's TLS probe is inconclusive, and the MCP `doctor` tool still answers (`TestAProbeThatHangsIsGivenUp`). The checks
  run side by side (`run_checks`: a daemon thread each, in a copy of the caller's context) within one budget,
  `BUDGET_SECONDS` (`PROBE_SECONDS` + 30); a check still running past it is a failed line, `not checked: time budget
  spent` (`TestReporting`). A check reads only, so it may run beside the others.
- **`torch-ext-lock`** reads this venv's torch from its metadata (`_torch_version`, never an import). From
  `_TORCH_OS_LOCK_SINCE` (2.14.1) it passes saying why; an older torch fails on a lock older than two minutes, only
  in this Python's own folder (`py<ver>_*`) (`tests/test_doctor_torch_extension_lock.py`).
- **`pylance-memory`** reads the newest `Python Language Server.log` under `_vscode_logs_root()` of a window opened on
  the workspace (picked by its `Starting service instance … for workspace "<root>"` line; an unreadable log is passed
  over). A `JavaScript heap out of memory` line with no `Client: Running with node:` after it fails with
  `"python.analysis.nodeExecutable": "auto"`; after one, a crash fails with `"python.analysis.nodeArguments"`
  (16 GB); a start on its own Node.js after the last crash passes. Both settings are `"scope": "machine"`, so the
  remedy names the user settings. No log (a remote machine) passes with a note (`tests/test_doctor_pylance_memory.py`).
- **The report proposes only tests the project still has** (`stats_report._Present` reads the nodeid's file with
  `ast`, never an import or a collection; what it cannot tell counts as present; `failed` keeps every test). A test its
  file marks `slow` counts as slow whatever its last run recorded; one an earlier fast run ran and the latest whole
  fast run did not counts as slow (`_left_the_fast_run`).
- **Weighing.** The fast run's time is the median of the latest `BASELINE_RUNS` (5) whole fast runs, never the
  window's. The overrun is converted to test time by `_parallel`: the median over the latest `PARALLEL_RUNS` (5) whole
  fast runs of each run's test seconds over its wall time, at least 1: in a parallel run (record 0059) a test moved
  out saves only its share of the wall time. Only the latest runs count, since a project that went parallel
  mid-window ran in one process before (`tests/test_stats_report.py`).
- Where the plugin records (record 0061), how it is turned off (record 0047), and what a run writes (record 0015) are
  their own records. A nodeid and CI's JUnit `classname::name` meet through `junit_address`, pytest's own mapping.
- aisland's own pytest settings live in `[tool.pytest.ini_options]` alone: pytest reads a `pytest.ini` instead of the
  table, and the table is what registers `slow` and the scaffold reads
  (`tests/test_workspace_fast_run_default.py::test_aislands_own_pytest_reads_the_table_that_registers_slow`).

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
