"""Whether this checkout of aisland sits inside a workspace, for the tests that check the REAL one.

A few tests assert facts of the workspace aisland is checked out in — its root, the MCP servers it ships, the shell
init it links. GitHub CI checks aisland out on its own, with no workspace above it, so those tests carry
:data:`needs_workspace` and are skipped there with its reason; inside a workspace (on a developer's machine, on the
local Jenkins) they run — a workspace of submodules or one with a root project alike.
"""

from pathlib import Path

import pytest

from aisland import locations

AISLAND_PROJECT = Path(__file__).resolve().parents[1]


def inside_a_workspace(project: Path) -> bool:
    """A workspace lists aisland as one of its projects — a ``.gitmodules`` above the checkout with a submodule at its
    path, or a ``workspace.toml`` with a project there: the rule aisland itself follows from a checkout
    (:func:`aisland.locations.listing_workspace`). Only a ``.gitmodules`` was read before, so in a workspace with a
    root project, which has none, every one of these tests was skipped."""
    return locations.listing_workspace(project) is not None


needs_workspace = pytest.mark.skipif(
    not inside_a_workspace(AISLAND_PROJECT),
    reason="aisland is not checked out inside a workspace (no workspace above it lists it)",
)
