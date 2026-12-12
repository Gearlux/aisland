# Every Python process of the workspace runs in UTF-8 mode

## Context

Python opens a text file whose encoding is not named in the locale's encoding, asked at the moment it is opened
(`nl_langinfo(CODESET)`), unless it runs in UTF-8 mode, where it is UTF-8. UTF-8 mode is on by itself only in a
process that starts in the C or POSIX locale. That process also coerces its locale to `C.UTF-8` and hands
`LC_CTYPE=C.UTF-8` to its children (PEP 538), which start in a UTF-8 locale but not in UTF-8 mode: the
pytest-xdist workers of a run started from a shell that sets no `LANG`, or a server started from a terminal that
sets `LANG=en_US.UTF-8`.

llvmlite, under numba, sets the WHOLE process's locale to C while it prints a module (`str(ModuleRef)`, which
numba's compile calls), and puts it back afterwards. That call releases the GIL, so for that moment every other
thread opens a file as ASCII. Measured: while one thread printed a module of 400 functions 1,500 times, a second
thread read a UTF-8 file holding an em dash with no encoding named. 7,652 of its 15,904 reads failed with
`'ascii' codec can't decode`; in UTF-8 mode none of 13,728 did. A server failed that way in a test: it read a
template while another of its threads imported a plugin whose numba functions compile on import. A project that
names `encoding="utf-8"` on each read is safe only for its own reads, never for its libraries'.

## Decision

- `venv.PYTHON_ENV` (`{"PYTHONUTF8": "1"}`) is what a Python process of the workspace runs with. Every environment
  aisland gives one holds it, unless that environment sets the variable already (`venv.with_python_env`,
  `venv.python_env_lines`):
  - `project.bashrc` exports `PYTHONUTF8="${PYTHONUTF8:-1}"` before it reads `.env`, so every terminal has it and so
    does every MCP server, which starts through the shell init (0031); `.env` may set it otherwise.
  - The `SessionStart` hook (`aisland workspace worktree env --hook`) appends the same line to every session's env
    file, a worktree's or not, before the worktree's `PYTHONPATH` line.
  - A supervised service's process (`BaseService._process_env`) and the quality gates (`aisland check`) get it under
    the environment they are given.
  - The CI files hold it for every stage and job that runs Python (the fact `python_env`): the `environment` block of
    both Jenkinsfiles and the `env` of `ci.yml`. A project of Rust alone has none.
- What these start inherits it: pytest-xdist's workers, a server's subprocesses.

## Consequences

- A file opened with no encoding named is UTF-8 in every thread, whatever a library does to the locale;
  `locale.getencoding()` still reports the locale's.
- A Python started from an environment aisland did not build still runs in the locale's encoding. That covers a
  terminal that never sourced `project.bashrc`, an editor's own test runner, a Claude Code session in a workspace
  without a root project, which gets no hooks, and a CI template set of the workspace's own that does not write
  `python_env`.
- From Python 3.15 UTF-8 mode is the default (PEP 686), and the variable changes nothing.
