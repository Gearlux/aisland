# The completion block leaves a non-interactive shell before it runs anything

## Context

The generated block does not describe completion, it fetches it: each click CLI contributes
`eval "$(_X_COMPLETE=bash_source X 2>/dev/null)" || true`, which RUNS that CLI at source time. Click, asked for a bash
script, first spawns `bash --norc -c 'echo "${BASH_VERSION}"'`, and a non-interactive bash reads `$BASH_ENV` even
with `--norc`. On a machine whose `BASH_ENV` pointed at the workspace's `project.bashrc` — which sources this file —
one `aisland` became: emit completion → probe the shell → source `project.bashrc` → run `aisland` → … without end.

Measured: it filled the process table (2931 processes against a per-user limit of 2666) in about five minutes.
Nothing could fork — not `ps`, `pkill` or a bare `echo` in a new shell — so the machine was rebooted twice. It is
self-sustaining: killed in slices it refills from the survivors, with no parent left to stop.

## Decision

The block's first line after its provenance header is `completion._INTERACTIVE_ONLY`:

```bash
case $- in *i*) ;; *) return 0 ;; esac
```

Completion means nothing without a prompt, so a shell without one leaves before anything runs. The guard is rendered
for every shell: zsh has no version probe but runs its CLIs at source time just the same. Rejected: a re-entry counter
or an "already loading" marker — they make the recursion shallower; the guard makes it impossible, whatever set
`BASH_ENV`.

## Consequences

- A non-interactive shell that sources the fragment costs nothing (unguarded: ~20 function definitions and two CLI
  runs in every `bash -c`); an interactive shell is unchanged.
- A chain already running does not stop when the file is fixed — those shells sourced the old copy — and is cleared
  by a loop. The loop's pattern is anchored to the bare, argument-less invocations: an unanchored
  `pkill -9 -f 'venv/bin/aisland'` killed a user's running command.

## Example

```text
measured, one `aisland`, capped subshell, 8 s           peak processes spawned
  without the guard                                           51   (hit the cap)
  with the guard                                               0
```

```bash
# clearing a chain that is already running (anchored: spares `aisland <subcommand>`)
end=$((SECONDS+40)); while [ $SECONDS -lt $end ]; do
    pkill -9 -f BASH_VERSION; pkill -9 -f 'venv/bin/aisland$'
done
```

## What you may change

- The guard's spelling, and the test a future shell needs for "interactive".
- What must not change: nothing in the generated block runs a program before the guard; a line added above it
  re-arms exactly this (`tests/test_completion.py::test_the_block_does_nothing_in_a_NON_interactive_shell`).

---

[The architecture and every decision](../architecture.md#the-decisions)
