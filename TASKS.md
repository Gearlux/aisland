# aisland — backlog

Open work for this project. Completed items are not archived here — git history is the record.

- [ ] **`aisland clean` does not sweep the tunnel's state** @low @maintenance — the VS Code CLI binary, the log and
  the account live in `~/.aisland/tunnel` (`tunnel/state.py`), outside the workspace state `clean.py` walks. Done:
  `clean` (or an `aisland tunnel` verb) moves or removes that folder, or `docs/tunnel.md` names the manual `rm` after
  `aisland tunnel stop`.
- [ ] **`aisland backups` has no scheduled sweep** @low @infrastructure — retention is applied only by `aisland clean`
  and `aisland backups prune` (`backups.prune_store`), which someone has to run. Done: a launchd/systemd timer, or a
  hook in what runs `aisland doctor` on the machine, calls the prune.
- [ ] **`aisland workspace configure source` for a project on a private INDEX** @low @infrastructure — the `pypi` kind
  (`workspace/sources.py`, `setup/source_commands.py`) assumes the public index; a private index reaches uv only
  through the generated root `uv.toml`. Done: a `pypi` source entry carries or resolves its index. (A private
  repository is covered by `github`.)
- [ ] **Transitive workspace dependencies of a `pypi`-sourced project are not checked** @low @infrastructure — a
  published project that depends on an unpublished workspace package fails at install time. Done:
  `aisland workspace configure source set <project> pypi` refuses it before the deinit (`setup/source_commands.py`).
- [ ] **The `tracker` selection has no "local only" preset** @low @feature — choosing the self-hostable set means
  spelling every name in `aisland workspace configure tracker set …`. Done: one named preset `set` accepts
  (`workspace/selection.py`), shown on `docs/selections.md`.
- [ ] **The `docker-creds` doctor check ignores per-registry `credHelpers`** @low @maintenance —
  `doctor.check_docker_credsstore` reads only the top-level `credsStore`; a `credHelpers` entry naming a missing helper
  fails pulls from that registry the same way. Done: the check walks the map too, with a test in
  `tests/test_doctor.py`.
- [ ] **Guard `tensorflow-metal` the way `opencv-python` is guarded** @low @maintenance — `tensorflow-metal` 1.2.0
  breaks `import tensorflow` beside TensorFlow 2.21 (its `libmetal_plugin.dylib` needs a library TF 2.21 ships under
  another install name). Done: a never-true marker for it in `setup.uv_config._ROOT_UV_BASE`, and a check in
  `doctor.CHECKS` that finds `site-packages/tensorflow-plugins/libmetal_plugin.dylib` beside a TF newer than 2.18 and
  prints the one-command fix. `jax-metal` needs no guard.
- [ ] **The push `Jenkinsfile` has no stage time limit** @low @infrastructure — `templates/ci/Jenkinsfile.jinja` does
  not use the `limited` helper `Jenkinsfile.local.jinja` uses. Done: its long stages run inside `limited` with limits
  measured on the Jenkins that runs it, `TestALongStageHasATimeLimit::test_the_push_jenkinsfile_carries_no_limit` is
  dropped, and `ci.yml`'s limits (`RUNNER_LIMIT_FACTOR`) are checked against real GitHub run durations.
- [ ] **No runnable example for the docs pages that change a workspace** @low @docs — `examples/` covers `tunnel`,
  `workspace init`, `doctor`, `completion` and `notebooks`; workspace setup, sources, selections, git, clean, wheels,
  services, CI, tests, editor, mcp and harness have none, because from a checkout aisland works on the workspace it is
  checked out in. Done: those examples run aisland from a wheel in a throwaway venv inside a throwaway workspace (the
  release smoke test's shape); services, CI and the tunnel also need Docker, Jenkins or a remote machine.
