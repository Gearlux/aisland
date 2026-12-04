# The supervisor owns every service, and what a service downloads is pinned

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [supervisor]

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

- Invariants: only supervisor-started services exist (one started elsewhere is invisible; the start-time port pre-flight
  naming the PID is the only signal). All service state lives under `<workspace>/aisland/data/` (from a wheel,
  `<workspace>/.aisland/data/`).
- Never `Popen` a service, track it by PID file/`pgrep` or kill it with a signal: register it in the generated
  `data/process-compose.yaml` and `apply()` (`tests/test_supervisor.py`).
  1. Stop = `disabled: true` + apply, never a bare `process stop`.
  2. Startup success = `supervisor.wait_for_outcome`, never a momentary `is_running`.
  3. Every HTTP service passes a `readiness={"port", "path"}` probe to `start()`.
  4. `start()` pre-flights the port (`supervisor.port_in_use`).
  5. A re-start after a failed run needs an explicit `process start` (`BaseService.start` does it): `project update`
     ignores an unchanged document.
  6. No secret literal in the document: `${VAR}` refs to `.env` keys, and `apply()` layers `envfile.read()` over
     `os.environ`. No literal `$` in any value.
- **`.env` is read as the shell reads it, by ONE reader.** `envfile.read` is what `project.bashrc`'s
  `set -a; source .env` exports: `export`, quotes (single literal, double expanded, `\` escapes), `$VAR`/`${VAR}` from
  an earlier line then the environment (unset = empty), a trailing ` # note` dropped, a line bash reads as no
  assignment (`KEY = value`) skipped. Services, `apply()` and Jenkins read it; never a second parser.
  `envfile.write` single-quotes a value the shell would change (`tests/test_workspace_env.py`, every case
  checked against bash).
- The supervisor listens on a socket in `aisland/data/` (macOS and Linux only: aisland does not run on Windows, so no
  code branches on it). process-compose comes from
  Homebrew (macOS) or `USERSPACE_TOOLS` (Linux), installed by the first command that needs it once the user agrees
  (`supervisor.ensure_binary` → `provision.ask_to_install`) [on-demand-tools].
- A userspace tool's archive is unpacked into a scratch folder and moved into place whole, so an interrupted unpack
  leaves no folder a later run takes for finished; an architecture aisland has no build for is refused, never read as
  amd64; a tool naming its builds otherwise (node: `x64`) says so in `arch_names`
  (`tests/test_provision.py`). Every `USERSPACE_TOOLS` entry pins a per-arch `sha256`, checked before extraction; bump
  `version` and digests in one edit; a missing digest is never shipped
  (`::test_registry_pins_wellformed_sha256_for_every_tool`).
- **The Jenkins WAR is pinned the same way** (`JenkinsService.WAR_VERSION`, `WAR_SHA256`): it downloads to a `.part`
  file and moves into place only on a matching digest; bump both together from jenkins.io's `jenkins.war.sha256`. The
  file is `bin/jenkins-<WAR_VERSION>.war`, so a new pin downloads its own and the older WARs go once it is in place;
  a WAR of the pinned version already in `bin/` is used as it is (`tests/test_jenkins_war.py`). **So is its plugin manager**
  (`MANAGER_VERSION`, `MANAGER_SHA256`, from its GitHub release's `.jar.sha256`), through the same `_fetch_pinned`;
  never "latest", since the jar is code `jenkins init` runs; the jars of other versions go once the pinned one is in
  place (`tests/test_errors_exit_one.py::test_a_plugin_manager_whose_digest_differs_is_refused_and_never_kept`).
- **The local Jenkins is this machine's alone.** It listens on `JenkinsService.LISTEN_ADDRESS` (`127.0.0.1`) — never
  every interface, Jenkins' default, which offers its script console and the `.env` values its jobs see to the
  network. Its home is `0700` on every launch: Jenkins saves its `config.xml`, which holds `.env`'s values, readable by
  all (`tests/test_jenkins_port.py`). Its initial admin password is named by its file (`admin_password_file`), never printed: output reaches
  scrollback, CI logs and, through `aisland-mcp`, an AI client. `jenkins init --local` may allow anonymous read
  (`allow_anonymous_read`: the nightly report, the SwiftBar menu and the scaffold's linter read without a login);
  never add back an option that turns the login or CSRF protection off — a page in the browser can post to
  localhost (`tests/test_jenkins_security.py`).
- **Every service is in ONE list, `services/registry.py` (`ENTRIES`, start order).** `aisland services
  [start|stop|restart|status|info|reset] [NAME…]` reads it: named → those, in the order given; of several, one that
  fails is reported and the others still get their turn (`registry._each`); unnamed → `status`/`info` every service,
  the others the `by_default` ones, `stop`/`reset` last-started first (the container engine last). A name no service
  has is refused before anything is done. There are no top-level `aisland start|stop|restart|status|info|reset`; a new
  service is one `Entry`, never a hand-written list in `aisland/cli/` (`tests/test_services_command.py`).
- **A project declares a service in its `pyproject.toml` and writes no aisland code.**
  `[tool.aisland.service.<name>]` (`command`, `port`, `ready`, `needs`) becomes a `services/declared.py`
  `DeclaredService` — its `port` checked free before it starts, probed only with both `port` and `ready` — appended after aisland's own (`registry.declared`),
  started only when named, offered only while every `needs` choice is in that selection's effective choice. It gets
  `aisland <name> …` from `_WorkspaceGroup.get_command`, after aisland's own commands; its help names the project that
  brings it (`Entry.project`). A name of one of aisland's services is a `DeclarationError` naming the line; a name of
  an aisland command is NOT: the service loses only its shortcut (`Entry.shortcut`), stays `aisland services <verb>
  <name>`, and `aisland workspace show` warns — so a command a later aisland adds never breaks a workspace
  (`docs/stability.md`; `tests/test_declared_services.py`).
- **A project implements a service in its own code, importing nothing of aisland.** An `aisland.plugins` entry point of
  kind `service` (a class needing only `start(ctx)`; `stop`, `status`, `info`, `reset` are `BaseService`'s unless it
  has them, its `info(ctx)` printed after aisland's) becomes a `services/plugin.py` `PluginService`, offered once its
  project is installed, started only when named, with `--port` on `start`/`restart` (`ctx.port`, `None` when not
  given). `ServiceContext` is all it gets: `name`, `workspace`, `data_dir`, `port`, `background`, `options`, `run`,
  `write_env`, `ports`, `echo`, `fail`, `workspace_name`, `read_env()`, `choose_command(selection, name)` — grow it only with a real
  service that needs more. A class may declare `options = {"name": "help"}` (offered as `--name` on
  `start`/`restart`; `port`/`background` refused), `supervised = False` when Docker runs it, and `reset_question` when
  its `reset` wipes no data. A moved service disappears with its project; its data folder stays `data/<name>/`
  (`tests/test_plugin_services.py`). `aisland.plugins` (`ServiceContext`, `ServicePlugin` Protocols; standard library
  only) is the typed copy of that contract a project names under `TYPE_CHECKING`, the one module `docs/stability.md`
  keeps: a context attribute grows in `ServiceContext` and the Protocol together, which `mypy aisland` holds
  (`services/plugin.py`'s `TYPE_CHECKING` line;
  `tests/test_plugin_services.py::test_the_context_aisland_hands_a_plugin_is_what_aisland_plugins_types`).
- **A service's state is data: `state()` → `services.base.ServiceState`** (`service`, `state` — `running`, `stopped`,
  `not installed`, `not supported`, `unknown` —, `pid`, `ports`, `ready`). `status()` prints it; `registry.states`
  is what `aisland services status --json` prints and the MCP tool `services_status` returns, and a service tool
  answers with it after its command. A service the supervisor does not run (Colima, Linux Docker, SwiftBar) overrides
  `state()`; a project's class Docker runs (`supervised = False`) is `unknown`, never guessed
  (`tests/test_server.py::test_services_status_is_what_the_command_prints_with_json`).
- A new service extends `BaseService` and implements `launch()` (command, env, probe); the base owns
  start/stop/status/reset. One `aisland/data/<service>/` and log each, made when the service first starts — a constructor only names paths, since
  `status`, the doctor and the MCP tools build every service; no shared state. A Docker-run service overrides
  `launch`/`stop`/`status`/`reset`; its `info()` skips `super().info()`. New services write `.env` through
  `envfile.write` (a project's class: `ctx.write_env`).
- A service never installs its backend: a project's tracking service fails naming `ctx.choose_command("tracker",
  <name>)` — `aisland workspace configure tracker set <the trackers already chosen> <name>` (`selection.add_command`),
  since `set` takes the whole list and naming the missing one alone would drop the rest
  (`tests/test_selection.py::test_the_command_that_adds_a_tracker_keeps_the_ones_chosen`).
- macOS external volumes: Full Disk Access for the RESOLVED process-compose binary, then `aisland supervisor down &&
  aisland services start --background`. Never "fix" it by moving `DATA_ROOT`, editing Jenkinsfiles or loosening volume
  ownership; diagnose with a live `log stream` (`docs/services.md`).
- `aisland jenkins init` seeds a multibranch job per `Jenkinsfile`; `--local` seeds `<project>.local` with
  `Jenkinsfile.local` embedded. Every job's `config.xml` is rendered from its template in `aisland/templates/jenkins/`
  (`jenkins_job_config.render_job`: autoescape, `StrictUndefined`), which escapes every value it interpolates (a remote url,
  a credential id, a name, a path, a pipeline script) once as XML text — never escape one by hand, never `|safe` [jenkins-job-templates] —
  and a url is printed without its `user:token@` (`jenkins_jobs._without_userinfo`; `tests/test_jenkins_security.py`,
  `tests/test_jenkins_job_templates.py`).
- **Jenkins' port is written once, `JenkinsService.DEFAULT_PORT` (9080); everything that talks to it asks
  `JenkinsService.port()` / `url()`** (`info`, the scaffold's validation, `aisland tests nightly`'s
  links, the SwiftBar menu): the port it runs on, else the one its supervisor registration records, else the default —
  so a `--port` once given survives `restart` and `jenkins init`. `launch(port=None)` takes it, and the CLI's `--port`
  has no default of its own. Never type the number elsewhere (`tests/test_jenkins_port.py`).
- Jenkins (and its plugin manager) runs on the Java its WAR accepts, by FULL path — never the bare `java` on PATH.
  `services/jenkins_java.py` probes each installed JDK, newest first, with `java -jar jenkins.war --version`; no Java
  version is written into aisland and the bare `openjdk` formula is never one of aisland's tools. On macOS
  `aisland workspace provision install` (never setup) and `aisland jenkins start`, after asking, install the `openjdk@N` the WAR names
  (`tests/test_jenkins_java.py`,
  `tests/test_workspace_provision.py::test_aisland_never_needs_the_floating_openjdk_formula`).

## Docker, containers, trackers

- Colima shares change ONLY through `aisland docker start|restart --mount`: `$HOME:w` always re-stated first, symlinks
  resolved, a missing directory refused, a running engine never restarted for the user
  (`tests/test_docker_service.py`) [containers]. `DockerService.is_running()` is `colima status`'s exit code, never its
  text; everything else reuses it.
- **Another engine's `/var/run/docker.sock` is replaced only after a yes** (`configure_socket`, `provision.agree(…,
  default=False)`): without a terminal or on a no it is left, and a warning names the `sudo rm` / `sudo ln -s` that
  switch it. **`sudo` never runs unasked:** a missing socket is linked only after a yes too (`default=True`), so an
  MCP tool, a script or CI never changes `/var/run` — the warning names the `sudo ln -s` (`tests/test_docker_socket.py`).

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
