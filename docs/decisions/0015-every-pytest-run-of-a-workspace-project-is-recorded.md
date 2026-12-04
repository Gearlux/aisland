# Every pytest run of a workspace project is recorded, and the split is read from the record

## Context

The workspace splits each project's tests into a fast run (plain `pytest`, within five minutes) and a slow run
(`pytest -m slow`), and keeps in the fast run only the integration tests that break (user ruling, aisland rules →
"Two Test Runs"). Both halves are measurements — how long a test takes, how often it fails. The local Jenkins keeps a
record, but of the wrong runs: code reaches CI only after it passes on the developer's machine (of 351 builds, 11 had
a failing test). The breaks that decide the fast run happen in the runs nobody kept: those agents and developers
make while they work.

## Decision

`aisland/pytest_stats.py` is the record; `ci/stats_report.py` reads it.

- **A pytest plugin, installed by entry point** (`pytest11` → `aisland_test_stats`), so every run in the workspace
  `.venv` loads it. It records a run only when pytest's rootdir is a project of an aisland workspace (record 0061) — a
  `pytester` project is not a run of the project — and never inside a Jenkins build (`JENKINS_URL` set): Jenkins keeps
  its own JUnit record and the report reads that. Each run appends one write to
  `<data>/test-stats/<project>/<date>.jsonl`: a line for the run (its leg — `fast`, `slow`, `all`, `other` — from the
  `-m` expression; whether it was the whole leg; wall seconds; exit status; commit) and a line per test (seconds over
  setup, call and teardown; the worst phase's outcome; its `slow` mark). Day files past `RETENTION_DAYS` (90) go.
- **The plugin never costs a run its result.** It imports only the standard library (it loads in every pytest start)
  and a record it cannot write is one printed line.
- **`aisland tests report <project>`** merges the local lines with the Jenkins builds' JUnit records (`junit_address`
  maps a nodeid as pytest's own JUnit writer does) and answers the rule's questions: the median whole fast run against
  `FAST_RUN_BUDGET_SECONDS`, the slowest fast tests, the failures, the never-failed fast tests that would cover an
  overrun, the slow tests that failed. `--json` prints the same `StatsReport`. Its weighting: record 0092.
- **The report proposes, it does not move.** A test changes leg by a reviewed edit to its `@pytest.mark.slow` (or a
  project's own fast sample list). Rejected: deselecting by history at collection time — the leg would change between
  two runs of one commit, and nobody could read from the code what the fast run holds.
- Rejected: CI only (the "breaks" column stays almost empty); a committed statistics file (every run dirties the
  tree).

## Consequences

- A recorded run costs one `git rev-parse` and one append. The records are per machine and git-ignored.
- A partial run (a file, `-k`, `-x`, `--lf`, `--deselect`) records its tests but its wall time never counts as the
  fast run's. An xdist worker records nothing; its controller does. One run opts out with `-p no:aisland_test_stats`.
- **The slow half fills because the local orchestrator builds every project at 01:00** (`NIGHTLY_CRON`):
  development and `/ship` run only the fast run. Only that run asks for the slow tests; a manual build is the fast run
  (user ruling). Project jobs learn it from the `SLOW_TESTS` parameter the orchestrator passes, since a downstream job
  cannot see its upstream's cause. Rejected: a second, nightly-only orchestrator (two project lists to keep in step).
  A machine asleep at 01:00 misses that night.
- **Jenkins reports a night; an AI agent moves the tests** (user ruling). `aisland tests nightly`
  (`services/nightly.py`), run by `<workspace>.nightly-check` at 09:30 on weekdays (`NIGHTLY_CHECK_CRON`), writes the
  night's report, notifies, and turns red when a night failed or had no run; moving a test needs judgment (a timeout
  under load is no caught break), so an agent's scheduled task does that. Rejected: the agent's task alone (it runs
  only while its app is open, and Jenkins showed nothing); Jenkins alone (no judgment).

## Example

```console
$ aisland tests report canvas
canvas - the last 30 days: 4 local runs, 3 Jenkins builds
Fast run: 6m 10s (median of 2 whole runs; last 6m 02s) - budget 5m 00s, 1m 10s over

Move to the slow run (never failed, slowest first) to fit 5m 00s:
      40.2 s  tests/test_app.py::TestPaletteAndForm::test_the_form_gives_every_node_its_parameter_schema
```

## What you may change

- The budget (`FAST_RUN_BUDGET_SECONDS`, only with the user: it is their ruling), the retention, the default window;
  what the report lists and its wording (`render_report`, `tests/test_stats_report.py`).
- What must not change: the plugin records only workspace projects' own runs, never fails a run, and never moves a
  test between legs; a test's leg is the code's `@pytest.mark.slow`.

---

[The architecture and every decision](../architecture.md#the-decisions)
