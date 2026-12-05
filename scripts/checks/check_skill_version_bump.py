#!/usr/bin/env python3
"""Gate: a PR that changes a skill must bump that skill's version.

For every `skills/<name>/` with a changed file relative to the merge base
with `--base` (default: `origin/$GITHUB_BASE_REF` in a pull_request run, else
`origin/main`):

  1. `skills/<name>/SKILL.md` declares `metadata.version`;
  2. that version is greater than the one at the merge base (a new skill
     only needs a version);
  3. CHANGELOG.md is changed too (an entry under `## [Unreleased]`).

Fix with `python3 scripts/tooling/bump_version.py skill <name> <level>`.
A PR that only moves paths or fixes typos across many skills can carry the
`skip-version-bump` label; the workflow then skips this gate.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.tooling.bump_version import skill_bump_problems  # noqa: E402
from scripts.tooling.versioning import VersionError  # noqa: E402


def main() -> int:
    default_base = (
        f"origin/{os.environ['GITHUB_BASE_REF']}"
        if os.environ.get("GITHUB_BASE_REF")
        else "origin/main"
    )
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--base", default=default_base)
    args = parser.parse_args()
    try:
        problems = skill_bump_problems(args.path.resolve(), args.base)
    except VersionError as exc:
        print(f"Skill version bump check could not run: {exc}")
        return 1
    if problems:
        print("Skill version bump check failed:")
        for p in problems:
            print(f"- {p}")
        print("Versioning rules: CONTRIBUTING.md, 'Versioning'.")
        return 1
    print("Skill version bump check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
