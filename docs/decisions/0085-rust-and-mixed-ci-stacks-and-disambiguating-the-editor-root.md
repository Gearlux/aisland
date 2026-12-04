# Rust and mixed CI stacks, and disambiguating the editor's workspace root

## Context

1. A project may be Python-only (`pyproject.toml`), Rust-only (`Cargo.toml`), or mixed (`pyproject.toml` with a Cargo
   workspace under `<project>/rust/Cargo.toml`). An operator needs zero-config detection and explicit control over the
   pipeline generated — across the workspace, per project, or for one `aisland jenkins scaffold` run — and a `cargo`
   gate in `aisland check`.
2. In a workspace whose root folder shares its name with its root project (`acme/` holding `[workspace] root = "acme"`
   at `acme/acme/`) or with a child folder, listing both `"path": "."` and `"path": "acme"` under `"name": "acme"` in
   `acme.code-workspace` makes VS Code's `${workspaceFolder:acme}` references ambiguous.

## Decision

- aisland's CI template set declares `stack` (`"auto"`, `"python"`, `"rust"`, `"mixed"`): `--stack` on `aisland
  jenkins scaffold` overrides `[project."<name>"] ci.stack`, which overrides `[ci.variables] stack`, default `"auto"`.
- Under `"auto"`, `workspace.rust.rust_folders` reads the git-visible `Cargo.toml` manifests (member crates of a Cargo
  `[workspace]` collapse into its root) beside `pyproject.toml`: both select `"mixed"`, `pyproject.toml` alone
  `"python"` (byte-identical output), `Cargo.toml` alone `"rust"`. A stack whose manifest is missing is refused before
  any file is written. All-project scaffolding, Jenkins seeding and `aisland check` include pure-Rust folders and skip
  the workspace's root project (`root_project.find`).
- Rust pipelines run `Rustfmt` (`cargo fmt --all -- --check`), `Clippy` (`-D warnings`, with and without
  `--all-features`), `Rustdoc` (`RUSTDOCFLAGS="-D warnings"`), `Rust Tests` and `Rust Examples`. `Jenkinsfile.local`
  installs nothing and limits the last two (`STAGE_LIMITS`, record 0013); `ci.yml`'s jobs get the runner limits.
- `aisland check` adds the `cargo` gate (`cargo fmt`, `cargo clippy`, `cargo test --all-features`; `--write` runs
  `cargo fmt --all`) for every project holding Rust sources.
- `aisland setup` (`provision.check_rust_projects`) and `aisland doctor` (`rust-toolchain`) probe `rustc`, `cargo`,
  `cargo fmt` and `cargo clippy` whenever an active project holds a `Cargo.toml`, accepting Homebrew `rust` or `rustup`
  in `${CARGO_HOME:-~/.cargo}/bin` without installing a second toolchain; that folder joins `project.bashrc`'s and the
  local Jenkins' `PATH`.
- `editor_files.write_code_workspace` lists the root project right after `"path": "."` (and `write_pyrightconfig`
  excludes it at the root); when another listed folder already carries `<name>`, folder 0 takes `<name>_workspace` and
  `${workspaceFolder:WORKSPACE}` expands to it, keeping `<name>.code-workspace` and `<name>-bash`.

## Consequences

- A Python-only workspace's files are unchanged; the stack is a fact of the project unless a person overrides it.
- aisland never installs Rust; a missing toolchain is a doctor line with its remedy.

## Example

```text
$ aisland jenkins scaffold lib --force                 # lib/pyproject.toml + lib/rust/Cargo.toml -> mixed
$ aisland jenkins scaffold lib --stack python --force  # Python stages only
$ aisland check cargo lib                              # fmt --check, clippy -D warnings, test --all-features
```

## What you may change

- The Rust stages' commands and limits, with `tests/test_jenkins_scaffold.py`.
- Never: a Rust toolchain installed by aisland, or a Python-only project's files changed by the Rust support.

---

[The architecture and every decision](../architecture.md#the-decisions)
