# A containerised service pins its image by digest and is told what the VM shares

## Context

Some services run as Docker containers (a tracking server, a recording viewer; the projects that use them bring them:
record 0044), and on macOS Docker is Colima, a Linux VM. A bind mount `-v <host>:<target>` binds a path *inside the
VM*, which sees only what Colima shares. Measured on colima 0.10.3: the default share is `$HOME` alone, so a mount
from `$DATA_ROOT=/Volumes/…` yields an EMPTY folder Docker creates in the VM — no error anywhere, the container lists
nothing. Passing `--mount` to colima *replaces* the default (`colima start --mount /Volumes/Data:r` left the VM with
no `$HOME`), and colima persists the flags into its profile, so a wrong flag survives every restart.

Separately, an image tag is not a pin: the viewer's `:latest` on ghcr was years old and `:pre` moves with every
merge.

## Decision

- **The mount contract lives in ONE place, `aisland docker start|restart --mount DIR[:w]`** (`services/docker.py`).
  It re-states `$HOME:w` ahead of every share, resolves symlinks (the VM resolves a shared link against its own tree),
  refuses a folder that does not exist, and refuses to change shares under a running engine — a VM restart stops
  every container, so it prints the `restart` command instead. The profile is the record of what the VM shares
  (`configured_mounts()`); liveness is the exit code of `colima status`, never its text.
- **A containerised service diagnoses the empty share at start** by comparing what the host and the container see,
  and names that fix.
- **An image is pinned as `<image>:<version>@<digest>`**: the tag documents, the digest is what Docker verifies; the
  two constants are bumped together. A checksum-pinned upstream compose file is the same rule for a config file.
- **Docker owns these lifecycles, not the supervisor**, and the service's `info()` says so.

## Consequences

- The empty mount has a name and a one-command remedy, which cannot drop `$HOME`, at the point it happens. A new
  containerised service inherits the contract by naming `aisland docker start --mount` and comparing counts.
- Forgetting the digest in a bump fails at start (Docker refuses a mismatch) instead of running an unverified image.
- Accepted cost: the check is a `docker exec` after the readiness wait; on Docker Desktop (which shares `/Volumes`)
  another cause of an empty mount gets the same message, which names Colima as the *usual* cause.

## Example

```bash
aisland docker start --mount "$DATA_ROOT:r"        # colima start --mount $HOME:w --mount /Volumes/Data:r
```

```text
The container sees NO sidecars under /Volumes/Data/recordings while the host has 77.
  The Docker VM does not share that directory (Colima shares only $HOME by default),
  so the bind mount came up empty. Share it, then start again:
      aisland docker restart --mount /Volumes/Data/recordings:r
```

```python
# The pin, in the service class of the project that brings the viewer.
IQENGINE_VERSION = "202512200500.0.0-pre-202512200500"
IQENGINE_DIGEST = "sha256:1b129f6e5e609c9abbd3ca1f2f3dbef533b31b95173f8845c5610ae202236f42"
image = f"{IQENGINE_IMAGE}:{IQENGINE_VERSION}@{IQENGINE_DIGEST}"
```

## What you may change

- The set of shares, the read-only default, the wording.
- What must not change: `$HOME:w` is re-stated whenever a mount is passed to colima; `start` never restarts a
  running engine; an image reference carries its digest; a containerised service reports the host/container
  mismatch. Mount logic inside a service (each editing the colima profile) recreates the drift this record prevents.

---

[The architecture and every decision](../architecture.md#the-decisions)
