# Project sources are a two-layer registry, and only the committed layer reaches a committed file

[sources]

## Context

Once a project is published to PyPI *and* carries more than one interesting branch, "which build of it am I
depending on?" is a real question. The files that must react to it are almost all **tracked**: a per-machine choice
that rewrote them would make `git status` dirty differently on every machine, and a shared choice nobody could
deviate from would stop one machine from developing a project the other consumes.

## Decision

A source is one of three kinds, the closed `Literal` `SourceKind`:

| kind | working tree | pinned by |
|---|---|---|
| `local` | checked out at `ref` | a branch/tag you can edit |
| `github` | none (deinit'd) | a branch/tag on the remote |
| `pypi` | none (deinit'd) | a release version |

`local` and `github` are the same pin at two levels of commitment. Naming them `git` and `github` was rejected: two
commands three characters apart, one keeping a checkout and the other deleting it. Call sites branch on the derived
predicates (`REF_KINDS`, `DETACHED_KINDS`, `ProjectSource.detached`), never on a kind by hand.

Configuration has **two layers**, as for `active`, both set with `aisland workspace configure source set|unset
[--machine-only]` (record 0035):

| layer | storage | committed |
|---|---|---|
| default | the project's table in `workspace.toml`: `source`, `version`, and `distribution` only where it differs from the name; a git source's ref is the project's own `branch` | yes |
| override | `git config --local aisland.source.<project>.source\|branch\|version` | no |

Each artifact reads exactly one layer:

| artifact | reads | why |
|---|---|---|
| `Jenkinsfile`, `ci.yml` | **neither** — asks PyPI "is this dep released?" | tracked and shared: a developer's source or `ref` must not reach another consumer's CI |
| `Jenkinsfile.local` | **nothing** | installs nothing; it tests the `.venv`, where the effective source was applied (record 0012) |
| `*.code-workspace` `folders` | effective, through the checkout | generated per machine, gitignored |
| submodule checkout, shared `.venv` | effective (override ?? committed) | untracked machine state — the point of an override |

**CI reads no source and no `ref`.** Two readings were rejected:

- *The `ref` in a tracked file* conflated "which commit do I depend on" (shared) with "which commit am I editing"
  (personal): a routine `--ref` switch rewrote seventeen projects' CI.
- *"Is this dep `pypi`-sourced?"* describes one machine's checkout, not the dependency: switching corelib to `local`
  to fix bugs made every consumer's committed CI install it from GitHub `main` (sixteen projects, twice).

User ruling: CI "should always point to released packages, and to GitHub for non-released ones". The scaffolder asks
`pypi.released_on_pypi(dep, owner)` — a final, non-yanked version whose metadata points at `github.com/<owner>/`, the
owner of the dependency's own remote (record 0045) — and clones `DEFAULT_REF` for one that is not released. An
unreachable PyPI raises `ReleaseProbeError` and no file is written. Rejected: a hand-kept "released" list — offline,
but forgetting it at a first release silently keeps a released dependency on GitHub.

A project in neither layer is *unmanaged*; `DEFAULT_REF = "main"` makes it and an explicit `local:main` produce
byte-identical build files.

## Consequences

- **No source change re-scaffolds anything.** A CI file changes at a dependency's first release, picked up by the
  next `aisland jenkins scaffold`.
- **Generating CI needs PyPI.** `released_on_pypi` is cached per process and raises when the index cannot answer:
  committed content must not depend on whether the network was up.
- **A consumer builds against the release of a released dependency, never its `main`.** Using something it has only
  on `main` fails that consumer's CI until the release — the accepted cost of the ruling.
- **A `pypi` switch resolves the distribution name first** (`acme` → `acme-tools`) and persists it in the committed
  layer: the deinit removes the `pyproject.toml` it is read from.
- **Provenance, not existence, is validated.** PyPI names are global; `_pypi_provenance` requires the owner of the
  project's remote in the published metadata, and `_remote_ref_exists` refuses a `github` ref the remote lacks. Both
  are *inconclusive*, not refusing, when the network is unreachable.
- **A detached project keeps its pin in CI**: `ci_scaffold.discover_github_projects` reads the distribution from
  `pyproject.toml`, which an emptied folder lacks, so the committed source's `distribution` is the fallback.
- **Nothing is forced, and a failed apply rolls back.** `git switch` and `git submodule deinit` run without `-f`; a
  dirty submodule refuses and the venv is untouched. `set_project_source` then restores `workspace.toml` byte for
  byte and the override, or every later `aisland setup` would retry a state the tree does not have.
- `activation.reconcile` folds `sources.detached_projects()` (both detaching kinds) into its active set, or the next
  `aisland setup` would re-init a folder the source says is empty.

## Example

```bash
$ aisland workspace configure source set models github --branch dev/main   # from local:main — no CI touched
==> models: committed source set to github:dev/main in workspace.toml
==> models: github @ dev/main (git+https://github.com/acme/models.git@dev/main)
```

```toml
# workspace.toml — the committed layer is the project's own table
[project."models"]
url = "git@github.com:acme/models.git"
branch = "dev/main"
source = "github"
```

## What you may change

- A new source kind extends the `SourceKind` `Literal`; the click `Choice` and the docs table derive from it via
  `get_args`. It decides first whether it carries a `ref` (`REF_KINDS`) and leaves a working tree (`DETACHED_KINDS`).
- A new committed per-project key is a string scalar written through `workspace.file.set_settings` (as
  `write_committed_sources` does) and listed in `sources.COMMITTED_KEYS`, so `workspace.check` does not call it
  unknown.
- The `local` kind's editable install has one spelling, `selection.editable_target`, shared with `setup_workspace`.
  Do not inline a bare `uv pip install -e <dir>`: that is how setting a source to `local` once dropped every extra
  `setup` had installed.
- What must not change: the layer→artifact mapping; that CI reads no source and no `ref`; that an unreachable PyPI
  stops the scaffold; that `Jenkinsfile.local` reads nothing — per-kind branching or any install there restores the
  churn this record removes.

---

[The architecture and every decision](../architecture.md#the-decisions)
