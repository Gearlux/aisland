# The status of a folder's files

`aisland files status` shows which files of a folder hold their own data and which are references to other files:
a symlink, a hard link (another name of the same file) or an APFS clone. It only reads. A clone, made by `cp -c` or
by a tool that clones a folder before writing into it, looks like a copy to `ls`, `stat`, `du` and Finder: its own
inode, one link, its full size. APFS itself knows how much of each file's data no other file shares, and
`aisland files status` asks it. macOS only.

[`examples/06_files_status.py`](../examples/06_files_status.py) makes a file, a clone, a copy, a hard link and a
symlink in a temporary folder and checks what the command says of each.

## One folder

With no path it looks at the current folder, walked:

```bash
cd v2 && aisland files status
# clone      a-clone.bin  shares 1.9M (100%) with a-edited.bin
# clone      a-edited.bin  shares 1.9M (99%) with a-clone.bin
# 4 files: 0 symlink, 0 hard link, 2 clone, 1 own data, 1 empty
```

A file APFS says shares data is a clone wherever its partner lies; its partner is named when it is among the files
looked at, else the line says `with files outside the paths given`.

## Naming the originals

Give the folder the clones were made from too, and each clone names the file it shares with:

```bash
aisland files status v1 v2
# hard link  v1/a-link.bin  2 links; same file: v1/a.bin  shares 1.9M (100%) with v2/a-clone.bin (+1 more)
# symlink    v1/a-sym.bin -> a.bin
# hard link  v1/a.bin  2 links; same file: v1/a-link.bin  shares 1.9M (100%) with v2/a-clone.bin (+1 more)
# clone      v2/a-clone.bin  shares 1.9M (100%) with v1/a-link.bin (+2 more)
# clone      v2/a-edited.bin  shares 1.9M (99%) with v1/a-link.bin (+2 more)
# 7 files: 1 symlink, 2 hard link, 2 clone, 1 own data, 1 empty
```

| kind | what it is |
| --- | --- |
| `symlink` | a link to another path (`->` its target); never followed, a linked folder is not walked |
| `hard link` | a file with more than one name: how many, and those among the files looked at |
| `clone` | a file sharing data with another file: how much of its data, and with which file looked at it shares most |
| `own data` | a file whose data is its own: a copy, or an original nothing was cloned from |
| `empty` | a file with no data |

A clone written since shares only what was not rewritten (the `99%` above). A file both linked and cloned is listed
as a hard link, with what it shares too.

`--all` lists every file, those with data of their own too. `--json` prints one object: each file's `path`, `kind`,
`size`, `allocated`, `shared` (bytes other files share), `links`, `target`, `same_file` and `shares` (bytes per
file looked at), and `counts` per kind. The MCP tool `files_status(paths)` answers the same object.

## Where it runs

APFS answers through `getattrlist` (a file's private size, its clone flags) and `fcntl(F_LOG2PHYS_EXT)` (where each
run of its data lies), on macOS. On Linux the command refuses, naming `filefrag -v <file>`, which prints a file's
runs there.
