# The local Jenkins also builds the last commits

Status: approved in conversation. Scope: aisland, then every project's `Jenkinsfile.local` written again.

## Intent

A local build runs in the folders people work in. A file saved half way fails a build that has nothing to do with it,
and a build that takes an hour tests a different state at its end than at its start. The local Jenkins must be able to
test what is committed on this machine, pushed or not, and nothing else — beside the builds of the live folders, in
which a change is checked before it is committed.

Not a goal: making a busy machine faster.

## Two jobs per project

| | `<project>.local`, `<workspace>.local` | `<project>.committed`, `<workspace>.committed` |
|---|---|---|
| Tests | the live folders, uncommitted work included | each project's last commit |
| Runs in | the workspace | `<workspace>-committed` |
| Runs when | started by hand | at 01:00, and by hand |

Both are the one `Jenkinsfile.local`, which reads off its job's name which folder it builds in. Only the second takes
the commits first. The morning report reads the second's nights.

## Approaches

| Approach | Why (not) |
|---|---|
| **A second folder beside the workspace, brought to the last commits at the start of a build** (picked) | One state for the whole build; caches stay between builds; nothing to push |
| Each job clones its own project and takes the others from the workspace | A project's dependencies would still be the live folders |
| A git worktree per project | A worktree locks its branch and shares the clone's index of worktrees; a build would change the clones people work in |

For the second folder's Python:

| Approach | Why (not) |
|---|---|
| **A small environment holding the projects alone, the other packages read from the workspace's `.venv`** (picked) | 6 s, 2 MB; what setup installed stays the one set of packages |
| A whole environment from `uv pip freeze` | Offline it failed on a package no longer in uv's cache; online it resolves again on every build |
| A copy of `.venv` | 51 s and 144,356 files, its scripts still naming the workspace's Python |

## Mechanism

- **The folder** is `<workspace>-committed`, beside the workspace as `<workspace>-worktrees` is. It holds a repository
  per project at the live clone's `HEAD`, fetched from the clone itself, on no branch; the workspace's own files (the
  root project's, or the root repository's); this machine's settings of the workspace; a link to `.env`.
- **`aisland jenkins checkout`** brings it there: fetch, check out, remove what is neither tracked nor ignored, so
  build caches stay. Then it makes the environment again, so the programs always match the commits. It prints each
  project's commit and the number of uncommitted files left out.
- **The environment:** `uv venv` on the workspace's Python, every project installed editable with `--no-deps`, a
  `.pth` file naming the workspace's `site-packages` (read after the projects; a `.pth` inside it is not processed, so
  the live editable installs stay out), and the workspace's programs with the new Python in their first line.
- **Node packages:** a folder whose tests run gets a copy of the live `node_modules`, taken again when npm's record of
  them differs. Never a link: an `npm ci` in the copy would empty the live folder.
- **One state per build.** The folder's marker lists the builds using it. A checkout changes nothing while one of them
  still runs: it keeps the commits and says whose they are. So the orchestrator's project jobs keep the
  orchestrator's, and a project job started by hand takes the newest.
- **The pipelines:** in a `.committed` job `Jenkinsfile.local` builds in `<workspace>-committed/<project>`, its first
  stage runs the checkout, and `WORKSPACE_ROOT`, `PROJECT_ROOT`, `VIRTUAL_ENV` and `PATH` name the copy. The
  orchestrator over those jobs gets the same first stage; it holds an executor for that stage alone.
- **The morning report** says it when a night built no project because that first stage failed.

## Limits

- The checkout is the workspace's own aisland: a half-finished edit there can stop a build at its start.
- Rust builds start from nothing once and fill a `target/` of their own.
- A package missing from the workspace's `.venv` is missing here too: `aisland setup` is still the one who installs.

## Proof

Tests for each rule above; a real checkout of a workspace of 35 projects; a Jenkins of its own, in a scratch folder,
running the generated pipelines.
