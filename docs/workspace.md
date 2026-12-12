# A workspace and its setup

This page covers how a workspace is created and set up: the bootstrap, `aisland workspace init`, tracking of projects,
`workspace.toml`, what projects declare, system tools, workspaces without `.gitmodules`, a workspace with a root
project, and optional projects.

## Create a workspace (`aisland workspace init`)

[`examples/02_workspace_init.py`](../examples/02_workspace_init.py) runs `init` in a temporary folder and checks what
it writes: the starting files, aisland's agent rules and the git aliases in the local config.

Make a workspace, give it a venv holding aisland, and set it up:

```bash
aisland workspace init ~/work/acme --add git@github.com:acme/models.git
cd ~/work/acme
uv venv --seed .venv && .venv/bin/pip install aisland
.venv/bin/aisland setup
```

```text
==> Created workspace acme in /Users/you/work/acme
    .git/                     git init
    models/                   submodule git@github.com:acme/models.git
    .gitignore                written
    .env                      written
    mypy.ini                  written
    vscode-init-bash.sh       written
    workspace.toml            the projects, how to start another machine from them
    git aliases               pull-all, push-all, … in the local git config
    .agents/                  harness: aisland (9 commands, 2 scripts, rules) (`.claude/commands` links to its commands)
    AGENTS.md                 written (imports the rules; CLAUDE.md and GEMINI.md link to it)
Next:
    cd /Users/you/work/acme
    uv venv --seed .venv && .venv/bin/pip install aisland
    .venv/bin/aisland setup
```

`init` never writes over a file that exists. In a folder that already is a git repository it sets
that one up instead: no `git init`, the `--add` projects added, the missing starting files written, the
aliases and the agent commands installed (`--from` and `--local` are refused there). Every file it writes is
a starting point you own. A workspace is a folder whose projects are subfolders holding a `pyproject.toml` —
submodules listed in `.gitmodules`, or, without one, every such subfolder (next section);
`aisland setup` needs the `.venv` and reads `workspace.toml`, `.env` and `mypy.ini` when they exist.

To take a newer template of a starting file, name it with `--rewrite` (repeat for several). In an
existing repository that is all `init` does; the old copy is kept as `<file>.bak`, and the run is
refused when that `.bak` already exists:

```
$ aisland workspace init . --rewrite vscode-init-bash.sh
==> Rewrote in /Users/you/work/acme
    vscode-init-bash.sh       rewritten (the old one kept as vscode-init-bash.sh.bak)
```

A wheel built from a checkout of aisland installs the same way: `python -m pip wheel --no-deps -w dist <checkout>`
writes `dist/aisland-<version>-py3-none-any.whl`, and `.venv/bin/pip install <that file>` takes the place of
`pip install aisland`.

### Developing aisland itself

A workspace can hold aisland's own checkout as one of its projects; that checkout is then the workspace's aisland,
and it works on the workspace it is checked out in, wherever you run it. `bash aisland/setup.sh`, run from the
workspace root, provisions the `.venv`, installs aisland in editable mode, hands off to `aisland setup` and installs
shell completion. [CONTRIBUTING](../CONTRIBUTING.md) covers both ways to work on aisland: this one, and a clone of its
own that only runs the tests.

### A root no one shares (`--local`), projects it does not record (`--untracked`)

Two choices of the root's, each its own flag:

- `--local` makes a new root repository that only this machine has. It tracks `.gitmodules` and the projects and
  nothing else (its `.gitignore` is `/*`); `.gitmodules` and the projects are its first commit.
- `--untracked` makes the root record none of its projects' commits: `git status` in the root never shows a
  project's new commits and `git pull-all` never records them. It works in a new root, a `--local` one or an
  existing repository.

```text
$ aisland workspace init ~/work/acme --local --untracked --add git@github.com:acme/models.git
==> Created workspace acme in /Users/you/work/acme
    .git/                     git init (local: it tracks only the projects)
    models/                   submodule git@github.com:acme/models.git
    ...
    models                    untracked: the root records none of its commits
    first commit              .gitmodules, models
$ cd ~/work/acme && git status --short
$
```

In a `--local` root, add a project later with `git submodule add -f <url>` (git refuses the ignored path without
`-f`), then run `aisland setup`: it commits the project with `.gitmodules`.

### A repository cloned into the workspace by hand

`aisland setup` adds each clone in the workspace folder that `.gitmodules` does not list — a folder that is its own
repository, with an `origin` and a `pyproject.toml` — as a submodule on the branch it is on, without asking. git keeps
the clone as it is, uncommitted edits included:

```text
$ .venv/bin/aisland setup
  - added foo as a submodule (https://host/team/foo.git, dev/main)
  - foo: untracked (the root records none of its commits)
```

Whether the root records the new submodule's commits follows the workspace's choice:

- **untracked** when `workspace.toml` says `[workspace] track = false` (which `init --untracked` writes, and so does
  `aisland workspace track unset` with no project named), or when this machine untracks every project;
- **tracked** otherwise.

A `--local` root commits it with `.gitmodules`; in a shared root they are left for you to commit.
So in a `--local --untracked` workspace, a project you clone into the folder needs only `aisland setup`: it becomes an
untracked submodule, listed in `workspace.toml` and in the editor's workspace file, and committed.

### A renamed project

`aisland setup` installs each project under the name its `pyproject.toml` has now. What the old name left in `.venv` is
uninstalled first, so the two never own the same package or command side by side:

- renamed in its folder (`name = "tools-manager"` became `name = "tools"`): the old distribution, just before the
  project installs;
- renamed with its folder (`lib/` became `core/`): the distribution installed from the folder that is gone, before
  any project installs.

```text
$ .venv/bin/aisland setup
==> Uninstalling tools-manager: installed from /Users/you/work/acme/tools, whose project is now tools.
==> Installing tools (/Users/you/work/acme/tools[dev])...
```

A distribution installed from anywhere else stays: from outside the workspace, from deeper in it, or from a folder
that is still there, such as an inactive project's.

### Track or untrack the projects: `aisland workspace track set|unset|status`

```bash
aisland workspace track unset                  # every project: the root records none of their commits
aisland workspace track unset models           # one project
aisland workspace track set models             # record its commits again
aisland workspace track unset --machine-only   # this machine only; nothing to commit
aisland workspace track status                 # which projects, whose choice, whether git agrees
```

```text
$ aisland workspace track unset models
==> untracked: models (in workspace.toml and .gitmodules — commit them)
  - models: untracked (the root records none of its commits)
```

`aisland workspace track` alone changes nothing: it lists the three commands.

The choice is written for everyone as `track = false` in the project's table of `workspace.toml` and `ignore = all`
in `.gitmodules` (a `--local` root commits it itself), or with `--machine-only` in `.git/config` alone, where it wins
over the committed one; `aisland setup` writes git's setting back from them. An untracked project is skipped by
`git add <project>` and by the `/commit-all` agent command ([harness](harness.md)); the root keeps the commit it last recorded, so a `git submodule update`
typed in the root would put the project back there, off its branch — `git pull-all` and `aisland setup` never do.
`track set` shows a project that moved meanwhile again (` M models`), and the next `git pull-all` records it once origin
has those commits.

`track status` changes nothing. With no project named it says the workspace's choice and lists the projects that differ
from it — a `track` of their own in `workspace.toml`, or this machine's choice — or that git does not yet agree with;
the others are counted:

```text
$ aisland workspace track status
==> the workspace default: tracked (the default: no track in workspace.toml)
  - models: untracked (its own track = false in workspace.toml; git: applied)
  - tools: untracked (this machine's aisland.track.tools.track = false; git: applied)
  - 2 more: tracked, as the workspace default says
```

When every project follows the workspace alike, it says so once (`==> untracked: all 31 projects …`). `track status
models tools` gives one line for each project named, and `--json` prints every project's row as one JSON object.
`git: NOT applied — run `aisland setup`` means `workspace.toml` and git's `ignore` disagree, so `git status` in the
root still shows the project; `git: ignore = dirty, yours, left alone` is a setting of your own that aisland never
rewrites.

An untracked project follows its **branch**, not the commit the root recorded. A fresh clone's `git submodule update`
leaves every project on that old commit and on no branch; `aisland setup`, `aisland workspace track unset` and
`git pull-all` then fetch it and put it on its branch — `.gitmodules`' `branch` (`.` is the root's branch), else
origin's default — at origin's newest commit (a local branch with commits of its own is switched to, then merged by
`git pull-all`). So on a new machine `git clone --recurse-submodules <root>` and `aisland setup` put every untracked
project on its branch:

```text
$ git pull-all
fetching the root and 2 submodules…
models                 on dev/main (it was on no branch)
models                 merged origin/dev/main (3 commits)
```

A switch is never forced: uncommitted edits in its way leave the project as it is, listed as
`on no branch, and git switch dev/main refused: …`. A tracked project on no branch is still left alone.

### The machine's environment: `env.complete`, `env.example` and `.env`

Each project lists every environment variable a person may set for it in its `env.complete`, every line commented
out, and the few a person normally sets in its `env.example`, in the same format:

```bash
# models: where the models find their data

# -- paths
# DATA_ROOT=/path/to/datasets   the folder every dataset config reads (README → Data)
# MODELS_CACHE=   a cache folder; empty: none
# not for .env: COMP_LINE COMP_POINT — set by the shell while it completes
```

A variable line is `# NAME=VALUE`, two spaces, then what it does; a secret's value stays empty. `# -- <heading>`
groups the lines below it, and `# not for .env: NAME … — reason` names what the project reads that nobody sets in
`.env` (set by the shell, by CI, by the project for its own child processes).

`aisland workspace env-example` writes the workspace's `env.complete` and `env.example` from them — `aisland setup`
writes them too — a section per project, each library before the projects that use it. A variable several projects
read is listed once, under the project that defines it, the others named and their own wording kept:

```
$ aisland workspace env-example
==> Wrote env.complete (12 variables from 4 projects)
    no env.complete: tools
==> Wrote env.example (3 variables from 2 projects)
    no env.example: app, tools
$ cp env.example .env        # a new machine: then uncomment and set what it needs
```

```bash
# ===== models: where the models find their data

# -- paths
# DATA_ROOT=/path/to/datasets   the folder every dataset config reads (README → Data)
#     also read by: app
#     app: the datasets the app opens
# MODELS_CACHE=   a cache folder; empty: none
```

Both files are per machine (they follow the projects checked out here) and ignored by git. `aisland workspace init`
starts a new `.env` from `env.example` (from `env.complete` while no project has an `env.example`); an existing
`.env` is never touched. To see which variables of `env.complete` an existing one lacks:

```
$ aisland workspace env-example --missing
==> Up to date: env.complete (12 variables from 4 projects)
==> Up to date: env.example (3 variables from 2 projects)
==> Not in .env (1) — copy the lines you need:
# -- models
# MODELS_CACHE=   a cache folder; empty: none
```

A name `.env` mentions at all, set or commented out, counts as mentioned.

`aisland workspace env-test [PROJECT…]` writes each project's `tests/test_env_example.py` (no project: every one
with an `env.complete`). The test reads the project's code and its shipped configs (`config/`, `examples/`,
`graphs/`, their comments left out) and fails, naming the file and line, on a variable its `env.complete` does not
list, on an `env.example` variable `env.complete` lacks, and on a line of either file that would set something. It
imports nothing of aisland. A name the code builds at run time is not seen: list it by hand.

### The same workspace on another machine: `workspace.toml`

Every workspace keeps one committed file of its projects, `workspace.toml`, shaped like `.gitmodules`.
`aisland setup` keeps it current — a new submodule is added, a changed url or folder followed — and its first lines
say how to start on a machine that has no aisland yet:

```toml
# workspace.toml — the acme workspace: its projects and its choices, committed.
# ...
#   1. A virtual environment with pip and aisland in it. ...
#        uv venv --seed --prompt acme .venv
#        .venv/bin/pip install aisland
#      --seed puts pip in it: `aisland setup` installs uv into the venv with that pip and stops
#      without it. A venv made without --seed gets it with:
#        uv pip install --python .venv/bin/python pip
#   2. ...
#        .venv/bin/aisland workspace init . --from workspace.toml
#   3. ...
#        .venv/bin/aisland setup
[workspace]
format = 1

[project."models"]
path = "models"
url = "git@github.com:acme/models.git"
branch = "dev/main"

[project."machine_learning"]
path = "ml"
url = "git@github.com:acme/machine_learning.git"
```

**The rest of the file is yours.** Setup and `aisland workspace configure` edit the file in place: a value they
change is rewritten where it stands, and every comment you wrote, the order of the keys and the type of each value (a
date stays a date) stay as they were. Only the how-to at the top — the comment block that opens with the file's
name — is aisland's, rewritten with the workspace's name and aisland's version. Setup rewrites it whenever it is out of
date, even with no row changed, and says so (`workspace.toml: the how-to rewritten for aisland 0.1.2`); a file that
opens with comments of your own keeps them and gets no how-to. A file naming a root project gets steps of its own
([a workspace with a root project](#a-workspace-with-a-root-project)).

A project is named after its repository; `path` is its folder (its name when left out) and `branch` the
branch it is cloned on (without one, the repository's default branch). A branch already in the file is
kept: setup only writes one for a project that has none. A link in the workspace folder to a project
(`ml -> machine_learning`) is written as its `path`, so a workspace that uses links comes back with
direct checkouts.

`format` says which shape of the file this is. A file without it is read as format 1; one written by a newer aisland
is refused with the upgrade to make:

```text
Error: workspace.toml:2: workspace.toml is format 2, written for a newer aisland; this one reads format 1. Upgrade it: pip install --upgrade aisland
```

**A key aisland does not read is named.** A project's table holds `path`, `url`, `branch` and the settings of
`aisland workspace configure` (`source`, `version`, `distribution`, `mirror`, `active`), of `track` and
`test-stats`, and its `ci` table ([ci](ci.md)); `[workspace]` holds `format`, `name`, `root`, `track`, `test-stats`
and the selections. Any other key — a typo,
most often — is kept as written and does nothing, so `aisland setup`, `aisland workspace show` and
`aisland workspace configure` name it with its line and the key it is closest to, and go on:

```text
Warning: workspace.toml:12: project 'models': sorce is no setting aisland reads (did you mean source?)
```

**Add a project by writing it in.** A project the file lists with a `url` that the workspace does not have yet is
cloned by the next `aisland setup`, as a submodule on its `branch`:

```text
$ cat >> workspace.toml
[project."lib"]
url = "git@github.com:acme/lib.git"
branch = "main"
$ .venv/bin/aisland setup
  - workspace.toml: lib is not in the workspace yet; setup adds it
  ...
  - add lib (active)
```

So removing a project means removing its section too: a submodule removed with `git rm` while its section stays is
cloned back by the next setup.

Take the file to the new machine and follow its three steps in the folder that will hold the workspace.
`init --from` clones each project as a submodule into its `path` on its `branch`, before any `--add`, and
the file becomes the new workspace's own. A file aisland cannot read is refused before anything is
written, naming the line:

```text
$ .venv/bin/aisland workspace init . --from workspace.toml
Error: workspace.toml:7: project 'tools' has no url
```

A project that cannot be cloned (a wrong url, no access) stops `init` and removes the folder it made, so the same
command runs again once the cause is fixed. A folder that held files before is never removed: the error says what
init left in it.

```text
$ aisland workspace init ~/work/acme --from workspace.toml
Error: [2/2] tools: could not add https://github.com/acme/tools.git as a submodule: fatal: repository 'https://github.com/acme/tools.git/' not found
/home/you/work/acme is removed again: this init made it. Run the same command once the cause is fixed.
```

While it clones, `init` says each project as it starts and ends, on stderr — on a terminal git's own download
progress is drawn on one line below it; the report it ends with goes to stdout alone:

```text
$ .venv/bin/aisland workspace init . --from workspace.toml
==> Creating workspace in /home/you/acme
[–]   viewer  skipped (optional: aisland setup asks)
[1/2] models  cloning git@github.com:acme/models.git (dev) …
[1/2] models  done in 3.1 s
[2/2] tools   cloning git@github.com:acme/tools.git …
[2/2] tools   done in 2.8 s
      writing the starting files, the git aliases and the agent rules …
==> Created workspace acme in /home/you/acme
```

aisland finds the venv at `.venv` in the workspace. To give it a name, use `--prompt` (the shell
then shows `(acme)`), or keep the venv elsewhere and link it in — `.gitignore` covers the link:

```bash
python3 -m venv ~/venvs/acme && ln -s ~/venvs/acme .venv
```

The workspace's name — the editor file `<name>.code-workspace`, the Jenkins jobs `<name>.local`, `<name>.committed` and
`<name>.nightly-check`, the how-to's `--prompt` — is its origin's repository name, else its folder's. A different
one is written in the file, before the projects:

```toml
[workspace]
name = "studio"
```

Run from that `.venv`, `init` leaves the venv line out of its `Next:` steps. A branch of `.` in
`.gitmodules` (follow the superproject's) is written as the root's branch.

How aisland finds its workspace depends on how it is installed:

| installed | the workspace | where aisland keeps its state (`data/`, `bin/`, `tools/`: service data, downloaded tools) |
|---|---|---|
| **from a wheel** — `pip install aisland`, `uv tool install aisland`: what PyPI gives you; and a clone of aisland no workspace lists (yours in `~/code`, CI's), installed editable or not | the first that applies, starting where you run it: (1) the folder `AISLAND_WORKSPACE` names; (2) the nearest folder at or above it holding `.gitmodules`; (3) the folder itself, when it holds projects; (4) inside a project, the project's parent; (5) a git repository with no project yet | `<workspace>/.aisland/` |
| **from a checkout** — a clone of aisland's own repository installed editable (`pip install -e`), which a workspace lists as one of its projects (its `.gitmodules` or `workspace.toml`), as aisland is developed | the workspace that lists the checkout, wherever you run it; `AISLAND_WORKSPACE` is ignored | `<workspace>/aisland/` |

From a wheel, outside a workspace, a command is refused before it writes anything; only
`aisland workspace …`, `aisland wheels …`, `aisland tunnel …`, `aisland doctor`, `aisland notebooks clean` and
`--help` run anywhere:

```text
$ aisland services
Error: No workspace here: /Users/you/Downloads is in no git repository and holds no project. Run aisland in your workspace or one of its projects, set AISLAND_WORKSPACE to it, or create one with `aisland workspace init <folder>`.
```

From a wheel, the git aliases `aisland setup` installs (`git pull-all`, …) name the scripts by
their place in the venv: after recreating the venv or installing a new aisland, run
`aisland setup` again. The editor file names the workspace's own folder
(`${workspaceFolder:acme}`, the `acme-bash` terminal profile) and takes the bash on `PATH` when
the template's is missing on the machine. aisland's own system tools (process-compose for
the services, Docker) are installed when a command first needs one ([System tools](#system-tools-aisland-workspace-provision)).

### What the projects declare (`aisland workspace show`)

A project tells aisland what it brings in its own `pyproject.toml` — nothing needs to be installed for aisland to
read it, and the project never imports aisland:

```toml
[tool.aisland.selection.framework]        # the project that asks the question defines the selection
question = "Which ML frameworks should this machine install?"
choices = ["torch", "keras"]              # each one an extra of this project; other projects add their own

[tool.aisland.service.notes]              # a service the project needs, run exactly as written
command = ["notes-server", "--port", "8123"]
port = 8123
ready = "/health"

[tool.aisland]
click-commands = ["app"]                  # scripts of [project.scripts] that are click commands: shell completion
mcp-servers = ["app-mcp"]                 # the script an MCP client starts: listed in the clients' files (mcp.md)

[project.entry-points."aisland.plugins"]  # code, for what a declaration cannot say
acme-db = "acme_plugin:Database"
```

`aisland workspace show` lists what every project of the workspace declares (`--json` for the same as one object):

```text
$ aisland workspace show
Declared by the projects:
  selection  framework  models      choices: torch, keras (models), torch (app)
  service    aim        models     port 43800
  plugin     acme-db    acme       acme_plugin:Database — not installed
```

A declaration aisland cannot use stops it with one line naming the file and the line of the table:

```text
Error: /path/to/app/pyproject.toml:8: app offers 'jax' for selection 'framework', but defines no extra of that name
```

### The projects in dependency order (`aisland workspace projects`)

`aisland workspace projects` prints the folder of each project with a checkout, every dependency before the projects
that need it — the order `aisland setup` installs them in, and the one a script that commits or releases them all
walks:

```text
$ aisland workspace projects
lib
models
app
```

`--json` prints `{"projects": [{"folder": …, "name": …}, …]}` in the same order, adding each project's distribution
name, which can differ from its folder. A script uses this command, never
an import of aisland's modules: those are no interface ([stability](stability.md)).

### System tools (`aisland workspace provision`)

A project declares the tools it needs from outside Python in its `pyproject.toml`; aisland has its own (the service
supervisor, Docker, Colima, `act`, SwiftBar, and Java for Jenkins):

```toml
[tool.aisland.sys-dependencies]
brew = ["node"]          # macOS, installed with Homebrew
userspace = ["node"]     # Linux, downloaded by aisland into its bin/ folder
```

```text
$ aisland workspace provision
  TOOL                           HOW   PROJECTS      INSTALLED
  act                            brew  aisland       yes
  node                           brew  viewer        no
  …
$ aisland workspace provision install      # install every one of them, aisland's own included
```

`aisland setup` installs only what the projects declare. aisland's own tool is installed when a command first needs
it — `aisland services start` the supervisor, `aisland docker start` Colima and Docker, `aisland swiftbar start`
SwiftBar, `aisland jenkins start` its WAR and Java — after the command asks; with no terminal to ask in, or on a "no",
it stops with the line that installs the tool and installs nothing. `aisland check` without `act` fails that gate with
the same line. On macOS `aisland workspace provision install` also installs the Java the Jenkins server runs on. A wrong declaration stops every command before
anything is installed, naming the file and the line:

```text
Error: /w/editor/pyproject.toml:4: sys-dependencies takes brew and userspace, not 'apt'
```

### A workspace without `.gitmodules`: a folder of projects

A folder whose subfolders are projects — plain folders, or each its own git clone — is a
workspace as it is: aisland reads it as if every subfolder holding a `pyproject.toml` were an
active submodule (hidden folders and folders without one are not projects):

```text
acme/                  ← the workspace (no .gitmodules, need not be a git repository)
├── alpha/             ← a project: pyproject.toml (here its own git clone)
├── beta/              ← a project, needing alpha
└── docs/              ← not a project: no pyproject.toml
```

```text
$ cd acme/beta && aisland wheels build beta
beta needs 1 workspace project that is not on PyPI. Its wheel is in beta/wheels (1 kB):
  alpha  0.1.0  main 3a126e4
```

The workspace git aliases ([Git](git.md)) work over the clones: `aisland setup` installs them into every clone, and the root when it is a repository. Each clone
merges and pushes its OWN branch — independent clones share none — and the root goes last; there
are no pointers to record:

```text
$ git pull-all            # from any clone
fetching 2 repositories…
alpha                  merged origin/main (1 commit)

$ git push-all
alpha                  main up to date
beta                   pushed main (1 commit)
```

`git pull-all` lists what needs you (edits in the way, `--autostash`, a detached clone, a
conflict) as it does for submodules, and `git push-all` pushes the root only when every clone
pushed. A root repository with no `origin` remote is neither pulled nor pushed. The others loop over the clones too, the root first for `status-all` and last otherwise:

```text
$ git status-all
alpha                  (@main)
 M f.txt
beta                   (@dev, 1 ahead)

$ git switch-all feature          # git merge-all <ref> reports the same way
alpha                  switched to feature
beta                   not switched: error: pathspec 'feature' did not match any file(s) known to git

$ git tag-all v1 "first release"  # every clone tagged first, then each tag pushed
```

`git safe "<message>"` runs the gates of the clone you are in with the workspace's `.venv` — mypy
from the workspace root against the clone's folder — then commits and pushes that clone.

What only a submodule can do is refused with the reason:

```text
$ aisland workspace configure source set alpha pypi
Error: 'alpha' is a folder of the workspace, not a submodule: a pypi source empties its folder, and nothing could check it out again. Keep it local.
```

A wheel is built from a project's last commit, so a project folder in no git repository is
refused (`alpha is in no git repository; …`); a mirror needs a submodule's `.gitmodules`
remote and is refused.

### A workspace with a root project

A workspace's shared files — `workspace.toml`, the rules agents read, a backlog — can live in a project of their own,
the **root project**. No root repository then records the projects: every project, the root project too, is a clone
holding its own repository on its own branch, and nothing records which commit of each goes with which. The folder
is no repository, or one that records nothing
([below](#a-root-repository-that-records-no-project-aisland-workspace-init)). The root project's `workspace.toml`
names it and lists every project, itself included:

```toml
# acme/workspace.toml, in the root project
[workspace]
format = 1
root = "acme"

[project."acme"]
url = "git@github.com:acme/acme.git"
branch = "main"

[project."models"]
url = "git@github.com:acme/models.git"
branch = "dev/main"
```

A new machine clones the root project into the workspace folder and runs setup there:

```bash
mkdir ~/work/acme && cd ~/work/acme
git clone -b main git@github.com:acme/acme.git acme
uv venv --seed .venv && .venv/bin/pip install aisland
.venv/bin/aisland setup
```

```text
  - linked workspace.toml to acme/workspace.toml, the root project's
==> Bringing the project folders in line with their activation...
  - clone models (dev/main)
```

```text
~/work/acme/                     ← no repository, no .gitmodules
├── acme/                        ← the root project
├── workspace.toml → acme/workspace.toml
├── AGENTS.md, CLAUDE.md         ← the rules: aisland's, then the root project's
├── TASKS.md → acme/TASKS.md     ← a file the root project's harness.toml places
├── models/                      ← a clone setup made
└── .venv
```

The file's first lines give a new machine these same steps. In a file naming a root project, the how-to clones the root
project from its row (its branch, url and folder), makes the venv, then runs `aisland setup`, in place of
`aisland workspace init`. `init --from` refuses such a file before it writes anything, since it would build a root
repository of submodules from it:

```text
$ aisland workspace init ~/work/acme --from acme/workspace.toml
Error: acme/workspace.toml:4: the file names a root project (acme), and init would make a root repository of submodules instead. In the folder for the workspace, clone it and run setup, as the file's first lines say:
  git clone -b main git@github.com:acme/acme.git acme
  .venv/bin/aisland setup
```

What setup does in such a workspace:

- **`workspace.toml` is a link to the root project's.** Every change setup or `aisland workspace configure … set` makes
  to it lands in the root project, to commit there. A `workspace.toml` of the folder's own, or a link to another
  file, is refused.
- **The file wins over the clones.** Each active project the folder lacks is cloned beside the root project on its
  branch, and each clone's `origin` follows the url its row gives: a url changed on another machine reaches this one,
  and a clone's old origin is never written back into the file.
- **The root project's rules and files arrive as a harness set** ([harness](harness.md)): without `[harness] sets`,
  the sets are aisland's and then the root project's. Its `AGENTS.md` is its rules, and its `harness.toml` places other
  files at the root, always as links, so an edit made at the root is an edit of the root project:

  ```toml
  # acme/harness.toml
  format = 1
  rules = "AGENTS.md"

  [files]
  "TASKS.md" = "TASKS.md"
  ```

- **This machine's choices** (`--machine-only`, the optional projects, the editor's theme) live in the root project's
  `.git/config`, never committed.
- **The root project is never installed**, whatever it holds; `aisland workspace projects` lists it last.

A project switched off on this machine (`aisland workspace configure active set models false --machine-only`), or
taking its release (`source set models pypi`), keeps its clone — its repository lives nowhere else — and is only
left out of the installs. `git pull-all` and `git push-all` treat the root project as one more clone, and record
nothing. `aisland workspace track` is refused there: nothing records commits.

#### A root repository that records no project (`aisland workspace init`)

git's workspace aliases are a repository's own, and an editor offers a session a worktree only in a repository. For
both, make the folder a repository that records nothing:

```bash
cd ~/work/acme && aisland workspace init .
```

```text
==> Set up the root repository of workspace acme in /Users/you/work/acme
    .git/                     git init: a root repository that records no project
    .git/info/exclude         /*: every file ignored, so nothing is ever staged
    git aliases               status-all, pull-all, … over every clone, the root project's included
Next:
    cd /Users/you/work/acme
    .venv/bin/aisland setup    # it also writes the hooks that give a session a worktree of the workspace
```

There is no `.gitmodules` and nothing is staged, so it is still a workspace with a root project: `git status-all` and
`git pull-all` at the root walk every clone, the root project's included, and skip the root, which has no origin. A
project still joins the workspace as a row of the root project's `workspace.toml`; `--add`, `--from`, `--local` and
`--rewrite`, which would put submodules or files beside the root project, are refused there. A session started at the
root works in a worktree of the whole workspace ([worktrees](worktrees.md)).

A root project beside a `.gitmodules` is a workspace of submodules still to convert, as below; setup says so, with
both ways on — `aisland workspace convert`, or taking `.gitmodules` (and the submodules it staged) away.

#### From a workspace of submodules (`aisland workspace convert`)

Put the workspace's shared files into a root project — its `workspace.toml` naming it as `root`, its rows the
projects —, push it, clone it into the workspace folder, then:

```bash
aisland workspace convert && aisland setup
```

```text
==> Converted /Users/you/work/acme: a folder of clones around its root project
  - models: a clone now, its repository moved from .git/modules/models into models/.git
  - this machine's settings: 3 copied into acme/.git/config
  - tools: off on this machine; its repository is kept in …/backups/.workspace-root/20250101-120000/files/.git/modules/tools
  - the old root repository and the 6 files it tracked: moved into …/backups/.workspace-root/20250101-120000/files
Next: aisland setup
```

Each project's repository moves from `.git/modules` into its folder — its commits, branches, stashes, uncommitted
edits and worktrees as they were. This machine's `aisland.*` settings are copied into the root project's
`.git/config`. The old root repository and the files it tracks move into aisland's backup store, never deleted,
with the repositories of the projects that are off on this machine; what it does not track (`.env`, `.venv`) stays.
Nothing moves while the root holds work no remote has (a change no commit holds, a commit its upstream lacks), has
worktrees of its own, or holds no root project yet:

```text
Error: not converted: the root repository holds work no remote has (TASKS.md has changes no commit holds). Push it, or carry it into the root project, first.
```

Convert each machine the same way, before or after its root pulled the commit that drops the submodules: the
repositories are found in `.git/modules` either way. A second run says `nothing to convert: no root repository records
the workspace's projects`.

## Optional projects & the generated `uv.toml`

A project whose table in `workspace.toml` has an `active` key is **optional**, and the value is its default; a project
without the key is always part of the workspace:

```toml
[project."tools"]
url = "https://bitbucket.example.com/scm/team/tools.git"
active = false          # optional, off unless a machine switches it on
```

`aisland workspace init --from` clones only the projects without `active`. `aisland setup` then **asks** about each
optional project this machine has not answered — `Activate 'tools'? (clone + install) [y/N]`, the default the
committed value — even under `-y` (a machine consciously opts into a private project), and keeps the answer in
`.git/config` (`aisland.active.<project>.active`), never in a committed file. It then brings the folders in line: an
active project is checked out (added from its `url` and `branch` when the workspace does not have it yet), an
inactive one emptied — never with `-f`, so a folder with uncommitted work is left and named, and so is one holding
git-ignored files a deinit would delete (`aisland clean <project>` moves them into a backup first). Setup also writes what
git reads: `.gitmodules` `active = false` for a project that is off by default, and this machine's
`submodule.<name>.active`.

```bash
aisland workspace configure active                                   # the optional projects, and this machine's choices
aisland workspace configure active set tools true --machine-only     # switch it on here (checks it out now)
aisland workspace configure active set app false              # make it optional, off by default (committed)
aisland workspace configure active unset app                  # always part of the workspace again
```

```text
$ aisland workspace configure active
  PROJECT  COMMITTED  THIS MACHINE  FOLDER
  tools    false      true          checked out
```

From the activated set, setup **generates `uv.toml` in the workspace folder**: a base that drops the GUI
`opencv-python` build (uv's `override-dependencies` with a marker that is never true) and pins headless opencv to one
range every project shares, merged with each *activated* project's own `uv.toml` (union of `extra-index-url`, etc.). Every setting a project's
file holds reaches it as written — an `[[index]]` table, a `[pip]` table, a path with a backslash, a marker with a
quote — and the merged file is read back as TOML before it is written: a project's setting never breaks the file every
install in the workspace reads.
`lightning` is dropped the same way, but only in a workspace where a project names `pytorch-lightning` (the two
conflict). The opencv lines are in every workspace's file, whatever its projects: `import cv2` is the headless build, so a
window (`cv2.imshow`) does not open. Both builds install the same `cv2/` files with different native libraries, and
a venv holding both breaks `import cv2`; `aisland doctor`'s `opencv` check names that state and its fix.
The file is **gitignored and regenerated** on every setup, so a private index (a company package index named in
`tools/uv.toml`) lands in it **only on a machine that activates that project** — a machine that skips it never tries
to contact the unreachable index.

Each activated project's `wheels/` folder (one `aisland wheels build` wrote, with its `wheels.yaml`) joins it as a
`find-links` path, relative to the file:

```toml
find-links = ["bridge/wheels"]
```

Every `uv pip install` run in the workspace — setup's, `aisland workspace configure … set`'s, your own — then finds
the wheels of what PyPI lacks without a separate step, and takes the folder's wheel over PyPI's of the same version.
A project checked out in the workspace still installs from its checkout.
