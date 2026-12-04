# A dev dependency that needs more than pip is declared by the dependency itself

## Context

Playwright's package cannot open a page on its own: the browser is a separate download (`playwright install
chromium`). A browser-driven test runs in the venv `aisland setup` builds and on the runners the scaffolded CI builds;
both install the `dev` extra with pip/uv and neither fetches the browser, so the test skips in both — a green build
that quietly checks less.

## Decision

The dependency IS the declaration. `selection.dev_extra_names` reads the `dev` extra's distribution names (through
`packaging.Requirement`); `playwright_browser.browser_install_command` turns a `playwright` among them into the venv's
`playwright install chromium`, which `aisland setup` runs right after that project's editable install. The CI
template set emits the same line after `.[dev]` in the runner files: once in `Jenkinsfile`, and in every `ci.yml` job
that runs pytest, with `--with-deps` (an Ubuntu runner lacks the OS libraries and has sudo). `Jenkinsfile.local`
fetches nothing (record 0012). As with the `slow` marker, a project opts in through something it declares anyway, and
one that does not gets byte-identical output.

Rejected: a generic `[tool.aisland] post-install = ["…"]` list of shell commands — a fourth grammar, rendered into
three templates and run by setup, for one known user. A second such dependency is the moment to generalise.

## Consequences

- A browser-driven test runs wherever the suite runs; its skip guards only a hand-built environment.
- Chromium only, one name in one constant (`PLAYWRIGHT_BROWSER`) shared by setup and the scaffold.
- A Jenkins agent downloads the browser once per user (Playwright's cache is per user); a GitHub runner per job.

## Example

```toml
# <project>/pyproject.toml — the whole declaration
[project.optional-dependencies]
dev = ["pytest>=7.0.0,<9.0.0", "playwright>=1.40.0,<2.0.0"]
```

```python
from aisland.setup.playwright_browser import browser_install_command
browser_install_command(Path("proj/pyproject.toml"), Path(".venv/bin"))
# ['.venv/bin/playwright', 'install', 'chromium']   — None for a project without the dependency
```

## What you may change

- The browser set: the constant, the template lines and the pins in `tests/test_jenkins_scaffold.py` together.
- A declared post-install list, once a second dependency needs it, as a replacement for this rule, never beside it.

---

[The architecture and every decision](../architecture.md#the-decisions)
