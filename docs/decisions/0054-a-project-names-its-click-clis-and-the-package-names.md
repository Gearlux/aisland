# A project names its click CLIs, and the package names nothing of the workspace it was written in

## Context

A package anyone installs must not carry names of the workspace it was written in: a completion row for one
project's CLI, a private project or a company in comments, the editor template's placeholder name. The completion
row cannot simply be computed: importing each script to ask "is it click?" took 2 minutes in a large workspace, and
still missed the one CLI it was for, whose `main` is a plain function calling a click group.

## Decision

A project names its click scripts in `[tool.aisland] click-commands`, read in stage 1 of discovery
(`discovery._click_commands`) and refused naming the line when no `[project.scripts]` entry has the name; `aisland
completion install` gives them click's completion beside aisland's own row of `NON_LIQUIFAI_CLIS`. The editor
template's placeholder is `WORKSPACE`; no file of the package holds a private or company name, pinned over every
file of the package (`tests/test_no_private_names.py`).

## Consequences

A workspace with a click CLI of its own declares it, or it gets no completion — the same opt-in as everything else a
project brings.

## Example

```toml
[project.scripts]
app = "app.cli:main"

[tool.aisland]
click-commands = ["app"]
```

## What you may change

- The refusal's wording, with `tests/test_completion.py::test_a_projects_declared_click_command_is_found_without_importing_it`.
- Never: importing a project's code to discover its CLI, a workspace's CLI named in aisland, or a private name in
  the package (`tests/test_no_private_names.py::test_no_file_of_the_package_names_a_private_project_or_a_company`).

---

[The architecture and every decision](../architecture.md#the-decisions)
