# A service a project brings: declared in its `pyproject.toml`, or a class of its own that imports nothing of aisland

[declarations]

## Context

A service belongs to the project that uses it: FiftyOne serves curator's datasets; MLflow, Aim and ClearML are
trainer's trackers; Label Studio is labels's. As classes inside aisland, a workspace without that project still
carries the service, adding one means editing aisland, and a message of theirs can name a command the workspace does
not have (an MLflow inside aisland named `aisland workspace configure tracker set mlflow`, which exists only where a
project defines the `tracker` selection).

## Decision

One list, `services/registry.py`, behind `aisland services [start|stop|…] [NAME…]`. A project adds to it in two ways:
a declaration (`[tool.aisland.service.<name>]`: command, port, ready path, `needs`), run as a `DeclaredService`; or an
`aisland.plugins` entry point of kind `service`, a class of its own needing only `start(ctx)`, run as a
`PluginService` — what it leaves out is aisland's own. The class never imports aisland. Both start only when
named, get `aisland <name> …`, and may not take a name aisland uses. A project's service exists only where its
project does.

aisland keeps Jenkins, Docker and SwiftBar alone — the services every workspace may want.

What a class may say, and what its `ServiceContext` (`aisland.plugins`) gives, grows only when a real service needs
it:

- `options` (Aim's `--repo`, offered beside `--port`); `supervised = False` (a container is Docker's, so `info`
  stands alone and the class brings its own `stop`/`status`/`reset`); `reset_question`, asked first by `aisland <name>
  reset` when the reset wipes something other than the data folder.
- The context: the workspace and `data_dir`, the port asked for, `run`, `fail`, `workspace_name`, `read_env()` /
  `write_env()` (ClearML reuses the login it wrote) and `choose_command(selection, name)` — the command that adds a
  choice keeping the ones chosen, the one wording of a "not installed" message. On an `extras` selection never chosen
  it keeps `dev` (`selection.add_command`): unset installs each project's `dev`, and `set labelstudio` alone would
  drop it.

## Consequences

- `aisland services start` without names starts no project's service; `aisland services start fiftyone` does.
- A service's data folder is `data/<name>/` whoever brings it, so a store written by one class is served by the
  next.
- A backend with heavy pins of its own is an extra installed only when named (Label Studio pins its own Django:
  labels's `labelstudio` extra).
- Listing the services imports no project's code (record 0063).

## Example

```python
class FiftyOne:                      # curator's — no aisland import
    kind = "service"

    def start(self, ctx):
        port = ctx.port or 5151
        ctx.write_env({"FIFTYONE_URL": f"http://localhost:{port}"})
        ctx.run([sys.executable, "-m", "fiftyone", "app", "launch", "--port", str(port), "--remote"],
                port=port, ready="/")
```

## What you may change

- What the context offers — when a real service needs more, never ahead of one.
- Never: a service class that imports aisland, or a project's service started by default.

---

[The architecture and every decision](../architecture.md#the-decisions)
