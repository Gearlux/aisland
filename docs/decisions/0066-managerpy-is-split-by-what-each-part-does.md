# `manager.py` is split by what each part does

## Context

A `manager.py` of 1722 lines held eight unrelated jobs: the workspace root and project list, the tool installers,
the state folders, `BaseService`, the editor files, the MCP client files, the root `uv.toml`, the quality gates —
and `aisland setup`, which runs them. 18 modules imported it, 13 of them in a cycle broken by imports placed inside
functions, and other modules reached into it by private names.

## Decision

One module per job; `setup/manager.py` keeps `aisland setup` (`setup_workspace`) and runs the others: the project
list is `workspace/projects.py`, the installers `setup/installers.py`, the state folders `paths.py`, the service base
`services/base.py`, the editor files `setup/editor_files.py`, the MCP client files `setup/mcp_config.py`, the root
`uv.toml` `setup/uv_config.py`, the quality gates `ci/quality.py`
([the layers](../architecture.md#the-layers)). A name another module uses has no underscore. No alias stands for a
moved name (pre-1.0: no backward compatibility).

## Consequences

A module that needs the workspace root or a tool does not import the whole of setup, and no import sits inside a
function to break a cycle. A test patching a name patches the module the name lives in.

## Example

```python
from aisland.workspace.projects import get_workspace_root
from aisland.workspace.model import Workspace                    # the install order: Workspace(root).install_order
from aisland.setup.installers import install_userspace_tool      # its table: aisland.userspace_tools.USERSPACE_TOOLS
```

## What you may change

Where a new step lives: give it its own module and call it from `setup_workspace`; never grow `manager.py` again.

---

[The architecture and every decision](../architecture.md#the-decisions)
