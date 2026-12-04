# Imports at the top, containers typed, one completion guard

(follows record 0077)

## Context

Counted after the module split: 40 imports inside functions (13 in the CLI alone), 22 bare `dict`/`set` types that
`mypy --strict` named, eight copies of one `try … except Exception: return []` around the shell-completion callbacks,
and two job builders of 154 and 177 lines.

## Decision

- Every aisland import is at the top of its module, and the module-level import graph is acyclic: a cycle is
  broken by moving the shared piece down a layer ([the layers](../architecture.md#the-layers)), never by an import
  inside a function. `tests/test_imports.py` imports every module first in a fresh interpreter: with a cycle between
  `projects` and the workspace file put back, 25 modules fail it.
- `disallow_any_generics` for the package (aisland's `mypy.ini`, with the rest of `--strict` but
  `no_implicit_reexport`): `projects.ProjectMetadata` and `mcp_config.McpServer` (TypedDicts) for the
  shapes read by key, `AbstractSet[str]`, `Dict[str, str]`, `CompletedProcess[str]` elsewhere.
- `errors.quiet_completion` wraps every completion callback; it is the one `except Exception` around aisland's own code.
- `init_pipelines` and `_create_orchestrator_job` read as their steps (`_projects_to_seed`, `_seed_project_job`,
  `_stop_with_a_config_xml` in `services/jenkins_jobs.py`; `build_phases`, `phase_stages`, `_build_stage`,
  `orchestrator_script`, `orchestrator_config` in `ci/jenkins_job_config.py`).

## Consequences

`import aisland.cli` is not slower with every import at the top (measured: 0.34 s, against 0.45 s with the lazy
imports). A guarded callback covers its whole body, not only its read.

## Example

```python
@errors.quiet_completion
def _complete_projects(ctx: click.Context, param: click.Parameter, incomplete: str) -> List[CompletionItem]:
    ...   # any error of its own: no completion, never a traceback in the user's shell
```

## What you may change

Which helper a step lives in. Never an import that makes `tests/test_imports.py` fail, and never one inside a
function to get past it: break the cycle by moving the shared piece down. Only a standalone script's optional
library stays lazy.

---

[The architecture and every decision](../architecture.md#the-decisions)
