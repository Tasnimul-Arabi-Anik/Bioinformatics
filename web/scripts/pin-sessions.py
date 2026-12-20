"""Operator-only import of linked thread histories into the active Codex profile."""

import json
import os
import shutil
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path.home() / ".local/share/bioresearch"
AREAS = {"Bacterial Genomics", "Metagenomics", "Phage Genomics"}


def validate(file, thread):
    if not file.is_file() or file.is_symlink():
        raise ValueError("Expected a regular rollout")
    with file.open("rb") as f:
        event = json.loads(f.readline(4194304))
    meta = event["payload"]
    if (
        event["type"] != "session_meta"
        or meta["id"] != thread
        or meta.get("model_provider") != "openai"
        or meta.get("dynamic_tools")
    ):
        raise ValueError("Unexpected session metadata")


def main():
    os.umask(0o077)
    source = Path(sys.argv[1]).resolve(strict=True) / "sessions"
    active = Path.home() / ".codex/sessions"
    pins = {}
    for line in sys.stdin:
        area, raw = line.strip().split("|")
        thread = str(UUID(raw))
        if area not in AREAS or area in pins or thread in pins.values():
            raise ValueError("Unexpected link")
        pins[area] = thread
    if not pins:
        raise ValueError("No links supplied")
    ROOT.mkdir(parents=True, exist_ok=True)
    for area, thread in pins.items():
        (src,) = source.glob("*/*/*/rollout-*-" + thread + ".jsonl")
        validate(src, thread)
        dst = active / src.relative_to(source)
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            temp = dst.with_suffix(".import")
            with src.open("rb") as f, temp.open("xb") as out:
                shutil.copyfileobj(f, out)
            try:
                os.link(temp, dst)
            finally:
                temp.unlink()
        validate(dst, thread)
        print(area, "ready")
    temp = ROOT / "threads.tmp"
    with temp.open("x") as out:
        json.dump(pins, out)
    temp.replace(ROOT / "threads.json")


if __name__ == "__main__":
    main()
