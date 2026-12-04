# Jenkins runs on the Java its WAR accepts, by full path

## Context

Jenkins runs only on the long-term Java releases its launcher names, and refuses any other before it starts:

```text
$ java -jar aisland/bin/jenkins.war --version        # java 26 first on PATH
Running with Java 26 from /opt/homebrew/Cellar/openjdk/26.0.2.1/…, which is not yet fully supported.
Supported Java versions are: [21, 25]
```

Declaring Homebrew's `openjdk` as a system dependency and starting Jenkins with the bare `java` broke this way: the
formula follows the newest Java, one setup moved it to 26, the supervisor ran Jenkins three times, each exited 1, and
the only trace was `Exited exit_code=1 process=jenkins` in its log — while a Java 25 JDK sat on the same machine. It
recurs whenever Java moves past the releases the WAR knows.

## Decision

`services/jenkins_java.py` asks the WAR. Every installed JDK is found (`$JAVA_HOME`, `java` on `PATH`, each Homebrew
`openjdk*` keg, `SYSTEM_JDK_GLOBS`), its version read from its `release` file (no JVM started), each listed once. The
JDKs are probed newest first with `java -jar <war> --version`; the first the launcher accepts is the one Jenkins and
its plugin manager run on, by the path it was found under (`/opt/homebrew/opt/openjdk@25/bin/java`; the `opt` link
survives a `brew upgrade`).

- **No Java version is written into aisland.** The releases come from the launcher's refusal line; the formula to
  install is `openjdk@<the newest one named>`.
- **`aisland jenkins start` refuses up front** when no JDK is accepted: it prints the refused JDKs and the install
  command and exits 1 before the supervisor is touched.
- **macOS provisioning installs the named formula** (`JenkinsService.provision_java`, by `aisland workspace provision
  install` or, after asking, `aisland jenkins start`; never by `aisland setup`: record 0052). A machine with no JDK
  that can run the launcher first gets the newest `openjdk@N` to ask with. Provisioning never exits.
- **The bare `openjdk` formula is never one of aisland's tools** (`provision.AISLAND_TOOLS`).
- **The WAR is a pinned release**: `JenkinsService.WAR_VERSION` and `WAR_SHA256`, downloaded to a `.part` file and
  moved into place only when its sha256 matches (record 0090). The file is `bin/jenkins-<WAR_VERSION>.war`, so a new
  pin downloads its own — under one fixed name, a new pin never reached a machine holding an older WAR — and the WARs
  of other versions are then removed.

Rejected:

- `openjdk@25` among aisland's tools: right for the pinned WAR, silently wrong once the pin moves past 25.
- `--enable-future-java`: Jenkins calls it preview support, and plugins are not tested on non-LTS Java.
- Reading the releases from `executable/Main.class` without a JVM: parsing bytecode constants, for a 0.1 s saving.

## Consequences

- Jenkins runs whatever `java` the user's shell prefers; the user's `PATH` and the bare keg are left alone.
- Each start probes one JDK or more, about 0.1 s each. Provisioning downloads the WAR (about 95 MB, once) to ask it.
- On a machine with no JDK that can ask, provisioning may install one JDK Jenkins then refuses (the newest
  `openjdk@N`) beside the one it accepts.
- Linux installs no Java; start and the doctor (`jenkins-java`) name the release to install.

## Example

```python
from aisland.services.jenkins import JenkinsService

choice = JenkinsService().resolve_java()          # probes the installed JDKs, newest first
choice.describe()   # 'Jenkins 2.555.2 runs on Java 25.0.3 (/opt/homebrew/opt/openjdk@25/bin/java)'
choice.supported    # (21, 25) — named by the launcher when it refused 26.0.2.1
```

```text
Error: Jenkins 2.555.2 runs on Java 21 or 25, and none is installed (found 26.0.2.1, 11.0.29).
Fix: brew install openjdk@25
```

## What you may change

- Where JDKs are looked for (`candidate_javas`, `SYSTEM_JDK_GLOBS`), the wording, the probe timeout, with
  `tests/test_jenkins_java.py`. A new WAR pin changes both constants together (`tests/test_jenkins_war.py`).
- What must not change: Jenkins starts by full path on a JDK the WAR accepted; the WAR is the only source of the
  supported releases; the bare `openjdk` formula is not declared; provisioning never exits.

---

[The architecture and every decision](../architecture.md#the-decisions)
