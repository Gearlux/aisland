# The scaffolder pre-installs the closure of what CI installs — not every reachable extras group

## Context

`.[dev]` alone cannot resolve an unreleased sibling from PyPI, so the generated pipelines first pre-install each
unreleased internal dependency from its git URL with `--no-deps`, and something must compute which. Walking "every
workspace name in `project.dependencies` or any extras group" transitively collected packages no install step
requests: an app depending on one sibling got that sibling's *dev* extra (`trainer`, `labels`) and trainer's
*compiler* extra (`compiler`), installed half-broken under `--no-deps`, for a project importing none of them. Mutual
dev-extra references also cycled back, so a pipeline pre-installed its *own* `main` over the checkout under test.

## Decision

The closure mirrors the install steps the templates emit, node by node:

- the **root** contributes its base dependencies plus the extras its CI installs — `.[dev,<the committed
  selections' extras>]` and the best-effort `.[notebook]` step;
- a **transitive** dependency contributes its base dependencies plus only the extras the incoming requirement named
  (`trainer[keras]` walks trainer's `keras` extra);
- the root's own distribution is discarded from the result;
- specs are parsed with `packaging.Requirement` (a regex split could not parse `trainer[torch]>=0.1.0`).

## Consequences

- A pre-install list is the project's real dependency cone (measured: twelve projects' lists shrank; the one-sibling
  app went from five to two). A sibling named only in a dependency's dev extra reaches no consumer; a root that needs
  it says so in its own extras, which is also where uv looks.
- The committed CI files do not change when an unrelated project edits its dev extra.
- Kept on purpose: transitive **base** dependencies (the reason the loop exists) and the topological order (by base
  dependencies only — every pre-install is `--no-deps`, so order is cosmetic).

## Example

```toml
# app/pyproject.toml                      # libmid/pyproject.toml
[project]                                 [project]
name = "app"                              name = "libmid"
dependencies = ["libmid>=0.1.0"]          [project.optional-dependencies]
                                          dev = ["libextra>=0.1.0", "pytest"]
```

```groovy
// app/Jenkinsfile — libmid is pre-installed; libextra is NOT (nothing requests libmid[dev]):
sh "${VENV_BIN}/uv pip install --no-deps git+https://github.com/acme/libmid.git@main"
sh "${VENV_BIN}/uv pip install -e .[dev]"
```

## What you may change

- Which extras count as installed by CI tracks the templates: a template that installs a new extras group adds it to
  the root-node walk in the same change (adjacent in `ci/ci_scaffold.py`).
- What must not change: no transitive extras walk "to be safe";
  `tests/test_jenkins_scaffold.py::TestTheInternalDepClosureFollowsWhatCIInstalls` pins both directions.

---

[The architecture and every decision](../architecture.md#the-decisions)
