"""`aisland parity`: whether a project's Rust port and the Python it follows still say the same."""

import json
from pathlib import Path
from typing import List, Tuple

import click

from aisland import parity as parity_check
from aisland.cli._base import Command


@click.command(name="parity", cls=Command)
@click.argument("folders", nargs=-1, type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("--accept", is_flag=True, help="Record that the pairs agree as they stand now (writes the lock).")
@click.option("--pair", "pairs", multiple=True, metavar="RUST_FILE", help="With --accept: only the pair of this file.")
@click.option("--all", "every", is_flag=True, help="List the pairs that are the same too.")
@click.option("--strict", is_flag=True, help="Exit 1 when a pair drifted or a file is not in the ledger.")
@click.option("--json", "as_json", is_flag=True, help="Print one JSON list: a report per project.")
@click.pass_context
def parity(
    ctx: click.Context,
    folders: Tuple[Path, ...],
    accept: bool,
    pairs: Tuple[str, ...],
    every: bool,
    strict: bool,
    as_json: bool,
) -> None:
    """Show where a project's Rust port and the Python it follows have moved apart since they last agreed.

    A project names its pairs in rust/parity.toml (a Rust file, the Python modules or names it follows). For each
    pair this says what changed since the last --accept: the Python surface (a signature, a default, a decorator, a
    new public name), the Python code (by the commits since), or the Rust file. Reads source files only and imports
    nothing. FOLDERS are projects (default: this folder, or the projects directly in it).

    \b
    aisland parity                       # every project here that has a ledger
    aisland parity models --all          # every pair of models
    aisland parity models --accept --pair models/src/scale.rs
    """
    if pairs and not accept:
        raise parity_check.ParityError("--pair goes with --accept")
    chosen: List[Path] = []
    for folder in folders or (Path.cwd(),):
        found = parity_check.projects_under(folder)
        if not found:
            raise parity_check.ParityError(f"{folder} has no rust/{parity_check.LEDGER}, nor has a folder in it")
        chosen += found
    if accept:
        for folder in chosen:
            click.echo(
                f"{folder.name}: {parity_check.count(parity_check.accept(folder, pairs or None), 'pair')} accepted"
            )
        return
    reports = [parity_check.check(folder) for folder in chosen]
    if as_json:
        click.echo(json.dumps([parity_check.summary(report) for report in reports], indent=2))
    else:
        for report in reports:
            for line in parity_check.lines(report, every=every):
                click.echo(line)
    if strict and any(report.drifted for report in reports):
        ctx.exit(1)
