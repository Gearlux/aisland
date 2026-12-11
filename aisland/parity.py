"""Whether a project's Rust port and the Python it follows still say the same.

A project that keeps a Rust crate beside its Python package (``<project>/rust/``) names, in a LEDGER it writes by
hand, which Rust files follow which Python modules or names::

    # <project>/rust/parity.toml
    watch = ["models.ops"]                      # packages whose every file is some pair's, or python_only

    [[pair]]
    rust = "models/src/scale.rs"                # under rust/; one path or a list
    python = ["models.ops.scale:Scale"]         # a module, or <module>:<name>
    differs = ["the Rust op names its parameters with set_param"]   # accepted differences, in words

    [python_only]
    "models.ops.plot" = "draws with matplotlib; never ported"

:func:`accept` writes what both sides of each pair look like into the LOCK beside it, ``parity.lock.json``, with the
commit it was written at — the moment a person says "these two agree". :func:`check` compares the present with the
lock and says, per pair, HOW it moved:

* the Python SURFACE — a signature, a default, a decorator, a base class, a class attribute, a public name added or
  gone — named change by change (:func:`surface_of`);
* the Python CODE — a body — named by the commits that touched its file since the sync;
* the Rust file.

A comment, a docstring, formatting and a private name's signature change no surface; a comment and a docstring change
no code either. Nothing is imported: the Python side is read as text (``ast``), so a project needs no environment to
be checked, and the Rust side only as bytes — which side is RIGHT stays a person's call, and the lock records it.
"""

import ast
import hashlib
import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Literal, Optional, Sequence, Set, Tuple, TypedDict, Union

from aisland import atomic, gitcmd
from aisland.errors import AislandError

#: A project's ledger and its lock, in the project's ``rust/`` folder.
LEDGER = "parity.toml"
LOCK = "parity.lock.json"
RUST_FOLDER = "rust"

#: How a pair stands, the gravest first: a Python name the ledger names is gone; its surface changed; only its code
#: did; only the Rust file did; nothing did; or the pair was never accepted.
Status = Literal["python gone", "python surface changed", "python code changed", "rust changed", "same", "not synced"]
#: How many re-exports (``from x import Name``) a name is followed through before it counts as not found.
_HOPS = 5
_Def = Union[ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef]


class ParityError(AislandError, ValueError):
    """A ledger that is not there or cannot be used, or a file it names that is not there."""


class TargetLock(TypedDict):
    """One Python target as the lock keeps it: its file under the project, its surface and its code's digest."""

    file: str
    code: str
    surface: Dict[str, str]


class PairLock(TypedDict):
    """One pair as the lock keeps it: the commit it was accepted at and both sides."""

    commit: str
    python: Dict[str, TargetLock]
    rust: Dict[str, str]


class PairSummary(TypedDict):
    rust: List[str]
    python: List[str]
    status: Status
    surface: List[str]
    commits: List[str]
    rust_changed: List[str]
    differs: List[str]


class ProjectSummary(TypedDict):
    """One project's report as ``--json`` prints it."""

    project: str
    folder: str
    drifted: bool
    pairs: List[PairSummary]
    unledgered: List[str]


@dataclass(frozen=True)
class Pair:
    """One entry of the ledger."""

    rust: List[str]
    python: List[str]
    differs: List[str]

    @property
    def key(self) -> str:
        return ", ".join(self.rust)


@dataclass(frozen=True)
class Ledger:
    """A project's ledger, read."""

    folder: Path
    pairs: List[Pair]
    watch: List[str]
    python_only: Dict[str, str]

    @property
    def rust_dir(self) -> Path:
        return self.folder / RUST_FOLDER


@dataclass
class PairReport:
    """How one pair stands: ``surface`` the changes of the Python surface (``+`` added, ``-`` gone, ``~`` changed),
    ``commits`` what touched the Python files since the sync, ``rust_changed`` the Rust files that changed."""

    rust: List[str]
    python: List[str]
    status: Status
    differs: List[str] = field(default_factory=list)
    surface: List[str] = field(default_factory=list)
    commits: List[str] = field(default_factory=list)
    rust_changed: List[str] = field(default_factory=list)


@dataclass
class ProjectReport:
    """A project's pairs, and the files of its watched packages that the ledger names nowhere."""

    folder: Path
    pairs: List[PairReport]
    unledgered: List[str]

    @property
    def project(self) -> str:
        return self.folder.name

    @property
    def drifted(self) -> bool:
        return bool(self.unledgered) or any(pair.status != "same" for pair in self.pairs)


# ----------------------------------------------------------------------------------------------------------------
# the ledger
# ----------------------------------------------------------------------------------------------------------------
def has_ledger(folder: Path) -> bool:
    return (folder / RUST_FOLDER / LEDGER).is_file()


def _texts(value: object, where: str) -> List[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and value and all(isinstance(item, str) for item in value):
        return [str(item) for item in value]
    raise ParityError(f"{where} must be a text or a list of texts")


def read_ledger(folder: Path) -> Ledger:
    """``folder``'s ledger; refused in words when it is not there, is no TOML or names a Rust file that is not there."""
    path = folder / RUST_FOLDER / LEDGER
    if not path.is_file():
        raise ParityError(f"{folder} has no {RUST_FOLDER}/{LEDGER}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise ParityError(f"{path}: {error}") from error
    pairs: List[Pair] = []
    for number, entry in enumerate(data.get("pair", []), start=1):
        where = f"{path}: pair {number}"
        if not isinstance(entry, dict) or "rust" not in entry or "python" not in entry:
            raise ParityError(f"{where} needs `rust` and `python`")
        pair = Pair(
            rust=_texts(entry["rust"], f"{where}: rust"),
            python=_texts(entry["python"], f"{where}: python"),
            differs=_texts(entry["differs"], f"{where}: differs") if "differs" in entry else [],
        )
        for rust in pair.rust:
            if not (folder / RUST_FOLDER / rust).is_file():
                raise ParityError(f"{where} names {rust}, which is not in {folder / RUST_FOLDER}")
        pairs.append(pair)
    only = data.get("python_only", {})
    if not isinstance(only, dict):
        raise ParityError(f"{path}: python_only must be a table of <module> = <why>")
    watch = _texts(data["watch"], f"{path}: watch") if data.get("watch") else []
    return Ledger(folder=folder, pairs=pairs, watch=watch, python_only={str(k): str(v) for k, v in only.items()})


# ----------------------------------------------------------------------------------------------------------------
# the Python side, read as text
# ----------------------------------------------------------------------------------------------------------------
def module_file(folder: Path, module: str) -> Optional[Path]:
    """The file of the dotted ``module`` under ``folder``: ``a/b.py``, else the package's ``a/b/__init__.py``."""
    base = folder.joinpath(*module.split("."))
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _parsed(path: Path) -> ast.Module:
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError) as error:
        raise ParityError(f"{path} cannot be read as Python: {error}") from error


def _find(folder: Path, module: str, name: str, hops: int = _HOPS) -> Optional[Tuple[Path, _Def]]:
    """Where ``name`` of ``module`` is WRITTEN: followed through ``from x import name`` to its ``def`` or ``class``."""
    path = module_file(folder, module)
    if path is None or hops < 0:
        return None
    tree = _parsed(path)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name:
            return path, node
    for node in tree.body:
        if not isinstance(node, ast.ImportFrom):
            continue
        for alias in node.names:
            if (alias.asname or alias.name) != name:
                continue
            origin = node.module or ""
            if node.level:  # relative: from the package this file is in
                package = module.split(".") if path.name == "__init__.py" else module.split(".")[:-1]
                package = package[: len(package) - (node.level - 1)]
                origin = ".".join([*package, origin] if origin else package)
            return _find(folder, origin, alias.name, hops - 1)
    return None


def _without_docstrings(node: ast.AST) -> ast.AST:
    for inner in ast.walk(node):
        body = getattr(inner, "body", None)
        if not isinstance(inner, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) or not body:
            continue
        first = body[0]
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
            inner.body = body[1:] or [ast.Pass()]
    return node


def _digest(node: ast.AST) -> str:
    """A digest of the code of ``node``: its syntax tree without docstrings — no comment, no layout."""
    return hashlib.sha256(ast.dump(_without_docstrings(node)).encode()).hexdigest()[:16]


def _public(name: str) -> bool:
    return not name.startswith("_") or (name.startswith("__") and name.endswith("__"))


def _signature(node: Union[ast.FunctionDef, ast.AsyncFunctionDef]) -> str:
    returns = f" -> {ast.unparse(node.returns)}" if node.returns is not None else ""
    return f"({ast.unparse(node.args)}){returns}"


def _decorated(node: _Def, text: str) -> str:
    return " ".join([*(f"@{ast.unparse(decorator)}" for decorator in node.decorator_list), text])


def surface_of(node: _Def, spelled: str) -> Dict[str, str]:
    """What a caller — or a port — of ``node`` sees, a line per name under ``spelled``: a function's signature and
    decorators; a class's decorators and bases, then each public method's signature and each class attribute."""
    if not isinstance(node, ast.ClassDef):
        return {spelled: _decorated(node, _signature(node))}
    bases = ", ".join(ast.unparse(base) for base in [*node.bases, *node.keywords])
    found = {spelled: _decorated(node, f"class {node.name}({bases})" if bases else f"class {node.name}")}
    for inner in node.body:
        if isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef)) and _public(inner.name):
            found[f"{spelled}.{inner.name}"] = _decorated(inner, _signature(inner))
        elif isinstance(inner, ast.AnnAssign) and isinstance(inner.target, ast.Name) and _public(inner.target.id):
            value = f" = {ast.unparse(inner.value)}" if inner.value is not None else ""
            found[f"{spelled}.{inner.target.id}"] = f": {ast.unparse(inner.annotation)}{value}"
        elif isinstance(inner, ast.Assign):
            for target in inner.targets:
                if isinstance(target, ast.Name) and _public(target.id):
                    found[f"{spelled}.{target.id}"] = f"= {ast.unparse(inner.value)}"
    return found


def read_target(folder: Path, target: str) -> Optional[TargetLock]:
    """A ledger's Python ``target`` as it is now — ``<module>`` (every public function and class it defines) or
    ``<module>:<name>`` — or ``None`` when it is not there."""
    module, _, name = target.partition(":")
    if name:
        found = _find(folder, module, name)
        if found is None:
            return None
        path, node = found
        surface = surface_of(node, target)
        return {"file": path.relative_to(folder).as_posix(), "code": _digest(node), "surface": surface}
    path_of_module = module_file(folder, module)
    if path_of_module is None:
        return None
    tree = _parsed(path_of_module)
    whole: Dict[str, str] = {}
    for one in tree.body:
        if isinstance(one, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and _public(one.name):
            whole.update(surface_of(one, f"{module}:{one.name}"))
    return {"file": path_of_module.relative_to(folder).as_posix(), "code": _digest(tree), "surface": whole}


# ----------------------------------------------------------------------------------------------------------------
# the lock
# ----------------------------------------------------------------------------------------------------------------
def _rust_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def read_lock(folder: Path) -> Dict[str, PairLock]:
    path = folder / RUST_FOLDER / LOCK
    if not path.is_file():
        return {}
    try:
        pairs: Dict[str, PairLock] = json.loads(path.read_text(encoding="utf-8"))["pairs"]
    except (ValueError, KeyError, TypeError) as error:
        raise ParityError(f"{path} cannot be read ({error}); accept the pairs again to write it anew") from error
    return pairs


def accept(folder: Path, rust: Optional[Sequence[str]] = None) -> int:
    """Record that the pairs of ``folder`` agree as they stand — every pair, or those naming a Rust file of ``rust``
    — and answer how many were recorded. A Python target that is not there is refused, nothing written."""
    ledger = read_ledger(folder)
    chosen = ledger.pairs
    if rust:
        for name in rust:
            if not any(name in pair.rust for pair in ledger.pairs):
                raise ParityError(f"no pair of {folder / RUST_FOLDER / LEDGER} names {name}")
        chosen = [pair for pair in ledger.pairs if set(rust) & set(pair.rust)]
    commit = gitcmd.read(folder, "rev-parse", "HEAD") or ""
    lock = read_lock(folder)
    for pair in chosen:
        python: Dict[str, TargetLock] = {}
        for target in pair.python:
            now = read_target(folder, target)
            if now is None:
                raise ParityError(f"{folder.name}: {target} (of {pair.key}) is not in {folder}")
            python[target] = now
        rust_now = {name: _rust_digest(ledger.rust_dir / name) for name in pair.rust}
        lock[pair.key] = {"commit": commit, "python": python, "rust": rust_now}
    kept = {pair.key: lock[pair.key] for pair in ledger.pairs if pair.key in lock}  # a pair taken out goes
    text = json.dumps({"pairs": kept}, indent=2, sort_keys=True) + "\n"
    atomic.write_text(folder / RUST_FOLDER / LOCK, text)
    return len(chosen)


# ----------------------------------------------------------------------------------------------------------------
# the check
# ----------------------------------------------------------------------------------------------------------------
def _since(folder: Path, commit: str, files: Sequence[str]) -> List[str]:
    """What touched ``files`` since ``commit``: a line per commit, the newest first, then each file holding a change
    not committed yet. Outside git, or for a commit git no longer has, nothing."""
    lines: List[str] = []
    if commit:
        logged = gitcmd.read(folder, "log", "--format=%h %s", f"{commit}..HEAD", "--", *files)
        lines += logged.splitlines() if logged else []
    for name in files:
        if gitcmd.read(folder, "status", "--porcelain", "--", name):
            lines.append(f"(not committed) {name}")
    return lines


def _check_pair(ledger: Ledger, pair: Pair, kept: Optional[PairLock]) -> PairReport:
    report = PairReport(rust=pair.rust, python=pair.python, status="same", differs=pair.differs)
    if kept is None or set(kept["python"]) != set(pair.python) or set(kept["rust"]) != set(pair.rust):
        report.status = "not synced"
        return report
    gone = code = False
    files: List[str] = []
    for target in pair.python:
        was = kept["python"][target]
        now = read_target(ledger.folder, target)
        if now is None:
            gone = True
            report.surface.append(f"- {target}")
            files.append(was["file"])
            continue
        before, after = was["surface"], now["surface"]
        for name in sorted(set(before) | set(after)):
            if name not in before:
                report.surface.append(f"+ {name}: {after[name]}")
            elif name not in after:
                report.surface.append(f"- {name}")
            elif before[name] != after[name]:
                report.surface.append(f"~ {name}: {before[name]} -> {after[name]}")
        if now["code"] != was["code"] or now["file"] != was["file"]:
            code = True
            files += [was["file"], now["file"]]
    report.rust_changed = [name for name in pair.rust if _rust_digest(ledger.rust_dir / name) != kept["rust"][name]]
    if gone:
        report.status = "python gone"
    elif report.surface:
        report.status = "python surface changed"
    elif code:
        report.status = "python code changed"
    elif report.rust_changed:
        report.status = "rust changed"
    if gone or code or report.surface:
        report.commits = _since(ledger.folder, kept["commit"], list(dict.fromkeys(files)))
    return report


def _defines(path: Path) -> bool:
    """Whether a Python file defines a function or a class of its own (a package file that only re-exports does not)."""
    return any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for node in _parsed(path).body)


def _unledgered(ledger: Ledger) -> List[str]:
    """The files of the watched packages that no pair's target is written in and ``python_only`` does not name."""
    named: Set[Path] = set()
    for pair in ledger.pairs:
        for target in pair.python:
            module, _, name = target.partition(":")
            found = _find(ledger.folder, module, name) if name else None
            path = found[0] if found else module_file(ledger.folder, module)
            if path is not None:
                named.add(path)
    apart: List[Path] = []
    for module in ledger.python_only:
        path = module_file(ledger.folder, module)
        if path is not None:
            apart.append(path.parent if path.name == "__init__.py" else path)
    missing: List[str] = []
    for package in ledger.watch:
        root = module_file(ledger.folder, package)
        if root is None:
            raise ParityError(f"{ledger.folder / RUST_FOLDER / LEDGER}: watch names {package}, which is not there")
        files = sorted(root.parent.rglob("*.py")) if root.name == "__init__.py" else [root]
        for path in files:
            if path in named or any(path == one or one in path.parents for one in apart):
                continue
            if path.name == "__init__.py" and not _defines(path):
                continue
            missing.append(path.relative_to(ledger.folder).as_posix())
    return sorted(set(missing))


def check(folder: Path) -> ProjectReport:
    """How every pair of ``folder``'s ledger stands against its lock. Reads only."""
    ledger = read_ledger(folder)
    lock = read_lock(folder)
    pairs = [_check_pair(ledger, pair, lock.get(pair.key)) for pair in ledger.pairs]
    return ProjectReport(folder=folder, pairs=pairs, unledgered=_unledgered(ledger))


# ----------------------------------------------------------------------------------------------------------------
# what is printed
# ----------------------------------------------------------------------------------------------------------------
def summary(report: ProjectReport) -> ProjectSummary:
    """The report as one JSON object."""
    return {
        "project": report.project,
        "folder": str(report.folder),
        "drifted": report.drifted,
        "pairs": [
            {
                "rust": pair.rust,
                "python": pair.python,
                "status": pair.status,
                "surface": pair.surface,
                "commits": pair.commits,
                "rust_changed": pair.rust_changed,
                "differs": pair.differs,
            }
            for pair in report.pairs
        ],
        "unledgered": report.unledgered,
    }


def count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def lines(report: ProjectReport, every: bool = False) -> List[str]:
    """The report as text: one line for the project, then each pair that moved with what moved under it (``every``:
    the pairs that are the same too), then the files the ledger does not name."""
    moved = [pair for pair in report.pairs if pair.status != "same"]
    total = len(report.pairs)
    head = f"{len(moved)} of {count(total, 'pair')} drifted" if moved else f"{count(total, 'pair')} the same"
    if report.unledgered:
        head += f", {count(len(report.unledgered), 'file')} not in the ledger"
    said = [f"{report.project}: {head}"]
    for pair in report.pairs if every else moved:
        said.append(f"  {pair.status}  {', '.join(pair.rust)}  <-  {', '.join(pair.python)}")
        said += [f"      {line}" for line in pair.surface]
        said += [f"      rust changed: {name}" for name in pair.rust_changed if pair.status != "rust changed"]
        said += [f"      since the sync: {line}" for line in pair.commits]
        said += [f"      accepted difference: {line}" for line in pair.differs]
    said += [f"  not in the ledger  {name}" for name in report.unledgered]
    return said


def projects_under(folder: Path) -> List[Path]:
    """``folder`` when it has a ledger, else the folders directly in it that have one, by name."""
    if has_ledger(folder):
        return [folder]
    return sorted(child for child in folder.iterdir() if child.is_dir() and has_ledger(child))


__all__ = [
    "LEDGER",
    "LOCK",
    "Ledger",
    "Pair",
    "PairReport",
    "ParityError",
    "ProjectReport",
    "Status",
    "accept",
    "check",
    "has_ledger",
    "lines",
    "module_file",
    "projects_under",
    "read_ledger",
    "read_lock",
    "read_target",
    "summary",
    "surface_of",
]
