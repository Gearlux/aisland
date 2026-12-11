# A Rust port and the Python it follows

A project that keeps a Rust crate beside its Python package changes on two sides. `aisland parity` says where the two
have moved apart since a person last said they agree: which Python signature, default, decorator or public name
changed, which commits changed a body, which Rust file changed. It reads source files only — nothing is imported,
nothing is compiled — so it runs on a project that is not installed.

## The ledger

A project names its pairs by hand in `rust/parity.toml`:

```toml
watch = ["models.ops"]                      # every file of these packages belongs to a pair or to python_only

[[pair]]
rust = "models/src/scale.rs"                # under rust/; one path or a list
python = ["models.ops.scale:Scale"]         # a module, or <module>:<name>
differs = ["the Rust op takes its parameters through set_param"]

[[pair]]
rust = "models/src/crc.rs"
python = ["models.crc"]

[python_only]
"models.ops.plot" = "draws with matplotlib; not ported"
```

- `python` names a whole module (every public function and class it defines) or one name of it. A name a package
  re-exports is read where it is written.
- `differs` lists the differences that are meant, in words. They are printed with the pair whenever it drifts.
- `watch` is optional. A Python file of a watched package that no pair names and `python_only` does not list is
  reported as `not in the ledger`: new Python code nobody decided about.

## Accepting

```bash
aisland parity models --accept                               # every pair of models
aisland parity models --accept --pair models/src/scale.rs    # one pair
```

`--accept` writes `rust/parity.lock.json`: per pair the commit, the Python surface and a digest of its code, and a
digest of each Rust file. Commit it with the change that brought the two sides together. Accepting is a person's
statement that the pair agrees; the command does not judge which side is right.

## Checking

```bash
aisland parity                # this project, or every project in this folder that has a ledger
# models: 2 of 9 pairs drifted, 1 file not in the ledger
#   python surface changed  models/src/scale.rs  <-  models.ops.scale:Scale
#       ~ models.ops.scale:Scale.__init__: (self, factor: float=2.0) -> None -> (self, factor: float=3.0) -> None
#       + models.ops.scale:Scale.keep: (self, record)
#       since the sync: 3f2a91c scale by three
#       accepted difference: the Rust op takes its parameters through set_param
#   rust changed  models/src/crc.rs  <-  models.crc
#   not in the ledger  models/ops/fresh.py
```

| a pair is | when |
|---|---|
| `same` | neither side changed since it was accepted |
| `python surface changed` | a signature, default, decorator, base class, class attribute or public name was added (`+`), removed (`-`) or changed (`~`) |
| `python code changed` | only a body changed; the commits that touched its file since are listed |
| `rust changed` | only the Rust file changed |
| `python gone` | a module or name the ledger names is no longer there |
| `not synced` | the pair is new in the ledger, or its files changed there, and was not accepted yet |

A comment, a docstring and formatting change nothing; a private name's signature is code, not surface. Under a pair
whose Python side changed, `rust changed:` says the Rust file changed too.

`--all` lists the pairs that are the same as well, `--json` prints one list with a report per project, and
`--strict` exits 1 when anything drifted — the form for a CI step or a commit hook.
