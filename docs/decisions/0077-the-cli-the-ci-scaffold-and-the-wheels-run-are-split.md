# The CLI, the CI scaffold and the wheels run are split by what they do

[module-split] (follows record 0066)

## Context

Three modules grew to the size `manager.py` had before its split (record 0066): one `cli.py` held all 103 commands in
2,234 lines; `services/jenkins.py` mixed the Jenkins service with CI-file generation (a 341-line scaffold method that
used `self` only for `self.url()`); one `wheels.py` ran the whole build in a 277-line function with 83 branches and
three nested closures.

## Decision

- `aisland/cli/` is a package. `_base.py` holds `main`, the group and command classes and what several groups share;
  each command group is a module (`workspace`, `configure`, `editor`, `worktree`, `toplevel`, `wheels`, `services`,
  `tunnel`). A module defines its group without `main` (`click.group(cls=Group)`), and `__init__.py` adds every
  group, so no command module imports the package and nothing registers itself on import. The entry point is
  `aisland.cli:main`.
- `ci/ci_scaffold.py` is `aisland jenkins scaffold`: `scaffold(project, force, jenkins_url)` over `project_facts`,
  functions of their own for the package folder, the selected extras, the internal dependencies and the token
  owner. `services/jenkins_jobs.py` holds the jobs aisland seeds, functions of the Jenkins home; only
  `init_pipelines` takes the service, which it stops and starts around them. Their settings are
  `services/jenkins_settings.py`. `services/jenkins.py` keeps the service itself.
- `wheels/` is a package, and `wheels.build.vendor_wheels` is a driver over the run's phases: a frozen `WheelsPlan`
  of what the target needs and what PyPI has, then the extra, the builds, the folder, the checks, the commit.
  `wheels/report.py`, `wheels/files.py` and `wheels/check.py` take the report, the files beside the wheels and the
  checks; they import nothing of `wheels/build.py`.
- A name another module uses is public (`provenance_header`, `ZIP_TIME`, `PYPI_INDEX_ARGS`, `owner_of`,
  `write_wheels`, …).

## Consequences

- A generated file names its generator by path: `Jenkinsfile.local`'s limit line (`STAGE_LIMITS in
  aisland/ci/ci_scaffold.py`), the wheels folder's `README.md` and `wheels.yaml` headers (`wheels/files.py`).
- Tests patch the module whose code makes the call: `ci_scaffold.is_private_repo`,
  `services.jenkins_settings.setup_global_properties`, `wheels.check.PYPI_INDEX_ARGS`, and the workspace root
  through `locations.workspace_root`, never a name bound in one CLI module.

## Example

```python
# aisland/cli/wheels.py — a group's module: no import of the package, no `main`
@click.group(name="wheels", cls=_WheelsGroup, invoke_without_command=True)
def wheels_group(...) -> None: ...

# aisland/cli/__init__.py adds it:  main.add_command(wheels_cli.wheels_group)
```

## What you may change

Which module a command group or a phase lives in, as long as no command module imports the package, the lower wheels
modules import nothing of `wheels/build.py`, and every `--help` stays what it was unless a change means it to
differ.

---

[The architecture and every decision](../architecture.md#the-decisions)
