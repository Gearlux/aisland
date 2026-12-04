# What each project installs: selections the projects declare, committed in `workspace.toml`

[frameworks] [config]

## Context

When a workspace's packages put each ML framework behind an extra, "install every extra" is wrong twice over: a
project's engine extras are alternatives no machine wants all of, and `dev`, `notebook` or `all` sit in the same
table, so no name rule tells an engine from a documentation extra. So a project declares its choices and the
workspace selects names, each project installing what it declares ∩ what is selected, in two layers like the
project sources. The CI scaffolder reads only the committed one: one developer's "I only use torch" reaching a
runner would turn a suite green by not running it.

Selections written into aisland (a framework list, a tracker list) would make aisland name what belongs to one
project.

## Decision

A selection is the projects': the one whose `[tool.aisland.selection.<name>]` has `question` defines it (trainer
asks `framework` and `tracker`), every project's `choices` are its menu, and discovery refuses a choice that is no
extra, naming the file and the line. aisland keeps only `extras`. The choice is committed as `[workspace] <name> =
[...]` in `workspace.toml` and chosen per machine as `aisland.<name>.selected`; each selection is a workspace-level
plugin of `aisland workspace configure` (`set NAME… [--machine-only]`, `unset [NAME…] [--machine-only]`), which
reinstalls at once. There is no `config.toml`, no `aisland config` and no `aisland framework|tracker`.
A service whose backend is missing names `set` with the trackers
already chosen plus its own: `set` takes the whole list, and a message naming its own alone would
drop the rest.

Every committed setting is in `workspace.toml` — a project's in its table, a selection's choice under
`[workspace]` — and its per-machine deviation in `.git/config`. `uv.toml` never joins it: uv reads only its own
settings file and rejects a foreign table (measured against uv 0.11.8:
``error: Failed to parse: `config.toml`. The `sources` field is not allowed in a `uv.toml` file.``), and the root
`uv.toml` is generated per machine from the activated projects and gitignored, so a private index reaches it only
while its project is active.

Four rules hold for every selection: unset is not empty (setup asks on unset; a recorded empty choice is honoured), the reinstall
runs in setup's install order (a consumer's extra can name a sibling's, `models[keras]` requiring `lib[keras]`, and
installing the consumer first resolves against the sibling's old metadata), deselecting uninstalls nothing, and a
project that needs one framework outright keeps it as a base dependency rather than a faked extra.

**A selection cannot take a name aisland reads.** The choice is committed under the selection's name in
`[workspace]` and the selection becomes `aisland workspace configure <name>`: a selection named `format` would make
`render` write `format` twice (the file no longer parses), and `track`, `test-stats`, `extras`, `active`, `mirror` or
`source` would shadow aisland's own. `discovery.RESERVED_SELECTION_NAMES` names each with why; discovery refuses them
with the file and the line, and a test holds the list equal to `check.WORKSPACE_KEYS`, `configure.PLUGINS` and
`selection.EXTRAS`.

## Consequences

- aisland names no framework or tracker; a workspace has exactly the selections its projects ask for, in one
  committed file.
- A machine opts out of a choice with `set … --machine-only`; choosing before a first setup is `set` then
  `setup -y`.

## Example

```toml
# trainer/pyproject.toml — defines the selection
[tool.aisland.selection.tracker]
question = "Which experiment-tracking backends should this machine install?"
choices = ["mlflow", "tensorboard", "aim", "clearml", "wandb"]

# workspace.toml — the committed choice
[workspace]
tracker = ["mlflow", "tensorboard", "aim", "clearml", "wandb"]
```

```bash
aisland workspace configure tracker set mlflow tensorboard                  # the whole list; reinstalls at once
aisland workspace configure tracker set mlflow --machine-only               # this machine: aisland.tracker.selected
```

## What you may change

- A selection's question (in the project that defines it), the listing's columns, the prompt's layout.
- Never: a selection named in aisland's code (but `extras`), a second committed file, `uv.toml`'s settings in
  `workspace.toml`, or a machine's choice reaching a generated CI file.

---

[The architecture and every decision](../architecture.md#the-decisions)
