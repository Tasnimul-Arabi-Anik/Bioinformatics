#!/usr/bin/env python3
"""Create a local demo project directory for UI/API development."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api" / "src"))

from services.storage_guard import create_project_layout  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projects-root", type=Path, default=Path("/mnt/storage/projects"))
    parser.add_argument("--user-id", default="user_dev_local")
    parser.add_argument("--title", default="Demo bacterial genomics project")
    parser.add_argument("--slug", default="demo-bacterial-genomics")
    args = parser.parse_args()
    storage = create_project_layout(args.projects_root, args.user_id, args.title, args.slug)
    print(storage.root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
