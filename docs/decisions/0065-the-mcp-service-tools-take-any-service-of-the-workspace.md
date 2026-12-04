# The MCP service tools take any service of the workspace

## Context

A tool schema that lists service names (`Literal["jenkins", "mlflow"]`) goes stale as services move into projects
(record 0044): Docker, SwiftBar and every project's service were unreachable, and a schema becomes public with a
release.

## Decision

`name` is a string; the tool checks it when it runs against the workspace's services (user choice, over
a fixed list of names) and passes `--background` only where the service takes it.

## Consequences

The schema names no service, so it never goes stale as projects come and go; an unknown name is refused in the
command's words, listing the services.

## Example

```text
service_start(name="clearml") → error: no service 'clearml' (the services: docker, jenkins, swiftbar)
```

## What you may change

The set of tools; never a tool for what prompts, runs for minutes or deletes.

---

[The architecture and every decision](../architecture.md#the-decisions)
