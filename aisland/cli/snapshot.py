"""`aisland snapshot …`, the workspace's code frozen at its last commits, and `aisland run`, which starts a program from
it (:mod:`aisland.snapshots`).
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Tuple

import click
from click.shell_completion import CompletionItem

from aisland import snapshots
from aisland.cli._base import Command, Group
from aisland.errors import quiet_completion
from aisland.workspace.projects import get_workspace_root


@quiet_completion
def _complete_snapshots(ctx: click.Context, param: click.Parameter, incomplete: str) -> List[CompletionItem]:
    names = [one.name for one in snapshots.listed(get_workspace_root())]
    return [CompletionItem(name) for name in names if name.startswith(incomplete)]


@click.group("snapshot", cls=Group)
def snapshot_group() -> None:
    """The workspace's code frozen at the last commit of every project, for a program that keeps running while the
    projects are worked on. `aisland run` starts a program from it."""


@snapshot_group.command("create")
@click.argument("name", required=False)
def snapshot_create(name: str) -> None:
    """Make <workspace>-snapshots/NAME beside the workspace — a copy of its .venv with every project installed from its
    last commit — and print its folder (the progress goes to stderr). NAME is the date and time unless given."""
    made = snapshots.create(get_workspace_root(), name or datetime.now().strftime("%Y-%m-%d-%H%M"))
    click.echo(str(made.folder))


@snapshot_group.command("list")
@click.option("--json", "as_json", is_flag=True, help="Print the snapshots as one JSON object.")
def snapshot_list(as_json: bool) -> None:
    """The workspace's snapshots, the oldest first: each one's folder, the commits its projects got since, and the
    processes that run from it."""
    root = get_workspace_root()
    found = snapshots.listed(root)
    since: Dict[str, Dict[str, int]] = {one.name: snapshots.commits_since(root, one) for one in found}
    pids: Dict[str, List[int]] = {one.name: snapshots.running(one) for one in found}
    if as_json:
        rows = [
            {
                "name": one.name,
                "folder": str(one.folder),
                "created": one.created,
                "newest": one is found[-1],
                "projects": one.projects,
                "since": since[one.name],
                "running": pids[one.name],
            }
            for one in found
        ]
        click.echo(json.dumps({"snapshots": rows}, indent=2))
        return
    if not found:
        click.echo("no snapshot")
    for one in found:
        commits = ", ".join(f"{path} ({count})" for path, count in since[one.name].items())
        click.echo(f"{one.name}  {one.folder}{'  (the newest: aisland run uses it)' if one is found[-1] else ''}")
        click.echo(f"    commits since: {commits or 'none'}")
        click.echo(f"    running from it: {', '.join(map(str, pids[one.name])) or 'nothing'}")


@snapshot_group.command("remove")
@click.argument("name", shell_complete=_complete_snapshots)
def snapshot_remove(name: str) -> None:
    """Take the snapshot NAME away: refused while a program runs from it."""
    snapshots.remove(get_workspace_root(), name)


@click.command("run", cls=Command, context_settings={"ignore_unknown_options": True, "allow_interspersed_args": False})
@click.option(
    "--snapshot", "name", default="", shell_complete=_complete_snapshots, help="The snapshot to take (default: newest)."
)
@click.argument("command")
@click.argument("arguments", nargs=-1, type=click.UNPROCESSED)
def run(name: str, command: str, arguments: Tuple[str, ...]) -> None:
    """Run COMMAND, a program of the workspace's venv, from a snapshot of its code (`aisland snapshot create`), in this
    folder. Everything after COMMAND goes to the program."""
    root = get_workspace_root()
    snapshot = snapshots.find(root, name)
    program = str(snapshots.program(snapshot, command))
    click.echo(f"{command} from snapshot {snapshot.name}", err=True)
    # The program takes this process over, so its signals, its terminal and its exit code are its own.
    os.execve(program, [program, *arguments], snapshots.environment(root, snapshot, os.environ))
