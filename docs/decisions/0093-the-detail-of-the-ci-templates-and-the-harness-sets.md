# The detail of the CI template set and of the harness sets

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [ci-harness-detail]

## Context

The CI files and the agent harness are both rendered or installed from sets a workspace can replace, into folders that
hold a person's own files, on paths that may hold a space.

## Decision

- A set says what it brings; aisland checks every path it would write before writing any.
- A copy aisland installed is replaced only while it is still the copy aisland wrote.
- A template change reaches a running Jenkins by posting each job's configuration.

## Consequences

- **The files come from a TEMPLATE SET.** [ci-templates] `ci_scaffold.scaffold` works out the project's FACTS
  (`ci_scaffold.project_facts` → `ci_templates.Facts`) and renders every file of the chosen set (`ci_templates.render`);
  it writes no file text of its own, so every rule below is a rule of the templates (`aisland/templates/ci/`) and the
  facts. Delimiters are `<[ ]>`, `<% %>`, `<# #>`, never Jinja's braces (`[[…]]` Groovy lists, `${{ }}` and `[[ ]]`
  shell tests appear in CI files); `StrictUndefined`, `keep_trailing_newline`. The set is chosen by `workspace.toml`
  `[ci] templates` (a folder of the workspace, else an `aisland.ci_templates` entry point name) and a project's `ci = {
  templates = … }`; variables: the set's defaults, `[ci.variables]`, the project's `ci` table — an undeclared one and a
  required one unset are refused naming the file. aisland writes each file's provenance header
  (`ci_templates.header`); a set never needs to. A change to aisland's own output is a change to its templates, held
  byte for byte by the existing pins (`tests/test_ci_templates.py`). A set's `[files]` paths and templates stay below
  their folders and out of `.git` in any case (`ci_templates._inside`), as a harness set's do
  (`::test_a_set_writing_outside_the_project_is_refused`). **Every path a generated `sh` step names is quoted**
  (`'${VENV_BIN}'/…`, `\"${VENV_BIN}\"/…` inside `bash -c '…'`): a workspace at `~/My Projects/acme` must build
  (`tests/test_jenkins_scaffold.py::TestTheLocalPipelineInstallsNothing::test_a_workspace_whose_path_holds_a_space_passes_the_check`).
- **A manual build is the fast run; the nightly one adds the slow tests.** A project with a
  `slow` marker gets a `SLOW_TESTS` parameter (default false) in `Jenkinsfile.local`, and its Slow Tests stage runs
  only `when` it is true; `Jenkinsfile` and `ci.yml` keep the slow leg on every push. The orchestrator passes
  `SLOW_TESTS: slowTests()` (true for its timer's run or a tick on its own `SLOW_TESTS`) to the projects with the
  marker only. Jenkins drops a parameter a job does not define, so a seeded job (`jenkins_job_config.local_job_config`) and
  the orchestrator define it before their first run (`::TestTheSlowMarkerSplitsTheTestInvocations`,
  `tests/test_orchestrator_executor.py`). A registered `slow` marker splits the test run in all three templates (exit 5
  tolerated); an unmarked project's output is byte-identical.
- Deploying a template change to a running Jenkins: `aisland jenkins scaffold --force`, then POST each job's
  `/job/<name>/config.xml` with a crumb and `Content-Type: application/xml; charset=utf-8` (no charset → HTTP 500). A
  running build keeps its script. `aisland jenkins init --local` also works but stops Jenkins and prompts.
- The pre-install closure follows what CI installs: the root's base deps + its CI extras; a transitive dep's base deps
  + only the extras its requirement names (never every extras group); specs via `packaging.Requirement`
  (`::TestTheInternalDepClosureFollowsWhatCIInstalls`) [closure].
- Every `uses:` in `ci.yml` comes from `GH_ACTIONS` (moving major tags on node24; `setup-uv` stays `@v7`); the
  hand-written `*/.github/workflows/release.yml` are bumped in the same change (`::TestTheWorkflowActionsRunOnNode24`).
  Every coverage run of the three templates passes `--cov-branch` (aisland rules → "Keep Branch Coverage On"), and
  aisland's own `pyproject.toml` sets `[tool.coverage.run] branch = true` (`::test_every_coverage_run_measures_branches`).
- `playwright` in a `dev` extra: setup and the runner files fetch chromium (`--with-deps` in `ci.yml`);
  `Jenkinsfile.local` fetches nothing (`tests/test_playwright_browser.py`) [playwright].
- **A `package.json` with a `test` script is a Node test run CI runs.** [node-tests] `ci_scaffold.node_test_folders`
  reads the `package.json` files git sees in the project (tracked, or untracked and not ignored; a walk skipping
  `node_modules` and hidden folders outside git) and keeps each folder whose `scripts.test` is a non-empty string (the
  fact `node_tests`, last in `Facts` and defaulted). Each gets a Node Tests stage after the unit tests: `npm ci` (else
  `npm install`) and `npm test` in `Jenkinsfile` and `ci.yml`'s `node-tests` job (`setup-node`, Node.js 24); in `Jenkinsfile.local` only `npm
  test`, a folder without `node_modules` stopping the stage with `<project>/<folder> has no node_modules - run npm
  install there` — the local pipeline installs nothing. The venv is first on the stage's `PATH` (`PATH+VENV`). A
  project without such a folder gets byte-identical files (`::TestAPackageJsonWithATestScriptGetsNodeTests`).
- Verify Examples runs `examples/*.py` and `examples/*/run.py` (`::test_scaffold_emits_directory_example_runner`).
- **A set's name is one plain folder name** (`harness._SET_NAME`: letters, digits, `.`, `_`, `-`, starting with a
  letter or digit), checked before a git set is cloned or its old clone removed — it names `.agents/<name>/` and the
  clone's folder under `clones_dir()`, so `..` or `/` would reach outside. A place a set writes never has `.git`, in any
  letter case, as any part (`tests/test_harness_sets.py`).
- **A workspace combines harness sets.** [harness-sets] `workspace.toml` `[harness] sets`, in order, `["aisland"]` when
  absent, `[]` installs nothing: `"aisland"`, a workspace project (its `[tool.aisland] harness` folder, else the
  project itself), a workspace folder, an `aisland.harnesses` entry point name, `{ git, ref, name?, exclude? }` (cloned
  into `harness.clones_dir()`, fetched again only when url or ref changes; no ref, an unreachable url or a missing ref
  is refused naming the line). A set's `harness.toml` (`rules`, `commands`, `scripts`, `[files]`) says what it brings;
  without one the usual places are read (`harness._usual_places`, never the `.claude/commands` link aisland makes).
  A set's `harness.toml` and a template set's `template.toml` carry `format` as `workspace.toml` does
  (`toml_places.format_refusal`: none is 1, a newer one refused naming the line and the upgrade, a value that is no
  whole number refused; `harness.SET_FORMAT`, `ci_templates.SET_FORMAT`); aisland's own sets write `format = 1`
  (`tests/test_harness_sets.py`, `tests/test_ci_templates.py`).
  Rules land in `.agents/<set>/AGENTS.md`, `.agents/rules.md` imports them in order, and the workspace `AGENTS.md`
  imports `@.agents/rules.md` (never edited: setup names the line). Two sets placing one path are REFUSED before
  anything is installed, naming both — never a precedence by position; `exclude` leaves a file out and one naming
  nothing is refused. A new place an agent reads joins `_usual_places`; a new `harness.toml` key joins `_SET_KEYS` and
  `docs/stability.md`.
- **A harness file reaches aisland through its commands, never its modules** (`aisland workspace projects` for the
  dependency order, never `python3 -c "from aisland…"`): `docs/stability.md` keeps the modules out of the interface,
  and the files run in other workspaces against other aisland releases.
- `harness/` holds ONLY what every aisland workspace shares: no workspace's project names, private names, domain
  rules or dated rulings — a dated ruling is one workspace's decision, kept in that workspace's records
  (`::test_the_harness_names_no_project_of_the_workspace_it_was_written_in`,
  `::test_the_harness_carries_no_dated_ruling_of_the_workspace_it_was_written_in`); a workspace's own rule goes in its
  `AGENTS.md` below the import line. A command cites a rule as `aisland rules → "<bold heading>"`, and
  `harness/AGENTS.md` must hold that heading (`::test_every_section_a_command_cites_is_in_the_rules`): rename a rule and
  its citations together.
- From a checkout, links; from a wheel, copies (`locations.FROM_CHECKOUT`) — but a set that LIVES IN THE WORKSPACE
  (kind `project` or `folder`, the root project's among them) is linked either way, since it is edited and committed
  where it lives (`tests/test_harness_sets.py::test_a_set_inside_the_workspace_is_linked_from_a_wheel_too`). A copy is
  replaced only while its
  fingerprint is the one `.agents/installed.json` recorded, or it equals its source; anything else is kept and named —
  never overwritten, never deleted. A file in `.agents/` aisland does not ship is never touched, and an existing
  workspace `AGENTS.md` is never edited.
- **Each installed project's skills are linked at the root** (`_project_skills`, `_link_skill`): `<root>/.claude/skills/<skill>`
  → `<project>/.claude/skills/<skill>` for every folder holding a `SKILL.md` of a project in `Workspace.install_order`
  (an off project's is not) and of the root project; recorded and ignored like the sets' files, taken away once no
  installed project ships it, none under `sets = []`. A skill two projects ship is linked from neither, a folder of
  the workspace's own is kept — both said, setup going on (`tests/test_harness_sets.py`).
- Every installed file is ignored by its own path, never by its folder, so a workspace's own command stays
  committable. Every project folder (a direct subfolder with a `pyproject.toml`) gets `.claude/commands` too — Claude
  Code reads only the folder a session starts in — excluded through ITS repository's `.git/info/exclude`, never a
  tracked `.gitignore`.
- Setup installs it before provisioning; the commands that commit carry `model: sonnet`. `harness/` is no package: a
  new file kind there joins `[tool.setuptools.package-data]`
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
