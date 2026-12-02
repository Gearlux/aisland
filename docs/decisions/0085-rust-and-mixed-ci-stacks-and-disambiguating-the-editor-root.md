# Rust and mixed CI stacks, and disambiguating the editor's workspace root

*2026-12-02*

## Context

1. Projects in an aisland workspace may be Python-only (`pyproject.toml`), Rust-only (`Cargo.toml`), or mixed
   (`pyproject.toml` with a Cargo workspace under `<project>/rust/Cargo.toml`), and an operator needs both zero-config
   detection and explicit control over whether Python, Rust, or mixed pipelines are generated across the workspace, per
   project, or for one `aisland jenkins scaffold` invocation — as well as a `cargo` gate in `aisland check`.
2. In a workspace whose root folder shares its name with its root project (`acme/` holding `[workspace] root = "acme"`
   at `acme/acme/`) or with a child project folder, listing both `"path": "."` and `"path": "acme"` under `"name":
   "acme"` in `acme.code-workspace` makes VS Code's `${workspaceFolder:acme}` references ambiguous.

## Decision

- `aisland`'s CI template set declares `stack` (`"auto"` by default, `"python"`, `"rust"`, or `"mixed"`), with `--stack`
  on `aisland jenkins scaffold` overriding `[project."<name>"] ci.stack`, which overrides `[ci.variables] stack`, which
  defaults to `"auto"`.
- Under `"auto"`, `ci_scaffold.rust_folders` inspects git-visible `Cargo.toml` manifests (collapsing member crates
  listed in a Cargo `[workspace] members` into their workspace root) alongside `pyproject.toml`: both present selects
  `"mixed"`, `pyproject.toml` alone selects `"python"` (producing byte-identical output), and `Cargo.toml` alone selects
  `"rust"`. Requesting a stack whose manifest is missing fails with `AislandError` before writing any file. All-project
  scaffolding, Jenkins seeding, and `aisland check` include pure-Rust sibling folders while skipping the workspace's
  root project (`root_project.find`).
- Rust pipelines run `Rustfmt` (`cargo fmt --all -- --check`), `Clippy` (`--all-targets --all-features -- -D warnings`
  and `--all-targets -- -D warnings`), `Rustdoc` (`RUSTDOCFLAGS="-D warnings" cargo doc --no-deps --all-features`),
  `Rust Tests` (`cargo test --all-features` and `cargo test`), and `Rust Examples` (`examples/*.rs` and
  `*/examples/*.rs`). `Jenkinsfile.local` installs nothing and wraps `Rust Tests` and `Rust Examples` in 15-minute
  limits (`STAGE_LIMITS`); `ci.yml` uses `actions/checkout@v7` (`GH_ACTIONS`, node24) with 45-minute runner limits.
- `aisland check` adds the `cargo` gate (`cargo fmt`, `cargo clippy`, `cargo test --all-features`, with `--write`
  rewriting formatting via `cargo fmt --all`) for every project holding Rust sources.
- `aisland setup` (`provision.check_rust_projects`) and `aisland doctor` (`rust-toolchain`) probe `rustc --version`,
  `cargo --version`, `cargo fmt --version`, and `cargo clippy --version` whenever an active workspace project holds a
  `Cargo.toml` (accepting either Homebrew `rust` or `rustup` in `${CARGO_HOME:-~/.cargo}/bin` without installing a
  conflicting second toolchain, and adding `${CARGO_HOME:-~/.cargo}/bin` to `project.bashrc` and local Jenkins' `PATH`).
- `editor_files.write_code_workspace` lists the root project (`root_project.find`) right after `"path": "."` (and
  `write_pyrightconfig` excludes it at the root); whenever another listed folder already carries `<name>`, folder 0
  takes `<name>_workspace` and expands `${workspaceFolder:WORKSPACE}` to `${workspaceFolder:<name>_workspace}`, keeping
  `<name>.code-workspace` and `<name>-bash`.

## Example

```text
$ aisland jenkins scaffold lib --force                 # lib/pyproject.toml + lib/rust/Cargo.toml -> mixed
$ aisland jenkins scaffold lib --stack python --force  # Python stages only
$ aisland check cargo lib                              # fmt --check, clippy -D warnings, test --all-features
```

---

[The architecture and every decision](../architecture.md#the-decisions)
