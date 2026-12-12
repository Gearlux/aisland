# A snapshot is a copy of the venv with the projects installed from their last commits

[snapshots]

## Context

The workspace's `.venv` installs its projects editable, so a program started from it imports the checkouts. A web
application the person uses is started from the same venv several sessions edit. Measured on one: a file edited under
the running server made an operation unreadable, the page then recorded a run with no folder, and deleting that run's
data left 176 GB behind that blocked every later one; two hours later a merge changed a class under the server and the
next run failed at once. The application was right both times to refuse code that is no longer the file it imported.

What is asked for: a program whose code stays as it is until the person moves it, made in a time one waits for.

## Decision

- **`aisland snapshot create [NAME]`** (`snapshots.py`) copies the `.venv` into `<workspace>-snapshots/<name>/` and
  installs there, not editable, each project the venv reads from a folder, from `git archive HEAD`
  (`wheels.export.export_head`). The projects are asked of the venv (`uv pip list --editable`), not of
  `workspace.toml`: a project installed by hand from anywhere else is read live too, and would go on being.
- **A snapshot is never changed.** There is no `update`: it would change code under the programs running from it,
  which is the failure a snapshot ends. Newer code is another snapshot, named by its time unless the person names it.
- **The copy is `cp -c` on macOS and `cp --reflink=auto` on Linux**: both share the blocks where the file system can and
  copy where it cannot. Every text program's path of the live venv is rewritten to the copy's; a shebang left as it was
  would run the live Python, which imports the checkouts.
- **`aisland run COMMAND…`** takes the newest snapshot, or `--snapshot NAME`. It replaces its own process
  (`os.execve`), so signals, terminal and exit code are the program's. The program must be the snapshot's: one of that
  name on `PATH` is never run instead. `PYTHONPATH` and `PYTHONHOME` are dropped — a session in a worktree has its
  projects on the first — and the snapshot's `bin` is first on `PATH`, so what the program starts is the snapshot's too.
  The line naming the snapshot goes to stderr.
- **`remove` refuses while a program runs from it**, read from the command line and the environment of every process
  (`ps`): a server's workers carry the folder in the environment alone. Nothing `ps` says is ever shown, only the
  process numbers.
- **aisland's own checkout stays editable.** The state of the workspace's services lies in it
  ([0027](0027-from-a-checkout-aisland-finds-everything-from-its-own.md)); an installed copy would look for it in
  `<workspace>/.aisland/` and find no service running.

Measured on a workspace of 34 projects and a 5.6 GB venv, on APFS: 44 s, 0.3 GB. From it a web application served, took
over from a running server with its own `restart`, opened a dataset of 370 recordings, and a one-epoch training ran; no
module came from a checkout.

Rejected:

- **A worktree of the whole workspace** ([0084](0084-a-root-repository-that-records-nothing-and-a-worktree-of-the-whole-workspace.md)):
  it shares the venv, whose installed packages and entry points are the checkouts'.
- **A small venv that holds the projects and reads every other package from the workspace's `.venv`** (a `.pth` file):
  made in seconds, but the next `aisland setup` changes code under what runs there. That suits a test run, which is
  over by then, not a server.
- **A fresh venv by `uv sync` or `uv tool install`**: resolves and may download every framework again, and gives other
  versions than the ones the workspace runs.
- **`aisland run` without a snapshot, making one on the way**: the command that starts a program would take 44 s or a
  second, depending on state the person does not see.

## Consequences

- A snapshot holds the installed environment as it was: a project whose last commits do not fit together gives a
  snapshot that does not work, and the older one is still there to run from.
- The bytes of a snapshot on a file system without clones are the venv's: the person removes the old ones, aisland
  never does.
