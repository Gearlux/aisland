# Snapshots: a program that keeps its code

The workspace's `.venv` installs your projects editable: a program reads the project folders themselves, for as long as
it runs. That is what you want while you write code, and what breaks a web app you use at the same time — a file
edited under it, or a package a merge renames, and its next click fails.

A **snapshot** is the workspace's code frozen at the last commit of every project. `aisland run` starts a program from
it, and nothing you edit, commit or pull afterwards reaches that program.

```bash
aisland snapshot create
```

```text
Warning: uncommitted work is not in the snapshot: models (2 files)
==> Copying /Users/you/work/acme/.venv
==> Installing 12 projects at the last commit
/Users/you/work/acme-snapshots/2030-05-04-0930
```

```bash
aisland run viewer open photos.yaml
```

```text
viewer from snapshot 2030-05-04-0930
```

`aisland run` takes any program of the `.venv` and gives it everything after its name, as it is. The program runs in the
folder you are in, with your terminal, your environment and its own exit code; only its code comes from the snapshot,
and so does the code of every program it starts. A worktree's `PYTHONPATH` is left out.

## Moving to newer code

A snapshot never changes. Newer code is a new snapshot, and the programs running from the old one keep theirs until you
start them again:

```bash
aisland snapshot create
```

```bash
aisland run viewer restart
```

`aisland run` uses the newest snapshot; `--snapshot` takes another one, for a program that must stay on a known state:

```bash
aisland snapshot create demo
```

```bash
aisland run --snapshot demo viewer open photos.yaml
```

A name is letters, digits, `.`, `_` and `-`; without one it is the date and time.

## What there is

```bash
aisland snapshot list
```

```text
demo  /Users/you/work/acme-snapshots/demo
    commits since: models (4), viewer (1)
    running from it: 4711
2030-05-04-0930  /Users/you/work/acme-snapshots/2030-05-04-0930  (the newest: aisland run uses it)
    commits since: none
    running from it: nothing
```

`commits since` counts what each project committed after the snapshot was made; `running from it` lists the processes.
`--json` prints the same as one object.

```bash
aisland snapshot remove demo
```

A snapshot a program runs from is kept:

```text
Error: /Users/you/work/acme-snapshots/demo is kept: a program runs from it (process 4711). Stop it, or restart it from another snapshot, then remove this one again
```

## What is in one

`<workspace>-snapshots/<name>/`, beside the workspace, holds a `.venv`: a copy of the workspace's, with every project
that one reads from a folder installed from its last commit instead. On APFS, Btrfs and XFS the copy shares its disk
space with the original, so a snapshot costs what changed since; on another file system it is a full copy.

- Uncommitted work is not in it. `create` names the projects that have some.
- The snapshot holds the code and the installed packages, no data: the program reads and writes the same files and
  settings as before.
- In a workspace that has aisland as one of its projects, the `aisland` command of a snapshot is still that checkout's:
  the state of the workspace's services is kept there.
- A command that names the workspace's own `.venv/bin/viewer` starts the live code, as before.
