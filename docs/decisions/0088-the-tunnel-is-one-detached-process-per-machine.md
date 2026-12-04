# The tunnel is one detached process per machine, and its pid is checked before it is signalled

[tunnel-process]

## Context

`aisland tunnel` runs VS Code's CLI on the machine to be reached. That machine has no process-compose, the tunnel must
be found again from any folder, and a pid kept in a file may, after a reboot, be any process's.

## Decision

- One detached process with a pidfile, outside the supervisor and outside `aisland services start`; its state is per
  machine.
- The pid is the tunnel only while its command line names the CLI aisland unpacked.
- The CLI is this system's build, its archive checked against the digest the update service lists before unpacking.

## Consequences

- `tunnel/host.py` is `aisland tunnel`: not a `BaseService` (the remote box has no process-compose), workspace-free
  (`_WORKSPACE_FREE`). Its state is `~/.aisland/tunnel` (`AISLAND_TUNNEL_HOME` overrides it), never derived from the
  working directory. `code tunnel` gets no account option: the sign-in runs first, separately.
- The pidfile's pid is the tunnel only while its command line names `binary.cli_path()` (`_is_tunnel`, read from
  `/proc/<pid>/cmdline`, else `ps -ww`; one that cannot be read is no tunnel), so after a reboot another process is
  never signalled. `stop` sends SIGTERM, then SIGKILL (`STOP_GRACE_S` each) and removes the pidfile only once the
  tunnel has exited (`tests/test_tunnel_process.py`).
- `binary.py` takes this system's build (`cli-alpine-*` on Linux, `cli-darwin-*` on macOS, any other refused), its url
  and SHA-256 from the update service's document (`CLI_RELEASE_URL`) — a document without an https url and a digest
  fetches nothing — and unpacks to a `.part` file moved into place whole; a CLI the system will not run is refused in
  words (`cannot_run`). `state.py` holds the folder and the name rule; `store.py` the remembered workspaces, where a
  bad file reads as empty.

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
