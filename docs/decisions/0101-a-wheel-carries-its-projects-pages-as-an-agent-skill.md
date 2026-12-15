# A wheel carries its project's pages as an agent skill

[wheels-agent-skills]

## Context

Where only a project's wheels are installed, a coding agent has the code and nothing that says how to use it: the
README survives in METADATA alone (not at all for a target not on GitHub, [0049](0049-a-project-not-on-github-gets-wheels-that-say-nothing.md)),
the `docs/` pages not at all, so the agent guesses the API from the source.

## Decision

- `aisland wheels build` adds to each wheel it builds (`wheels.agents.add_agent_files`) an agent skill at
  `<package>/.agents/skills/<distribution>/`: a generated `SKILL.md` (what the package is, import name, commands,
  extras, an index of the pages), `README.md` and the `docs/` pages it links. The path is the one proposed for skills a library ships
  (<https://tiangolo.com/ideas/library-agent-skills>).
- The pages are the ones about USE, and the README's links say which: a release publishes them, also of a project whose
  repository is private, and a hand-over or a plan under `docs/` must not go out with them. `AGENTS.md`, `docs/architecture.md` and the folders under `docs/` stay out: they
  bind whoever changes the source and cite tests and files no wheel holds.
- A project's own `.claude/skills/<name>/` goes in as it is; one named after the distribution replaces the generated
  skill.
- `install.py` copies the skills of the wheels it installed into the project's `.agents/skills/` and `.claude/skills/`:
  agents read the project's folder, not `site-packages`. Each copy's `.gitignore` keeps it out of git and is the mark by
  which a rerun knows its own; anything without it is the user's and is kept.
- A release to PyPI is built by the project's own workflow, which runs `aisland wheels skill dist/*.whl` between the
  build and the upload: one implementation, no copy of it in any project. `wheels.yaml` names the workspace's projects
  taken from PyPI (`from_pypi:`), whose skills `install.py` places from the environment.
- For a target not on GitHub the pages are scrubbed (`wheels.scrub.scrub_markdown`).

Rejected:

- **Shipping `AGENTS.md`**: its rules are for changing the project, and it names what the project keeps to itself.
- **A build step in each project's `setup.py`**: one copy per project of the same code, and the scrub, which knows the
  target, could not run.
- **Links from the project's folder into the environment**: they break with the environment, and need rights Windows
  does not give by default.
- **Placing the skills of every installed package**: a third party's text would become instructions in the project
  unasked.

## Consequences

- A release workflow needs an aisland on PyPI that has the command: aisland is released first.
- The source package carries no skill. The comparison of a checkout with PyPI's wheel leaves skills out, or every
  release would read as behind.
- A copy in the project's folder is as old as the last `install.py` run; one of a package since removed stays until the
  user deletes it.
- A scrubbed page can lose part of a sentence with a line that named the workspace.
