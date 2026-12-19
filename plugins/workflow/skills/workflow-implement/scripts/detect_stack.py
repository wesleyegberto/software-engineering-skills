#!/usr/bin/env python3
"""Stacks and projects of a repository, as JSON. Standard library only.

    detect_stack.py [repo] [--feature-folder DIR]

The root and, in a monorepo, the packages below it (3 levels). Each project: folder, stack, agent, session
folder (`.<stack>-dev`), artifacts folder and test command. With --feature-folder, the `## Projects` table
of its `codebase-analysis.md` wins over detection. An empty list means no stack was recognized.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wfcore import plan  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", nargs="?", type=Path, default=Path("."))
    ap.add_argument("--feature-folder", type=Path)
    a = ap.parse_args(argv)
    print(json.dumps(plan.project_report(a.feature_folder.resolve() if a.feature_folder else None,
                                         a.repo.resolve()), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
