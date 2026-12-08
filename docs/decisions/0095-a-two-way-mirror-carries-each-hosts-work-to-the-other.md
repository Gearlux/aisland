# A two-way mirror carries each host's work to the other

## Context

Record 0024 makes a mirror a copy: it only receives the primary's state, and a commit pushed straight to it stops
that branch's sync until someone merges it into the primary by hand. Some projects are worked on at both hosts — a
team commits to the Bitbucket copy while the GitHub one stays where the workspace clones from — and there every
commit made at the mirror is a refusal and a manual merge.

## Decision

- A project's `mirror-direction` says which way its sync goes: `push` (the default, record 0024) or `two-way`. It is
  a key of the `mirror` plugin, in both layers like the URL (`workspace.toml`; this machine's
  `aisland.mirror.<project>.mirror-direction`), set with `aisland workspace configure mirror set … --direction`.
  `set` without `--direction` leaves the layer's direction as it is, so a new URL never turns a two-way mirror into
  a copy; the default is never written to the file.
- The primary keeps its place: `git pull-all` fetches it and `git push-all` pushes to it; only the sync talks to the
  mirror. A two-way sync is what brings the mirror's commits into the primary.
- A two-way sync carries every branch either host has (`dev/main` and `main` first, the local branches listed as in
  a one-way sync): a branch on one host is created on the other, a branch one host is behind on is fast-forwarded
  there, and a branch both hosts moved is merged when it merges without a conflict and refused, naming the merge to
  run, when it does not.
- The merge is built from the two hosts' commits alone — `git merge-tree --write-tree`, then `git commit-tree` with
  the primary's commit as first parent — so the checkout's work tree, index and branches are never touched, and a
  dry run reports `to merge` from the same `merge-tree` without writing a commit.
- The primary is pushed first, `--atomic`; when it refuses (a push landed meanwhile) nothing goes to the mirror, so a
  merge commit never reaches the mirror alone, and the next sync starts over from both hosts' state. The mirror's
  push keeps record 0024's leases.
- Tags: a tag on one host only is pushed to the other; a tag that differs is refused, never overwritten.
- What record 0024 forbids still holds both ways: no force, no delete, no tag overwrite; and a mirror's commit on the
  history a wheels prune rewrote never reaches the primary (refused, with record 0079's cherry-pick for a branch the
  primary has too).
- `/pull-all` runs `aisland workspace mirror sync --two-way` before `git pull-all`, so what was pushed
  to the mirror reaches the checkout in the same pull; `/push-all` and `/ship` keep syncing every mirror last.

## Consequences

- Both hosts accept work, and they converge at each sync; between syncs they differ.
- A conflicting change made on both hosts stops that branch's sync until someone merges it in a checkout and pushes
  the merge to the primary.
- A merge commit names the sync's machine user as its author (`git commit-tree` uses the git identity there); a
  machine with no identity is refused with git's message.
- A two-way sync pushes to the primary — `/pull-all` does too, through it — but only commits one of the two hosts
  already has, never a local one.
- A sync costs up to five network round trips per project (two `ls-remote`, the fetches, two pushes).

## Example

```bash
aisland workspace configure mirror set models https://bitbucket.example.com/scm/team/models.git --direction two-way
aisland workspace mirror sync
```
```
==> models ⇄ https://bitbucket.example.com/scm/team/models.git
    dev/main     merged (2 from the primary, 1 from the mirror), pushed to both
    main         in sync
    feature/csv  pushed to the primary (new branch)
    tags         in sync
```

## What you may change

- The wording of the rows and of the merge commit's message, in `aisland/workspace/mirrors.py` with
  `docs/sources.md` and `tests/test_mirrors.py`; `/push-all`, `/ship` and `/pull-all` quote the rows.
- What must not change: the primary stays `origin`; the merge never touches the checkout; the primary is pushed
  first and atomically, and the mirror not at all when it refuses; no force, no delete, no tag overwrite.

---

[The architecture and every decision](../architecture.md#the-decisions)
