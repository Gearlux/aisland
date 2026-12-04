# `aisland workspace configure`: one set of commands built from each plugin's keys; `source` the first

[sources] — the committed and per-machine layers of a project's source move.

## Context

A command group per setting (`aisland source`, `aisland mirror`, `aisland framework`, …) means a list/set/unset
written by hand for each, and a source kept in a settings file of its own beside `workspace.toml` writes a project's
branch twice, its distribution often equal to its name.

## Decision

`aisland workspace configure` builds `<plugin>` (the listing, `--json`), `set PROJECT VALUE [--<key> VALUE…]
[--machine-only]` and `unset PROJECT [--machine-only]` from a `configure.Plugin`'s keys; a plugin writes no command.
`source` is the first: its settings go into the project's table of `workspace.toml` (`source`, `version`, and
`distribution` only where it differs from the name; a git source's ref is the project's own `branch`), this machine's
into `.git/config` as `aisland.source.<project>.source|branch|version`. No backward compatibility: an old table or
one-key override is simply not read (user ruling). There is no `source apply`: setup applies.
`mirror` is the same: the project's `mirror`, `aisland.mirror.<project>.mirror`, the action
`aisland workspace mirror sync` one level up.

## Consequences

- There is no `aisland source …`; the generic commands carry every plugin (`active`, `mirror`, `source`, and the
  selections the projects declare: record 0039).

## Example

```text
$ aisland workspace configure source set loggair local --branch dev/main --machine-only
$ git config --local --get-regexp '^aisland\.source\.loggair'
aisland.source.loggair.source local
aisland.source.loggair.branch dev/main
```

## What you may change

- A plugin's keys, help and listing columns; a new plugin in `configure.PLUGINS`.
- Never: a plugin with commands of its own, or a setting written twice in `workspace.toml`.

---

[The architecture and every decision](../architecture.md#the-decisions)
