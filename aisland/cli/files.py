"""`aisland files`: what the files of a folder are — `status`, which hold their own data and which are references
(symlinks, hard links, APFS clones)."""

import json
from pathlib import Path
from typing import Tuple

import click

from aisland import file_status
from aisland.cli._base import Command, Group


@click.group(name="files", cls=Group)
def files() -> None:
    """What the files of a folder are: their own data, or references to other files."""


@files.command(name="status", cls=Command)
@click.argument("paths", nargs=-1, type=click.Path(exists=True, path_type=Path))
@click.option("--all", "every", is_flag=True, help="List every file, those with data of their own too.")
@click.option("--json", "as_json", is_flag=True, help="Print one JSON object: every file, what it is, what it shares.")
def status(paths: Tuple[Path, ...], every: bool, as_json: bool) -> None:
    """Show which files under PATHS (default: this folder) are references — symlinks, hard links, APFS clones — and
    which hold their own data. Reads only; changes nothing.

    A clone (`cp -c`) looks like a copy to ls, stat, du and Finder; APFS itself says how much of each file's data
    other files share. Give the folder a clone was made from too, and its partner is named. macOS only.

    \b
    aisland files status                 # this folder
    aisland files status v2 --all        # every file of v2
    aisland files status v1 v2           # v2's clones named with their files in v1
    """
    reports = file_status.status(list(paths) or [Path(".")])
    if as_json:
        click.echo(json.dumps(file_status.summary(reports), indent=2))
        return
    for line in file_status.lines(reports, every=every):
        click.echo(line)
