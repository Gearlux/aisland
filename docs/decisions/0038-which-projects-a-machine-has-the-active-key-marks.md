# Which projects a machine has: the `active` key marks a project optional, its value the default

[activation]

## Context

Some projects only some machines have (a private one, a heavy one). Keeping a machine's answer in git's own
`submodule.<name>.active` fails: `git submodule deinit` erases it, so it had to be written back after every deinit;
and an `init --from` that clones every project clones the private ones too.

## Decision

`workspace.toml` says it: a project with an `active` key is optional and the value is its default. `init --from`
clones only the projects without the key; `aisland setup` asks about each optional one and keeps the answer in
`aisland.active.<project>.active`, then checks out (adding a project the workspace does not have yet from its url and
branch) or empties each folder, and writes what git reads — `.gitmodules` `active = false` for a default-off project
and `submodule.<name>.active` — from the effective value. `aisland workspace configure active set|unset
[--machine-only]` is the one way to change it: no setup flag changes it, and a deinit writes nothing back.

## Consequences

- A fresh machine gets only the projects everyone has, and is asked about the private ones once.
- An optional project `.gitmodules` lacks is not "gone": setup's upkeep keeps it in the file.

## Example

```toml
[project."tools"]
url = "https://bitbucket.example.com/scm/team/tools.git"
active = false
```

## What you may change

- The question's wording and the listing's columns.
- Never: a second place that makes a project optional, or a choice kept in a key git can erase.

---

[The architecture and every decision](../architecture.md#the-decisions)
