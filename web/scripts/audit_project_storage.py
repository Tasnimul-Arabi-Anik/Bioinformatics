#!/usr/bin/env python3
"""Audit project storage root without reading private project data."""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/mnt/storage/projects"))
    args = parser.parse_args()
    root = args.root
    status = "PASS" if root.exists() and root.is_dir() else "WARN"
    user_dirs = sorted(path for path in root.glob("user_*") if path.is_dir()) if root.exists() else []
    print(f"STATUS	{status}")
    print(f"ROOT	{root}")
    print(f"USER_DIRS	{len(user_dirs)}")
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
