# System tools: declared by the projects, checked before installing, aisland's own in the package

[provision]

## Context

Projects declare the system tools they need in `[tool.aisland.sys-dependencies]`. Read loosely, a wrong key or a value
that is no list is skipped silently, an unknown userspace tool surfaces only in the middle of setup, and nothing shows
what a machine needs without installing it. And aisland's own tools cannot live in its `pyproject.toml`: a workspace
whose aisland came from a wheel has none to read, and got no service supervisor.

## Decision

Discovery reads the declaration (stage 1) and refuses what it cannot use, naming the file and the line. aisland's own
tools are `provision.AISLAND_TOOLS`, in the package. `aisland workspace provision` lists this machine's tools (who
needs each, whether it is installed) and `install` installs them; setup runs it for the projects' declarations only
(record 0052). There is no configure plugin: which projects a machine has (the `active` plugin) already decides its tools.

## Consequences

- The same tools install from a checkout and from a wheel.
- A bad declaration fails `aisland setup` before its first install.

## Example

```text
$ aisland workspace provision
  TOOL                           HOW   PROJECTS      INSTALLED
  f1bonacc1/tap/process-compose  brew  aisland       yes
  node                           brew  canvas  yes
```

## What you may change

- The listing's columns; a new tool in `AISLAND_TOOLS` or a project's declaration.
- Never: aisland's tools back in its `pyproject.toml`, or an install that starts before the declarations are read.

---

[The architecture and every decision](../architecture.md#the-decisions)
