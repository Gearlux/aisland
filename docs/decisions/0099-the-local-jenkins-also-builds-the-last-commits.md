# The local Jenkins also builds the last commits, in a folder of its own

## Context

The local pipelines ran in the folders people work in (record 0012). A file saved half way failed a build that had
nothing to do with it, and a build of every project, which takes an hour, tested another state at its end than at its
start: a project built late met a dependency changed since the first one passed. Nothing said which state a result
belonged to.

Two questions were answered by one job. *Does my change work?* is asked before a commit, of the folder as it is. *Does
what is committed work?* is asked of every project at once, and of one state: what is committed on this machine, whether
it is pushed or not.

## Decision

- **Each project has two jobs, and the workspace an orchestrator over each set.** `<project>.local` builds in the live
  folder, as it always did; `<project>.committed` builds the last commit in the folder below
  (`jenkins_job_config.LOCAL`, `COMMITTED`; `jenkins_jobs._seed_local_job`).
- **One file, `Jenkinsfile.local`, is both.** It reads off its job's name which of them it is
  (`_local_folder.groovy.jinja`: `lastCommits`, `buildFolder`), so a stage is never added to one and forgotten in the
  other.
- **The nightly run is `<workspace>.committed`'s**, and so is the morning report: a file saved half way never fails the
  night. `<workspace>.local` has no timer. The dashboard, the menu and `aisland tests report` read both sets.
- **The folder of the commits is `<workspace>-committed`, beside the workspace.** `aisland jenkins checkout`
  (`services/jenkins_checkout.py`) brings it to each live clone's `HEAD`, and names each project's commit and the
  number of uncommitted files it left out. What was there in another project's name is taken away; a folder of that
  name aisland did not make is refused.
- **What it holds is a copy of the workspace at its commits** (`committed.take`): a repository per project, fetched
  from the live clone itself and on no branch; the workspace's own files; this machine's settings of the workspace; a
  link to `.env`; a copy of each `node_modules` a project's tests run on — never a link, since an `npm ci` in the copy
  would empty the folder people work in. Files git ignores stay, so a build's caches serve the next one.
- **Its environment holds the projects alone** (`committed.make_environment`): made anew each time, every project
  installed editable without its dependencies, the workspace's `site-packages` named by a `.pth` file read last. Python
  reads no `.pth` file inside a folder another one names, so the workspace's editable installs, which name the live
  folders, stay out. `aisland setup` stays the only one that installs a package.
- **One state per build.** The folder's marker (`.aisland-committed.json`) lists the builds that use it. A checkout
  changes nothing while one of them still runs, and says whose commits it keeps. Whether a build runs is read from its
  `build.xml` in the Jenkins home: a Jenkins that asks for a login answers no question. So every project of a run of the
  orchestrator is built at the commits the run started with, and a project built by hand gets the newest ones.
- **The pipelines take the commits themselves.** The `.committed` orchestrator and jobs start with the stage *Take the
  commits*, which a `.local` job skips; `Jenkinsfile.local` gives every step the folder it builds in as its workspace
  (`WORKSPACE_ROOT`, `PROJECT_ROOT`, `VIRTUAL_ENV`, `PATH`). The stage has a limit in `STAGE_LIMITS` (record 0013). The
  orchestrator holds an executor for that stage alone; its phases hold none (record 0012).
- **A night that built no project is a failed night** (`NightlyRun.built_nothing`): when the first stage fails there is
  no project's failure to report.

Rejected: the last commits only, with `aisland check` for the rest (a session then has no build of its change before it
commits it); a second Jenkinsfile for the commits (two files to keep alike in every project); a git worktree per
project (it locks the branch people work on and shares their clone's index of worktrees); each job cloning its own
project alone (its dependencies would still be the live folders); a whole environment made from `uv pip freeze` (it
resolves again on every build, and failed offline on a package uv no longer kept); a copy of the whole `.venv` (51 s
and 144,356 files, its scripts still naming the workspace's Python).

## Consequences

- Measured on a workspace of 35 projects: the first checkout took 57 s and 950 MB, the next ones 12 s, the environment
  in them 6 s and 2 MB.
- The checkout runs the workspace's own aisland, so a half-finished edit there can stop a build at its start.
- A Rust project builds from nothing once and fills a `target/` of its own.
- A package the workspace's `.venv` lacks is missing here too: the build fails with `ModuleNotFoundError` until
  `aisland setup` has run (record 0012).
- A run of both sets at once shares the node's two executors, so each takes longer.
- A `.local` build still tests what somebody is editing: only a `.committed` one answers for the commits.

## Example

```text
$ aisland jenkins checkout
==> The last commits of acme, in /home/you/acme-committed:
  - compiler  4f1c2ab
  - lib       9d03e71  2 uncommitted files left out
$ aisland jenkins checkout          # while the nightly run builds
==> The commits stay as they are: acme.committed #26 is building them.
```

## What you may change

- What the folder holds beside the projects, and how the environment is made, as long as nothing in it is a link a
  build could write through into the live folders, and no live folder is imported (`tests/test_jenkins_checkout.py`
  runs the environment's own Python).
- The folder's name: `jenkins_checkout.SUFFIX` and the templates' `buildFolder` together, and the jobs' names:
  `jenkins_job_config.COMMITTED` and the templates' `lastCommits` together
  (`tests/test_jenkins_scaffold.py::TestOneLocalPipelineHasTwoJobs`).
- What must not change: a `.committed` build tests one state from its start to its end and only reads the live folders,
  and a change can be built before it is committed.

---

[The architecture and every decision](../architecture.md#the-decisions)
