# No test reaches the real workspace or its state unless it says so

*Written down 2026-12-04, from the rules the agent rulebook carried; the mechanisms are older.* [test-isolation]

## Context

From a checkout aisland finds its workspace and its state from the package's own place, so a test that forgot to point
either elsewhere worked on the workspace aisland is developed in. GitHub's runners in turn check aisland out alone,
where that workspace does not exist.

## Decision

- Two autouse fixtures make the real workspace root and the real state folder unreachable; a test that means the real
  workspace says so with a marker and is skipped where there is none.
- A test patches the module whose code makes the call.
- The wheels tests reach no network.

## Consequences

- **A test patches the module whose code makes the call**, never the one that defines the name (`from x import f`
  binds a copy). The workspace root has one source: a test points it at its folder with
  `monkeypatch.setattr(locations, "workspace_root", lambda: tmp_path)`. **No test reaches the real workspace unless it
  says so:** the autouse `tests/conftest.py::no_real_workspace` makes `locations.workspace_root()` raise
  `RealWorkspaceReached` naming the test; one that tests the real workspace's facts carries `needs_workspace` or
  `@pytest.mark.real_workspace`. An `aisland` a test starts as its own process is not covered (from a checkout it finds
  the real root by its place): pass its folder another way or run a read-only command
  (`tests/test_no_real_workspace.py`). **Nor its state:** from a checkout `locations.state_dir()` is the checkout itself,
  so the autouse `tests/conftest.py::no_real_state` answers a folder of the test's own instead (a test pointing
  `state_dir` elsewhere replaces it; `real_workspace` keeps the real one).
- GitHub CI checks aisland out ALONE and installs only `.[dev]`, so `dev` holds everything the gates and suite need
  (the tools, `liquifai`, `setuptools`, `wheel`, `uv`). A test asserting the REAL workspace carries `needs_workspace`
  (`tests/workspace_layout.py`) and is skipped there with its reason, never failed. The runners have no git
  identity: every test commits as `conftest.git_identity`'s author. Reproduce CI in a fresh venv holding only
  `aisland[dev]` and `pip`, in a `git clone` of aisland alone, with `HOME` an empty folder, before changing either.
- Tests reach no network: the end-to-end tests run the real uv with `UV_OFFLINE=1`, a fresh cache, and
  `wheels.check.PYPI_INDEX_ARGS` pointed at a local folder (`offline_uv`); the pip tests run with
  `PIP_CONFIG_FILE=/dev/null` against a local PEP 503 index. A wheel a test writes by hand
  (`tests/test_wheels.py::_wheel`) gives every member one fixed time (`wheels.files.ZIP_TIME`), as a real build stamps

## Example

```python
def test_setup_writes_the_file(tmp_path, monkeypatch):
    monkeypatch.setattr(locations, "workspace_root", lambda: tmp_path)   # the one source of the root
    ...

@pytest.mark.real_workspace
def test_the_real_workspace_has_no_unsatisfiable_internal_specs(): ...
```

## What you may change

The fixtures' mechanics. Not: a test that reads or writes the real workspace or its state without the marker, or a
marked test that fails instead of being skipped where the workspace is absent.

---

[The architecture and every decision](../architecture.md#the-decisions)
