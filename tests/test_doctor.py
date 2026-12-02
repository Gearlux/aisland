"""`aisland doctor` — preflight checks for known recurring venv skew.

Each check encodes an invariant the workspace enforces elsewhere (the uv override policy in
`uv_config._ROOT_UV_BASE`, the huggingface_hub floor in the root AGENTS.md). These tests drive
the checks through both the healthy state and the exact broken state that motivated them, so
a future refactor cannot silently turn a check into a no-op.
"""

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest
from click.testing import CliRunner

from aisland import doctor
from aisland.cli import main
from aisland.tunnel import binary as tunnel_binary


@pytest.fixture()
def installed(monkeypatch: pytest.MonkeyPatch) -> Dict[str, Optional[str]]:
    """Control what `_installed_version` reports, without touching the real venv."""
    table: Dict[str, Optional[str]] = {}
    monkeypatch.setattr(doctor, "_installed_version", lambda name: table.get(name))
    return table


@pytest.fixture()
def probe(monkeypatch: pytest.MonkeyPatch) -> Dict[str, Any]:
    """Control the import probe's outcome and record the statements it was asked to run."""
    state: Dict[str, Any] = {"ok": True, "output": "4.13.0", "calls": []}

    def _fake(statement: str) -> Any:
        state["calls"].append(statement)
        return state["ok"], state["output"]

    monkeypatch.setattr(doctor, "_import_probe", _fake)
    return state


class TestOpenCVCheck:
    def test_healthy_when_only_headless_is_installed(
        self, installed: Dict[str, Optional[str]], probe: Dict[str, Any]
    ) -> None:
        installed["opencv-python-headless"] = "4.13.0.92"
        result = doctor.check_opencv_single_variant()
        assert result.ok is True
        assert "only opencv-python-headless=4.13.0.92" in result.detail

    def test_both_variants_installed_fails(self, installed: Dict[str, Optional[str]]) -> None:
        # The state that produced the dlopen failure: both wheels own cv2/, so an install of
        # either one leaves the other's .dylibs behind.
        installed["opencv-python"] = "4.13.0.92"
        installed["opencv-python-headless"] = "4.13.0.92"
        result = doctor.check_opencv_single_variant()
        assert result.ok is False
        assert "both own cv2/" in result.detail
        assert "uv pip uninstall opencv-python" in result.remedy

    def test_gui_wheel_alone_still_fails(self, installed: Dict[str, Optional[str]]) -> None:
        # Matching versions are not the invariant — the override drops this wheel outright.
        installed["opencv-python"] = "4.13.0.92"
        result = doctor.check_opencv_single_variant()
        assert result.ok is False
        assert "the workspace override drops it" in result.detail

    def test_no_opencv_at_all_is_not_a_failure(self, installed: Dict[str, Optional[str]]) -> None:
        assert doctor.check_opencv_single_variant().ok is True

    def test_broken_native_bundle_is_reported_with_the_dlopen_line(
        self, installed: Dict[str, Optional[str]], probe: Dict[str, Any]
    ) -> None:
        installed["opencv-python-headless"] = "4.13.0.92"
        probe["ok"] = False
        probe["output"] = "ImportError: dlopen(...): Library not loaded: @loader_path/libsrt.1.5.3.dylib"
        result = doctor.check_opencv_single_variant()
        assert result.ok is False
        assert "libsrt.1.5.3.dylib" in result.detail
        assert "force-reinstall" in result.remedy

    def test_import_is_probed_out_of_process(self, installed: Dict[str, Optional[str]], probe: Dict[str, Any]) -> None:
        # A broken native bundle can abort the interpreter; the doctor must not die with it.
        installed["opencv-python-headless"] = "4.13.0.92"
        doctor.check_opencv_single_variant()
        assert probe["calls"] == ["import cv2; print(cv2.__version__)"]


class TestHuggingFaceHubCheck:
    def test_skipped_when_transformers_absent(self, installed: Dict[str, Optional[str]]) -> None:
        result = doctor.check_huggingface_hub_floor()
        assert result.ok is True
        assert "not installed" in result.detail

    def test_healthy_when_the_import_surface_exists(
        self, installed: Dict[str, Optional[str]], probe: Dict[str, Any]
    ) -> None:
        installed["transformers"] = "5.1.0"
        probe["output"] = "1.12.2"
        result = doctor.check_huggingface_hub_floor()
        assert result.ok is True and "1.12.2" in result.detail

    def test_stale_hub_reports_the_pin_free_remedy(
        self, installed: Dict[str, Optional[str]], probe: Dict[str, Any]
    ) -> None:
        installed["transformers"] = "5.1.0"
        probe["ok"] = False
        probe["output"] = "ImportError: cannot import name 'is_offline_mode' from 'huggingface_hub'"
        result = doctor.check_huggingface_hub_floor()
        assert result.ok is False
        assert "is_offline_mode" in result.detail
        assert result.remedy == "uv pip install 'huggingface_hub>=1.5.0,<2.0'"


class TestMcpServerApiCheck:
    """The 2.x MCP SDK renamed the server class AND its module; the two never coexist.

    The real incident: `mcp` 2.0.0 resolved into the shared venv against an unbounded
    `mcp>=1.9.0` floor, `mcp.server.fastmcp` vanished, and `app-mcp` died on import —
    discovered only when someone tried to use it.
    """

    def test_skipped_when_mcp_absent(self, installed: Dict[str, Optional[str]]) -> None:
        result = doctor.check_mcp_server_api()
        assert result.ok is True
        assert "not installed" in result.detail

    def test_healthy_when_the_server_class_imports(
        self, installed: Dict[str, Optional[str]], probe: Dict[str, Any]
    ) -> None:
        installed["mcp"] = "2.0.0"
        probe["output"] = "2.0.0"
        result = doctor.check_mcp_server_api()
        assert result.ok is True
        assert "2.0.0" in result.detail

    def test_missing_server_class_reports_the_upgrade(
        self, installed: Dict[str, Optional[str]], probe: Dict[str, Any]
    ) -> None:
        installed["mcp"] = "1.28.1"
        probe["ok"] = False
        probe["output"] = "ModuleNotFoundError: No module named 'mcp.server.mcpserver'"
        result = doctor.check_mcp_server_api()
        assert result.ok is False
        assert "mcp.server.mcpserver" in result.detail
        assert "mcp>=2.0" in result.remedy

    def test_probes_the_exact_symbol_the_servers_import(
        self, installed: Dict[str, Optional[str]], probe: Dict[str, Any]
    ) -> None:
        """Guards against a refactor that turns the check into a version comparison.

        A version number does not prove the class is importable; the symbol does.
        """
        installed["mcp"] = "2.0.0"
        doctor.check_mcp_server_api()
        assert any("from mcp.server.mcpserver import MCPServer" in call for call in probe["calls"])


class TestDockerCredsStoreCheck:
    """A `credsStore` naming an absent helper kills EVERY docker pull before the registry is contacted.

    The real incident (2026-08-31): `~/.docker/config.json` still carried `"credsStore":
    "desktop"` after Docker Desktop was replaced by Colima, so `aisland iqengine start` died
    with `exec: "docker-credential-desktop": executable file not found in $PATH` — for a
    PUBLIC image that needs no credentials at all.
    """

    @pytest.fixture()
    def docker_config(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
        """Point `Path.home()` at a temp dir; return the docker config path inside it (not yet written)."""
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        (tmp_path / ".docker").mkdir()
        return tmp_path / ".docker" / "config.json"

    @pytest.fixture()
    def helpers(self, monkeypatch: pytest.MonkeyPatch) -> Dict[str, str]:
        """Control which `docker-credential-*` binaries `shutil.which` finds."""
        table: Dict[str, str] = {}
        monkeypatch.setattr(doctor.shutil, "which", lambda name: table.get(name))
        return table

    def test_no_config_file_is_healthy(self, docker_config: Path, helpers: Dict[str, str]) -> None:
        result = doctor.check_docker_credsstore()
        assert result.ok is True
        assert "nothing to skew" in result.detail

    def test_no_credsstore_key_is_healthy(self, docker_config: Path, helpers: Dict[str, str]) -> None:
        # The post-fix state of the incident machine: auths empty, no credsStore at all.
        docker_config.write_text(json.dumps({"auths": {}, "currentContext": "colima"}))
        result = doctor.check_docker_credsstore()
        assert result.ok is True
        assert "no credsStore" in result.detail

    def test_missing_helper_fails_with_the_removal_remedy(self, docker_config: Path, helpers: Dict[str, str]) -> None:
        # The exact state that produced the incident.
        docker_config.write_text(json.dumps({"auths": {}, "credsStore": "desktop"}))
        result = doctor.check_docker_credsstore()
        assert result.ok is False
        assert "docker-credential-desktop" in result.detail
        assert "config.json.bak" in result.remedy  # the remedy backs up before editing
        assert "credsStore" in result.remedy

    def test_present_helper_is_healthy(self, docker_config: Path, helpers: Dict[str, str]) -> None:
        # A working helper is NOT the skew — only a dangling reference is.
        docker_config.write_text(json.dumps({"credsStore": "osxkeychain"}))
        helpers["docker-credential-osxkeychain"] = "/usr/local/bin/docker-credential-osxkeychain"
        result = doctor.check_docker_credsstore()
        assert result.ok is True
        assert "osxkeychain" in result.detail

    @pytest.mark.parametrize("content", ["not json {{", "[]"])
    def test_unreadable_config_is_inconclusive_not_a_failure(
        self, docker_config: Path, helpers: Dict[str, str], content: str
    ) -> None:
        # An inconclusive probe must never cry wolf (same principle as
        # `supervisor._preflight_full_disk_access`): a mangled config is docker's problem
        # to report, not this check's.
        docker_config.write_text(content)
        result = doctor.check_docker_credsstore()
        assert result.ok is True
        assert "inconclusive" in result.detail


class TestColimaVmTrustCheck:
    """The Colima VM must verify TLS on the network the host is on, or every pull fails.

    The real incident (2026-08-31): a TLS-intercepting corporate firewall re-signs all
    traffic with a private CA that macOS trusts (System keychain) but the Ubuntu VM inside
    Colima does not — `docker pull` died with `tls: failed to verify certificate: x509:
    certificate signed by unknown authority` on the blob host. The fix (installing the CA
    into the VM) does NOT survive `colima delete`, which is why a doctor check exists.
    """

    @pytest.fixture()
    def colima(self, monkeypatch: pytest.MonkeyPatch) -> Dict[str, Any]:
        """Control colima's presence, the VM's run state, and the in-VM curl probe."""
        state: Dict[str, Any] = {"installed": True, "running": True, "curl_exit": 0, "urls": []}
        monkeypatch.setattr(
            doctor.shutil,
            "which",
            lambda name: "/opt/homebrew/bin/colima" if (name == "colima" and state["installed"]) else None,
        )
        monkeypatch.setattr(doctor, "_colima_running", lambda: state["running"])

        def _fake_curl(url: str) -> int:
            state["urls"].append(url)
            return int(state["curl_exit"])

        monkeypatch.setattr(doctor, "_vm_curl_exit", _fake_curl)
        return state

    def test_skipped_when_colima_is_not_installed(self, colima: Dict[str, Any]) -> None:
        colima["installed"] = False
        result = doctor.check_colima_vm_trust()
        assert result.ok is True
        assert "not installed" in result.detail
        assert colima["urls"] == []  # nothing was probed

    def test_a_stopped_vm_is_not_probed_and_not_a_failure(self, colima: Dict[str, Any]) -> None:
        # The doctor must never boot a VM, and a laptop not running Docker must pass preflight.
        colima["running"] = False
        result = doctor.check_colima_vm_trust()
        assert result.ok is True
        assert "not probed" in result.detail
        assert colima["urls"] == []

    def test_cert_failure_reports_the_ca_install_remedy(self, colima: Dict[str, Any]) -> None:
        # curl exit 60 is specifically "certificate verification failed" — the incident state.
        colima["curl_exit"] = 60
        result = doctor.check_colima_vm_trust()
        assert result.ok is False
        assert "cannot verify TLS" in result.detail
        assert "s_client" in result.remedy  # the CA is captured from a live handshake
        assert "update-ca-certificates" in result.remedy
        assert "restart docker" in result.remedy

    def test_a_network_hiccup_is_inconclusive_not_a_failure(self, colima: Dict[str, Any]) -> None:
        # Exit 7 = connection refused/unreachable: the handshake never happened, so trust
        # was not tested — an inconclusive probe must never cry wolf.
        colima["curl_exit"] = 7
        result = doctor.check_colima_vm_trust()
        assert result.ok is True
        assert "inconclusive" in result.detail

    def test_healthy_when_the_vm_verifies(self, colima: Dict[str, Any]) -> None:
        result = doctor.check_colima_vm_trust()
        assert result.ok is True
        assert "verifies TLS" in result.detail

    def test_probes_the_registry_the_workspace_pulls_from(self, colima: Dict[str, Any]) -> None:
        """Guards against a refactor silently retargeting the probe at an unrelated host."""
        doctor.check_colima_vm_trust()
        assert colima["urls"] == ["https://ghcr.io/v2/"]


class TestTunnelRelayCheck:
    """The relay probe runs only where a tunnel has been used, and names what to do when it fails."""

    def test_a_machine_with_no_tunnel_passes_without_probing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def explode(*args: Any, **kwargs: Any) -> None:
            raise AssertionError("a machine with no tunnel must not probe the relay")

        monkeypatch.setattr(doctor.tunnel, "relay_reachable", explode)

        result = doctor.check_tunnel_relay()

        assert result.ok
        assert "no tunnel configured here" in result.detail

    def test_a_reachable_relay_passes_with_what_it_answered(self, monkeypatch: pytest.MonkeyPatch) -> None:
        tunnel_binary.cli_path().parent.mkdir(parents=True, exist_ok=True)
        tunnel_binary.cli_path().write_text("")
        monkeypatch.setattr(doctor.tunnel, "relay_reachable", lambda *a, **k: (True, "the relay answers (HTTP 404)"))

        result = doctor.check_tunnel_relay()

        assert result.ok
        assert "HTTP 404" in result.detail

    def test_an_unreachable_relay_fails_with_a_command_to_run(self, monkeypatch: pytest.MonkeyPatch) -> None:
        doctor.tunnel.provider_path().parent.mkdir(parents=True, exist_ok=True)
        doctor.tunnel.provider_path().write_text("github\n")
        monkeypatch.setattr(doctor.tunnel, "relay_reachable", lambda *a, **k: (False, "the relay is unreachable: x"))

        result = doctor.check_tunnel_relay()

        assert not result.ok
        assert "cannot reach the editor" in result.detail
        assert result.remedy.startswith("curl ")
        assert doctor.tunnel.RELAY_HOST in result.remedy


class TestTunnelConnectCheck:
    """Where `aisland tunnel connect` has been used, what it needs here is checked, each gap with its fix."""

    @staticmethod
    def _used_here() -> None:
        doctor.tunnel_connect.cache_path().parent.mkdir(parents=True, exist_ok=True)
        doctor.tunnel_connect.cache_path().write_text("[]\n")

    @staticmethod
    def _devtunnel(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, user_show: str, status: int = 0) -> None:
        """A `devtunnel` on PATH whose `user show` prints ``user_show`` and exits with ``status``."""
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        script = bin_dir / "devtunnel"
        script.write_text(f"#!/bin/sh\necho '{user_show}'\nexit {status}\n")
        script.chmod(0o755)
        monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")

    @pytest.fixture()
    def msgpack_imports(self, monkeypatch: pytest.MonkeyPatch) -> List[str]:
        asked: List[str] = []

        def fake(statement: str) -> Any:
            asked.append(statement)
            return True, ""

        monkeypatch.setattr(doctor, "_import_probe", fake)
        return asked

    def test_a_machine_that_never_connected_passes_without_asking(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, msgpack_imports: List[str]
    ) -> None:
        monkeypatch.setenv("PATH", str(tmp_path))  # no devtunnel at all

        result = doctor.check_tunnel_connect()

        assert result.ok
        assert "`aisland tunnel connect` not used here" in result.detail
        assert msgpack_imports == []

    def test_a_forward_alone_counts_as_used(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, msgpack_imports: List[str]
    ) -> None:
        doctor.tunnel_connect.log_path().parent.mkdir(parents=True, exist_ok=True)
        doctor.tunnel_connect.log_path().write_text("Connected to tunnel: x\n")
        monkeypatch.setenv("PATH", str(tmp_path))

        assert not doctor.check_tunnel_connect().ok

    def test_without_devtunnel_the_fix_is_its_install(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, msgpack_imports: List[str]
    ) -> None:
        self._used_here()
        monkeypatch.setenv("PATH", str(tmp_path))

        result = doctor.check_tunnel_connect()

        assert not result.ok
        assert "no `devtunnel` on PATH" in result.detail
        assert result.remedy == doctor.tunnel_connect.install_hint()

    def test_without_msgpack_the_fix_is_the_extra(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        self._used_here()
        self._devtunnel(monkeypatch, tmp_path, "Logged in as someone@example.com using Microsoft.")
        monkeypatch.setattr(
            doctor, "_import_probe", lambda s: (False, "ModuleNotFoundError: No module named 'msgpack'")
        )

        result = doctor.check_tunnel_connect()

        assert not result.ok
        assert "No module named 'msgpack'" in result.detail
        assert result.remedy == "pip install 'aisland[connect]'"

    def test_not_signed_in_the_fix_is_the_sign_in(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, msgpack_imports: List[str]
    ) -> None:
        self._used_here()
        self._devtunnel(monkeypatch, tmp_path, "Not logged in.")

        result = doctor.check_tunnel_connect()

        assert not result.ok
        assert "devtunnel is not signed in" in result.detail
        assert result.remedy.startswith("devtunnel user login")

    def test_signed_in_passes_naming_the_account(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, msgpack_imports: List[str]
    ) -> None:
        self._used_here()
        self._devtunnel(monkeypatch, tmp_path, "Logged in as someone@example.com using Microsoft.")

        result = doctor.check_tunnel_connect()

        assert result.ok
        assert "Logged in as someone@example.com using Microsoft." in result.detail
        assert msgpack_imports == ["import msgpack"]

    def test_a_devtunnel_that_cannot_answer_passes_with_a_note(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, msgpack_imports: List[str]
    ) -> None:
        """The sign-in question goes to the service; offline, the doctor says so rather than failing."""
        self._used_here()
        self._devtunnel(monkeypatch, tmp_path, "Unable to reach the tunnel service.", status=1)

        result = doctor.check_tunnel_connect()

        assert result.ok
        assert "could not ask devtunnel" in result.detail
        assert "Unable to reach the tunnel service." in result.detail


class TestRustToolchainCheck:
    """`rust-toolchain` checks `rustc`, `cargo`, `rustfmt` and `clippy` whenever an active workspace project holds a
    `Cargo.toml`, and passes with a note when none does."""

    @staticmethod
    def _rust_workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, with_rust: bool = True) -> Path:
        root = tmp_path / "acme"
        (root / "lib").mkdir(parents=True)
        (root / "lib" / "pyproject.toml").write_text('[project]\nname = "lib"\nversion = "0.1.0"\n')
        if with_rust:
            (root / "lib" / "rust").mkdir()
            (root / "lib" / "rust" / "Cargo.toml").write_text('[package]\nname = "lib"\nversion = "0.1.0"\n')
        monkeypatch.setattr(doctor.locations, "workspace_root", lambda: root)
        monkeypatch.setattr(doctor.locations, "is_workspace", lambda folder, environ=os.environ: True)
        return root

    @staticmethod
    def _bin(folder: Path, name: str, body: str) -> None:
        script = folder / name
        script.write_text("#!/bin/sh\n" + body + "\n")
        script.chmod(0o755)

    def test_passes_when_no_project_holds_rust(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self._rust_workspace(tmp_path, monkeypatch, with_rust=False)
        result = doctor.check_rust_toolchain()
        assert result.ok is True
        assert "Cargo not needed" in result.detail

    def test_fails_when_cargo_is_missing(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self._rust_workspace(tmp_path, monkeypatch)
        bins = tmp_path / "bins"
        bins.mkdir()
        monkeypatch.setenv("PATH", str(bins))
        monkeypatch.setattr(doctor, "_cargo_bin_dir", lambda: tmp_path / "no-cargo-home")

        monkeypatch.setattr(doctor.sys, "platform", "darwin")
        result_mac = doctor.check_rust_toolchain()
        assert result_mac.ok is False
        assert "cargo is not on PATH (needed by lib)" in result_mac.detail
        assert "brew install rust" in result_mac.remedy

        monkeypatch.setattr(doctor.sys, "platform", "linux")
        result_linux = doctor.check_rust_toolchain()
        assert result_linux.ok is False
        assert "https://sh.rustup.rs" in result_linux.remedy

    def test_fails_when_rustup_has_no_default_toolchain(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self._rust_workspace(tmp_path, monkeypatch)
        bins = tmp_path / "bins"
        bins.mkdir()
        self._bin(bins, "rustup", "echo 'rustup 1.28.0'")
        self._bin(bins, "rustc", "echo 'error: rustup could not choose a version of rustc to run' >&2; exit 1")
        self._bin(bins, "cargo", "echo 'error: rustup could not choose a version of cargo to run' >&2; exit 1")
        monkeypatch.setenv("PATH", f"{bins}:/bin:/usr/bin")
        monkeypatch.setattr(doctor, "_cargo_bin_dir", lambda: tmp_path / "no-cargo-home")

        result = doctor.check_rust_toolchain()
        assert result.ok is False
        assert "rustup could not choose a version" in result.detail
        assert result.remedy == "rustup default stable && rustup component add rustfmt clippy"

    def test_fails_when_clippy_or_rustfmt_component_is_missing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._rust_workspace(tmp_path, monkeypatch)
        bins = tmp_path / "bins"
        bins.mkdir()
        self._bin(bins, "rustup", "echo 'rustup 1.28.0'")
        self._bin(bins, "rustc", "echo 'rustc 1.100.0'")
        self._bin(
            bins,
            "cargo",
            'case "$1" in --version) echo "cargo 1.100.0";; fmt) echo "rustfmt 1.11.0";; '
            'clippy) echo "error: cargo-clippy is not installed" >&2; exit 1;; esac',
        )
        monkeypatch.setenv("PATH", f"{bins}:/bin:/usr/bin")
        monkeypatch.setattr(doctor, "_cargo_bin_dir", lambda: tmp_path / "no-cargo-home")

        result = doctor.check_rust_toolchain()
        assert result.ok is False
        assert "clippy" in result.detail and "lib" in result.detail
        assert result.remedy == "rustup component add rustfmt clippy"

    def test_passes_when_rustc_cargo_rustfmt_and_clippy_all_run(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._rust_workspace(tmp_path, monkeypatch)
        bins = tmp_path / "bins"
        bins.mkdir()
        self._bin(bins, "rustc", "echo 'rustc 1.100.0'")
        self._bin(
            bins,
            "cargo",
            'case "$1" in --version) echo "cargo 1.100.0";; fmt) echo "rustfmt 1.11.0";; '
            'clippy) echo "clippy 0.1.100";; esac',
        )
        monkeypatch.setenv("PATH", f"{bins}:/bin:/usr/bin")
        monkeypatch.setattr(doctor, "_cargo_bin_dir", lambda: tmp_path / "no-cargo-home")

        result = doctor.check_rust_toolchain()
        assert result.ok is True
        assert "rustc 1.100.0" in result.detail and "cargo 1.100.0" in result.detail and "lib" in result.detail


class TestAProbeThatHangsIsGivenUp:
    """`aisland doctor` and the MCP server's `doctor` tool wait on every probe: one that never ends is named after
    `PROBE_SECONDS`, never waited on."""

    def test_an_import_that_never_ends_fails_naming_the_limit(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(doctor, "PROBE_SECONDS", 1)
        assert doctor._import_probe("import time; time.sleep(60)") == (False, "did not finish within 1 s")

    def test_a_vm_that_never_answers_is_inconclusive_not_a_trust_failure(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        colima = tmp_path / "colima"
        colima.write_text("#!/bin/sh\nsleep 60\n")
        colima.chmod(0o755)
        monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
        monkeypatch.setattr(doctor, "_colima_running", lambda: True)
        monkeypatch.setattr(doctor, "PROBE_SECONDS", 1)
        result = doctor.check_colima_vm_trust()
        assert result.ok
        assert "did not answer within 1 s" in result.detail


class TestReporting:
    def test_exit_code_is_zero_when_everything_passes(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(doctor, "CHECKS", (lambda: doctor.CheckResult("x", True, "fine"),))
        assert doctor.run_doctor() == 0

    def test_exit_code_is_one_and_remedy_is_printed_on_failure(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ) -> None:
        monkeypatch.setattr(doctor, "CHECKS", (lambda: doctor.CheckResult("x", False, "bad", "do the thing"),))
        assert doctor.run_doctor() == 1
        out = capsys.readouterr().out
        assert "✗ x" in out and "fix: do the thing" in out

    def test_a_check_that_breaks_is_one_failed_line_and_the_others_still_report(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
    ) -> None:
        def check_broken_jdk() -> doctor.CheckResult:
            raise OSError("exec format error: java")

        monkeypatch.setattr(doctor, "CHECKS", (check_broken_jdk, lambda: doctor.CheckResult("x", True, "fine")))
        assert doctor.run_doctor() == 1
        out = capsys.readouterr().out
        assert "✗ broken-jdk" in out and "the check itself failed: OSError: exec format error: java" in out
        assert "fix: aisland --debug doctor" in out and "✓ x" in out

    @pytest.mark.usefixtures("empty_workspace")
    def test_every_registered_check_returns_a_result(self) -> None:
        results: List[doctor.CheckResult] = doctor.run_checks()
        assert len(results) == len(doctor.CHECKS)
        # Each reports under the one name it is registered with, which the doctor's own lines about it use too.
        assert [r.name for r in results] == [doctor._check_name(check) for check in doctor.CHECKS]
        assert "colima-tls" in [r.name for r in results] and "torch-ext-lock" in [r.name for r in results]
        assert all(isinstance(r, doctor.CheckResult) and r.detail for r in results)
        assert all(r.ok or r.remedy for r in results), "a failing check must carry a remedy"

    def test_the_checks_run_side_by_side(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Each check waits on the other: run one after the other, neither would ever pass the barrier."""
        barrier = threading.Barrier(2, timeout=10)

        def check_left() -> doctor.CheckResult:
            barrier.wait()
            return doctor.CheckResult("left", True, "met")

        def check_right() -> doctor.CheckResult:
            barrier.wait()
            return doctor.CheckResult("right", True, "met")

        monkeypatch.setattr(doctor, "CHECKS", (check_left, check_right))
        assert [(r.name, r.ok) for r in doctor.run_checks()] == [("left", True), ("right", True)]

    def test_a_check_past_the_budget_is_reported_unchecked_and_the_report_still_comes(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The MCP tool `doctor` must answer: a check still running when the budget is spent is a line of the report,
        never a report that does not come."""
        released = threading.Event()

        @doctor._reports(doctor.COLIMA_TLS)
        def check_stuck_vm() -> doctor.CheckResult:
            released.wait(timeout=30)
            return doctor.CheckResult(doctor.COLIMA_TLS, True, "late")

        monkeypatch.setattr(doctor, "CHECKS", (lambda: doctor.CheckResult("x", True, "fine"), check_stuck_vm))
        started = time.monotonic()
        try:
            results = doctor.run_checks(budget=0.5)
        finally:
            released.set()
        assert time.monotonic() - started < 10
        assert [r.name for r in results] == ["x", "colima-tls"]  # the name the check reports, as the docs give it
        assert results[0].ok and not results[1].ok
        assert results[1].detail.startswith("not checked: time budget spent") and results[1].remedy

    def test_cli_command_exits_nonzero_when_a_check_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(doctor, "CHECKS", (lambda: doctor.CheckResult("x", False, "bad", "fix it"),))
        result = CliRunner().invoke(main, ["doctor"])
        assert result.exit_code == 1
        assert "fix: fix it" in result.output
