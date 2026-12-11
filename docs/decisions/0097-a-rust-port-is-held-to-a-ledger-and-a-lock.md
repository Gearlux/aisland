# A Rust port is held to a ledger and a lock

## Context

A project with a Rust crate beside its Python package holds the two together with reference files: the Python side
writes its answers, the crate's tests read them. That says whether the crate still ANSWERS what Python answered when
the files were written. It does not say that Python has since gained a parameter, a method or a module the crate has
no counterpart of, nor which commits a port has to follow; and the differences that are meant live in prose.

## Decision

- A project names its pairs by hand in `rust/parity.toml` (`parity.read_ledger`): Rust files under `rust/`, the
  Python modules or `<module>:<name>` targets they follow, the accepted differences in words, the packages to
  `watch`, and the modules that are `python_only`.
- `aisland parity --accept` (`parity.accept`) writes `rust/parity.lock.json`: per pair the project's commit, each
  Python target's surface and code digest, each Rust file's digest. Accepting is a person's statement; a pair the
  ledger no longer holds leaves the lock.
- `aisland parity` (`parity.check`) compares the present with the lock and names the gravest change of a pair:
  `python gone`, `python surface changed`, `python code changed`, `rust changed`, `same`, `not synced`.
- The Python side is read with `ast`, never imported. The surface (`parity.surface_of`) is one line per public name:
  a function's decorators and signature; a class's decorators and bases, each public method's signature and each
  class attribute. The code digest is the syntax tree without docstrings, so a comment or a reformat changes
  neither.
- A changed body is named by `git log <commit>..HEAD -- <file>` through `gitcmd`, with a line per file holding an
  uncommitted change.
- The Rust side is a digest of the file. The crate is not parsed: which Rust item answers which Python name is the
  ledger's statement.
- The module is a leaf (`aisland/parity.py`); the command (`cli/parity.py`) runs outside a workspace too.

## Consequences

- The commits listed are those that touched the target's FILE: for a `<module>:<name>` target some may have changed
  another name of it.
- A formatting-only change of a Rust file reads as `rust changed`.
- A pair naming a whole large module drifts with every change of it; naming the names a file follows keeps it quiet.
- The lock is rewritten only by `--accept`; the check writes nothing.
