"""What a wheel keeps of its METADATA when its folder goes into a repository that is not on GitHub.

A project whose own remote is elsewhere (a company's server) must not reveal the workspace it is developed in, and the
wheels ``aisland wheels build`` writes beside it are the workspace's own projects: their METADATA carries each one's
README (with its links to the GitHub repositories), its GitHub URLs and an author naming the workspace or its GitHub
owner. :func:`scrub_wheel` rewrites a wheel without them. What installs stays as built: the code, the requirements (a
third-party ``git+https`` requirement among them), the entry points. The rewrite is a function of the wheel, so a
rebuild of an unchanged project still gives the same file.

The pages a wheel carries for agents (:mod:`aisland.wheels.agents`) are held to the same: :func:`scrub_markdown`.
:func:`rewrite_wheel` is the one place a built wheel's members change, RECORD following.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import zipfile
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from aisland.errors import AislandError

#: The fields that hold a URL: one naming GitHub goes.
URL_FIELDS = ("home-page", "download-url", "project-url")

#: The fields that name a person or an organisation: one naming the workspace or a GitHub owner goes.
AUTHOR_FIELDS = ("author", "author-email", "maintainer", "maintainer-email")

#: The description, which is the project's README: in the body, or (older metadata) in a field of its own. It goes.
DESCRIPTION_FIELDS = ("description", "description-content-type")

_GITHUB = "github.com"

#: A Markdown link or image: its text and its target. The text holds at most one level of brackets.
_LINK = re.compile(r"!?\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(([^()\s]+)(?:\s+\"[^\"]*\")?\)")

#: A regular file's mode, as a zip member's ``external_attr``.
_REGULAR = 0o644 << 16

#: A dist-info file at the wheel's top level.
_DIST_INFO = re.compile(r"[^/]+\.dist-info/(?P<file>[^/]+)")


def scrub_metadata(text: str, names: Sequence[str]) -> str:
    """``text``, a wheel's METADATA, without its description, its URL fields naming GitHub and its author and
    maintainer fields naming one of ``names`` (in any case). Every other field stays as it is, in its place."""
    head = text.partition("\n\n")[0]
    lowered = [name.lower() for name in names if name]
    kept = [lines for key, lines in _fields(head) if not _drops(key, lines, lowered)]
    return "".join(f"{line}\n" for lines in kept for line in lines)


def _fields(head: str) -> List[Tuple[str, List[str]]]:
    """The header's fields in order: each one's key (lower case) and its lines, continuation lines included."""
    fields: List[Tuple[str, List[str]]] = []
    for line in head.splitlines():
        if line[:1] in (" ", "\t") and fields:
            fields[-1][1].append(line)
        else:
            fields.append((line.partition(":")[0].strip().lower(), [line]))
    return fields


def _drops(key: str, lines: List[str], names: Sequence[str]) -> bool:
    value = "\n".join(lines).partition(":")[2].lower()
    if key in DESCRIPTION_FIELDS:
        return True
    if key in URL_FIELDS:
        return _GITHUB in value
    if key in AUTHOR_FIELDS:
        return any(name in value for name in names)
    return False


def scrub_markdown(text: str, names: Sequence[str]) -> str:
    """``text``, a Markdown page, without ``names`` (in any case): a link whose target holds one keeps its text only,
    then each line that still holds one goes. A page naming none comes back as it was."""
    lowered = [name.lower() for name in names if name]

    def hides(part: str) -> bool:
        return any(name in part.lower() for name in lowered)

    text = _LINK.sub(lambda link: link[1] if hides(link[2]) else link[0], text)
    return "".join(line for line in text.splitlines(keepends=True) if not hides(line))


def scrub_wheel(wheel: Path, names: Sequence[str]) -> bool:
    """Rewrite ``wheel`` in place with its METADATA scrubbed (:func:`scrub_metadata`) and RECORD's line for it
    following; every other member is copied as it is, with its own time and attributes. Returns whether the wheel
    changed: one with nothing to scrub is left untouched."""
    with zipfile.ZipFile(wheel) as archive:
        metadata = _dist_info_file(wheel, archive.namelist(), "METADATA")
        old = archive.read(metadata)
    new = scrub_metadata(old.decode("utf-8"), names).encode("utf-8")
    if new == old:
        return False
    rewrite_wheel(wheel, {metadata: new})
    return True


def rewrite_wheel(wheel: Path, files: Mapping[str, bytes]) -> None:
    """Rewrite ``wheel`` in place holding ``files`` (member → bytes): one it has is replaced, a new one goes in before
    its dist-info with METADATA's time. RECORD names each; every other member is copied as it is, with its own time and
    attributes."""
    with zipfile.ZipFile(wheel) as archive:
        infos = archive.infolist()
        contents: Dict[str, bytes] = {info.filename: archive.read(info) for info in infos}
    metadata = _dist_info_file(wheel, list(contents), "METADATA")
    record = _dist_info_file(wheel, list(contents), "RECORD")
    new = [name for name in files if name not in contents]
    added = []
    for name in new:
        info = zipfile.ZipInfo(name, date_time=archive.getinfo(metadata).date_time)
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = _REGULAR
        added.append(info)
    first = next(index for index, info in enumerate(infos) if info.filename.split("/")[0].endswith(".dist-info"))
    infos[first:first] = added
    contents.update(files)
    text = contents[record].decode("utf-8")
    for name in files:
        text = _record_with(text, name, files[name], record if name in new else None)
    contents[record] = text.encode("utf-8")
    part = wheel.with_name(f"{wheel.name}.part")
    with zipfile.ZipFile(part, "w") as archive:
        for info in infos:
            archive.writestr(info, contents[info.filename])
    os.replace(part, wheel)


def _dist_info_file(wheel: Path, members: Sequence[str], name: str) -> str:
    found = [m for m in members if (match := _DIST_INFO.fullmatch(m)) and match["file"] == name]
    if len(found) != 1:
        raise AislandError(f"{wheel.name}: expected one dist-info {name}, found {len(found)}")
    return found[0]


def _record_with(record: str, member: str, data: bytes, before: Optional[str] = None) -> str:
    """``record`` with ``member``'s line naming ``data``'s digest and size; its line ending is kept. A RECORD without
    the line is returned as it is — or, for a member that is new, with the line put in front of ``before``'s (at the
    end when that has none)."""
    digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
    line = f"{member},sha256={digest},{len(data)}"
    lines = record.splitlines(keepends=True)
    if before is not None:
        at = next((i for i, held in enumerate(lines) if held.split(",", 1)[0] == before), len(lines))
        lines.insert(at, line + ("\r\n" if "\r\n" in record else "\n"))
        return "".join(lines)
    for index, held in enumerate(lines):
        if held.split(",", 1)[0] == member:
            lines[index] = line + held[len(held.rstrip("\r\n")) :]
    return "".join(lines)
