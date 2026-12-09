# A file's status is read from APFS

## Context

A symlink and a hard link show in `ls -li`, but an APFS clone does not: `cp -c` (`clonefile`) makes a file with its
own inode, one link and its full size in `du`, sharing its original's blocks until one of them is written. Tools
that clone a folder before writing into it leave a person unable to tell whether a version's files are its own or
its parent's. No command macOS ships says so; a person asks it of one folder, not of a pair.

## Decision

- `aisland files status [PATH…]` (`file_status.status`; the current folder when none is given) walks the paths,
  listing symlinks without following them.
- APFS is asked per file with `getattrlist` and `FSOPT_ATTR_CMN_EXTENDED`: `ATTR_CMNEXT_PRIVATESIZE` (the bytes no
  other file shares), `ATTR_CMNEXT_EXT_FLAGS` (`EF_MAY_SHARE_BLOCKS`, `EF_SHARES_ALL_BLOCKS`), `ATTR_CMNEXT_CLONEID`
  and `ATTR_CMNEXT_CLONE_REFCNT`. A file flagged as sharing shares its allocated size less its private size — so a
  clone is named in its own folder alone, wherever its partner lies.
- Only for those files, the runs of data on the device are read with `fcntl(F_LOG2PHYS_EXT)` (the query's
  `l2p_devoffset` carries the offset into the file, the answer the run's device offset and length); a sweep over the
  runs sorted by device offset counts the bytes each pair of files looked at shares, which names a clone's partner.
- A file's kind is one word: `symlink`, `hard link` (more than one link), `clone`, `own data`, `empty`.
- The module is a leaf (`aisland/file_status.py`); the command (group `files`, `cli/files.py`) and the MCP tool
  `files_status` print or answer the same `file_status.summary`.
- Linux has no private size and reports extents through `FS_IOC_FIEMAP`; neither is read, and the command refuses
  there naming `filefrag -v`.

## Consequences

- A clone written since shares only what was not rewritten: measured on a 2 MB clone with 9 bytes rewritten, its
  private size was 16 KB, its share 99 %.
- A file written again in full no longer shares with the clones made of the old one; the clones then hold their own
  data and are listed so.

## Example

```python
from pathlib import Path
from aisland import file_status

for report in file_status.status([Path("v2")]):
    print(report.kind, report.path, report.shared)
```

## What you may change

The kinds' words and the text lines (the JSON keys are what a script reads); a Linux path through `FS_IOC_FIEMAP`.
