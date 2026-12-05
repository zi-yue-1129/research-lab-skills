"""Shared version helpers for bump_version.py and check_skill_version_bump.py.

Versions in this repository are canonical `N.N.N` (optionally a fourth hotfix
segment). Two kinds exist:

* a **skill version** in each `skills/<name>/SKILL.md` frontmatter
  (`metadata.version`), mirrored in the `.claude/CLAUDE.md` Skills Overview
  table, and bumped in the same PR as any change to that skill;
* the **suite version**, which names a release: `.claude/CLAUDE.md`
  `**Suite version**`, the newest `## [X.Y.Z]` in CHANGELOG.md, the plugin
  manifests, package.json and the README badges. It moves only when a release
  is cut (`bump_version.py release`).

Edits are textual so that the files keep their formatting.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import yaml

LEVELS = ("patch", "minor", "major")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:\.\d+)?$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(?P<fm>.*?)\r?\n---(?:\r?\n|$)", re.DOTALL)


class VersionError(Exception):
    """A version surface is missing or malformed."""


def parse(version: str) -> tuple[int, ...]:
    if not SEMVER_RE.match(version or ""):
        raise VersionError(f"not a canonical N.N.N version: {version!r}")
    return tuple(int(p) for p in version.split("."))


def compare(a: str, b: str) -> int:
    """-1, 0 or 1 as a <, ==, > b (shorter padded with zeros)."""
    ta, tb = parse(a), parse(b)
    n = max(len(ta), len(tb))
    ta, tb = ta + (0,) * (n - len(ta)), tb + (0,) * (n - len(tb))
    return (ta > tb) - (ta < tb)


def bump(version: str, level: str) -> str:
    major, minor, patch = parse(version)[:3]
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    if level == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise VersionError(f"unknown bump level {level!r} (expected one of {LEVELS})")


def level_between(old: str, new: str) -> str | None:
    """The bump level that takes old to new, or None if new is not greater."""
    if compare(new, old) <= 0:
        return None
    o, n = parse(old), parse(new)
    if n[0] != o[0]:
        return "major"
    if n[1] != o[1]:
        return "minor"
    return "patch"


# --------------------------------------------------------------------------
# SKILL.md frontmatter
# --------------------------------------------------------------------------

def skill_version_from_text(text: str) -> str | None:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return None
    try:
        data = yaml.safe_load(match.group("fm")) or {}
    except yaml.YAMLError:
        return None
    metadata = data.get("metadata") if isinstance(data, dict) else None
    if not isinstance(metadata, dict) or metadata.get("version") is None:
        return None
    return str(metadata["version"])


def set_skill_version(text: str, version: str, date: str) -> str:
    """Return SKILL.md text with metadata.version and metadata.last_updated set.

    Adds either key directly under `metadata:` when it is missing.
    """
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise VersionError("SKILL.md has no YAML frontmatter")
    fm = match.group("fm")
    lines = fm.split("\n")
    try:
        meta_idx = next(i for i, line in enumerate(lines) if line.rstrip() == "metadata:")
    except StopIteration:
        lines.append("metadata:")
        meta_idx = len(lines) - 1
    # The metadata block is the indented run after `metadata:`.
    end = meta_idx + 1
    while end < len(lines) and (lines[end].startswith(" ") or not lines[end].strip()):
        end += 1
    block = lines[meta_idx + 1:end]
    indent = "  "
    for line in block:
        if line.strip():
            indent = line[: len(line) - len(line.lstrip())]
            break

    def upsert(block: list[str], key: str, value: str, position: int) -> list[str]:
        pattern = re.compile(rf"^{re.escape(indent)}{key}:")
        new_line = f'{indent}{key}: "{value}"'
        for i, line in enumerate(block):
            if pattern.match(line):
                block[i] = new_line
                return block
        block.insert(position, new_line)
        return block

    block = upsert(block, "version", version, 0)
    block = upsert(block, "last_updated", date, 1)
    lines[meta_idx + 1:end] = block
    new_fm = "\n".join(lines)
    return text[: match.start("fm")] + new_fm + text[match.end("fm"):]


# --------------------------------------------------------------------------
# .claude/CLAUDE.md
# --------------------------------------------------------------------------

def table_row_re(skill: str) -> re.Pattern[str]:
    return re.compile(rf"^(\|\s*`{re.escape(skill)}`\s+v)([0-9.]+)(\s*\|)", re.MULTILINE)


SUITE_RE = re.compile(r"^(\s*-\s*\*\*Suite version\*\*:\s*)([0-9.]+)", re.MULTILINE)


def suite_version(root: Path) -> str:
    match = SUITE_RE.search((root / ".claude" / "CLAUDE.md").read_text(encoding="utf-8"))
    if not match:
        raise VersionError(".claude/CLAUDE.md: no '**Suite version**: X.Y.Z' line")
    return match.group(2)


# --------------------------------------------------------------------------
# git
# --------------------------------------------------------------------------

def git(root: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=False
    )
    if check and result.returncode != 0:
        raise VersionError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout if result.returncode == 0 else ""


def file_at(root: Path, ref: str, path: str) -> str | None:
    result = subprocess.run(
        ["git", "show", f"{ref}:{path}"], cwd=root, capture_output=True, text=True
    )
    return result.stdout if result.returncode == 0 else None


def skill_names(root: Path) -> list[str]:
    skills = root / "skills"
    return sorted(
        p.name for p in skills.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()
    )


def latest_release_tag(root: Path) -> str | None:
    out = git(root, "tag", "--list", "v*", "--sort=-v:refname", check=False)
    for tag in out.split():
        if SEMVER_RE.match(tag[1:]):
            return tag
    return None
