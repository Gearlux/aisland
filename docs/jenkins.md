# Jenkins

A Jenkins of the workspace's own, on this machine: started, unlocked, given the GitHub credential, then seeded with a
job per project. The Java Jenkins runs on, the nightly run and each stage's time limit are on
[services](services.md#manage-jenkins); the files the jobs run, on [ci](ci.md).

## Starting Jenkins

### 1. Start Jenkins
To download the base Jenkins binary (if missing) and launch the server:
```bash
aisland jenkins start --background
```
- **Default URL:** [http://localhost:9080](http://localhost:9080). Jenkins listens on this machine only
  (`127.0.0.1`): another machine on the network cannot reach it. From a remote machine, forward the port (the
  [tunnel](tunnel.md) does).
- **Home Directory:** `.aisland/data/jenkins/` in the workspace (`aisland/data/jenkins/` when aisland runs from its own checkout)
- **Which Jenkins:** one long-term-support release, Jenkins 2.555.2 in this aisland, pinned by its version and its
  SHA-256 and downloaded from `get.jenkins.io` once. A download that does not match the digest is refused and nothing
  is installed. The WAR is kept as `.aisland/bin/jenkins-<version>.war` (`aisland/bin/` from a checkout), so a newer
  aisland pinning a newer release downloads that one and removes the older WARs once it is there.
- **Its plugin manager:** the plugin installation manager `aisland jenkins init` runs is pinned the same way, by
  version and SHA-256, downloaded from its GitHub release and checked before it is ever run. The plugins it installs
  are their current releases from the Jenkins update center; aisland pins neither their versions nor their digests.
  When either download fails, `start` and `init` say so and stop there: Jenkins is not started without them.

*Note: `start` does not install plugins. It brings the server up and checks whether you have configured credentials.*

### 2. Initial setup and unlock
If this is a clean installation, `aisland jenkins start` will detect that no credentials exist and print instructions to the console. 
The first start keeps Jenkins' setup wizard, so security is on from the start. Unlock it with the initial admin
password. aisland never prints the password itself; `aisland jenkins start`, `status` and `info` name the file that
holds it:
```bash
cat .aisland/data/jenkins/secrets/initialAdminPassword   # aisland/data/jenkins/… from aisland's own checkout
```
Paste it into the Jenkins web interface to unlock it, then create your admin user.

---

## Credentials, plugins and pipelines

### 1. Add the git credentials (a manual step)
If your projects use private GitHub repositories, add your credentials to Jenkins *before* initializing pipelines:
1.  Navigate to **Manage Jenkins** -> **Credentials** -> **System** -> **Global credentials (unrestricted)**.
2.  Click **Add Credentials**.
3.  **Kind:** SSH Username with private key OR Username with password (personal access token).
4.  **ID:** You **MUST** enter exactly `aisland-github` in this field. If it is named anything else, local pipeline creation will fail to scan GitHub.
5.  **Username:** Your GitHub username.
6.  **Password/Key:** Your GitHub Personal Access Token or Private SSH Key.

### 2. Install the plugins and initialize the pipelines
Once credentials are in place, use the `init` command. This single command handles plugin management and job seeding:

#### Initialize every project
```bash
aisland jenkins init
```
This command performs the following steps:
1. **Plugins:** checks that every required plugin is installed and downloads the missing ones with the Jenkins
   Plugin Manager.
2. **Pipelines:** finds every project of the workspace with a `Jenkinsfile`, determines its Git remote, links a
   GitHub repository to the `aisland-github` credential and writes a **Multibranch Pipeline** job for it, then the
   orchestrator job that builds them all.
3. **Restart:** Jenkins must be stopped while its `config.xml` is edited — a running Jenkins writes its own copy over
   the changes. A stopped Jenkins is first started once, so that it writes `config.xml`; then Jenkins is **stopped**,
   the dashboard view and the workspace's global properties are written, and Jenkins is started again in the
   background. A Jenkins that was running is restarted the same way: builds running at that moment stop.

`aisland jenkins init --local` seeds two jobs per project instead, `<project>.local` and `<project>.committed`, each
with its `Jenkinsfile.local` embedded: they build [your folders as they are, or this machine's last
commits](#your-folders-or-the-last-commits), with nothing fetched from a server. It also seeds an orchestrator over
each set, `<workspace>.local` and `<workspace>.committed`, and the job that reports the nightly runs (`aisland tests
nightly`). Before the restart it asks one question:

```text
Allow anonymous read access? (the nightly report, the SwiftBar menu and the scaffold's linter read Jenkins without logging in; the login and CSRF protection stay) [y/N]:
```

A yes lets a visitor who has not logged in read jobs and builds. The login and CSRF protection always stay on: Jenkins
listens on this machine only, but a page open in your browser can still send it requests.

#### Initialize a single project
```bash
aisland jenkins init models
```

### Your folders, or the last commits

Each project has two local jobs, and the workspace has an orchestrator over each set:

| | `<project>.local`, `<workspace>.local` | `<project>.committed`, `<workspace>.committed` |
| :--- | :--- | :--- |
| What it tests | your folders as they are now, with what you have not committed | each project's last commit on this machine; it needs no push |
| Where it runs | in the workspace | in `<workspace>-committed`, beside it |
| Use it to | check a change before you commit it | know that what is committed works, whatever is being edited |
| Can change while it runs | yes, with your edits | no |
| When it runs | when you start it | every night at 01:00, and when you start it |

Both run the same `Jenkinsfile.local`: the job's name says which folder it builds in.

The first stage of a `.committed` build, *Take the commits*, brings `<workspace>-committed` to the last commits. You can
run the same command yourself:

```bash
aisland jenkins checkout
```

```text
==> The last commits of acme, in /Users/you/acme-committed:
  - lib     4f1c2ab
  - models  9d03e71  2 uncommitted files left out
```

While a `.committed` build runs, the folder stays as it is: a run of every project tests one state from its start to its
end. A `.committed` build you start by hand meanwhile tests those same commits, and says so:

```text
==> The commits stay as they are: acme.committed #26 is building them.
  - models  9d03e71
```

The folder has a small `.venv` of its own that holds the projects; every other package is read from the workspace's
`.venv`. So a package you just added to a `pyproject.toml` still needs `aisland setup`. You can delete the folder at any
time: the next build makes it again, with the caches of its builds (a Rust `target/`) gone.

---

## Command reference

| Command | Description |
| :--- | :--- |
| `aisland jenkins start` | Starts the Jenkins server (use `--background` or `-b` for detached mode). |
| `aisland jenkins stop` | Stops the running Jenkins server. |
| `aisland jenkins status` | Shows if Jenkins is running, its PID, and the file holding the initial admin password. |
| `aisland jenkins restart` | Stops and starts Jenkins (`--port`, `--background`). |
| `aisland jenkins info` | Shows its URL, `JENKINS_HOME` and the file holding the initial admin password. |
| `aisland jenkins init [PROJECT]` | Creates Multibranch Pipeline jobs for projects in the workspace, then restarts Jenkins. |
| `aisland jenkins init --local [PROJECT]` | Creates two jobs per project that run its `Jenkinsfile.local`: `<project>.local` on your folder, `<project>.committed` on its last commit ([which is which](#your-folders-or-the-last-commits)). |
| `aisland jenkins checkout` | Brings the folder the `.committed` builds run in to every project's last commit ([which is which](#your-folders-or-the-last-commits)). |
| `aisland jenkins scaffold [PROJECT]` | Writes a project's `Jenkinsfile`, `Jenkinsfile.local` and GitHub Actions `ci.yml` ([ci](ci.md)). |
| `aisland jenkins templates` | Shows the template set `scaffold` writes from, and copies aisland's to start your own ([ci](ci.md)). |
| `aisland jenkins remove [PROJECT]` | Removes a specific project pipeline or all pipelines from Jenkins (asks first; `-y` does not). PROJECT is the job's folder name; a name with a `/` or `..` is refused. |
| `aisland jenkins reset` | Stops Jenkins and wipes ALL data, including jobs, logs, and configurations. |
| `aisland jenkins reset --project PROJECT` | Removes the pipeline and build data for a specific project (its job's folder name, as for `remove`). |

---

## Troubleshooting

### A plugin is missing

When Jenkins reports a missing plugin or dependency at start, run `aisland jenkins init` again: it installs every
required plugin that is missing and keeps the jobs. `aisland jenkins reset` downloads every plugin again too, but it
deletes every job, build and setting first, so keep it for a Jenkins you mean to start over.

### The credential is not found

`init` looks for the GitHub credential under the ID `aisland-github` exactly. When it warns that it found none, open
the credential in Jenkins and set its **ID** to `aisland-github`. Jenkins cannot rename an ID, so delete the credential
and add it again with that ID, then run `aisland jenkins init` again.
