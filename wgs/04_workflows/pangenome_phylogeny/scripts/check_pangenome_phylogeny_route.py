#!/usr/bin/env python3
"""Check pangenome/phylogeny route readiness in the WGS workspace."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve()
if SCRIPT_PATH.parent.name == "09_scripts":
    ROOT = SCRIPT_PATH.parents[1]
else:
    ROOT = SCRIPT_PATH.parents[3]
WORKFLOW = ROOT / "04_workflows" / "pangenome_phylogeny"
KNOWN_PANAROO_ENV = Path("/home/ai-pc/miniconda3/envs/panaroo_env")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print JSON only.")
    return parser.parse_args()


def exists(path: Path) -> str:
    return "PRESENT" if path.exists() else "MISSING"


def command_status(name: str) -> dict[str, str]:
    path = shutil.which(name)
    return {"status": "PRESENT" if path else "MISSING", "path": path or ""}


def main() -> None:
    args = parse_args()
    checks = {
        "workflow_dir": {"status": exists(WORKFLOW), "path": str(WORKFLOW)},
        "env_yaml": {"status": exists(WORKFLOW / "envs" / "pangenome_phylogeny.yml"), "path": str(WORKFLOW / "envs" / "pangenome_phylogeny.yml")},
        "run_wrapper": {"status": exists(ROOT / "09_scripts" / "run_pangenome_phylogeny.sh"), "path": str(ROOT / "09_scripts" / "run_pangenome_phylogeny.sh")},
        "figure_script": {"status": exists(WORKFLOW / "scripts" / "generate_pangenome_phylogeny_figures.py"), "path": str(WORKFLOW / "scripts" / "generate_pangenome_phylogeny_figures.py")},
        "known_panaroo_env": {"status": exists(KNOWN_PANAROO_ENV), "path": str(KNOWN_PANAROO_ENV)},
        "known_panaroo_bin": {"status": exists(KNOWN_PANAROO_ENV / "bin" / "panaroo"), "path": str(KNOWN_PANAROO_ENV / "bin" / "panaroo")},
        "known_iqtree_bin": {"status": exists(KNOWN_PANAROO_ENV / "bin" / "iqtree"), "path": str(KNOWN_PANAROO_ENV / "bin" / "iqtree")},
        "path_panaroo": command_status("panaroo"),
        "path_iqtree": command_status("iqtree"),
        "path_iqtree2": command_status("iqtree2"),
        "path_roary": command_status("roary"),
    }
    core_ready = checks["workflow_dir"]["status"] == "PRESENT" and checks["known_panaroo_bin"]["status"] == "PRESENT" and checks["known_iqtree_bin"]["status"] == "PRESENT"
    result = {
        "route": "pangenome_phylogeny",
        "status": "READY_FOR_PANAROO_CORE_AND_SNP" if core_ready else "NEEDS_ENVIRONMENT_SETUP",
        "checks": checks,
        "notes": [
            "Roary is optional; install/activate envs/pangenome_phylogeny.yml if Roary comparator is needed.",
            "The bundled Python SNP extractor means snp-sites is not required.",
            "No large databases are required; shared database policy still points to /mnt/storage/db for other WGS routes.",
        ],
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Route status: {result['status']}")
        for name, check in checks.items():
            print(f"{name}\t{check['status']}\t{check['path']}")


if __name__ == "__main__":
    main()
