#!/usr/bin/env python3
"""Bump skill and suite versions, so agents never edit version strings by hand.

Usage (from the repo root):

  # A PR changed a skill: bump that skill (patch | minor | major).
  python3 scripts/tooling/bump_version.py skill natural-prose minor

  # What changed on this branch, and which skills still need a bump?
  python3 scripts/tooling/bump_version.py status [--base origin/main]

  # Cut a release (only when the maintainer asks for one). `auto` picks the
  # largest skill bump since the last v* tag; or pass patch | minor | major.
  python3 scripts/tooling/bump_version.py release auto [--dry-run]

`skill` sets `metadata.version` and `metadata.last_updated` in the skill's
SKILL.md and its row in the `.claude/CLAUDE.md` Skills Overview table.
`release` moves CHANGELOG `[Unreleased]` under a new `## [X.Y.Z] - DATE`
heading and sets the suite version in `.claude/CLAUDE.md`, the plugin
manifests, package.json and every README badge. The rules for choosing a
level are in CONTRIBUTING.md, "Versioning".
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.tooling.versioning import (  # noqa: E402
    LEVELS,
    SUITE_RE,
    VersionError,
    bump,
    compare,
    file_at,
    git,
    latest_release_tag,
    level_between,
    set_skill_version,
    skill_names,
    skill_version_from_text,
    suite_version,
    table_row_re,
)

ROOT = Path(__file__).resolve().parents[2]
UNRELEASED_RE = re.compile(r"^## \[Unreleased\][^\n]*\n", re.MULTILINE)
NEXT_H2_RE = re.compile(r"^## \[", re.MULTILINE)


def _today() -> str:
    return _dt.date.today().isoformat()


# --------------------------------------------------------------------------
# skill
# --------------------------------------------------------------------------

def bump_skill(root: Path, name: str, level: str, date: str) -> tuple[str | None, str]:
    skill_md = root / "skills" / name / "SKILL.md"
    if not skill_md.is_file():
        raise VersionError(f"{skill_md}: no such skill")
    text = skill_md.read_text(encoding="utf-8")
    old = skill_version_from_text(text)
    new = "1.0.0" if old is None else bump(old, level)

    claude_md = root / ".claude" / "CLAUDE.md"
    claude_text = claude_md.read_text(encoding="utf-8")
    row = table_row_re(name)
    if not row.search(claude_text):
        raise VersionError(
            f"{claude_md}: Skills Overview table has no row for `{name}`. Add "
            f"'| `{name}` v{new} | <one-line purpose> |' and run again."
        )
    skill_md.write_text(set_skill_version(text, new, date), encoding="utf-8")
    claude_md.write_text(row.sub(rf"\g<1>{new}\g<3>", claude_text), encoding="utf-8")
    if old is not None:
        update_mirrors(root, name, old, new, date)
    return old, new


def update_mirrors(root: Path, name: str, old: str, new: str, date: str) -> list[str]:
    """Update the other places that state a skill's *current* version.

    * the `## Version Info` table in the SKILL.md body
      (`| Skill Version | X |`, `| Last Updated | D |`);
    * table rows and the mermaid node in docs/ARCHITECTURE.md
      (`` `name` vX ``, `name<br/>orchestrator<br/>vX`).

    Prose such as "introduced in v3.6.3" is feature history and is left alone.
    """
    touched: list[str] = []
    skill_md = root / "skills" / name / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    updated = re.sub(
        rf"^(\|\s*Skill Version\s*\|\s*){re.escape(old)}(\s*\|)", rf"\g<1>{new}\g<2>", text, flags=re.MULTILINE
    )
    if updated != text:
        updated = re.sub(
            r"^(\|\s*Last Updated\s*\|\s*)[0-9-]+(\s*\|)", rf"\g<1>{date}\g<2>", updated, flags=re.MULTILINE
        )
        skill_md.write_text(updated, encoding="utf-8")
        touched.append(str(skill_md.relative_to(root)))

    arch = root / "docs" / "ARCHITECTURE.md"
    if arch.is_file():
        text = arch.read_text(encoding="utf-8")
        lines = text.split("\n")
        cell = re.compile(rf"(`{re.escape(name)}`\s+v){re.escape(old)}(?![0-9.])")
        node = re.compile(rf"({re.escape(name)}<br/>[^\]]*?<br/>v){re.escape(old)}(?![0-9.])")
        for i, line in enumerate(lines):
            if line.lstrip().startswith("|"):
                line = cell.sub(rf"\g<1>{new}", line)
            lines[i] = node.sub(rf"\g<1>{new}", line)
        updated = "\n".join(lines)
        if updated != text:
            arch.write_text(updated, encoding="utf-8")
            touched.append("docs/ARCHITECTURE.md")
    return touched


# --------------------------------------------------------------------------
# status
# --------------------------------------------------------------------------

def changed_skills(root: Path, base: str) -> tuple[str, dict[str, list[str]], bool]:
    """(merge_base, {skill: [changed paths]}, changelog_changed) vs base.

    Compares the working tree (committed or not, plus untracked files) so an
    agent can run it before committing.
    """
    merge_base = git(root, "merge-base", base, "HEAD").strip()
    paths = set(git(root, "diff", "--name-only", merge_base).split())
    paths |= set(git(root, "ls-files", "--others", "--exclude-standard").split())
    by_skill: dict[str, list[str]] = {}
    for p in sorted(paths):
        parts = p.split("/")
        if len(parts) >= 3 and parts[0] == "skills" and "__pycache__" not in parts:
            by_skill.setdefault(parts[1], []).append(p)
    return merge_base, by_skill, "CHANGELOG.md" in paths


def skill_bump_problems(root: Path, base: str) -> list[str]:
    merge_base, by_skill, changelog_changed = changed_skills(root, base)
    problems: list[str] = []
    for name, paths in by_skill.items():
        skill_md = root / "skills" / name / "SKILL.md"
        if not skill_md.is_file():
            continue  # skill removed: nothing to version
        new = skill_version_from_text(skill_md.read_text(encoding="utf-8"))
        old_text = file_at(root, merge_base, f"skills/{name}/SKILL.md")
        old = skill_version_from_text(old_text) if old_text else None
        hint = f"python3 scripts/tooling/bump_version.py skill {name} <patch|minor|major>"
        if new is None:
            problems.append(f"skills/{name}: changed ({len(paths)} files) but SKILL.md has no metadata.version. Run: {hint}")
        elif old is not None and compare(new, old) <= 0:
            problems.append(
                f"skills/{name}: changed ({len(paths)} files, e.g. {paths[0]}) but version is still {new} "
                f"(base {old}). Run: {hint}"
            )
    if by_skill and not changelog_changed:
        problems.append(
            "CHANGELOG.md: skills changed but no entry was added under ## [Unreleased]."
        )
    return problems


def cmd_status(root: Path, base: str) -> int:
    merge_base, by_skill, changelog_changed = changed_skills(root, base)
    print(f"Base: {base} (merge-base {merge_base[:10]})")
    if not by_skill:
        print("No skill changed on this branch.")
    for name, paths in by_skill.items():
        skill_md = root / "skills" / name / "SKILL.md"
        new = skill_version_from_text(skill_md.read_text(encoding="utf-8")) if skill_md.is_file() else None
        old_text = file_at(root, merge_base, f"skills/{name}/SKILL.md")
        old = skill_version_from_text(old_text) if old_text else None
        state = "removed" if not skill_md.is_file() else (
            f"{old or 'unversioned'} -> {new}" if new and (old is None or compare(new, old) > 0)
            else f"NEEDS BUMP (still {new})"
        )
        print(f"  {name}: {len(paths)} files changed, {state}")
    print(f"CHANGELOG.md changed: {'yes' if changelog_changed else 'no'}")
    tag = latest_release_tag(root)
    if tag:
        level = release_level(root, tag)
        print(f"Since {tag}: suggested release level {level or 'none (no skill bumped)'}")
    problems = skill_bump_problems(root, base)
    for p in problems:
        print(f"PROBLEM: {p}")
    return 1 if problems else 0


# --------------------------------------------------------------------------
# release
# --------------------------------------------------------------------------

def release_level(root: Path, tag: str) -> str | None:
    """The largest skill bump between `tag` and the working tree.

    A skill that is new since the tag counts as minor; a removed skill as major.
    """
    rank = {None: -1, "patch": 0, "minor": 1, "major": 2}
    best: str | None = None
    current = set(skill_names(root))
    tagged = {
        p.split("/")[1]
        for p in git(root, "ls-tree", "-r", "--name-only", tag, "skills/").split()
        if p.count("/") == 2 and p.endswith("/SKILL.md")
    }
    for name in current | tagged:
        if name not in current:
            level = "major"
        elif name not in tagged:
            level = "minor"
        else:
            old = skill_version_from_text(file_at(root, tag, f"skills/{name}/SKILL.md") or "")
            new = skill_version_from_text((root / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))
            level = level_between(old, new) if old and new else ("minor" if new else None)
        if rank[level] > rank[best]:
            best = level
    return best


def _replace_all(path: Path, old: str, new: str, patterns: list[str]) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    updated = text
    for pattern in patterns:
        updated = updated.replace(pattern.format(v=old), pattern.format(v=new))
    if updated != text:
        path.write_text(updated, encoding="utf-8")
        return True
    return False


def cut_release(root: Path, level: str, date: str, dry_run: bool) -> tuple[str, str, list[str]]:
    old = suite_version(root)
    tag = latest_release_tag(root)
    if level == "auto":
        level = (release_level(root, tag) if tag else None) or "patch"
    new = bump(old, level)

    changelog = root / "CHANGELOG.md"
    text = changelog.read_text(encoding="utf-8")
    m = UNRELEASED_RE.search(text)
    if not m:
        raise VersionError("CHANGELOG.md: no '## [Unreleased]' section")
    nxt = NEXT_H2_RE.search(text, m.end())
    body = text[m.end(): nxt.start() if nxt else len(text)]
    if not body.strip():
        raise VersionError("CHANGELOG.md: [Unreleased] is empty, nothing to release")
    if dry_run:
        return old, new, []

    touched: list[str] = []
    changelog.write_text(
        text[: m.end()] + f"\n## [{new}] - {date}\n" + text[m.end():], encoding="utf-8"
    )
    touched.append("CHANGELOG.md")

    claude_md = root / ".claude" / "CLAUDE.md"
    claude_md.write_text(
        SUITE_RE.sub(rf"\g<1>{new}", claude_md.read_text(encoding="utf-8"), count=1),
        encoding="utf-8",
    )
    touched.append(".claude/CLAUDE.md")

    for rel in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", "package.json"):
        path = root / rel
        if _replace_all(path, old, new, ['"version": "{v}"']):
            json.loads(path.read_text(encoding="utf-8"))  # still valid JSON
            touched.append(rel)

    for readme in sorted(root.glob("README*.md")):
        if _replace_all(readme, old, new, ["badge/version-v{v}-", "releases/tag/v{v})"]):
            touched.append(readme.name)
    return old, new, touched


# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--path", type=Path, default=ROOT, help="repo root")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_skill = sub.add_parser("skill", help="bump one skill's version")
    p_skill.add_argument("name")
    p_skill.add_argument("level", choices=LEVELS)
    p_skill.add_argument("--date", default=_today())

    p_status = sub.add_parser("status", help="show skills changed vs a base ref")
    p_status.add_argument("--base", default="origin/main")

    p_rel = sub.add_parser("release", help="cut a suite release")
    p_rel.add_argument("level", choices=(*LEVELS, "auto"), nargs="?", default="auto")
    p_rel.add_argument("--date", default=_today())
    p_rel.add_argument("--dry-run", action="store_true")

    args = parser.parse_args(argv)
    root = args.path.resolve()
    try:
        if args.cmd == "skill":
            old, new = bump_skill(root, args.name, args.level, args.date)
            print(f"{args.name}: {old or '(none)'} -> {new}")
            print("Now add a line for it under ## [Unreleased] in CHANGELOG.md.")
            return 0
        if args.cmd == "status":
            return cmd_status(root, args.base)
        old, new, touched = cut_release(root, args.level, args.date, args.dry_run)
        print(f"Suite: {old} -> {new}" + (" (dry run)" if args.dry_run else ""))
        for t in touched:
            print(f"  updated {t}")
        if not args.dry_run:
            print(f"After this merges to main, the release workflow tags v{new} and publishes the GitHub Release.")
        return 0
    except VersionError as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
