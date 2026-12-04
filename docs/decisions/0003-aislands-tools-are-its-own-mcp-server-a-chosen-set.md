# aisland's tools are its own MCP server, a chosen set

## Context

An AI client working in the workspace should check the environment, read test statistics, start Jenkins or MLflow
and set the editor's colours without parsing terminal text. Another project of the workspace serves its libraries'
tools over MCP; the maintainer ruled that aisland's commands never become that server's tools: aisland runs where
that project is not installed, and it installs the projects that server needs. liquifai (one signature as a command
and a tool) is out for the same reason.

## Decision

`aisland/server.py` is a stdio MCP server, `aisland-mcp`, behind the `[mcp]` extra. Its tools are a list chosen with
the user, not the CLI generated, in three groups: `_READING`; `_CHANGING`, which change this machine without
destroying anything (the editor's theme and colours, starting a service or the tunnel); and `_STOPPING`, which end
something running, annotated `destructive_hint=True` so a client asks first: stopping `docker` stops every
container, stopping the tunnel ends every remote session. Each tool returns one JSON object: the data its command
prints with `--json`, from the same function (`doctor.run_checks`, `stats_report.build_report`, `sources.describe`,
`tunnel.store.store_payload`, `editor.*`). A service tool runs the `aisland` command as a subprocess (this
interpreter, `-P`, the workspace root) and takes any service of the workspace (record 0065). The server drops the
resources and prompts handlers, so it advertises tools only.

## Consequences

- What prompts, runs for minutes or deletes stays a command; an agent cannot `clean` or `reset`.
- `tunnel_start` has no `cli` argument: a VS Code CLI archive of one's own is run unchecked (the download policy's
  checksum is skipped for it), so it stays `aisland tunnel start --cli`, a person's choice.
- `.mcp.json` lists the server through the existing discovery — no registration code.
- A print in a tool lands on stderr: the SDK's stdio transport serves the protocol from a private copy of stdout.
- The base install is unchanged: without the extra, `aisland-mcp` says what to install.

## Example

```text
→ tools/call editor_set_color {"role": "background", "color": "navy"}
← {"theme": "Monokai Pro", "background": "navy", "foreground": "white", "area": "frame"}
→ tools/call service_start {"name": "clearml"}
← error: no service 'clearml' (the services: docker, jenkins, swiftbar)
```

## What you may change

- Add a tool: a function returning one JSON object, in `_READING`, `_CHANGING` or `_STOPPING`, its command's
  `--json` the same data; `tests/test_server.py::READ_ONLY`/`CHANGING`/`STOPPING` name it.
- What must not change: no tool that prompts, runs for minutes or deletes; the extra stays optional; aisland's
  tools stay out of that server; a tool that ends something stays in `_STOPPING`; `tunnel_start` takes no `cli`
  argument.

---

[The architecture and every decision](../architecture.md#the-decisions)
