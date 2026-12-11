"""`aisland files status` — which files hold their own data and which are references: symlinks, hard links and APFS
clones.

A clone (`cp -c`) looks like a copy to ls, stat and du; `aisland files status` asks APFS how much of each file's data
other files share, and names the files given that share it. This example makes, in a temporary folder:

- `v1/a.bin` and a hard link to it, `v1/a-link.bin`, and a symlink, `v1/a-sym.bin`;
- `v2/a-clone.bin`, a clone of `a.bin`, and `v2/a-copy.bin`, a copy of it;

then asserts the command names each one so, the clone sharing all of its data with `a.bin`.

macOS only, on APFS: `python examples/06_files_status.py`. The page: docs/files.md.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AISLAND = str(Path(sys.executable).with_name("aisland"))
SIZE = 1_000_000


def main() -> None:
    if sys.platform != "darwin":
        print("aisland files status asks APFS, on macOS: nothing to show here")
        return
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        (root / "v1").mkdir()
        (root / "v2").mkdir()
        original = root / "v1" / "a.bin"
        original.write_bytes(os.urandom(SIZE))
        os.link(original, root / "v1" / "a-link.bin")
        (root / "v1" / "a-sym.bin").symlink_to("a.bin")
        subprocess.run(["cp", "-c", str(original), str(root / "v2" / "a-clone.bin")], check=True)
        subprocess.run(["cp", str(original), str(root / "v2" / "a-copy.bin")], check=True)

        shown = subprocess.run(
            [AISLAND, "files", "status", "v1", "v2"], cwd=root, capture_output=True, text=True, check=True
        )
        print(shown.stdout)
        answer = subprocess.run(
            [AISLAND, "files", "status", "--json", "v1", "v2"], cwd=root, capture_output=True, text=True, check=True
        )
    kinds = {Path(entry["path"]).name: entry["kind"] for entry in json.loads(answer.stdout)["files"]}
    assert kinds == {
        "a.bin": "hard link",
        "a-link.bin": "hard link",
        "a-sym.bin": "symlink",
        "a-clone.bin": "clone",
        "a-copy.bin": "own data",
    }, kinds
    clone = next(entry for entry in json.loads(answer.stdout)["files"] if entry["path"].endswith("a-clone.bin"))
    assert clone["shares"][str(Path("v1") / "a.bin")] == SIZE, clone
    assert shown.stdout.rstrip().endswith("5 files: 1 symlink, 2 hard link, 1 clone, 1 own data, 0 empty")


if __name__ == "__main__":
    main()
