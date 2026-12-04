# The tunnel is one detached process per machine, and its pid is checked before it is signalled

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [tunnel-process]

## Context

`aisland tunnel` runs VS Code's CLI on the machine to be reached. That machine has no process-compose, the tunnel must
be found again from any folder, and a pid kept in a file may, after a reboot, be any process's.

## Decision

- One detached process with a pidfile, outside the supervisor and outside `aisland services start`; its state is per
  machine.
- The pid is the tunnel only while its command line names the CLI aisland unpacked.
- The CLI is this system's build, its archive checked against the digest the update service lists before unpacking.

## Consequences

- **`tunnel/`** — `host.py`: `aisland tunnel` — a VS Code Remote Tunnel to the machine aisland runs on. One detached process with
  a pidfile, NOT a `BaseService` (the remote box has no process-compose) and not in `aisland services start`;
  workspace-free (`_WORKSPACE_FREE`). State is PER MACHINE, `~/.aisland/tunnel` (`AISLAND_TUNNEL_HOME` overrides it),
  never derived from the working directory. `code tunnel` is passed NO account option (the sign-in runs first,
  separately). The pidfile's pid is the tunnel only while its command line names `binary.cli_path()` (`_is_tunnel`, read
  from `/proc/<pid>/cmdline`, else with `ps -ww`; a command line that cannot be read is NO tunnel): after a reboot the
  number may be any process's, which is never signalled; `stop` removes the pidfile
  only once the tunnel has exited (SIGTERM, then SIGKILL, `STOP_GRACE_S` each), else keeps it and says so
  (`tests/test_tunnel_process.py`). The package's other parts: `state.py` (the per-machine folder, the name rule — the
  leaf the others import), `binary.py` (the VS Code CLI — this system's build, `cli-alpine-*` on Linux, `cli-darwin-*` (a `.zip`) on macOS,
  any other refused —, a CLI the system will not run refused in words (`cannot_run`), its archive's url and SHA-256
  read from the update service's document
  `CLI_RELEASE_URL` and checked before anything is unpacked — a document without an https url and a digest fetches
  nothing —, unpacked to a `.part` file and moved into place whole),
  `store.py` (the remembered workspaces: every reader treats a bad file as empty); the completers live in
  `cli/tunnel.py`.

## Example

```text
$ aisland tunnel start
$ aisland tunnel status        # the same answer from any folder: ~/.aisland/tunnel
$ aisland tunnel stop          # SIGTERM, then SIGKILL; the pidfile goes only once the tunnel has exited
```

## What you may change

Where the per-machine folder is (`AISLAND_TUNNEL_HOME`), the grace period. Not: state derived from the working
directory, a signal sent to a pid whose command line was not read, or an archive unpacked before its digest matched.

---

[The architecture and every decision](../architecture.md#the-decisions)
