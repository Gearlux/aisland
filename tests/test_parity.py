"""``aisland parity`` — whether a project's Rust port and the Python it follows still say the same.

- A project's ledger, ``rust/parity.toml``, pairs Rust files with the Python modules or names they follow; ``--accept``
  writes what both sides look like now into ``rust/parity.lock.json``.
- Afterwards each pair is ``same`` until a side changes: a changed Python signature, default, decorator or a new public
  name is the SURFACE, named change by change; a changed body is the CODE, named by the commits since the sync; a
  changed Rust file is said too. A comment, a docstring or a private name's signature is no surface change.
- A Python name that is gone, a pair never synced and a Python file of a watched package that no pair names are said.
- Nothing is imported: the Python side is read as text. ``--strict`` exits 1 on any drift; ``--json`` is the object.
"""

import json
import subprocess
from pathlib import Path
from typing import Dict

import pytest
from click.testing import CliRunner

from aisland import parity
from aisland.cli import main
from aisland.parity import ParityError

OPS = '''\
"""Ops."""
from dataclasses import dataclass


def configurable(**marks):
    return lambda cls: cls


@configurable(category="op", group="demo")
class Scale:
    """Scales."""

    def __init__(self, factor: float = 2.0, field: str = "image") -> None:
        self.factor = factor

    def __call__(self, record):
        return record  # as it is


def crc16(data: bytes, seed: int = 0) -> int:
    """A sum."""
    return seed + len(data)


def _helper(x):
    return x
'''

LEDGER = """\
watch = ["demo"]

[[pair]]
rust = "demo/src/scale.rs"
python = ["demo.ops:Scale"]
differs = ["the Rust op names its parameters with set_param"]

[[pair]]
rust = ["demo/src/crc.rs"]
python = ["demo.ops:crc16"]

[python_only]
"demo.extra" = "a notebook helper, never ported"
"""


def _git(folder: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A project with a Python package ``demo``, a Rust crate beside it and a ledger, committed and synced."""
    folder = tmp_path / "demo-project"
    (folder / "demo").mkdir(parents=True)
    (folder / "demo" / "__init__.py").write_text("from demo.ops import Scale, crc16\n")
    (folder / "demo" / "ops.py").write_text(OPS)
    (folder / "demo" / "extra.py").write_text("def plot():\n    return 1\n")
    source = folder / "rust" / "demo" / "src"
    source.mkdir(parents=True)
    (source / "scale.rs").write_text("pub struct Scale;\n")
    (source / "crc.rs").write_text("pub fn crc16() {}\n")
    (folder / "rust" / "parity.toml").write_text(LEDGER)
    _git(folder, "init", "-q")
    _git(folder, "add", "-A")
    _git(folder, "commit", "-q", "-m", "first")
    parity.accept(folder)
    return folder


def _edit(project: Path, old: str, new: str, message: str = "") -> None:
    path = project / "demo" / "ops.py"
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))
    if message:
        _git(project, "commit", "-q", "-am", message)


def _by_rust(project: Path) -> Dict[str, parity.PairReport]:
    return {report.rust[0]: report for report in parity.check(project).pairs}


SCALE, CRC = "demo/src/scale.rs", "demo/src/crc.rs"


class TestSynced:
    def test_a_project_just_accepted_is_the_same_everywhere(self, project: Path) -> None:
        report = parity.check(project)
        assert [pair.status for pair in report.pairs] == ["same", "same"]
        assert report.unledgered == [] and not report.drifted
        assert _by_rust(project)[SCALE].differs == ["the Rust op names its parameters with set_param"]

    def test_the_lock_names_the_commit_it_was_written_at(self, project: Path) -> None:
        lock = json.loads((project / "rust" / parity.LOCK).read_text())
        assert lock["pairs"][SCALE]["commit"] == _git(project, "rev-parse", "HEAD")

    def test_a_comment_a_docstring_and_a_private_signature_are_no_change_of_the_surface(self, project: Path) -> None:
        _edit(project, '"""Scales."""', '"""Scales every value."""')
        _edit(project, "return record  # as it is", "return record  # unchanged")
        assert _by_rust(project)[SCALE].status == "same"


class TestThePythonSideChanged:
    def test_a_changed_default_is_named(self, project: Path) -> None:
        _edit(project, "factor: float = 2.0", "factor: float = 3.0", "scale by three")
        scale = _by_rust(project)[SCALE]
        assert scale.status == "python surface changed"
        assert scale.surface == [
            "~ demo.ops:Scale.__init__: (self, factor: float=2.0, field: str='image') -> None"
            " -> (self, factor: float=3.0, field: str='image') -> None"
        ]
        assert [line.split(" ", 1)[1] for line in scale.commits] == ["scale by three"]
        assert _by_rust(project)[CRC].status == "same"  # the other name of the same file did not change

    def test_a_new_parameter_a_new_method_and_a_changed_decorator_are_named(self, project: Path) -> None:
        _edit(project, 'group="demo"', 'group="demo", role="preprocess"')
        _edit(
            project,
            "    def __call__(self, record):",
            "    def keep(self, record):\n        return True\n\n    def __call__(self, record):",
        )
        lines = _by_rust(project)[SCALE].surface
        assert any(line.startswith("~ demo.ops:Scale: ") and "role='preprocess'" in line for line in lines)
        assert "+ demo.ops:Scale.keep: (self, record)" in lines

    def test_a_changed_body_is_the_code_named_by_its_commits(self, project: Path) -> None:
        _edit(project, "return seed + len(data)", "return (seed + len(data)) & 0xFFFF", "wrap the sum")
        crc = _by_rust(project)[CRC]
        assert crc.status == "python code changed" and crc.surface == []
        assert [line.split(" ", 1)[1] for line in crc.commits] == ["wrap the sum"]

    def test_a_change_not_committed_yet_is_said_so(self, project: Path) -> None:
        _edit(project, "return seed + len(data)", "return seed")
        assert _by_rust(project)[CRC].commits == ["(not committed) demo/ops.py"]

    def test_a_name_that_is_gone_is_said(self, project: Path) -> None:
        _edit(project, "def crc16(", "def crc_16(")
        crc = _by_rust(project)[CRC]
        assert crc.status == "python gone" and crc.surface == ["- demo.ops:crc16"]

    def test_a_whole_module_names_a_new_public_name(self, project: Path) -> None:
        ledger = project / "rust" / "parity.toml"
        ledger.write_text(ledger.read_text().replace('python = ["demo.ops:crc16"]', 'python = ["demo.ops"]'))
        parity.accept(project)
        _edit(project, "def _helper(x):", "def crc32(data: bytes) -> int:\n    return 0\n\n\ndef _helper(x):")
        assert _by_rust(project)[CRC].surface == ["+ demo.ops:crc32: (data: bytes) -> int"]

    def test_a_name_a_package_re_exports_is_found_where_it_is_written(self, project: Path) -> None:
        ledger = project / "rust" / "parity.toml"
        ledger.write_text(ledger.read_text().replace("demo.ops:Scale", "demo:Scale"))
        parity.accept(project)
        _edit(project, "factor: float = 2.0", "factor: float = 3.0")
        assert _by_rust(project)["demo/src/scale.rs"].status == "python surface changed"


class TestTheRustSideChanged:
    def test_rust_alone_changed_is_said_and_both_sides_too(self, project: Path) -> None:
        (project / "rust" / SCALE).write_text("pub struct Scale { factor: f64 }\n")
        assert _by_rust(project)[SCALE].status == "rust changed"
        _edit(project, "factor: float = 2.0", "factor: float = 3.0")
        scale = _by_rust(project)[SCALE]
        assert scale.status == "python surface changed" and scale.rust_changed == [SCALE]


class TestTheLedger:
    def test_a_python_file_of_a_watched_package_that_no_pair_names_is_said(self, project: Path) -> None:
        (project / "demo" / "fresh.py").write_text("def new():\n    return 1\n")
        report = parity.check(project)
        assert (
            report.unledgered == ["demo/fresh.py"] and report.drifted
        )  # extra.py is python_only, __init__ only re-exports

    def test_a_pair_added_since_the_sync_is_not_synced_yet(self, project: Path) -> None:
        ledger = project / "rust" / "parity.toml"
        ledger.write_text(ledger.read_text() + '\n[[pair]]\nrust = "demo/src/lib.rs"\npython = ["demo.extra"]\n')
        (project / "rust" / "demo" / "src" / "lib.rs").write_text("")
        assert _by_rust(project)["demo/src/lib.rs"].status == "not synced"

    def test_accepting_one_pair_leaves_the_others_as_they_were(self, project: Path) -> None:
        _edit(project, "factor: float = 2.0", "factor: float = 3.0")
        _edit(project, "return seed + len(data)", "return seed")
        parity.accept(project, [CRC])
        states = {rust: pair.status for rust, pair in _by_rust(project).items()}
        assert states == {SCALE: "python surface changed", CRC: "same"}

    def test_what_cannot_be_read_is_refused_in_words(self, project: Path, tmp_path: Path) -> None:
        with pytest.raises(ParityError, match="no rust/parity.toml"):
            parity.check(tmp_path)
        with pytest.raises(ParityError, match="no pair of .* names demo/src/none.rs"):
            parity.accept(project, ["demo/src/none.rs"])
        (project / "rust" / "parity.toml").write_text('[[pair]]\nrust = "demo/src/gone.rs"\npython = ["demo.ops"]\n')
        with pytest.raises(ParityError, match="demo/src/gone.rs"):
            parity.check(project)


class TestTheCommand:
    def test_it_prints_a_line_per_pair_and_what_changed_under_it(self, project: Path) -> None:
        _edit(project, "factor: float = 2.0", "factor: float = 3.0", "scale by three")
        result = CliRunner().invoke(main, ["parity", str(project)])
        assert result.exit_code == 0, result.output
        assert "demo-project: 1 of 2 pairs drifted" in result.output
        assert "python surface changed  demo/src/scale.rs  <-  demo.ops:Scale" in result.output
        assert "~ demo.ops:Scale.__init__" in result.output and "scale by three" in result.output
        assert "demo/src/crc.rs" not in result.output  # a pair that is the same is counted, not listed

    def test_strict_exits_one_on_drift_and_zero_without(self, project: Path) -> None:
        assert CliRunner().invoke(main, ["parity", "--strict", str(project)]).exit_code == 0
        _edit(project, "return seed + len(data)", "return seed")
        assert CliRunner().invoke(main, ["parity", "--strict", str(project)]).exit_code == 1

    def test_accept_writes_the_lock_and_json_is_the_object(self, project: Path) -> None:
        _edit(project, "return seed + len(data)", "return seed")
        said = json.loads(CliRunner().invoke(main, ["parity", "--json", str(project)]).output)
        assert said[0]["project"] == "demo-project" and said[0]["drifted"] is True
        assert [pair["status"] for pair in said[0]["pairs"]] == ["same", "python code changed"]
        accepted = CliRunner().invoke(main, ["parity", "--accept", str(project)])
        assert accepted.exit_code == 0 and "demo-project: 2 pairs accepted" in accepted.output
        assert not parity.check(project).drifted

    def test_with_no_folder_it_takes_this_one_or_the_projects_in_it(
        self, project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(project)
        assert "demo-project: 2 pairs the same" in CliRunner().invoke(main, ["parity"]).output
        monkeypatch.chdir(project.parent)
        assert "demo-project: 2 pairs the same" in CliRunner().invoke(main, ["parity"]).output
