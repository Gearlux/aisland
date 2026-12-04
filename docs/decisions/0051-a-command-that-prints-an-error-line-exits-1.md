# A command that prints an `Error:` line exits 1

[failures]

## Context

A command that prints `Error: …` with `click.echo` and returns ends with exit 0: about forty places did so
(`aisland setup` after a project failed to install, a service whose port was taken), and a script, CI or the MCP
server's `aisland` call saw success. Some of those failures must not end the command — setup installs every project,
`services start` starts the others — so raising everywhere would change what the commands do.

## Decision

Two kinds. A failure that ends the command raises (an `AislandError`: record 0062): one `Error:` line on stderr,
exit 1. A
failure the command goes on past calls `aisland.failures.report(line)`: the line goes to stderr, the command carries
on, and the top-level group's `invoke` turns a run that reported any into exit 1 — also over the command's own
`SystemExit(0)`; a non-zero code of its own is kept. The count is per command (a context variable, so MCP calls served
at once never count each other's).

## Consequences

- Error lines go to stderr, never stdout.
- `aisland check` with a gate tool missing fails that gate (`isort is not installed in …`) instead of a traceback.

## Example

```python
from aisland import failures

for project in projects:
    try:
        install(project)
    except subprocess.CalledProcessError as error:
        failures.report(f"  - Error: Failed to install {project}: {error}")   # setup goes on; the run exits 1
```

## What you may change

- Which failures end a command and which it goes on past.
- Never: an `Error:` line printed with `click.echo` and a return, or a library `sys.exit`.

---

[The architecture and every decision](../architecture.md#the-decisions)
