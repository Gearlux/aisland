# The test-run record is written only in an aisland workspace

## Context

The pytest plugin loads in every pytest run of an environment aisland is installed in. From a wheel, taking the
workspace to be whatever `find_workspace` answers — for a lone repository its parent — made `pytest` in `~/code/app`
write `~/code/.aisland/data/test-stats/app/<date>.jsonl`, uninvited, on a machine that never set up a workspace; and
the off switch could only write a `workspace.toml` into `~/code`.

## Decision

Record only in an aisland workspace (user choice): `locations.is_workspace` — from a checkout
always; from a wheel a folder holding `workspace.toml` or `.gitmodules`, or the one `AISLAND_WORKSPACE` names.
`test-stats on|off` refuses outside one, and `--machine-only` refuses where the workspace is no git repository.
`find_workspace` keeps its rules: `workspace init` and `setup` still start in a lone repository.

## Consequences

A workspace `aisland workspace init` made, or `aisland setup` wrote down, records. A folder of projects that never ran
`setup` records nothing until it does.

## Example

```python
locations.is_workspace(Path("~/code").expanduser(), {})          # False: nothing written beside ~/code/app
locations.is_workspace(Path("~/code").expanduser(), {"AISLAND_WORKSPACE": str(Path("~/code").expanduser())})  # True
```

## What you may change

The markers (`locations.WORKSPACE_MARKERS`) — add one only for a file aisland itself writes into every workspace.

---

[The architecture and every decision](../architecture.md#the-decisions)
