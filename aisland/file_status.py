"""The status of the files in a folder: which hold their own data and which are references — symlinks, hard links,
APFS clones.

A symlink and a hard link show in ``ls -li`` (the arrow; a link count above 1), but a clone does not: ``cp -c`` (APFS
``clonefile``) makes a file of its own — its own inode, one link, the full size in ``du`` — whose data blocks are
its original's until one of the two is written. APFS knows, per file: ``getattrlist`` answers its PRIVATE size (the
bytes no other file shares), whether it may share blocks and whether it shares all of them, and the id of the clone
family it belongs to (:func:`apfs_facts`). So one folder's status needs no other folder: a file sharing data is
named so wherever its partner lies. Where the partner is among the paths given, :func:`extents` (where each run of
data lies on the disk, ``fcntl(F_LOG2PHYS_EXT)``) names it and counts the bytes the two share.

macOS only: Linux reports neither, and the module refuses there in words.
"""

import ctypes
import ctypes.util
import fcntl
import os
import stat
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterator, List, Literal, Sequence, Tuple, get_args

from aisland.errors import AislandError

#: ``<sys/fcntl.h>``: the run of a file's data at an offset — ``struct log2phys`` in and out.
F_LOG2PHYS_EXT = 65
#: ``struct log2phys`` (``#pragma pack(4)``): ``l2p_flags`` (unused), ``l2p_contigbytes`` (in: the bytes asked
#: about; out: how many of them lie in one run), ``l2p_devoffset`` (in: the offset into the file; out: the run's
#: offset on the device).
_LOG2PHYS = struct.Struct("=Iqq")

#: ``<sys/attr.h>``: the extended common attributes asked of ``getattrlist`` (in its ``forkattr`` slot, with
#: ``FSOPT_ATTR_CMN_EXTENDED``), answered in this order after the buffer's length.
ATTR_CMNEXT_PRIVATESIZE = 0x8
ATTR_CMNEXT_CLONEID = 0x100
ATTR_CMNEXT_EXT_FLAGS = 0x200
ATTR_CMNEXT_CLONE_REFCNT = 0x1000
FSOPT_NOFOLLOW = 0x1
FSOPT_ATTR_CMN_EXTENDED = 0x20
#: ``EF_*`` of ``ATTR_CMNEXT_EXT_FLAGS``: the file may share blocks with another (a clone), or shares all of them.
EF_MAY_SHARE_BLOCKS = 0x1
EF_SHARES_ALL_BLOCKS = 0x40
#: The answer: ``u_int32_t`` length, ``off_t`` private size, ``u_int64_t`` clone id, ``u_int64_t`` flags,
#: ``u_int32_t`` clone reference count.
_FACTS = struct.Struct("=IqQQI")

#: What a file is: a link to another path, another name of the same file, a file sharing data with another one, a file
#: whose data is its own, or a file with no data at all.
Kind = Literal["symlink", "hard link", "clone", "own data", "empty"]
#: The order the kinds are listed and counted in.
KINDS: Tuple[Kind, ...] = get_args(Kind)


class FileStatusError(AislandError, OSError):
    """A file APFS cannot answer for, or a system that does not answer."""


class _AttrList(ctypes.Structure):
    """``struct attrlist``: which attributes ``getattrlist`` is asked for."""

    _fields_ = [
        ("bitmapcount", ctypes.c_ushort),
        ("reserved", ctypes.c_uint16),
        ("commonattr", ctypes.c_uint32),
        ("volattr", ctypes.c_uint32),
        ("dirattr", ctypes.c_uint32),
        ("fileattr", ctypes.c_uint32),
        ("forkattr", ctypes.c_uint32),
    ]


@dataclass(frozen=True)
class ApfsFacts:
    """What APFS says of one file: the bytes only it holds, its clone family, its ``EF_*`` flags and how many files
    share its clone id."""

    private_size: int
    clone_id: int
    flags: int
    clone_refs: int


@dataclass(frozen=True)
class Extent:
    """One run of a file's data: where it starts in the file, where on the device, and how long it is (bytes)."""

    file_offset: int
    device_offset: int
    length: int


@dataclass
class FileReport:
    """One file found under the paths given.

    ``allocated`` is the space its data takes, ``shared`` how much of it other files share (anywhere: APFS's own
    count), ``links`` its hard-link count (above 1: other names exist), ``same_file`` the other paths given that ARE
    this file (one inode), ``shares`` the bytes it shares with each other file given, ``target`` where a symlink
    points."""

    path: Path
    kind: Kind
    size: int
    allocated: int = 0
    shared: int = 0
    links: int = 1
    target: str = ""
    same_file: List[Path] = field(default_factory=list)
    shares: Dict[Path, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return {
            "path": str(self.path),
            "kind": self.kind,
            "size": self.size,
            "allocated": self.allocated,
            "shared": self.shared,
            "links": self.links,
            "target": self.target,
            "same_file": [str(path) for path in self.same_file],
            "shares": {str(path): count for path, count in self.shares.items()},
        }


def _supported() -> None:
    if sys.platform != "darwin":
        raise FileStatusError(
            "a file's status is read from APFS (getattrlist, F_LOG2PHYS_EXT), on macOS only; on Linux, compare the "
            "physical offsets `filefrag -v <file>` prints"
        )


def apfs_facts(path: Path) -> ApfsFacts:
    """What APFS says of ``path`` (a link is not followed).

    Raises:
        FileStatusError: Not macOS, or a file system that does not answer (not APFS).
    """
    _supported()
    asked = _AttrList(
        5,
        0,
        0,
        0,
        0,
        0,
        ATTR_CMNEXT_PRIVATESIZE | ATTR_CMNEXT_CLONEID | ATTR_CMNEXT_EXT_FLAGS | ATTR_CMNEXT_CLONE_REFCNT,
    )
    answer = ctypes.create_string_buffer(_FACTS.size + 16)
    libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    if libc.getattrlist(
        os.fsencode(path),
        ctypes.byref(asked),
        answer,
        len(answer),
        FSOPT_NOFOLLOW | FSOPT_ATTR_CMN_EXTENDED,
    ):
        raise FileStatusError(
            f"{path}: its file system does not say what it shares ({os.strerror(ctypes.get_errno())})"
        )
    _length, private, clone_id, flags, refs = _FACTS.unpack_from(answer.raw)
    return ApfsFacts(private_size=private, clone_id=clone_id, flags=flags, clone_refs=refs)


def extents(path: Path) -> List[Extent]:
    """The runs ``path``'s data lies in on the device, in file order; ``[]`` for an empty file.

    Raises:
        FileStatusError: Not macOS, or the file cannot be opened or its extents read.
    """
    _supported()
    try:
        handle = os.open(path, os.O_RDONLY)
    except OSError as error:
        raise FileStatusError(f"{path}: cannot be read ({error.strerror})") from error
    try:
        size = os.fstat(handle).st_size
        found: List[Extent] = []
        offset = 0
        while offset < size:
            try:
                answer = fcntl.fcntl(handle, F_LOG2PHYS_EXT, _LOG2PHYS.pack(0, size - offset, offset))
            except OSError as error:
                raise FileStatusError(
                    f"{path}: its extents cannot be read at byte {offset} ({error.strerror})"
                ) from error
            _flags, length, device = _LOG2PHYS.unpack(answer)
            if length <= 0:  # nothing more mapped: the rest is a hole
                break
            found.append(Extent(file_offset=offset, device_offset=device, length=length))
            offset += length
        return found
    finally:
        os.close(handle)


def files_under(paths: Sequence[Path]) -> Iterator[Path]:
    """Every file and symlink ``paths`` name, a folder's walked (symlinks are listed, never followed), in order."""
    for path in paths:
        if path.is_dir() and not path.is_symlink():
            for folder, folders, names in os.walk(path):
                folders.sort()
                for name in sorted(names + [one for one in folders if (Path(folder) / one).is_symlink()]):
                    yield Path(folder) / name
        elif path.is_symlink() or path.is_file():
            yield path
        else:
            raise FileStatusError(f"{path}: no such file or folder")


def _shared(runs: List[Tuple[int, int, int]]) -> Dict[Tuple[int, int], int]:
    """The bytes each pair of files shares: ``runs`` are ``(device start, device end, file id)``."""
    shared: Dict[Tuple[int, int], int] = {}
    active: List[Tuple[int, int, int]] = []
    for start, end, owner in sorted(runs):
        active = [run for run in active if run[1] > start]
        for _other_start, other_end, other in active:
            if other != owner:
                pair = (min(owner, other), max(owner, other))
                shared[pair] = shared.get(pair, 0) + min(end, other_end) - start
        active.append((start, end, owner))
    return shared


def status(paths: Sequence[Path]) -> List[FileReport]:
    """Each file under ``paths`` and what it is: a symlink, a hard link, a clone (APFS says it shares data with
    another file, wherever that lies), a file with its own data, or an empty one. Only a file APFS says shares data
    has its extents read, to name the files given it shares with. A file both linked and cloned is named a hard link
    and carries its ``shared`` bytes too.

    Raises:
        FileStatusError: Not macOS, a path that does not exist, or a file APFS cannot answer for.
    """
    _supported()
    reports: List[FileReport] = []
    by_inode: Dict[Tuple[int, int], List[int]] = {}
    runs: List[Tuple[int, int, int]] = []
    for path in files_under(paths):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            reports.append(FileReport(path=path, kind="symlink", size=info.st_size, target=os.readlink(path)))
            continue
        index = len(reports)
        allocated = info.st_blocks * 512
        report = FileReport(path=path, kind="own data", size=info.st_size, allocated=allocated, links=info.st_nlink)
        reports.append(report)
        key = (info.st_dev, info.st_ino)
        if key in by_inode:  # another name of a file already read: same data, same answer
            report.shared = reports[by_inode[key][0]].shared
            by_inode[key].append(index)
            continue
        by_inode[key] = [index]
        facts = apfs_facts(path)
        if facts.flags & (EF_MAY_SHARE_BLOCKS | EF_SHARES_ALL_BLOCKS):
            report.shared = max(0, allocated - facts.private_size)
        if report.shared:
            runs += [(run.device_offset, run.device_offset + run.length, index) for run in extents(path)]
    names_of = {names[0]: names for names in by_inode.values()}  # a file read, by the first name it was read under
    for (first, second), count in _shared(runs).items():
        for one, other in ((first, second), (second, first)):
            for name in names_of[one]:
                for other_name in names_of[other]:
                    reports[name].shares[reports[other_name].path] = count
    for names in by_inode.values():
        for index in names:
            report = reports[index]
            report.same_file = [reports[other].path for other in names if other != index]
            if report.links > 1:
                report.kind = "hard link"
            elif report.shared:
                report.kind = "clone"
            elif report.size == 0:
                report.kind = "empty"
    return reports


def counts(reports: Sequence[FileReport]) -> Dict[Kind, int]:
    """How many files there are of each kind, every kind named."""
    return {kind: sum(1 for report in reports if report.kind == kind) for kind in KINDS}


def summary(reports: Sequence[FileReport]) -> Dict[str, object]:
    """What ``aisland files status --json`` prints and the MCP tool answers: every file, and how many there are of
    each kind."""
    return {"files": [report.to_dict() for report in reports], "counts": counts(reports)}


def size_text(count: int) -> str:
    """A byte count as ``ls -lh`` writes one."""
    value = float(count)
    for unit in ("B", "K", "M", "G"):
        if value < 1024:
            return f"{value:.0f}{unit}" if unit == "B" else f"{value:.1f}{unit}"
        value /= 1024
    return f"{value:.1f}T"


def lines(reports: Sequence[FileReport], every: bool = False) -> List[str]:
    """``aisland files status``' text: a line per file that is a reference — a symlink, a hard link, a clone —
    (``every``: per file), then how many of each kind there are."""
    said: List[str] = []
    for report in reports:
        if report.kind == "symlink":
            said.append(f"symlink    {report.path} -> {report.target}")
        elif report.kind in ("hard link", "clone") or every:
            detail = ""
            if report.kind == "hard link":
                others = ", ".join(str(path) for path in report.same_file) or "names outside the paths given"
                detail = f"  {report.links} links; same file: {others}"
            if report.shared:
                share = report.shared / report.allocated if report.allocated else 0.0
                detail += f"  shares {size_text(report.shared)} ({share:.0%})"
                if report.shares:
                    best = max(report.shares, key=lambda path: report.shares[path])
                    more = f" (+{len(report.shares) - 1} more)" if len(report.shares) > 1 else ""
                    detail += f" with {best}{more}"
                else:
                    detail += " with files outside the paths given"
            said.append(f"{report.kind:<10} {report.path}{detail}")
    found = counts(reports)
    said.append(f"{len(reports)} files: " + ", ".join(f"{found[kind]} {kind}" for kind in KINDS))
    return said


__all__ = [
    "KINDS",
    "ApfsFacts",
    "Extent",
    "FileReport",
    "FileStatusError",
    "Kind",
    "apfs_facts",
    "counts",
    "extents",
    "files_under",
    "lines",
    "size_text",
    "status",
    "summary",
]
