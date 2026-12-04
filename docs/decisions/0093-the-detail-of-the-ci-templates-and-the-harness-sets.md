# The detail of the CI template set and of the harness sets

[ci-harness-detail]

## Context

The CI files and the agent harness are both rendered or installed from sets a workspace can replace, into folders that
hold a person's own files, on paths that may hold a space.

## Decision

- A set says what it brings; aisland checks every path it would write before writing any.
- A copy aisland installed is replaced only while it is still the copy aisland wrote.
- A template change reaches a running Jenkins by posting each job's configuration.

## Consequences

**CI templates** (the mechanism: record 0068; the closure: 0010; playwright: 0011; Node tests: 0072).

- `ci_scaffold.scaffold` works out `ci_templates.Facts` (`project_facts`) and renders the chosen set
  (`ci_templates.render`, `StrictUndefined`, `keep_trailing_newline`); it writes no file text of its own, so every
  rule below is a rule of the templates and the facts. Variables come from the set's defaults, `[ci.variables]`, and
  the project's `ci` table. A change to aisland's own output is a change to its templates, held byte for byte
  (`tests/test_ci_templates.py`). A set's `[files]` paths stay below their folders and out of `.git`
  (`ci_templates._inside`, `::test_a_set_writing_outside_the_project_is_refused`).
- **Every path a generated `sh` step names is quoted** (`'${VENV_BIN}'/…`, `\"${VENV_BIN}\"/…` inside `bash -c '…'`):
  a workspace at `~/My Projects/acme` must build
  (`tests/test_jenkins_scaffold.py::TestTheLocalPipelineInstallsNothing::test_a_workspace_whose_path_holds_a_space_passes_the_check`).
- **A manual build is the fast run; the nightly one adds the slow tests** (why: record 0015). A project with a `slow`
  marker gets a `SLOW_TESTS` parameter (default false) in `Jenkinsfile.local`, and its Slow Tests stage runs only
  `when` it is true; `Jenkinsfile` and `ci.yml` keep the slow leg on every push. The orchestrator passes `SLOW_TESTS:
  slowTests()` (true for its timer's run or a tick on its own `SLOW_TESTS`) to the projects with the marker only.
  Jenkins drops a parameter a job does not define, so a seeded job (`jenkins_job_config.local_job_config`) and the
  orchestrator define it before their first run (`::TestTheSlowMarkerSplitsTheTestInvocations`,
  `tests/test_orchestrator_executor.py`). A registered `slow` marker splits the test run in all three templates (exit
  5 tolerated); an unmarked project's output is byte-identical.
- **Deploying a template change to a running Jenkins:** `aisland jenkins scaffold --force`, then POST each job's
  `/job/<name>/config.xml` with a crumb and `Content-Type: application/xml; charset=utf-8` (without the charset, HTTP
  500). A running build keeps its script. `aisland jenkins init --local` also works but stops Jenkins and prompts.
- Every `uses:` in `ci.yml` comes from `GH_ACTIONS` (moving major tags on node24; `setup-uv` stays `@v7`); the
  hand-written `release.yml` files are bumped in the same change (`::TestTheWorkflowActionsRunOnNode24`). Every
  coverage run of the three templates passes `--cov-branch` (aisland rules → "Keep Branch Coverage On"), and aisland's
  own `pyproject.toml` sets `[tool.coverage.run] branch = true` (`::test_every_coverage_run_measures_branches`).
- Node tests are found by `ci_scaffold.node_test_folders` (the fact `node_tests`, last in `Facts` and defaulted). In
  `Jenkinsfile.local` a folder without `node_modules` stops the stage with `<project>/<folder> has no node_modules -
  run npm install there`; the venv is first on the stage's `PATH` (`PATH+VENV`)
  (`::TestAPackageJsonWithATestScriptGetsNodeTests`).
- Verify Examples runs `examples/*.py` and `examples/*/run.py` (`::test_scaffold_emits_directory_example_runner`).

**Harness sets** (the mechanism: records 0029 and 0075).

- **A set's name is one plain folder name** (`harness._SET_NAME`: letters, digits, `.`, `_`, `-`, starting with a
  letter or digit), checked before a git set is cloned or its old clone removed: it names `.agents/<name>/` and the
  clone's folder under `clones_dir()`, so `..` or `/` would reach outside. A place a set writes never has `.git`, in
  any letter case, as any part (`tests/test_harness_sets.py`).
- `[harness] sets = []` installs nothing. A git entry without a ref, an unreachable url or a missing ref is refused
  naming the line. Without a `harness.toml` the usual places are read (`harness._usual_places`).
- A set's `harness.toml` and a template set's `template.toml` carry `format` as `workspace.toml` does
  (`toml_places.format_refusal`: none is 1, a newer one refused naming the line and the upgrade, a value that is no
  whole number refused; `harness.SET_FORMAT`, `ci_templates.SET_FORMAT`); aisland's own sets write `format = 1`.
- **A harness file reaches aisland through its commands, never its modules** (`aisland workspace projects` for the
  dependency order, never `python3 -c "from aisland…"`): `docs/stability.md` keeps the modules out of the interface,
  and the files run in other workspaces against other aisland releases.
- `harness/` holds only what every aisland workspace shares: no workspace's project names, private names, domain rules
  or dated rulings — a dated ruling is one workspace's decision, kept in that workspace's records
  (`::test_the_harness_names_no_project_of_the_workspace_it_was_written_in`,
  `::test_the_harness_carries_no_dated_ruling_of_the_workspace_it_was_written_in`). A command cites a rule as
  `aisland rules → "<bold heading>"`, which `harness/AGENTS.md` must hold
  (`::test_every_section_a_command_cites_is_in_the_rules`): rename a rule and its citations together.
- From a checkout, links; from a wheel, copies (`locations.FROM_CHECKOUT`) — but a set that lives in the workspace
  (kind `project` or `folder`, the root project's among them) is linked either way, since it is edited and committed
  where it lives (`::test_a_set_inside_the_workspace_is_linked_from_a_wheel_too`). A copy is replaced only while its
  fingerprint is the one `.agents/installed.json` recorded, or it equals its source; anything else is kept and named.
  A file in `.agents/` aisland does not ship is never touched.
- Projects' skills are linked by `_project_skills` / `_link_skill`, for projects in `Workspace.install_order` and the
  root project; none under `sets = []`.
- Every installed file is ignored by its own path, never its folder, so a workspace's own command stays committable.
  Every project folder gets `.claude/commands` too — Claude Code reads only the folder a session starts in — excluded
  through its repository's `.git/info/exclude`.
- Setup installs the harness before provisioning; the commands that commit carry `model: sonnet`. `harness/` is no
  package: a new file kind there joins `[tool.setuptools.package-data]`
  (`tests/test_packaging.py::test_the_package_holds_the_templates_and_the_git_scripts`).

## Example

```toml
# workspace.toml
[harness]
sets = ["aisland", "acme", { git = "https://example.com/team/harness.git", ref = "v1" }]

[ci]
templates = "ci-templates"
```

## What you may change

A set's keys, with `docs/stability.md`. Not: a precedence by position between two sets placing one path, a file
written outside its folder or into `.git`, or a kept file overwritten or deleted.

---

[The architecture and every decision](../architecture.md#the-decisions)
