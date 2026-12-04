# The editor's theme and colours are a per-machine choice laid over the generated workspace file

## Context

A window of one workspace should be told apart at a glance, or shown in a theme of its own. VS Code reads
`workbench.colorTheme` and `workbench.colorCustomizations` from a `.code-workspace` file, but aisland rewrites that
file on every `aisland setup` (record 0002), so a choice made in VS Code at *Workspace* scope (or by the Peacock
extension, which writes there) is lost. A colour is a personal choice: the user ruled it must stay on the machine and
never reach a committed file.

## Decision

`aisland/editor.py` keeps the choice in `git config --local aisland.editor.{theme,background,foreground,area}` — the
per-machine layer `--machine-only` already uses — and `editor_files.write_code_workspace` adds
`editor.workspace_settings(editor.read_choice(root))` over the template's settings on every write.

- The theme is what VS Code stores in `workbench.colorTheme`: a contributed theme's `id`, else its label (a `%key%`
  label read from the extension's `package.nls.json`). The list comes from VS Code's own extension folder (found from
  the `code` command, else `editor.INSTALL_FOLDERS`) and `~/.vscode/extensions` (only what its `extensions.json`
  lists).
- **No theme found means VS Code is not on this machine**, so the window showing the workspace comes from another
  one (a remote window): `set_theme` keeps the name as typed (`ChosenTheme(checked=False)`) and says so
  (`editor.UNCHECKED_THEME`; the MCP tool's `note`), and `theme list` prints `editor.NO_THEMES_HERE`. A machine with
  any theme refuses an unknown name. Asking the local VS Code was rejected: the terminal's socket back to it
  (`$VSCODE_IPC_HOOK_CLI`) lists only the remote's extensions, and a theme is a UI extension installed locally.
- The colours are written unscoped (no `"[Theme]"` key), so they lie over whichever theme is active. A colour is one
  of CSS Color 4's 148 names (`css_colors.py`) or a hex form VS Code reads. `frame` colours what Peacock colours (title
  bar, activity bar, status bar); `sidebar` adds the side bar with its headers; `both` adds the editor, gutter, side
  bar, panel and terminal.
- A hand-edited value in `.git/config` that cannot be read is skipped with a warning; setup still writes the file.

## Consequences

- The choice survives every rewrite and never dirties a tracked file; nothing chosen, the file is byte-identical.
- A workspace that is no git repository cannot keep one (`theme|color set` say so).
- A typo on a remote machine is kept, and VS Code silently falls back to its default theme. The detection needs no
  environment variable, so it holds in an `aisland tunnel connect` shell, which has no `code`; a VS Code installed
  where aisland does not look (Insiders, VSCodium) is likewise unchecked, never wrongly refused.

## Example

```text
$ git config --local --get-regexp '^aisland\.editor\.'
aisland.editor.theme Solarized Dark
aisland.editor.background navy
```

```jsonc
"workbench.colorTheme": "Solarized Dark",
"workbench.colorCustomizations": {
    "titleBar.activeBackground": "#000080",
    "titleBar.inactiveBackground": "#000080",
    "activityBar.background": "#000080",
    "statusBar.background": "#000080"
}
```

## What you may change

- The keys each area colours (`editor._FRAME`, `editor._SIDEBAR`, `editor._CODE`), new areas, the places VS Code is
  looked for (`editor.INSTALL_FOLDERS`), the wording of the unchecked note.
- Checking a remote name against a list the local VS Code hands over, should such a channel appear (it would need an
  extension of aisland's own on the local machine).
- What must not change: the choice stays per machine and out of every committed file, and the colours stay unscoped.

---

[The architecture and every decision](../architecture.md#the-decisions)
