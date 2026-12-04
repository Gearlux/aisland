# Jenkins' port is written once

## Context

Jenkins' port 9080 was typed in thirteen places. Started with `--port 9081`, Jenkins still got its safe restart, its
Jenkinsfile validation and the SwiftBar links on 9080; and with a `--port` default of 9080, `restart` and `jenkins
init` brought a Jenkins started elsewhere back on 9080.

## Decision

The port is written once, `JenkinsService.DEFAULT_PORT`. `JenkinsService.port()` is the port Jenkins runs on, else the
one its supervisor registration records (the last it ran on; a `reset` drops it), else `DEFAULT_PORT`; `url()` is
built on it. Everything that talks to Jenkins asks them — `info`, the safe restart, the scaffold's Jenkinsfile
validation, `aisland tests nightly`'s links, the SwiftBar menu — and `--port` has no default of its own
(`launch(port=None)` takes `port()`).

## Consequences

A port once given stays: every part of aisland reaches Jenkins on it, across restarts, until a `reset`.

## Example

```python
def port(self) -> int:
    ports = self.get_ports()
    if ports:
        return ports[0]
    registered = supervisor.get_registered_port(self.name)
    return self.DEFAULT_PORT if registered is None else registered
```

## What you may change

- The default, in `DEFAULT_PORT` alone, with `tests/test_jenkins_port.py`.
- Never: a port typed beside `DEFAULT_PORT`, or a `--port` default.

---

[The architecture and every decision](../architecture.md#the-decisions)
