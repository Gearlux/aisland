# Changelog

All notable changes to aisland are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). The newest entry is the
next release: it reads `- Unreleased` until the release dates it.

## [0.1.2] - Unreleased

### Added
- **Every wheel `aisland wheels build` makes tells a coding agent how to use its package.** It carries an agent skill at
  `<package>/.agents/skills/<distribution>/`: a generated `SKILL.md`, the project's README and the docs pages it links, and the
  skills the project wrote itself. `wheels/install.py` copies them into the project's `.agents/skills/` and
  `.claude/skills/`, where agents read them, and never touches a skill of your own; `--no-skills` places none.
  `aisland wheels skill dist/*.whl` adds the skill to a wheel another tool built, as in a release workflow
  ([wheels](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/wheels.md#agent-skills-an-agent-knows-how-to-use-what-is-installed)).
- **`aisland snapshot create|list|remove` and `aisland run`.** A snapshot is the workspace's code frozen: a copy of the
  `.venv` beside the workspace with every project installed from its last commit. `aisland run <program> …` starts a
  program from the newest one, or from `--snapshot NAME`, in the folder you are in, so a web app you use keeps working
  while its projects are edited. A newer snapshot leaves the older one, and what runs from it, alone
  ([snapshots](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/snapshots.md)).
- **`aisland parity [FOLDER…]`** shows where a project's Rust port and the Python it follows have moved apart. The
  project pairs Rust files with Python modules or names in `rust/parity.toml`; `--accept` records that they agree
  (`rust/parity.lock.json`), and afterwards each pair says what changed: the Python surface, change by change, the
  Python code by its commits, or the Rust file. It reads source files only; `--strict` exits 1 on drift
  ([parity](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/parity.md)).
- **`aisland files status [PATH…]`** shows which files of a folder (the current one by default) hold their own
  data and which are references: symlinks, hard links and APFS clones, which `ls` and `du` show as copies. APFS says
  how much of each file other files share; with the originals' folder given too, each clone names its partner.
  `--json` and the MCP tool `files_status` answer the same object. macOS only
  ([files](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/files.md)).
- **Two-way mirrors.** `aisland workspace configure mirror set <project> <url> --direction two-way` makes a mirror a
  host people work on too: `aisland workspace mirror sync` then carries every branch and tag of either host to the
  other, fast-forwards the one behind, and merges a branch both hosts moved when it merges cleanly — from the commits
  alone, never touching the checkout — refusing it, with the merge to run, when it conflicts. `--two-way` syncs only
  those mirrors; `/pull-all` runs it before it pulls ([sources](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/sources.md#two-way-mirrors)).
- **`/detach`, `/export-session` and `/import-session`**, three agent commands of the harness. `/detach <n>` opens a
  proposed next action as a session of its own that waits for the go; `/export-session` writes a handoff of a session
  (its whole chat, a brief, each repository's branch and commit — no code) and `/import-session` restores the chat in
  a workspace on another machine, its paths rewritten for that machine, and lists it in the Claude desktop app's
  sidebar, so the conversation goes on there ([harness](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/harness.md#agent-commands-and-rules-in-every-workspace-the-harness)).
- **A workspace with a root project.** A clone whose `workspace.toml` names it (`[workspace] root`) holds the
  workspace's shared files; clone it into a folder and `aisland setup` links its `workspace.toml`, its rules and the
  files its `harness.toml` places, then clones every other project beside it. There is no `.gitmodules` and no root
  repository recording the projects, so nothing records their commits; this machine's choices live in the root
  project's `.git/config`. The file's how-to then starts a new machine with the root project's `git clone` and setup, and
  `aisland workspace init --from` refuses the file, naming those two commands. `aisland workspace convert` turns a
  workspace of submodules into one, its repositories moved into their folders and the old root kept in the backup
  store ([workspace](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/workspace.md#a-workspace-with-a-root-project)).
- **A worktree of the whole workspace, for a session started at its root.** `aisland workspace init` in a folder
  holding a root project makes it a repository that records nothing (`/*` in `.git/info/exclude`, no `.gitmodules`, no
  submodule), so `git status-all` and `git pull-all` work at the root, over every clone, the root project's included.
  `aisland setup` writes Claude Code's `WorktreeCreate`, `WorktreeRemove` and `SessionStart` hooks into the root's
  `.claude/settings.json`, keeping every other entry there. A session started in a worktree — the desktop app's
  Worktree option, `claude --worktree`, or asking for one — then works in `<workspace>-worktrees/<name>/` beside the
  workspace: a git worktree of every project on `dev/<name>`, the workspace's files linked in, the worktree's
  projects first on its `PYTHONPATH`. `aisland workspace worktree create|remove|list|env` do the same by hand; `remove`
  keeps uncommitted work, and every branch that got commits ([worktrees](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/worktrees.md)).

- **Each installed project's skills reach a session at the workspace root.** Setup links every
  `<project>/.claude/skills/<skill>` into the root's `.claude/skills/`, and takes the link away once the project is no
  longer installed there ([harness](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/harness.md#agent-commands-and-rules-in-every-workspace-the-harness)).
- **Rules for what a project's `AGENTS.md` and `TASKS.md` hold.** The harness rules give an `AGENTS.md` six
  sections in a fixed order (what the project is, its structure, its architecture decisions, its rules, the standing
  rulings, how to work on it), keep history, measurements and feature lists out of it, require every name it cites to
  exist, and split a file past 400 lines by moving reasons to `docs/architecture.md`; a `TASKS.md` holds open work only.
  A project's `tests/test_agents_cites.py` fails when its `AGENTS.md` cites a file, a test or a record number that
  is not there
  ([harness](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/harness.md#agent-commands-and-rules-in-every-workspace-the-harness)).

### Changed
- **The local Jenkins also builds the last commits.** `aisland jenkins init --local` seeds a second job per project:
  `<project>.local` builds your folder as it is, `<project>.committed` its last commit on this machine, in
  `<workspace>-committed` beside the workspace. Nothing needs a push, uncommitted files are left out and counted, and a
  run of `<workspace>.committed` tests one state from its start to its end. `aisland jenkins checkout` brings that folder
  to the last commits by hand. Write each project's file again with `aisland jenkins scaffold --force`, then run
  `aisland jenkins init --local` once
  ([jenkins](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/jenkins.md#your-folders-or-the-last-commits)).
- **The 01:00 run is `<workspace>.committed`'s**, and `aisland tests nightly` reports it: a file saved half way no longer
  fails the night. `<workspace>.local` runs when you start it.
- **`aisland tests nightly` reports a night that built no project** as a failed one.
- **A harness set that lives in the workspace — a project's or a folder's — is linked**, from a wheel too: a copy kept
  an edit made through the workspace's `.agents/` from reaching the set
  ([harness](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/harness.md#agent-commands-and-rules-in-every-workspace-the-harness)).
- **A project's MCP server is declared, never guessed.** It is the script it names in `[tool.aisland] mcp-servers`;
  aisland no longer reads a `<pkg>.server:main` module for `mcp.server`, a guess that missed every server built on
  a framework that imports the SDK for it. A project whose server the clients' files should list adds the one line
  ([mcp](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/mcp.md#mcp-client-configuration-aisland-mcp)).

### Fixed
- **Python reads and writes files as UTF-8 in every process of the workspace.** A file opened with no encoding named
  was read in the locale's encoding. A library may set that to C for a moment, in every thread: llvmlite does while
  numba compiles. A non-ASCII character then stopped the read. Every environment aisland gives Python now sets
  `PYTHONUTF8=1`, unless it sets the variable already: `project.bashrc` (so every terminal and MCP server), each
  Claude Code session through the `SessionStart` hook, each service, `aisland check` and the CI files, where a
  template set of your own reads it as the fact `python_env`
  ([worktrees](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/worktrees.md#what-a-worktree-holds)).
- **`workspace.toml`'s how-to no longer goes stale.** `aisland setup` rewrote the file only when a row changed, so a
  new how-to — a new aisland version, a file naming a root project — waited for one; it is now rewritten on its own,
  every row left as it is, and setup says so
  ([workspace](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/workspace.md#the-same-workspace-on-another-machine-workspacetoml)).
- **A renamed project is installed under its new name alone.** `aisland setup` uninstalls what the old name left in
  `.venv` first, renamed in its folder or with it, and still writes the right version into `workspace.toml`'s how-to
  ([workspace](https://github.com/Gearlux/aisland/blob/v0.1.2/docs/workspace.md#a-renamed-project)).

## [0.1.1] - 2026-11-13

### Added
- **`aisland wheels prune --all`** strips every committed wheel version from every branch and tag, the ones a branch,
  a tag, HEAD or the root's commit holds too, so no tip keeps a wheel ([wheels](https://github.com/Gearlux/aisland/blob/v0.1.1/docs/wheels.md#old-committed-wheels-aisland-wheels-prune-and-aisland-wheels-reset)).

## [0.1.0] - 2026-11-13

The first release on PyPI: `pip install aisland`.

### Added
- **A workspace in two commands.** `aisland workspace init <folder>` makes one git repository whose projects are
  submodules, listed in `workspace.toml`. `aisland setup` installs every project editable into one `.venv`,
  dependencies first, along with the system tools the projects declare, the git aliases (`git pull-all`,
  `git push-all`), the editor's workspace file and `project.bashrc` ([workspace](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/workspace.md)).
- **Per-project and per-machine choices.** `aisland workspace configure` picks where each project comes from (a
  checkout, GitHub or PyPI), whether this machine has it, where it is mirrored, and which extras the projects
  install ([sources](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/sources.md), [selections](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/selections.md)).
- **Local services.** `aisland services` runs Jenkins, the container engine, SwiftBar and the services projects
  declare, under one process-compose supervisor. Jenkins is a pinned LTS release with checked downloads, and it
  listens on this machine only ([services](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/services.md), [jenkins](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/jenkins.md)).
- **Generated CI and the quality gates.** `aisland jenkins scaffold` writes a project's `Jenkinsfile`,
  `Jenkinsfile.local` and GitHub `ci.yml` from a template set, aisland's own or yours. `aisland check` runs isort,
  black, flake8, mypy, pytest and `act` the way CI does ([ci](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/ci.md)).
- **Wheels for a machine without the workspace.** `aisland wheels build|zip|install` carries a project and its
  unreleased dependencies elsewhere. `aisland wheels prune|reset` drops old committed wheels from a project's
  history, with a backup bundle (the `prune` extra; [wheels](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/wheels.md)).
- **The machine's environment.** `aisland doctor` checks it and prints the fix for each problem it finds.
  `aisland workspace env-example` collects every variable the projects read into `env.complete` and `env.example`
  ([doctor](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/doctor.md)).
- **Test-run statistics.** A pytest plugin records each run of a workspace project, and `aisland tests report`
  proposes which tests to move between the fast and slow runs ([tests](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/tests.md)).
- **AI coding agents.** `aisland setup` installs the agent rules and commands from the harness sets
  `workspace.toml` lists. `aisland mcp claude|gemini` writes the client files, and `aisland-mcp` (the `mcp` extra)
  offers a chosen set of aisland's commands to an AI client ([harness](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/harness.md), [mcp](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/mcp.md)).
- **Remote machines.** `aisland tunnel` opens a VS Code Remote Tunnel, and `aisland tunnel connect` (the `connect`
  extra) a terminal over it ([tunnel](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/tunnel.md)).
- **Predictable failures and versioned files.** Every error is one `Error:` line with exit code 1, and
  `aisland --debug` adds the traceback. `workspace.toml`, template sets and harness sets carry a `format`, so a file
  written for a newer aisland is refused with the upgrade to make ([stability](https://github.com/Gearlux/aisland/blob/v0.1.0/docs/stability.md)).

[0.1.2]: https://github.com/Gearlux/aisland/releases/tag/v0.1.2
[0.1.1]: https://github.com/Gearlux/aisland/releases/tag/v0.1.1
[0.1.0]: https://github.com/Gearlux/aisland/releases/tag/v0.1.0
