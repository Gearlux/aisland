# `workspace.toml`: the workspace written down like `.gitmodules`, kept current by setup

[workspace-file]

## Context

Setting a workspace up on another machine means knowing three things: how to make a venv aisland works from, how
to install aisland into it, and every project's address and branch. A file written on request (an `export` command)
and read only by `init --from` goes stale the moment a submodule is added, and beside a settings file it is a
second committed description of the same workspace in a second format.

## Decision

One file, `workspace.toml`, at the root and committed, shaped like `.gitmodules`: the how-to comments, `[workspace]`,
then a `[project."<name>"]` per project with `path`, `url` and `branch`. `aisland setup` keeps the projects current
(`workspace.file.refresh`): new ones added, a changed url or path followed, a branch written once kept.
`init --from` clones from it and copies it in. Every committed setting lives in the same tables, each a key of the
plugin that owns it (record "`aisland workspace configure`").

- **A row with a url is a project to add.** `refresh` keeps a listed project with a url that the workspace lacks,
  saying `lib is not in the workspace yet; setup adds it`, and the activation step clones it; only a row nothing
  could clone is dropped. Dropping it as "no longer in the workspace" lost a row a person had just written. The cost,
  accepted by the user: a project leaves the workspace only when its row goes too (a `git rm` alone is undone by the
  next setup).
- **Setup leaves the projects clean.** What setup makes in a project (`pyrightconfig.json`, the editable install's
  `<name>.egg-info/`) is ignored through the project's own `.git/info/exclude` (`git_exclude.exclude`, as the agent
  harness does for its link): per machine, never committed. A `.gitignore` written into each project left untracked
  entries that made `aisland wheels build` refuse every project.
- The how-to stays comments: nothing can read the file before aisland is installed. TOML, because the standard
  library reads it. A file `init --from` refuses leaves the folder as it was, the refusal naming the file and line.
- No venv-name setting (user ruling): `.venv` is read in some twenty places, a name of one's own is had with `--prompt`
  or a link, and `init`'s `.gitignore` writes `.venv` rather than `.venv/` so a link is ignored too.

Rejected: a file written on request (wrong by the next submodule); generating `.gitmodules` from the file (git and
every git tool read `.gitmodules`; the file follows it); a script running the how-to's steps (they differ per machine:
uv or pip, PyPI or a wheel).

## Consequences

- Every workspace has the file after its next `aisland setup`.
- A branch changed in `.gitmodules` does not reach the file once a branch is written there; the source plugin
  changes it.

## Example

```toml
[project."models"]
path = "models"
url = "git@github.com:acme/models.git"
branch = "dev/main"
```
```python
from aisland.workspace import file as workspace_file
workspace_file.refresh(Path("~/work/acme").expanduser())   # ['workspace.toml: added models']
```

## What you may change

- The how-to comments (`workspace.file._header`) and the wording of `refresh`'s lines.
- A new key of a project belongs to a plugin of `aisland workspace configure`, never to `workspace/file.py`.
- What must not change: a row with a url is never dropped; setup creates or edits no file a project tracks
  (`tests/test_setup_leaves_projects_clean.py`).

---

[The architecture and every decision](../architecture.md#the-decisions)
