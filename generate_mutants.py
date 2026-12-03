"""Export the selected mutmut mutations into separate TOML parser snapshots."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "generated_mutants"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="Manifest names to export (default: all)")
    args = parser.parse_args()
    manifest = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
    known = set()
    for entry in manifest:
        name = entry["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError(f"Invalid generated mutant name: {name!r}")
        if name in known:
            raise ValueError(f"Duplicate generated mutant name: {name}")
        known.add(name)
    if args.names:
        unknown = set(args.names) - known
        if unknown:
            parser.error(f"Unknown mutant names: {', '.join(sorted(unknown))}")
        manifest = [entry for entry in manifest if entry["name"] in args.names]
    destinations = [OUTPUT / entry["name"] for entry in manifest]
    for destination in destinations:
        if destination.exists():
            raise FileExistsError(f"Refusing to overwrite {destination}")
    if not (ROOT / ".mutmut-cache").is_dir():
        raise FileNotFoundError("Run 'mutmut run' to generate .mutmut-cache first")

    with tempfile.TemporaryDirectory(prefix="mutmut-export-") as directory:
        workspace = Path(directory)
        shutil.copytree(ROOT / ".mutmut-cache", workspace / ".mutmut-cache")
        shutil.copy2(ROOT / "pyproject.toml", workspace / "pyproject.toml")

        for entry, destination in zip(manifest, destinations):
            shutil.copytree(
                ROOT / "sut",
                workspace / "sut",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            subprocess.run(
                [sys.executable, "-m", "mutmut", "apply", entry["mutmut_id"]],
                cwd=workspace,
                check=True,
            )
            shutil.copytree(workspace / "sut" / "tomli", destination / "tomli")
            shutil.rmtree(workspace / "sut")
            print(f"Exported {entry['name']}: {entry['mutmut_id']}")


if __name__ == "__main__":
    main()
