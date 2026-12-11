"""``aisland files status`` — which files of a folder hold their own data and which are references.

- A clone (``cp -c``) is named a clone in its own folder alone — APFS says it shares data, wherever its partner is —
  and, with its original's folder given too, its partner is named and the bytes they share counted.
- A copy has data of its own; an edited clone shares only what was not rewritten.
- A hard link is named so, with its other names among the files given; a symlink with its target, never followed.
- An empty file is empty; a path that does not exist, a system that is not macOS and a file system that does not
  answer are refused in words.
- The command looks at the current folder when given none, prints a line per reference and the counts (``--all``:
  every file), ``--json`` the object the MCP tool answers, and runs outside a workspace.
"""

import ctypes
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

import pytest
from click.testing import CliRunner

from aisland import file_status, server
from aisland.cli import main
from aisland.file_status import FileReport, FileStatusError

SIZE = 2_000_000

macos = pytest.mark.skipif(sys.platform != "darwin", reason="APFS answers on macOS only")


def _data(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(os.urandom(SIZE))
    return path


def _clone(source: Path, target: Path) -> Path:
    """``target`` an APFS clone of ``source`` — or the test skips where the file system clones nothing."""
    target.parent.mkdir(parents=True, exist_ok=True)
    made = subprocess.run(["cp", "-c", str(source), str(target)], capture_output=True, text=True, check=False)
    if made.returncode != 0:
        pytest.skip(f"this file system makes no clone: {made.stderr.strip()}")
    return target


def _by_name(reports: List[FileReport]) -> Dict[str, FileReport]:
    return {report.path.name: report for report in reports}


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """``v1/`` with a file, a hard link and a symlink; ``v2/`` with a clone of v1's file, a copy, an edited clone and
    an empty file."""
    original = _data(tmp_path / "v1" / "a.bin")
    os.link(original, tmp_path / "v1" / "a-link.bin")
    (tmp_path / "v1" / "a-sym.bin").symlink_to("a.bin")
    _clone(original, tmp_path / "v2" / "a-clone.bin")
    (tmp_path / "v2" / "a-copy.bin").write_bytes(original.read_bytes())
    edited = _clone(original, tmp_path / "v2" / "a-edited.bin")
    with edited.open("r+b") as handle:
        handle.seek(SIZE // 2)
        handle.write(b"rewritten")
    (tmp_path / "v2" / "empty.bin").write_bytes(b"")
    return tmp_path


@macos
class TestWhatEachFileIs:
    def test_a_clone_is_named_in_its_own_folder_alone(self, tree: Path) -> None:
        clone = _by_name(file_status.status([tree / "v2"]))["a-clone.bin"]
        assert clone.kind == "clone" and clone.links == 1
        assert clone.shared == clone.allocated > 0

    def test_with_its_originals_folder_its_partner_is_named(self, tree: Path) -> None:
        clone = _by_name(file_status.status([tree / "v1", tree / "v2"]))["a-clone.bin"]
        assert clone.shares[tree / "v1" / "a.bin"] == SIZE
        assert clone.shares[tree / "v1" / "a-link.bin"] == SIZE, "both names of the original are named"

    def test_a_copy_has_data_of_its_own(self, tree: Path) -> None:
        copy = _by_name(file_status.status([tree / "v1", tree / "v2"]))["a-copy.bin"]
        assert copy.kind == "own data" and copy.shared == 0 and copy.shares == {}

    def test_an_edited_clone_shares_what_was_not_rewritten(self, tree: Path) -> None:
        edited = _by_name(file_status.status([tree / "v2"]))["a-edited.bin"]
        assert edited.kind == "clone"
        assert SIZE // 2 < edited.shared < edited.allocated

    def test_a_hard_link_names_its_other_names_and_what_it_shares(self, tree: Path) -> None:
        found = _by_name(file_status.status([tree / "v1", tree / "v2"]))
        link = found["a-link.bin"]
        assert link.kind == "hard link" and link.links == 2
        assert link.same_file == [tree / "v1" / "a.bin"]
        assert link.shared == found["a.bin"].shared > 0
        assert link.shares[tree / "v2" / "a-clone.bin"] == SIZE

    def test_a_symlink_names_its_target_and_is_not_followed(self, tree: Path) -> None:
        sym = _by_name(file_status.status([tree / "v1"]))["a-sym.bin"]
        assert sym.kind == "symlink" and sym.target == "a.bin" and sym.shares == {}

    def test_an_empty_file_is_empty(self, tree: Path) -> None:
        assert _by_name(file_status.status([tree / "v2"]))["empty.bin"].kind == "empty"

    def test_a_linked_folder_is_listed_not_walked(self, tree: Path) -> None:
        (tree / "v1" / "elsewhere").symlink_to(tree / "v2", target_is_directory=True)
        found = _by_name(file_status.status([tree / "v1"]))
        assert found["elsewhere"].kind == "symlink"
        assert "a-clone.bin" not in found

    def test_what_apfs_says_of_a_clone_and_a_copy(self, tree: Path) -> None:
        clone = file_status.apfs_facts(tree / "v2" / "a-clone.bin")
        copy = file_status.apfs_facts(tree / "v2" / "a-copy.bin")
        assert clone.private_size == 0 and clone.flags & file_status.EF_SHARES_ALL_BLOCKS
        assert clone.clone_id == file_status.apfs_facts(tree / "v1" / "a.bin").clone_id
        assert copy.private_size >= SIZE and copy.flags & file_status.EF_MAY_SHARE_BLOCKS == 0

    def test_the_runs_of_an_edited_clone(self, tree: Path) -> None:
        runs = file_status.extents(tree / "v2" / "a-edited.bin")
        assert len(runs) >= 3 and sum(run.length for run in runs) == SIZE
        assert runs[0].device_offset == file_status.extents(tree / "v1" / "a.bin")[0].device_offset


class TestRefusals:
    def test_a_path_that_does_not_exist(self, tmp_path: Path) -> None:
        with pytest.raises(FileStatusError, match="no such file or folder"):
            list(file_status.files_under([tmp_path / "missing"]))

    def test_another_system(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setattr(file_status.sys, "platform", "linux")
        with pytest.raises(FileStatusError, match="filefrag"):
            file_status.status([tmp_path])
        with pytest.raises(FileStatusError, match="filefrag"):
            file_status.extents(tmp_path)
        with pytest.raises(FileStatusError, match="filefrag"):
            file_status.apfs_facts(tmp_path)

    @macos
    def test_a_file_system_that_does_not_answer(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        class _NoAnswer:
            def getattrlist(self, *_: object) -> int:
                ctypes.set_errno(45)  # ENOTSUP
                return -1

        monkeypatch.setattr(file_status.ctypes, "CDLL", lambda *_, **__: _NoAnswer())
        with pytest.raises(FileStatusError, match="does not say what it shares"):
            file_status.apfs_facts(_data(tmp_path / "a.bin"))

    @macos
    def test_a_file_that_cannot_be_read(self, tmp_path: Path) -> None:
        locked = _data(tmp_path / "locked.bin")
        locked.chmod(0)
        try:
            with pytest.raises(FileStatusError, match="cannot be read"):
                file_status.extents(locked)
        finally:
            locked.chmod(0o600)

    def test_it_is_an_os_error_and_aislands(self) -> None:
        assert issubclass(FileStatusError, OSError)


class TestWhatIsPrinted:
    def _reports(self, tmp_path: Path) -> List[FileReport]:
        return [
            FileReport(path=tmp_path / "s", kind="symlink", size=1, target="a"),
            FileReport(path=tmp_path / "h", kind="hard link", size=10, allocated=4096, links=3),
            FileReport(
                path=tmp_path / "c",
                kind="clone",
                size=2048,
                allocated=4096,
                shared=4096,
                shares={tmp_path / "a": 1024, tmp_path / "b": 2048},
            ),
            FileReport(path=tmp_path / "far", kind="clone", size=2048, allocated=4096, shared=2048),
            FileReport(path=tmp_path / "o", kind="own data", size=5, allocated=4096),
            FileReport(path=tmp_path / "e", kind="empty", size=0),
        ]

    def test_a_line_per_reference_then_the_counts(self, tmp_path: Path) -> None:
        said = file_status.lines(self._reports(tmp_path))
        assert said == [
            f"symlink    {tmp_path / 's'} -> a",
            f"hard link  {tmp_path / 'h'}  3 links; same file: names outside the paths given",
            f"clone      {tmp_path / 'c'}  shares 4.0K (100%) with {tmp_path / 'b'} (+1 more)",
            f"clone      {tmp_path / 'far'}  shares 2.0K (50%) with files outside the paths given",
            "6 files: 1 symlink, 1 hard link, 2 clone, 1 own data, 1 empty",
        ]

    def test_every_file_with_all(self, tmp_path: Path) -> None:
        said = file_status.lines(self._reports(tmp_path), every=True)
        assert f"own data   {tmp_path / 'o'}" in said and f"empty      {tmp_path / 'e'}" in said

    def test_the_json_names_every_file_and_counts_every_kind(self, tmp_path: Path) -> None:
        answer = file_status.summary(self._reports(tmp_path))
        assert answer["counts"] == {"symlink": 1, "hard link": 1, "clone": 2, "own data": 1, "empty": 1}
        files = answer["files"]
        assert isinstance(files, list) and files[2]["shared"] == 4096
        assert files[2]["shares"] == {str(tmp_path / "a"): 1024, str(tmp_path / "b"): 2048}
        json.dumps(answer)

    def test_sizes_as_ls_writes_them(self) -> None:
        assert [file_status.size_text(count) for count in (12, 2048, 3 * 1024**2, 5 * 1024**4)] == [
            "12B",
            "2.0K",
            "3.0M",
            "5.0T",
        ]


@macos
class TestTheCommandAndTheTool:
    def test_with_no_path_it_looks_at_this_folder(self, tree: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.chdir(tree / "v2")
        result = CliRunner().invoke(main, ["files", "status"])
        assert result.exit_code == 0, result.output
        assert "clone      a-clone.bin  shares 1.9M (100%) with a-edited.bin" in result.output
        assert result.output.rstrip().endswith("4 files: 0 symlink, 0 hard link, 2 clone, 1 own data, 1 empty")

    def test_with_the_originals_folder_the_partner_is_named(self, tree: Path) -> None:
        result = CliRunner().invoke(main, ["files", "status", str(tree / "v1"), str(tree / "v2")])
        assert result.exit_code == 0, result.output
        assert f"clone      {tree / 'v2' / 'a-clone.bin'}  shares 1.9M (100%) with {tree / 'v1'}" in result.output

    def test_json_is_what_the_mcp_tool_answers(self, tree: Path) -> None:
        result = CliRunner().invoke(main, ["files", "status", "--json", str(tree / "v2")])
        assert result.exit_code == 0, result.output
        assert json.loads(result.output) == server.tool_files_status([str(tree / "v2")])

    def test_a_missing_path_is_a_usage_error(self, tmp_path: Path) -> None:
        result = CliRunner().invoke(main, ["files", "status", str(tmp_path / "missing")])
        assert result.exit_code == 2 and "does not exist" in result.output
