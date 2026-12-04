# The supervisor owns every service, and what a service downloads is pinned

[supervisor]

## Context

Services started by hand, tracked by pid files and stopped by signals drifted from what aisland believed was running.
A local Jenkins also holds the workspace's `.env` values and a script console, and what it downloads is code that runs
on this machine.

## Decision

- A service is an entry of the generated process-compose document; aisland changes the document and applies it.
- Every service is one `Entry` of one list, and its state is data.
- A WAR, a plugin manager and a userspace tool are pinned by digest and moved into place whole.
- The local Jenkins listens on this machine only, and no step that needs `sudo` runs unasked.

## Consequences

- **Only supervisor-started services exist** (one started elsewhere is invisible; the start's port pre-flight naming
  the PID is the only signal). Never `Popen` a service, track it by pid file or `pgrep`, or kill it with a signal:
  register it in the generated `process-compose.yaml` under the state's data folder and `apply()`
  (`tests/test_supervisor.py`):
  1. Stop = `disabled: true` + apply, never a bare `process stop`.
  2. Startup success = `supervisor.wait_for_outcome`, never a momentary `is_running`.
  3. Every HTTP service passes a `readiness={"port", "path"}` probe to `start()`; `start()` pre-flights the port
     (`supervisor.port_in_use`).
  4. A re-start after a failed run needs an explicit `process start` (`BaseService.start` does it): `project update`
     ignores an unchanged document.
  5. No secret literal in the document: `${VAR}` refs to `.env` keys, and `apply()` lays `envfile.read()` (record
     0057) over `os.environ`. No literal `$` in any value.
- process-compose comes from Homebrew (macOS) or `USERSPACE_TOOLS` (Linux), installed by the first command that needs
  it once the user agrees (`supervisor.ensure_binary` → `provision.ask_to_install`, record 0052).
- **One list, `services/registry.py` (`ENTRIES`, start order).** `aisland services
  [start|stop|restart|status|info|reset] [NAME…]`: named → those, in the order given, and of several one that fails is
  reported while the others get their turn (`registry._each`); unnamed → `status`/`info` every service, the others the
  `by_default` ones, `stop`/`reset` last-started first. A name no service has is refused before anything is done. A
  project's services join the list (record 0044); one named like an aisland command loses only its shortcut
  (`Entry.shortcut`), so a command a later aisland adds never breaks a workspace (`tests/test_services_command.py`,
  `tests/test_declared_services.py`).
- **A service's state is data**: `state()` → `services.base.ServiceState` (`running`, `stopped`, `not installed`, `not
  supported`, `unknown`, with pid, ports, ready). `registry.states` is what `aisland services status --json` prints and
  the MCP tool returns; a service the supervisor does not run (Colima, Linux Docker, SwiftBar) overrides `state()`, a
  Docker-run project class is `unknown`, never guessed
  (`tests/test_server.py::test_services_status_is_what_the_command_prints_with_json`).
- A new service extends `BaseService` and implements `launch()` (command, env, probe); the base owns
  start/stop/status/reset. Its data folder and log are made when it first starts: a constructor only names paths, since
  `status`, the doctor and the MCP tools build every service.
- **Pins**: every `USERSPACE_TOOLS` entry pins a per-arch `sha256`, checked before extraction, unpacked into a scratch
  folder and moved into place whole; an architecture aisland has no build for is refused, never read as amd64
  (`arch_names`; `tests/test_provision.py::test_registry_pins_wellformed_sha256_for_every_tool`). The Jenkins WAR is
  pinned the same way (record 0018), and so is its plugin manager (`MANAGER_VERSION`, `MANAGER_SHA256`, through the
  same `_fetch_pinned`; never "latest", since the jar is code `jenkins init` runs). Version and digest change in one
  edit.
- **The local Jenkins is this machine's alone.** It listens on `JenkinsService.LISTEN_ADDRESS` (`127.0.0.1`), never
  every interface — Jenkins' default offers its script console and the `.env` values its jobs see to the network. Its
  home is `0700` on every launch (its `config.xml` holds `.env`'s values). Its initial admin password is named by its
  file (`admin_password_file`), never printed: output reaches scrollback, CI logs and, through `aisland-mcp`, an AI
  client. `jenkins init --local` may allow anonymous read (`allow_anonymous_read`: the nightly report, the SwiftBar menu
  and the linter read without a login); never an option that turns the login or CSRF protection off — a page in the
  browser can post to localhost. A url is printed without its `user:token@` (`jenkins_jobs._without_userinfo`;
  `tests/test_jenkins_security.py`). Its port: record 0056; its Java: record 0018; its jobs' `config.xml`: record 0069.
- **`sudo` never runs unasked.** Another engine's `/var/run/docker.sock` is replaced, and a missing one linked, only
  after a yes (`docker.configure_socket`, `provision.agree`); without a terminal or on a no, a warning names the
  `sudo` command (`tests/test_docker_socket.py`). Colima's shares: record 0009.
- macOS external volumes need Full Disk Access for the resolved process-compose binary, then `aisland supervisor down
  && aisland services start --background`. Never "fix" it by moving `DATA_ROOT`, editing Jenkinsfiles or loosening
  volume ownership (`docs/services.md`).

## Example

```python
# services/jenkins.py: a service hands the base class its command, environment and probe
self.start(cmd, env=env, background=background, readiness={"port": port, "path": "/login"})
```

## What you may change

The pins (version and digest together), a service's probe. Not: a service started or stopped outside the supervisor, a
download used before its digest matched, a listening address beyond this machine, or an option that turns the login or
CSRF protection off.

---

[The architecture and every decision](../architecture.md#the-decisions)
