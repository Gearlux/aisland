# The local pipeline tests the venv, it does not install

## Context

`aisland jenkins scaffold` emits a `Jenkinsfile.local` per project, seeded into the local Jenkins as
`<project>.local` and run inside the workspace checkout against the shared `.venv` (since record 0099 a second job,
`<project>.committed`, runs it at the last commits, in a folder of their own). An `Initialize` stage that
installed into that venv changed nothing — `aisland setup` already has every project editable-installed from its
checkout — but re-resolved the full dependency set each time. Measured on a slow VPN link: compiler's `Initialize`
took 1430 s to reinstall only compiler, while the gates and tests after it took about 12 s; the installs also
serialised builds on the venv's exclusive lock.

A second queue sat in front: a `<workspace>.local` orchestrator declaring `agent { node { label 'built-in' } }` held
one of the built-in node's two executors for its whole run, though it only triggers jobs, so each "parallel" phase ran
its projects one at a time.

## Decision

- **`Jenkinsfile.local` installs no package.** Installing is `aisland setup`'s job; the pipeline runs the gates against
  the packages of the workspace's venv as setup left them. The folder of the last commits has an environment holding the
  projects alone, made by `aisland jenkins checkout` (record 0099), never by a step of the pipeline.
- **`Initialize` keeps one check** (`_venv_check.groovy.jinja`): the project's distribution must record THIS checkout
  as its source (`direct_url.json`), else the build stops naming `aisland setup`, or `aisland jenkins checkout` in the folder of the last commits. It reads the distribution, not a
  package: nothing is imported, and a project may ship code inside another project's namespace (`detector-yolo`
  installs `detector/yolo/`). It runs `python3 -P`: Jenkins runs inside the checkout, and without `-P` a stale
  `<name>.egg-info` there shadows the venv's record (measured: exit 1 without `-P`, exit 0 with it).
- **The orchestrator declares `agent none`** (`jenkins_job_config.py`); `build job:` needs no node. Only the first
  stage of the one over the last commits, which takes them, holds one, and gives it back before the first phase.
- The runner files (`Jenkinsfile`, `ci.yml`) do install: a runner has no workspace venv.

Rejected: faster installs (resolving only a private package from its index, caching harder) — two owners of the venv,
and still a resolve per build for nothing.

## Consequences

- A project that gains a dependency fails its local build with `ModuleNotFoundError` until `aisland setup` has run:
  the intended signal.
- `Jenkinsfile.local` carries no dependency list and reads no source or selection, so no `aisland workspace
  configure` change rewrites it (record 0001).
- Nothing holds the venv lock, and a phase's builds run in parallel, bounded by the node's executors.

## Example

```text
compiler -> /home/you/acme/compiler                                                                              # exit 0
compiler is not installed from /home/you/acme/compiler (found: file:///Users/you/other/compiler) - run `aisland setup`   # exit 1
```

## What you may change

- What counts as "this checkout", as long as the check imports nothing, keys on the distribution and does not let the
  working directory decide (`tests/test_jenkins_scaffold.py::TestTheLocalPipelineInstallsNothing` runs the emitted
  shell from a checkout with a stale `egg-info`).
- The orchestrator's phase layout. What must not change: its phases hold no executor (`tests/test_orchestrator_executor.py`),
  and `Jenkinsfile.local` gains no install step.

---

[The architecture and every decision](../architecture.md#the-decisions)
