# A long stage of the local pipeline has a time limit, and past it the stage fails

## Context

The local orchestrator builds every project at 01:00 and waits for each build (`build job:`, `wait: true`); nothing
bounded that wait. Measured: the Unit Tests stage of a `labels.local` build waited 108.9 min on a test waiting for a
SIGINT that Jenkins' background shell ignores, until a hand `kill` ended pytest; it held the orchestrator "building"
from 01:00 into the afternoon, and the morning report could only say "still building". Healthy stages over six prior
nights were small and steady: Unit Tests at most 6.0 min, Slow Tests at most 29.6 min, examples and notebooks under
2 min.

The killed build also showed that pytest killed before it writes `--junitxml` leaves the previous build's
`test-report.xml` in the checkout, and the `junit` step recorded the previous build's passed cases for it.

## Decision

- **Each stage of `Jenkinsfile.local` that runs the project's own code has a time limit** from one table,
  `ci_scaffold.STAGE_LIMITS` (Unit Tests 15, Slow Tests 60, Verify Examples 15, Verify Notebooks 15 min — about twice
  the longest healthy run; Node Tests 10, Rust Tests 15, Rust Examples 15), and so has the one that takes the commits
  (15; record 0099). Initialize and the quality gates run
  tools, not the project's code, and get none. The wait for an executor is not counted.
- **Past its limit the stage FAILS**, naming itself and the limit (`TIMED_OUT_MESSAGE`). Measured on probe jobs with
  a 1 min limit around a shell ignoring SIGINT: a per-stage `timeout` turned into `error(...)` ends the stage FAILED,
  the build FAILURE, the post block run and the next stages skipped. Rejected: one whole-build `options { timeout }`,
  which ends ABORTED with Jenkins' own wording, names no stage, skips the `failure` block, and meets the
  orchestrator's `catchError` and the morning report on a path never measured. FAILURE is the path every failing
  project already takes.
- **The helper `limited(stage, minutes, body)`** (`templates/ci/_limited.groovy.jinja`, above `pipeline {`) rethrows a
  `FlowInterruptedException` that arrives before the limit: Abort clicked by hand stays an abort. It needs no sandbox
  approval (`System.currentTimeMillis` and `Closure.call` are generically whitelisted).
- **Each pytest step first removes the report files it writes** (`rm -f test-report.xml coverage.xml`), in both
  Jenkins templates. A timed-out stage then records nothing, and the report finds the timed-out line in the console
  (`nightly._TIMED_OUT`).
- **`ci.yml`'s jobs that run the project's code get `runner_limit(stage)`** = `RUNNER_LIMIT_FACTOR` (3, the user's
  choice) × the stage's limit as `timeout-minutes`, from the same table; without one a hung job holds a GitHub runner
  for six hours. `release.yml` (hand-written) limits its own jobs. The push `Jenkinsfile` gets no limit: it runs on a
  Jenkins nobody has measured.

Rejected: bounding the orchestrator's `build job:` wait instead — the project build would keep its executor for the
rest of the night, and its own record would say nothing.

## Consequences

- The hung process may outlive the stage (Jenkins printed `After 20s process did not stop`); the orchestrator is
  unblocked, and the process is the test's own bug.
- A project whose healthy run grows past its limit fails nightly with the line above until `STAGE_LIMITS` is raised
  and every project re-scaffolded. `aisland tests nightly` says `labels (timed out after 15 min)` and quotes the line.

## Example

```groovy
def limited(String stage, int minutes, Closure body) {
    long started = System.currentTimeMillis()
    try {
        timeout(time: minutes, unit: 'MINUTES') { body() }
    } catch (org.jenkinsci.plugins.workflow.steps.FlowInterruptedException interrupted) {
        if (System.currentTimeMillis() - started < minutes * 60000L) { throw interrupted }
        error("${stage} timed out after ${minutes} min - its limit in Jenkinsfile.local (STAGE_LIMITS in aisland/ci/ci_scaffold.py)")
    }
}
```

```text
ERROR: Slow Tests timed out after 60 min - its limit in Jenkinsfile.local (STAGE_LIMITS in aisland/ci/ci_scaffold.py)
Finished: FAILURE
```

## What you may change

- The numbers in `STAGE_LIMITS` and which stages carry one, as long as the table stays the one source
  (`tests/test_jenkins_scaffold.py::TestALongStageHasATimeLimit`) and the files are regenerated.
- The wording of `TIMED_OUT_MESSAGE`, together with `nightly._TIMED_OUT`
  (`tests/test_nightly.py::test_the_line_the_pipeline_writes_is_the_line_the_report_reads`).
- What must not change: a timed-out stage FAILS, an abort before the limit is rethrown, and every pytest step removes
  its report files first.

---

[The architecture and every decision](../architecture.md#the-decisions)
