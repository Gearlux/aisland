# Completion install is a command, not a section of the bootstrap script

## Context

Shell completion installed by inline shell in `setup.sh` could only be refreshed by running `setup.sh`, which also
provisions the venv, runs `aisland setup` and rewrites the git config. Nobody re-provisions a machine to refresh a
tab-completion: a section for the click apps added there never reached the machine it was written on, `aisland
<TAB>` did nothing while every other app completed, and nothing said so. It was found a month later. Two properties
caused it: the cost of running was unrelated to the cost of the work, and logic in a provisioning script is logic no
unit test executes.

## Decision

The install is `aisland/setup/completion.py`, exposed as `aisland completion install`; `setup.sh` calls it in one
line. The CLI families (liquifai apps, click apps, argcomplete apps) are data (`NON_LIQUIFAI_CLIS`, the projects'
declarations) plus rendering, in a module aisland's tests import. liquifai's installer is called through its Python
API, not its `liquifai-install-completions` script, so a PATH miss cannot silently skip a whole family.

Two rules guard against a failure that destroys the file rather than merely failing:

- **The pruner stands down when discovery finds nothing** (`prune and installed`). Dropping blocks of programs that
  are gone is required (liquifai merges by marker and leaves foreign blocks forever), but "no liquifai app found"
  means discovery broke; pruning on it empties the file.
- **Program lookup is venv-first** (`sys.prefix/bin`, then `PATH`). A `PATH`-only check makes every app look missing
  from an unactivated venv — exactly when someone runs the command to repair their setup.

## Consequences

- Adding a project is `aisland completion install`, not a re-provision. `--target-rc` writes the workspace fragment
  `project.bashrc` sources (default) or the user's own rc.
- The command reports what it installed, pruned, and whether anything sources the file yet — the signal whose
  absence hid the failure. It smoke-checks that the click app emits a script (`verify_click_completion`): the block
  is an `eval` of that output, and an app emitting nothing installs an inert block.
- The cost is liquifai's app discovery, which probes every binary that has not declared the `liquifai.apps` entry
  point (measured: ~36 s in a large workspace), paid per invocation. The fix is for apps to declare the entry point,
  not for aisland to cache a guess.

## Example

```bash
aisland completion install                       # workspace fragment (default)
aisland completion install --target-rc ~/.bashrc # or your own rc
```

```python
NON_LIQUIFAI_CLIS = (NonLiquifaiCli("aisland", "click"),)   # a project's click CLIs: its [tool.aisland] click-commands
```

## What you may change

- aisland's own CLIs are the rows of `NON_LIQUIFAI_CLIS`; a project's click CLI is declared by the project (record
  0054), never a row here. A fourth completion mechanism is a new `CliKind` and its renderer.
- What must not change: none of this moves back into `setup.sh`, nor grows a second copy there — it would rot unseen.

---

[The architecture and every decision](../architecture.md#the-decisions)
