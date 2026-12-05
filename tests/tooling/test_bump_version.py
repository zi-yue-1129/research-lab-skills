"""Tests for scripts/tooling/bump_version.py and scripts/checks/check_skill_version_bump.py."""
from __future__ import annotations

import json
import subprocess
import textwrap
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.tooling import versioning as v
from tests.test_helpers import run_script

REPO = Path(__file__).resolve().parents[2]
BUMP = REPO / "scripts" / "tooling" / "bump_version.py"
GATE = REPO / "scripts" / "checks" / "check_skill_version_bump.py"

SKILL = textwrap.dedent(
    """\
    ---
    name: {name}
    description: "fixture"
    metadata:
    {meta}  data_access_level: raw
      task_type: open-ended
    ---

    # {name}

    ## Version Info

    | Item | Content |
    |------|---------|
    | Skill Version | {ver} |
    | Last Updated | 2026-01-01 |
    """
)


def _skill(root: Path, name: str, version: str | None) -> None:
    meta = f'  version: "{version}"\n  last_updated: "2026-01-01"\n' if version else ""
    d = root / "skills" / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(SKILL.format(name=name, meta=meta, ver=version or "-"), encoding="utf-8")


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def _repo(root: Path) -> None:
    """A minimal repo with every version surface, committed on main and tagged v1.0.0."""
    _skill(root, "alpha", "1.0.0")
    _skill(root, "beta", None)
    (root / ".claude").mkdir()
    (root / ".claude" / "CLAUDE.md").write_text(
        "| Skill | Description |\n|---|---|\n"
        "| `alpha` v1.0.0 | a |\n| `beta` v0.0.0 | b |\n\n- **Suite version**: 1.0.0\n",
        encoding="utf-8",
    )
    (root / ".claude-plugin").mkdir()
    (root / ".claude-plugin" / "plugin.json").write_text('{"version": "1.0.0"}', encoding="utf-8")
    (root / ".claude-plugin" / "marketplace.json").write_text(
        '{"metadata": {"version": "1.0.0"}, "plugins": [{"name": "p", "version": "1.0.0"}]}',
        encoding="utf-8",
    )
    (root / "package.json").write_text('{\n  "version": "1.0.0"\n}\n', encoding="utf-8")
    (root / "README.md").write_text(
        "[![V](https://img.shields.io/badge/version-v1.0.0-blue)](https://x/releases/tag/v1.0.0)\n",
        encoding="utf-8",
    )
    (root / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [1.0.0] - 2026-01-01\n\n- first\n", encoding="utf-8"
    )
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "init")
    _git(root, "tag", "v1.0.0")
    _git(root, "checkout", "-q", "-b", "feature")


class TestVersionHelpers(unittest.TestCase):
    def test_bump_levels(self) -> None:
        self.assertEqual(v.bump("1.2.3", "patch"), "1.2.4")
        self.assertEqual(v.bump("1.2.3", "minor"), "1.3.0")
        self.assertEqual(v.bump("1.2.3", "major"), "2.0.0")

    def test_level_between(self) -> None:
        self.assertEqual(v.level_between("1.2.3", "1.2.4"), "patch")
        self.assertEqual(v.level_between("1.2.3", "1.10.0"), "minor")
        self.assertEqual(v.level_between("1.2.3", "2.0.0"), "major")
        self.assertIsNone(v.level_between("1.2.3", "1.2.3"))

    def test_set_skill_version_inserts_when_missing(self) -> None:
        text = "---\nname: x\nmetadata:\n  task_type: open-ended\n---\nbody\n"
        out = v.set_skill_version(text, "1.0.0", "2026-12-05")
        self.assertEqual(v.skill_version_from_text(out), "1.0.0")
        self.assertIn('  last_updated: "2026-12-05"', out)
        self.assertTrue(out.endswith("---\nbody\n"))


class TestBumpSkill(unittest.TestCase):
    def test_bump_updates_frontmatter_table_and_version_info(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            r = run_script(BUMP, "--path", str(root), "skill", "alpha", "minor", "--date", "2026-12-05")
            self.assertEqual(r.returncode, 0, r.stdout)
            text = (root / "skills/alpha/SKILL.md").read_text(encoding="utf-8")
            self.assertEqual(v.skill_version_from_text(text), "1.1.0")
            self.assertIn("| Skill Version | 1.1.0 |", text)
            self.assertIn("| Last Updated | 2026-12-05 |", text)
            self.assertIn("| `alpha` v1.1.0 |", (root / ".claude/CLAUDE.md").read_text(encoding="utf-8"))

    def test_unversioned_skill_starts_at_1_0_0(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            r = run_script(BUMP, "--path", str(root), "skill", "beta", "patch")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("(none) -> 1.0.0", r.stdout)

    def test_skill_without_table_row_is_refused(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            _skill(root, "gamma", "1.0.0")
            r = run_script(BUMP, "--path", str(root), "skill", "gamma", "patch")
            self.assertEqual(r.returncode, 1)
            self.assertIn("no row for `gamma`", r.stdout)


class TestGate(unittest.TestCase):
    def _gate(self, root: Path) -> subprocess.CompletedProcess:
        return run_script(GATE, "--path", str(root), "--base", "main")

    def test_change_without_bump_fails(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            (root / "skills/alpha/notes.md").write_text("new\n", encoding="utf-8")
            r = self._gate(root)
            self.assertEqual(r.returncode, 1)
            self.assertIn("skills/alpha", r.stdout)
            self.assertIn("CHANGELOG.md", r.stdout)

    def test_change_with_bump_and_changelog_passes(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            (root / "skills/alpha/notes.md").write_text("new\n", encoding="utf-8")
            run_script(BUMP, "--path", str(root), "skill", "alpha", "patch")
            cl = root / "CHANGELOG.md"
            cl.write_text(cl.read_text().replace("## [Unreleased]\n", "## [Unreleased]\n\n- alpha notes\n"))
            r = self._gate(root)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_no_skill_change_passes(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            (root / "other.txt").write_text("x\n", encoding="utf-8")
            r = self._gate(root)
            self.assertEqual(r.returncode, 0, r.stdout)


class TestRelease(unittest.TestCase):
    def test_release_auto_takes_largest_skill_bump(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            run_script(BUMP, "--path", str(root), "skill", "alpha", "minor")
            cl = root / "CHANGELOG.md"
            cl.write_text(cl.read_text().replace("## [Unreleased]\n", "## [Unreleased]\n\n- alpha\n"))
            r = run_script(BUMP, "--path", str(root), "release", "auto", "--date", "2026-12-05")
            self.assertEqual(r.returncode, 0, r.stdout)
            # alpha went minor and beta gained its first version (counts as minor).
            self.assertIn("1.0.0 -> 1.1.0", r.stdout)
            self.assertIn("**Suite version**: 1.1.0", (root / ".claude/CLAUDE.md").read_text())
            self.assertEqual(json.loads((root / "package.json").read_text())["version"], "1.1.0")
            market = json.loads((root / ".claude-plugin/marketplace.json").read_text())
            self.assertEqual(market["plugins"][0]["version"], "1.1.0")
            readme = (root / "README.md").read_text()
            self.assertIn("version-v1.1.0-blue", readme)
            self.assertIn("releases/tag/v1.1.0", readme)
            changelog = cl.read_text()
            self.assertIn("## [Unreleased]\n\n## [1.1.0] - 2026-12-05\n\n- alpha\n", changelog)

    def test_release_with_empty_unreleased_is_refused(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _repo(root)
            r = run_script(BUMP, "--path", str(root), "release", "patch")
            self.assertEqual(r.returncode, 1)
            self.assertIn("nothing to release", r.stdout)


if __name__ == "__main__":
    unittest.main()
