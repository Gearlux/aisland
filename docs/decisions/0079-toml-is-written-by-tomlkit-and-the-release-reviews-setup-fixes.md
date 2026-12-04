# TOML is written by tomlkit, and the release review's setup, wheels and CI fixes

(follows record 0078)

## Context

A release review of setup, the wheels run, the CI scaffold and the workspace model found one class of defect three
times over: a TOML serializer of aisland's own. One pasted strings into `"…"` unescaped and wrote a list of tables as
Python's repr, so one project's `[[index]]` table made the root `uv.toml` — read by every install — unreadable; one
rebuilt the committed `workspace.toml` from its parsed data, so a person's comments vanished; one inserted the
`--extra` block by line and missed the same table written inline or dotted, failing after every wheel was built.

Beside it: writes that fail open or leave work behind (a Jenkinsfile written as validated when the linter answered
403; a failed wheels check leaving the clone's files rewritten; a PyPI wheel without a SHA-256 accepted unchecked;
`.env`'s FIRST assignment replaced while the shell keeps the LAST), and a mirror left on the old history after a
prune, so the next sync named a merge that brought the stripped wheels back.

## Decision

- **tomlkit writes every TOML file aisland writes** [toml-writer] — a base dependency (`tomlkit>=0.12.0`, the floor
  the three writers' tests pass on), kept out of the standard-library-only modules by the `stdlib-only` contract. Reading stays `tomllib` (`pyproject.py`, `workspace.file.read`).
  - `workspace.toml` is EDITED: `render(workspace, name, text)` parses the file as it is and syncs it to the
    `WorkspaceFile` — a key gone is deleted, a changed value replaced where it stands, a new key or project added at
    the end, a value equal to the one written left as written. The how-to (the comment block opening with the file's
    name) is aisland's and rewritten; a file opening with comments of its own keeps them.
  - The `--extra` block is one function, `wheels.extra.edit`: the old blocks out, each table moved into a table of its
    own when the project writes it inline or dotted (tomlkit; the move must change no value), the blocks in, and the
    result read back as the file's settings plus exactly what was generated. `check_extra` runs it on the text as a
    dry run before the first build.
  - The root `uv.toml` is a tomlkit document under the header, read back with tomllib before it is written.
- **A write that cannot be checked is not written as checked.** The scaffold's linter keeps Jenkins' session cookie
  with its crumb; an HTTP error refuses the file, and only an unreachable Jenkins writes it unchecked, saying so. A
  failed wheels check puts `wheels/` and `pyproject.toml` back as they were (`build._Before`) and makes no zip. A PyPI
  file without a digest is refused before it is fetched. The import run stops after `IMPORT_SECONDS` (900), its
  process group killed, naming the module it was importing (each name written to `<result>.progress` first).
- **The mirror after a prune** [mirror-after-prune]. The prune never rewrites another remote's refs — they are that
  host's, and rewritten they would claim it holds commits it has not got — so `--apply` refuses while one reaches a
  version that goes, naming the command that drops them. The sync reads the primary's `refs/wheels-prune/map`
  (`workspace/prune_record.py`, below both layers): a mirror's branch or tag on a commit a prune rewrote receives the
  primary's commit — a descendant of the rewritten twin — leased on the mirror's commit, never fetched; the record
  goes too, so a clone of the mirror can `reset`; commits pushed to the mirror on top of the old history are refused
  with a `cherry-pick` of exactly them. Record 0024's "never force" keeps every other case; the lease is what keeps a push
  made to the mirror meanwhile.
- The rest: `.env` is written under one lock (`atomic.locked`) and its LAST assignment replaced, `export` kept;
  setup reports each project `activation.reconcile` could not bring in line; the MCP client files keep every key but
  `mcpServers`, and one that is no JSON object is reported and left; `aisland wheels`' projects come from
  `Workspace.folders`, a broken `pyproject.toml` raised only where the run needs that project, two projects of one
  distribution refused; the scaffold finds a project by its name, its `workspace.toml` row or its folder (a link
  resolves to its folder), lists the unreleased dependencies by name (the same files on every machine) and measures a
  child package's own subpackage (`coverage`, from `[tool.setuptools.packages.find] include`); `configure <selection>
  set` installs setup's dependency groups; the prune's root pointer leaves a gitlink the user staged; `atomic` fsyncs
  the file before the move and the folder after; every state or committed file of setup and the wheels run goes through
  `atomic.write_text`.

## Consequences

- A person's `workspace.toml` keeps its layout through every setup; a project added by setup is appended, not placed
  by the projects' order.
- A first `--extra` on a project with an inline `optional-dependencies` rewrites that one table as a table of its own.
- Pruning a mirrored project takes one more command (drop the mirror's refs), and the next sync pushes every rewritten
  branch with a lease.
- A failed wheels check leaves no wheels to inspect; the report names what failed.

## Example

```text
$ aisland wheels prune app --apply
Error: app: the refs of remote 'mirror' reach wheel versions the prune strips — drop them first (the next fetch of mirror brings them back): git -C /w/app for-each-ref --format='delete %(refname)' refs/remotes/mirror/ | git -C /w/app update-ref --stdin
$ aisland workspace mirror sync app
==> app → git@github.com:Org/app.git
    dev/main      pushed (the primary's history after a wheels prune)
```

## What you may change

- `IMPORT_SECONDS`, the tomlkit floor (with a run of the TOML writers' tests on it), the wording of every refusal.
- What must not change: no hand-written TOML; a mirror's ref moves without a fast-forward only from a commit a prune's
  record lists, leased; a failed check leaves the clone as it was.

---

[The architecture and every decision](../architecture.md#the-decisions)
