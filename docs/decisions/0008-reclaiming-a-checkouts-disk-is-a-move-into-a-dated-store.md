# Reclaiming a checkout's disk is a MOVE into a dated store, and it is per-project

## Context

A checkout accumulates gigabytes git never sees: `.venv/`, `build/`, `.mypy_cache/`, `runs/`, downloaded
checkpoints. Measured: `vision` alone carried 1.4 GiB across 48 ignored entries, invisible to `git status`.
`git clean -Xdf` was rejected for one reason: an ignored path can be load-bearing — aisland's `bin/` holds provisioned
binaries, its `data/` every service's state, the workspace `.env` makes `$DATA_ROOT` resolve. Deleting them is
recoverable only by re-provisioning, and the mistake is found after the delete. The store is on the same filesystem,
so a move costs the same for a 2 GiB `.venv` as for an empty folder.

## Decision

`aisland clean <project>` **renames** every git-ignored path into the backup store
(`<data>/backups/<project>/<YYYYMMDD-HHMMSS>/files/`, mirroring its path in the project) and writes a
`manifest.json` beside it. Space is reclaimed by the **retention sweep** that runs on every invocation, before the
move: backups older than `--keep-days` (default 7) are deleted, across all projects, so a run on a full disk frees the
expiring space first.

- **One project per run, no `--all`**, and the workspace root refused: "every ignored file in the workspace" is the
  shared `.venv`, every service's data and the `.env`, from a command whose name sounds routine.
- **Discovery is `git status --porcelain --ignored -z`**: `--ignored` collapses a fully ignored folder into one entry
  (a 30k-file virtualenv is one rename), `-z` keeps a name with a space or newline exact.
- `aisland backups list|restore|prune` is its own group: it acts on the store, `clean` on a working tree.

Three invariants protect the destructive half:

| Invariant | What it prevents |
|---|---|
| The project folder must BE its repository's root (`rev-parse --show-toplevel` equality) | `git status` run inside a repository reports THAT repository's ignored set: a name resolving to a plain subfolder would clean the enclosing tree |
| An ignored entry containing the backup store is split into its children (`_split_around`) | `aisland clean aisland`: `data/` is ignored wholesale and the store is inside it, so the collapsed entry **contains the destination** |
| The sweep deletes only folders whose name parses as `STAMP_FORMAT` | anything a person dropped under the store; it is also why an interrupted run (no manifest) still expires, and why an mtime, which any write underneath changes, is not the clock |

Restore **moves** as well and consumes the backup (manifest rewritten, an emptied backup removed):

- A path the project has a **different** copy of is skipped, never clobbered, and the command exits 1 — usually a
  cache or `.venv` that rebuilt itself, the copy to keep. `--force` replaces instead, after asking.
- A path with an **identical** copy is reported `already`, the backup copy dropped, exit 0. Because that deletes
  data the comparison is real: size and file count, then the path set, then byte for byte; any `OSError` means "not
  the same". An rsync-style size+mtime check was rejected: the case is a path put back with `cp -R`, which restamps
  every file.
- The **manifest** is the granularity: a backed-up `data/jenkins` merges into a `data/` the project has re-created,
  where a top-level walk would collide with `data` itself. A manifest-less backup falls back to the top level.

## Consequences

- A clean is undoable for `--keep-days` days, by `aisland backups restore` or a plain `cp -R` of `files/` — the
  reason the payload mirrors the tree instead of being an archive: recovery needs no tool and survives this code
  being what broke. `clean` prints both forms.
- Disk usage stays until expiry; `--keep-days 0` is the escape hatch on a full volume. The manifest's `bytes` is what
  the sweep reports as freed, so it never re-walks an expiring tree.
- Cleaning `aisland` takes away its provisioned `bin/` and every service's `data/`: honest behaviour for "move what
  git ignores", documented rather than special-cased. `aisland services reset` wipes a service's subfolder, never the
  whole `data/` tree, so backups survive it.

## Example

```bash
aisland clean vision --dry-run     # the plan + which backups expire; nothing changes
aisland clean vision               # confirm, sweep, move
aisland backups restore vision     # put it back
```

```text
Moved 48 entries (1.4 GiB) into .../aisland/data/backups/vision/20260804-164945
Restore with:  cp -R .../backups/vision/20260804-164945/files/. /home/you/acme/models/
```

## What you may change

- The retention window, the manifest's fields and the output format. A new manifest field is cheap; relying on one
  being present is not — an interrupted clean leaves no manifest, and sweep and restore work without it.
- Moving the store out of aisland's `data/` means revisiting `_split_around`, which exists because the store lives
  inside a project that can itself be cleaned.
- What must not change: move instead of delete on both sides, one project per run, the toplevel-equality guard,
  restore's skip-don't-clobber default, and a sweep that deletes only what it created.

---

[The architecture and every decision](../architecture.md#the-decisions)
