# A recurring environment skew becomes a doctor check, not a note

## Context

The workspace `.venv` is shared and built incrementally, so one install can leave a package
pair inconsistent: both OpenCV wheels installed (they own the same `cv2/` files, so their native
libraries mix), `huggingface_hub` left below what `transformers` imports, an MCP SDK whose server
module was renamed between majors. The Docker layer drifts the same way: a `credsStore` entry
naming a credential helper that was uninstalled, and a Colima VM whose trust store lacks the CA
of a TLS-intercepting proxy the host already trusts. Each failure surfaces far from its cause — a
`dlopen` error during pytest collection, every `docker pull` dying on credentials it does not need. Written up as a
note in an `AGENTS.md`, a skew is diagnosed again from the start at every recurrence: a note does not run.

## Decision

`aisland doctor` runs the tuple `CHECKS` of `check_*` functions. Each returns
`CheckResult(name, ok, detail, remedy)`; the command exits 1 when any check failed, so a CI step
can gate on it.

- **A check is specific.** It names one known skew and carries the copy-pasteable command that
  fixes it; the test suite asserts every failing result has a remedy.
- **Imports run in a subprocess** (`_import_probe`). A broken native bundle can abort the
  interpreter, and a doctor that dies while diagnosing is worse than none.
- **A check mirrors an invariant enforced elsewhere, and names it.** The OpenCV check mirrors the
  `opencv-python ; sys_platform == 'never'` override in `uv_config._ROOT_UV_BASE`, so the doctor
  cannot grow a second policy that drifts from the first.
- **A probe that cannot run passes with a note**: no Colima installed, a stopped VM (the doctor
  never boots one), an unparseable config, a network error. This is the rule
  `supervisor._preflight_full_disk_access` follows: an inconclusive probe must never cry
  wolf, or the operator learns to ignore the tool.
- **VM state is `DockerService.is_running()`** (the exit code of `colima status`), never a second
  parse of colima's output.

Rejected: a generic venv linter. `pip check` already lists lines that are expected here — a
library pinning one exact OpenCV build, libraries asking for the GUI wheel the workspace drops on
purpose — and a doctor that reported them would fail on every healthy machine.

## Consequences

- A recurrence costs one command and one fix line instead of a forensic session; a laptop without Docker passes.
- The `colima-tls` remedy stays manual (user ruling): installing the network's CA automatically at `aisland docker
  start` would silently trust whatever intercepts TLS on any network the machine joins, to save a rare one-command
  fix. The CA install does not survive `colima delete`, which is why the check exists.
- A check judges what the machine runs, not a proxy for it. `torch-ext-lock` reads this venv's torch: torch up to 2.13
  locks a JIT build with a lock file whose existence blocks, 2.14 holds an OS lock and leaves the file behind after
  every healthy build (measured: a build killed mid-compile left the next import waiting over 240 s on 2.13.0 and
  loading in 43 s on 2.14.1), so from `_TORCH_OS_LOCK_SINCE` the check passes saying why.
- A fix aisland may not apply is written where the user meets the problem. Pylance died with `JavaScript heap out of
  memory` seven times in a morning in a 28-project workspace, silently taking completion away; only a Node.js of its
  own (`python.analysis.nodeExecutable: auto`) stopped it, and Pylance reads that setting from User settings only.
  `pylance-memory` reads the language-server log and fails with the line to add; aisland never writes the user's VS
  Code settings (the root `pyrightconfig.json` excluding the projects: record 0091).
- Each check's inputs and edge cases: record 0092.

## Example

```python
# aisland/doctor.py — a new check is one function plus one tuple entry
CHECKS: Tuple[Callable[[], CheckResult], ...] = (
    check_opencv_single_variant,
    check_huggingface_hub_floor,
    check_mcp_server_api,
    check_docker_credsstore,
    check_colima_vm_trust,
    check_jenkins_java,      # record 0018
    check_torch_extension_lock,
    check_tunnel_relay,
    check_tunnel_connect,
    check_pylance_memory,
    check_rust_toolchain,
)
```

```text
# the opencv check's report when both OpenCV wheels are installed (exit 1)
  ✗ opencv           opencv-python=4.12.0.88 is installed; the workspace override drops it and keeps opencv-python-headless=4.13.0.92 — both own cv2/, so .dylibs will mix
      fix: uv pip uninstall opencv-python && uv pip install --force-reinstall opencv-python-headless   # use `uv pip`, not `pip` — pip does not read uv.toml's overrides
```

## What you may change

- Add a check: a `check_*` returning `CheckResult`, appended to `CHECKS`, with tests for its failing, passing and
  inconclusive branches. The report's wording and order; the log lines `pylance-memory` matches
  (`_PYLANCE_OUT_OF_MEMORY`, `_PYLANCE_OWN_NODE`) when Pylance rewords them; `_TORCH_OS_LOCK_SINCE` down to 2.14.0
  once a 2.14.0 build is measured the same way.
- What must not change: a failing result carries a remedy; imports stay out of process; an
  inconclusive probe passes; the doctor only reads — it never changes the environment and never
  boots a VM.

---

[The architecture and every decision](../architecture.md#the-decisions)
