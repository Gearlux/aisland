"""The agent skills in a wheel: what `aisland wheels build` adds (aisland/wheels/agents.py), and where the folder's
`install.py` places them (aisland/wheels/install.py)."""

from __future__ import annotations

import base64
import csv
import hashlib
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import pytest
import yaml
from click.testing import CliRunner

from aisland.cli import main
from aisland.errors import AislandError
from aisland.wheels import build as w
from aisland.wheels import files as wheels_files
from aisland.wheels import install as wi
from aisland.wheels.agents import add_agent_files, add_to_wheel, package_folder
from aisland.wheels.check import wheel_differences
from aisland.wheels.projects import WorkspaceProject
from aisland.wheels.scrub import scrub_markdown
from tests.test_wheels import _commit, _project, _pypi, _workspace
from tests.test_wheels_scrub import _real_wheel

_METADATA = "Metadata-Version: 2.4\nName: lib\nVersion: 0.1.0\n"

_README = """\
# lib

See [storage](https://github.com/acmeorg/lib/blob/main/docs/storage.md#layout), the
[example](https://github.com/acmeorg/lib/blob/main/examples/run.py) and
[models](https://github.com/acmeorg/models/blob/main/docs/models.md).

## Installation

```bash
## no section: a comment in a code block
pip install git+https://github.com/acmeorg/lib.git
```

## Quick start

Call `lib.run()`. The [records](https://github.com/acmeorg/lib/blob/main/docs/architecture.md) say why, and
`docs/handover.md` where it stands.
"""


def _source(tmp_path: Path, files: Optional[Dict[str, str]] = None) -> Path:
    """The source of `lib`: its README, a docs page and the pages that are not for using it."""
    source = tmp_path / "src" / "lib"
    pages = {
        "README.md": _README,
        "docs/storage.md": "# How records are stored\n\nBack to the "
        "[README](https://github.com/acmeorg/lib/blob/dev/main/README.md).\n",
        "docs/architecture.md": "# Architecture\n",
        "docs/handover.md": "# Where it stands\n",
        "docs/decisions/0001-one.md": "# One\n",
        "AGENTS.md": "# Rules for changing lib\n",
    }
    for name, text in {**pages, **(files or {})}.items():
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_text(text)
    return source


def _lib(source: Path) -> WorkspaceProject:
    table = {"name": "lib", "description": 'Stores "records".', "optional-dependencies": {"cli": ["click"]}}
    return WorkspaceProject("lib", "lib", source, {"project": table})


def _built(tmp_path: Path, source: Path, hidden: Sequence[str] = (), name: str = "lib") -> Path:
    files = {
        "lib/store/__init__.py": "",
        "lib-0.1.0.data/data/share/lib/config/run.yaml": "a: 1\n",
        "lib-0.1.0.dist-info/entry_points.txt": "[console_scripts]\nlib-run = lib.cli:main\n",
    }
    (tmp_path / name).mkdir()
    wheel = _real_wheel(tmp_path / name / "lib-0.1.0-py3-none-any.whl", _METADATA, files)
    assert add_agent_files(wheel, _lib(source), source, hidden) == ["lib"]
    return wheel


def _skill(wheel: Path, skill: str = "lib") -> Dict[str, str]:
    """The skill's files in the wheel, its folder left out."""
    return {name: data.decode() for name, data in wi.wheel_skills(wheel)[skill].items()}


class TestTheSkillInAWheel:
    def test_it_holds_the_pages_for_using_the_package_and_none_for_changing_it(self, tmp_path: Path) -> None:
        skill = _skill(_built(tmp_path, _source(tmp_path)))

        # Not the page the README names without a link, nor the architecture, linked or not.
        assert sorted(skill) == ["README.md", "SKILL.md", "docs/storage.md"]

    def test_skill_md_says_what_the_package_is_and_indexes_its_pages(self, tmp_path: Path) -> None:
        text = _skill(_built(tmp_path, _source(tmp_path)))["SKILL.md"]

        _, head, body = text.split("---\n", 2)
        assert yaml.safe_load(head) == {
            "name": "lib",
            "description": 'How to use the installed Python package lib (import lib): Stores "records". '
            "Read it before writing code, configuration or commands that use lib.",
        }
        assert "# lib 0.1.0\n" in body
        assert "`lib-run`" in body and "`cli`" in body and "`<environment>/share/lib/` (1)" in body
        assert "- [README.md](README.md)\n    - Installation\n    - Quick start\n- [docs/storage.md]" in body
        assert "[docs/storage.md](docs/storage.md) — How records are stored\n" in body

    def test_a_link_to_a_page_it_holds_leads_to_that_page(self, tmp_path: Path) -> None:
        skill = _skill(_built(tmp_path, _source(tmp_path)))

        assert "[storage](docs/storage.md#layout)" in skill["README.md"]
        assert "[README](../README.md)" in skill["docs/storage.md"]
        # A file the wheel lacks and another project's page keep their address.
        assert "(https://github.com/acmeorg/lib/blob/main/examples/run.py)" in skill["README.md"]
        assert "(https://github.com/acmeorg/models/blob/main/docs/models.md)" in skill["README.md"]

    def test_for_a_target_not_on_github_its_pages_name_neither_the_workspace_nor_the_owner(
        self, tmp_path: Path
    ) -> None:
        skill = _skill(_built(tmp_path, _source(tmp_path), hidden=("acme", "acmeorg")))

        assert not [name for name, text in skill.items() if "acme" in text.lower()]
        assert "[storage](docs/storage.md#layout), the\nexample and\nmodels.\n" in skill["README.md"]
        assert "Call `lib.run()`." in skill["README.md"]

    def test_the_projects_own_skills_go_in_as_they_are(self, tmp_path: Path) -> None:
        own = {".claude/skills/annotate/SKILL.md": "mine\n", ".claude/skills/annotate/run.py": "X = 1\n"}
        source = _source(tmp_path, {**own, ".claude/skills/notes.md": "no skill\n"})
        wheel = _real_wheel(tmp_path / "lib-0.1.0-py3-none-any.whl", _METADATA)

        assert add_agent_files(wheel, _lib(source), source) == ["annotate", "lib"]
        assert _skill(wheel, "annotate") == {"SKILL.md": "mine\n", "run.py": "X = 1\n"}

    def test_a_skill_the_project_named_after_itself_replaces_the_generated_one(self, tmp_path: Path) -> None:
        source = _source(tmp_path, {".claude/skills/lib/SKILL.md": "mine\n"})
        wheel = _real_wheel(tmp_path / "lib-0.1.0-py3-none-any.whl", _METADATA)

        assert add_agent_files(wheel, _lib(source), source) == ["lib"]
        assert _skill(wheel) == {"SKILL.md": "mine\n"}

    def test_the_record_names_every_member_and_the_code_stays_as_built(self, tmp_path: Path) -> None:
        source = _source(tmp_path)
        wheel = _built(tmp_path, source)

        with zipfile.ZipFile(wheel) as archive:
            record = {
                row[0]: row[1:] for row in csv.reader(archive.read("lib-0.1.0.dist-info/RECORD").decode().split())
            }
            members = {name: archive.read(name) for name in archive.namelist()}
        assert set(record) == set(members)
        for name, data in members.items():
            if not name.endswith("/RECORD"):
                digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
                assert record[name] == [f"sha256={digest}", str(len(data))], name
        assert members["lib/__init__.py"] == b""

    def test_an_unchanged_project_gives_the_same_file(self, tmp_path: Path) -> None:
        source = _source(tmp_path)

        assert _built(tmp_path, source).read_bytes() == _built(tmp_path, source, name="again").read_bytes()

    def test_a_wheel_of_plain_modules_gets_none(self, tmp_path: Path) -> None:
        source = _source(tmp_path)
        wheel = tmp_path / "lib-0.1.0-py3-none-any.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr("lib.py", "")
        before = wheel.read_bytes()

        assert add_agent_files(wheel, _lib(source), source) == []
        assert wheel.read_bytes() == before

    @pytest.mark.parametrize(
        "names, folder",
        [
            (["lib/__init__.py", "lib/store/__init__.py"], "lib"),
            # A wheel that ships inside another package leaves that one's __init__.py out.
            (["family/part/__init__.py", "family/part/a/__init__.py"], "family/part"),
            (["another/__init__.py", "my_lib/__init__.py"], "my_lib"),
            (["lib.py"], None),
        ],
    )
    def test_it_lies_in_the_wheels_own_package(self, names: List[str], folder: Optional[str]) -> None:
        assert package_folder(names, "my-lib") == folder


@pytest.mark.parametrize(
    "readme, shipped",
    [
        ("See [storage](docs/storage.md).", True),
        ("See [storage][s].\n\n[s]: https://github.com/acmeorg/lib/blob/main/docs/storage.md", True),
        ("See [storage](<docs/storage.md#layout>).", True),
        ("The plan is `docs/storage.md`.", False),
        ("See [another](docs/storage.md.txt).", False),
    ],
)
def test_the_readmes_links_say_which_pages_go_in(tmp_path: Path, readme: str, shipped: bool) -> None:
    source = _source(tmp_path, {"README.md": readme})

    assert ("docs/storage.md" in _skill(_built(tmp_path, source))) is shipped


def test_a_page_naming_nothing_hidden_comes_back_as_it_was() -> None:
    text = "See [the guide](https://docs.example.com) and ![a [b] c](x.png).\r\nLast line"

    assert scrub_markdown(text, ("acme",)) == text


def test_the_run_gives_each_wheel_its_projects_skill(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _workspace(tmp_path, "app", "lib")
    _project(root, "app", deps=["lib"])
    _project(root, "lib")
    (root / "lib" / "README.md").write_text("# lib\n\nThe committed page.\n")
    for name in ("app", "lib"):
        _commit(root / name)
    _pypi(monkeypatch, {})

    def _build(uv: str, source: Path, out: Path, timestamp: Optional[int] = None) -> Path:
        out.mkdir(parents=True, exist_ok=True)
        return _real_wheel(out / f"{source.name}-0.1.0-py3-none-any.whl", _METADATA)

    monkeypatch.setattr(w, "_uv", lambda root: "uv")
    monkeypatch.setattr(w, "build_wheel", _build)
    monkeypatch.setattr(w, "install_and_import", lambda uv, target, wheels, packages, scratch: (None, {}, packages))

    w.vendor_wheels(root, "app", include_project=True)

    folder = root / "app" / "wheels"
    assert "The committed page." in _skill(folder / "lib-0.1.0-py3-none-any.whl")["README.md"]
    assert list(wi.wheel_skills(folder / "app-0.1.0-py3-none-any.whl")) == ["app"]


class TestAWheelAnotherToolBuilt:
    """`aisland wheels skill`, the step of a release workflow."""

    @staticmethod
    def _project_and_wheel(tmp_path: Path, name: str = "lib") -> Tuple[Path, Path]:
        source = _source(tmp_path)
        (source / "pyproject.toml").write_text(f'[project]\nname = "{name}"\nversion = "0.1.0"\n')
        (source / "dist").mkdir()
        return source, _real_wheel(source / "dist" / "lib-0.1.0-py3-none-any.whl", _METADATA)

    def test_it_adds_the_skill_without_a_workspace_and_again_changes_nothing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        source, wheel = self._project_and_wheel(tmp_path)
        monkeypatch.chdir(source)

        first = CliRunner().invoke(main, ["wheels", "skill", "dist/lib-0.1.0-py3-none-any.whl"])

        assert first.output == "dist/lib-0.1.0-py3-none-any.whl: agent skills lib\n" and first.exit_code == 0
        assert "[storage](docs/storage.md#layout)" in _skill(wheel)["README.md"]
        added = wheel.read_bytes()
        assert CliRunner().invoke(main, ["wheels", "skill", str(wheel), "--source", str(source)]).exit_code == 0
        assert wheel.read_bytes() == added

    def test_a_wheel_of_another_project_is_refused(self, tmp_path: Path) -> None:
        source, wheel = self._project_and_wheel(tmp_path, name="models")

        with pytest.raises(AislandError, match=r"lib-0.1.0-py3-none-any.whl is no wheel of models"):
            add_to_wheel(wheel, source)

    def test_a_folder_without_a_pyproject_is_refused(self, tmp_path: Path) -> None:
        _, wheel = self._project_and_wheel(tmp_path)

        with pytest.raises(AislandError, match="holds no pyproject.toml"):
            add_to_wheel(wheel, tmp_path)

    def test_a_release_with_the_skill_is_not_behind_the_checkout(self, tmp_path: Path) -> None:
        source, wheel = self._project_and_wheel(tmp_path)
        local = tmp_path / wheel.name
        local.write_bytes(wheel.read_bytes())

        add_to_wheel(wheel, source)

        assert wheel_differences(wheel, local) == []


class TestPlacingTheSkills:
    """`install.py` copies them where agents read them, and touches nothing of the user's."""

    def test_they_land_in_both_places_kept_out_of_git(self, tmp_path: Path) -> None:
        wheel = _built(tmp_path, _source(tmp_path))
        project = tmp_path / "app"
        project.mkdir()
        subprocess.run(["git", "init", "-q", str(project)], check=True)

        lines = wi.place_skills(project, wi.wheel_skills(wheel))

        assert lines == [f"agent skills in {project / place}: lib" for place in (".agents/skills", ".claude/skills")]
        for place in wi.SKILL_PLACES:
            assert (project / place / "lib" / "SKILL.md").is_file()
            assert (project / place / "lib" / "docs" / "storage.md").is_file()
        status = subprocess.run(["git", "status", "--porcelain"], cwd=project, capture_output=True, text=True)
        assert status.stdout == ""

    def test_a_rerun_replaces_the_copy_whole(self, tmp_path: Path) -> None:
        wheel = _built(tmp_path, _source(tmp_path))
        wi.place_skills(tmp_path, wi.wheel_skills(wheel))
        stale = tmp_path / ".claude" / "skills" / "lib" / "docs" / "gone.md"
        stale.write_text("an older version's page")

        wi.place_skills(tmp_path, wi.wheel_skills(wheel))

        assert not stale.exists()
        assert (stale.parent / "storage.md").is_file()

    def test_a_skill_of_the_users_own_is_kept_and_said(self, tmp_path: Path) -> None:
        wheel = _built(tmp_path, _source(tmp_path))
        own = tmp_path / ".claude" / "skills" / "lib"
        own.mkdir(parents=True)
        (own / "SKILL.md").write_text("mine")
        linked = tmp_path / ".agents" / "skills" / "lib"
        linked.parent.mkdir(parents=True)
        linked.symlink_to(own, target_is_directory=True)

        lines = wi.place_skills(tmp_path, wi.wheel_skills(wheel))

        assert lines == ["kept your own .agents/skills/lib", "kept your own .claude/skills/lib"]
        assert (own / "SKILL.md").read_text() == "mine" and linked.is_symlink()
        assert sorted(p.name for p in own.iterdir()) == ["SKILL.md"]

    @pytest.mark.parametrize("flags, placed", [([], True), (["--no-skills"], False), (["--dry-run"], False)])
    def test_the_script_places_those_of_the_wheels_it_installed(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, flags: List[str], placed: bool
    ) -> None:
        wheel = _built(tmp_path, _source(tmp_path))
        folder = tmp_path / "app" / "wheels"
        folder.mkdir(parents=True)
        wheel.rename(folder / wheel.name)
        (folder / "wheels.yaml").write_text(
            f"project: app\nwheels:\n  - wheel: {wheel.name}\n    project: lib\n    needed: true\n    install: true\n"
        )
        monkeypatch.setattr(wi.subprocess, "run", lambda command: subprocess.CompletedProcess(command, 0))

        assert wi.main(flags, folder=folder) == 0

        assert (tmp_path / "app" / ".claude" / "skills" / "lib" / "SKILL.md").is_file() is placed

    def test_it_also_places_those_of_the_projects_taken_from_pypi(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """`from_pypi:` names them; another installed package's skill is never placed unasked."""
        site = tmp_path / "site"
        with zipfile.ZipFile(_built(tmp_path, _source(tmp_path))) as archive:
            archive.extractall(site)
        monkeypatch.syspath_prepend(str(site))
        folder = tmp_path / "app" / "wheels"
        folder.mkdir(parents=True)
        listed = wheels_files.render_wheels_yaml("app", "unpublished", [], [], {}, from_pypi=["lib", "not-installed"])
        (folder / "wheels.yaml").write_text(listed)
        monkeypatch.setattr(wi.subprocess, "run", lambda command: subprocess.CompletedProcess(command, 0))

        assert wi.main([], folder=folder) == 0

        assert (tmp_path / "app" / ".claude" / "skills" / "lib" / "docs" / "storage.md").is_file()
        unlisted = wheels_files.render_wheels_yaml("app", "unpublished", [], [], {})
        assert "from_pypi" not in unlisted

    def test_pip_installs_the_skill_with_the_package(self, tmp_path: Path) -> None:
        wheel = _built(tmp_path, _source(tmp_path))
        environment = {**os.environ, "PIP_CONFIG_FILE": os.devnull, "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
        target = tmp_path / "site"

        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "--no-deps", "--no-index", "--target", target, wheel],
            check=True,
            env=environment,
        )

        assert (target / "lib" / ".agents" / "skills" / "lib" / "SKILL.md").is_file()
        assert "lib/.agents/skills/lib/SKILL.md" in (target / "lib-0.1.0.dist-info" / "RECORD").read_text()
