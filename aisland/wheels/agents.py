"""What a wheel tells a coding agent about the package it installs: an agent skill inside the package.

An agent working where only the wheel is installed has the code and nothing that says how to use it: the README and the
``docs/`` pages stay in the checkout. :func:`add_agent_files` puts them into a built wheel as a skill, at
``<package>/.agents/skills/<distribution>/``:

* ``SKILL.md`` — generated: what the package is, its import name, commands, extras and shipped files, and an index of
  the pages below with their titles and sections, so an agent opens the one it needs;
* ``README.md`` and the ``docs/`` pages it links — the project's own pages, a link to one of them on the project's GitHub page made a
  link to the file beside it.

A project's own skills (``.claude/skills/<name>/``) go in beside it, as they are; one named after the distribution
replaces the generated one. Left out: ``AGENTS.md`` and ``docs/architecture.md`` with its records, which are for
changing the project's source and cite tests and files no wheel holds.

For a target not on GitHub each page is scrubbed as the METADATA is (:func:`aisland.wheels.scrub.scrub_markdown`).
``aisland wheels build`` adds it to every wheel it builds (:func:`add_agent_files`), a project's release workflow to the
one it uploads (:func:`add_to_wheel`). What is added is a function of the sources and the wheel, so an unchanged project still rebuilds byte for byte.
``install.py`` places the skills where agents read them (:mod:`aisland.wheels.install`).
"""

from __future__ import annotations

import configparser
import json
import os
import re
import zipfile
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Sequence, Tuple

from packaging.utils import canonicalize_name

from aisland import pyproject as pyproject_toml
from aisland.errors import AislandError
from aisland.wheels.install import SKILLS_IN_PACKAGE
from aisland.wheels.projects import WorkspaceProject
from aisland.wheels.scrub import rewrite_wheel, scrub_markdown

SKILL_FILE = "SKILL.md"

#: Where a project keeps the skills it wrote itself.
PROJECT_SKILLS = ".claude/skills"

#: The pages about the project's source, not its use.
_NOT_FOR_USE = ("architecture.md",)

#: The longest description a skill may have (the agent skills format).
_DESCRIPTION_LIMIT = 1024


def package_folder(names: Sequence[str], distribution: str) -> Optional[str]:
    """The folder of the wheel's package: the shallowest one with an ``__init__.py`` — ``lib``, or ``family/part`` for
    a wheel that ships inside another package. Of several, the one named after the distribution, else the first by
    name. None for a wheel of plain modules."""
    folders = [PurePosixPath(name).parent for name in names if PurePosixPath(name).name == "__init__.py"]
    if not folders:
        return None
    own = canonicalize_name(distribution).replace("-", "_")
    return min(folders, key=lambda f: (len(f.parts), f.name != own, f.as_posix())).as_posix()


def _outline(text: str) -> Tuple[Optional[str], List[str]]:
    """A Markdown page's title (its first ``#`` heading) and its ``##`` sections, code blocks left out."""
    title: Optional[str] = None
    sections: List[str] = []
    fence = ""
    for line in text.splitlines():
        mark = re.match(r"\s*(```+|~~~+)", line)
        if mark:
            if not fence:
                fence = mark[1]
            elif mark[1].startswith(fence):
                fence = ""
            continue
        heading = None if fence else re.match(r"(#{1,2})\s+(.+?)\s*#*$", line)
        if heading and heading[1] == "#":
            title = title or heading[2]
        elif heading:
            sections.append(heading[2])
    return title, sections


def _local_links(text: str, page: str, project: str, pages: Sequence[str]) -> str:
    """``text`` (the page at ``page``) with each link to one of ``pages`` on the project's GitHub page — absolute in a
    README, since a package index resolves no relative link — made relative to it."""
    start = os.path.dirname(page) or "."

    def local(match: "re.Match[str]") -> str:
        return os.path.relpath(match[1], start) if match[1] in pages else match[0]

    url = rf"https://github\.com/[^/\s()]+/{re.escape(project)}/blob/(?:dev/)?[^/\s()]+/([^\s()#\"'<>]+)"
    return re.sub(url, local, text)


def _commands(archive: zipfile.ZipFile) -> List[str]:
    """The console scripts the wheel installs."""
    found = [name for name in archive.namelist() if re.fullmatch(r"[^/]+\.dist-info/entry_points\.txt", name)]
    if not found:
        return []
    parser = configparser.ConfigParser(delimiters=("=",), interpolation=None)
    parser.read_string(archive.read(found[0]).decode("utf-8"))
    return sorted(parser["console_scripts"]) if parser.has_section("console_scripts") else []


def _shared_folders(names: Sequence[str]) -> Dict[str, int]:
    """Each ``share/<name>`` folder the wheel installs under the environment, and how many files it holds."""
    folders: Dict[str, int] = {}
    for name in names:
        match = re.match(r"[^/]+\.data/data/(share/[^/]+)/", name)
        if match:
            folders[match[1]] = folders.get(match[1], 0) + 1
    return dict(sorted(folders.items()))


def render_skill(
    project: WorkspaceProject,
    version: str,
    module: str,
    commands: Sequence[str],
    shared: Dict[str, int],
    pages: Dict[str, str],
) -> str:
    """The generated ``SKILL.md``: ``module`` the name to import, ``pages`` each page's path in the skill and text."""
    table = (project.pyproject or {}).get("project") or {}
    summary = " ".join(str(table.get("description") or "").split())
    extras = sorted(table.get("optional-dependencies") or {})
    what = f"How to use the installed Python package {project.distribution} (import {module})"
    description = (
        f"{what}{': ' + summary.rstrip('.') if summary else ''}. "
        f"Read it before writing code, configuration or commands that use {module}."
    )
    facts = [f"- Import: `import {module}`"]
    if commands:
        facts.append(f"- Commands (`<command> --help`): {', '.join(f'`{c}`' for c in commands)}")
    if extras:
        listed = ", ".join(f"`{extra}`" for extra in extras)
        facts.append(f'- Extras (`pip install "{project.distribution}[<extra>]"`): {listed}')
    facts += [
        f"- Files installed beside the code: `<environment>/{folder}/` ({count}), where `<environment>` is "
        'what `python -c "import sys; print(sys.prefix)"` prints'
        for folder, count in shared.items()
    ]
    index = []
    for page, text in pages.items():
        title, sections = _outline(text)
        index.append(f"- [{page}]({page})" + (f" — {title}" if title and page != "README.md" else ""))
        if page == "README.md":
            index += [f"    - {section}" for section in sections]
    parts = [
        "---",
        f"name: {canonicalize_name(project.distribution)}",
        f"description: {json.dumps(description[:_DESCRIPTION_LIMIT], ensure_ascii=False)}",
        "---",
        "",
        f"# {project.distribution} {version}",
        "",
        *([summary, ""] if summary else []),
        *facts,
        "",
    ]
    if index:
        parts += [
            "## Pages",
            "",
            "Open the page for the task instead of guessing an API; they describe this version. A link to a file that "
            "is not listed here (an example, a test) points into the project's source, which is not installed.",
            "",
            *index,
            "",
        ]
    parts += [
        "## The code",
        "",
        "The signatures and docstrings of the installed version decide where a page is silent:",
        "",
        f'    python -c "import {module} as m; print(m.__path__[0])"    # the folder of the code',
        f"    python -m pydoc {module}",
        "",
    ]
    return "\n".join(parts)


def _pages(source: Path) -> Dict[str, str]:
    """The project's README and the ``docs/`` pages it links, path → text, the README first. A page the README does not
    link, inline or by reference (a hand-over, a plan), is not for the package's users, so it is never published with it.
    """
    readme = source / "README.md"
    if not readme.is_file():
        return {}
    pages = {"README.md": readme.read_text(encoding="utf-8")}
    for path in sorted((source / "docs").glob("*.md")):
        link = rf"\](?:\(|:[ \t]*)<?(?:[^\s()<>]*/)?docs/{re.escape(path.name)}(?=[\s)#>]|$)"
        if path.name not in _NOT_FOR_USE and re.search(link, pages["README.md"]):
            pages[f"docs/{path.name}"] = path.read_text(encoding="utf-8")
    return pages


def _own_skills(source: Path) -> Dict[str, bytes]:
    """The files of the skills the project wrote itself, ``<skill>/<path>`` → bytes."""
    folder = source / PROJECT_SKILLS
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for skill in (sorted(folder.iterdir()) if folder.is_dir() else [])
        if (skill / SKILL_FILE).is_file()
        for path in sorted(skill.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def add_to_wheel(wheel: Path, source: Path) -> List[str]:
    """Add the skills of the project in the folder ``source`` to ``wheel``, the one its own build made (``aisland wheels
    skill``: a release workflow, on a machine with no workspace); returns their names. The folder's name is taken for
    the repository's, as a checkout's is."""
    source = source.resolve()
    pyproject = source / "pyproject.toml"
    if not pyproject.is_file():
        raise AislandError(f"{source} holds no pyproject.toml: name the project's folder with --source")
    data = pyproject_toml.read(pyproject)
    distribution = str((data.get("project") or {}).get("name") or "")
    built = wheel.name.split("-")[0]
    if canonicalize_name(built) != canonicalize_name(distribution):
        raise AislandError(f"{wheel.name} is no wheel of {distribution or 'a project without a name'} ({pyproject})")
    added = add_agent_files(wheel, WorkspaceProject(source.name, distribution, source, data), source)
    if not added:
        raise AislandError(f"{wheel.name} has no package folder to hold an agent skill")
    return added


def add_agent_files(wheel: Path, project: WorkspaceProject, source: Path, hidden: Sequence[str] = ()) -> List[str]:
    """Add the skills of ``project``, built from ``source``, to ``wheel`` in place; returns the skills' names — none
    for a wheel of plain modules, which has no package to hold them. ``hidden`` are the names its pages must not carry
    (a target not on GitHub)."""
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        commands = _commands(archive)
    package = package_folder(names, project.distribution)
    if package is None:
        return []
    files = _own_skills(source)
    skill = canonicalize_name(project.distribution)
    if f"{skill}/{SKILL_FILE}" not in files:
        pages = _pages(source)
        pages = {page: _local_links(text, page, project.name, list(pages)) for page, text in pages.items()}
        version, module = wheel.name.split("-")[1], package.replace("/", ".")
        pages[SKILL_FILE] = render_skill(project, version, module, commands, _shared_folders(names), pages)
        files.update({f"{skill}/{page}": text.encode("utf-8") for page, text in pages.items()})
    if hidden:
        files = {
            name: scrub_markdown(data.decode("utf-8"), hidden).encode("utf-8") if name.endswith(".md") else data
            for name, data in files.items()
        }
    rewrite_wheel(wheel, {f"{package}/{SKILLS_IN_PACKAGE}/{name}": files[name] for name in sorted(files)})
    return sorted({name.split("/", 1)[0] for name in files})
