# No test reaches the real workspace or its state unless it says so

[test-isolation]

## Context

From a checkout aisland finds its workspace and its state from the package's own place, so a test that forgot to point
either elsewhere worked on the real workspace aisland is developed in. GitHub's runners in turn check aisland out alone,
where no workspace exists.

## Decision

- Two autouse fixtures make the real workspace root and the real state folder unreachable; a test that means the real
  workspace says so with a marker and is skipped where there is none.
- A test patches the module whose code makes the call.
- The wheels tests reach no network.

## Consequences

- **The root has one source**: a test points it with `monkeypatch.setattr(locations, "workspace_root", lambda:
  tmp_path)`, patching the module whose code makes the call, never the one that defines a name (`from x import f`
  binds a copy).
- The autouse `tests/conftest.py::no_real_workspace` makes `locations.workspace_root()` raise `RealWorkspaceReached`
  naming the test; `tests/conftest.py::no_real_state` answers a state folder of the test's own (from a checkout
  `locations.state_dir()` is the checkout itself). A test of the real workspace's facts carries `needs_workspace`
  (`tests/workspace_layout.py`) or `@pytest.mark.real_workspace`, and is skipped where there is none, never failed. An
  `aisland` a test starts as its own process is not covered: pass its folder another way or run a read-only command
  (`tests/test_no_real_workspace.py`).
- **GitHub CI checks aisland out alone and installs only `.[dev]`**, so `dev` holds everything the gates and suite
  need (the tools, `liquifai`, `setuptools`, `wheel`, `uv`). The runners have no git identity: every test commits as
  `conftest.git_identity`'s author. Reproduce CI in a fresh venv holding only `aisland[dev]`, a lone clone and an
  empty `HOME` before changing either.
- **Tests reach no network**: the end-to-end tests run the real uv with `UV_OFFLINE=1`, a fresh cache and
  `wheels.check.PYPI_INDEX_ARGS` pointed at a local folder (`offline_uv`); the pip tests run with
  `PIP_CONFIG_FILE=/dev/null` against a local PEP 503 index. A wheel a test writes by hand
  (`tests/test_wheels.py::_wheel`) gives every member one fixed time (`wheels.files.ZIP_TIME`), as a real build does.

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
