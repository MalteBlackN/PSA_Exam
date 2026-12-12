"""Export the selected mutmut mutations into separate TOML parser snapshots."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOML_ROOT = Path(__file__).resolve().parent
ROOT = TOML_ROOT.parents[1]
OUTPUT = TOML_ROOT / "generated_mutants"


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
    cache = ROOT / ".mutmut-cache"
    if (cache / "suts" / "tomli" / "sut" / "tomli" / "_parser.py").is_file():
        source_dir = Path("suts/tomli/sut")
        config = ROOT / "pyproject.toml"
    elif (cache / "toml_sut" / "sut" / "tomli" / "_parser.py").is_file():
        source_dir = Path("toml_sut/sut")
        config = cache / "pyproject.toml"
    elif (cache / "sut" / "tomli" / "_parser.py").is_file():
        source_dir = Path("sut")
        config = cache / "pyproject.toml"
    else:
        raise FileNotFoundError(
            "Run 'mutmut run' from the repository root to generate a cache "
            "for suts/tomli/sut first"
        )
    if not config.is_file():
        raise FileNotFoundError(f"Missing mutmut configuration for cache: {config}")

    with tempfile.TemporaryDirectory(prefix="mutmut-export-") as directory:
        workspace = Path(directory)
        shutil.copytree(cache, workspace / ".mutmut-cache")
        shutil.copy2(config, workspace / "pyproject.toml")

        for entry, destination in zip(manifest, destinations):
            shutil.copytree(
                TOML_ROOT / "sut",
                workspace / source_dir,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            mutant_id = entry["mutmut_id"]
            for prefix in ("suts.tomli.", "toml_sut."):
                mutant_id = mutant_id.removeprefix(prefix)
            if not mutant_id.startswith("sut.tomli."):
                raise ValueError(f"Invalid TOMLI mutant ID: {mutant_id}")
            if source_dir == Path("suts/tomli/sut"):
                mutant_id = "suts.tomli." + mutant_id
            elif source_dir == Path("toml_sut/sut"):
                mutant_id = "toml_sut." + mutant_id
            subprocess.run(
                [sys.executable, "-m", "mutmut", "apply", mutant_id],
                cwd=workspace,
                check=True,
            )
            shutil.copytree(
                workspace / source_dir / "tomli", destination / "tomli"
            )
            shutil.rmtree(workspace / source_dir)
            print(f"Exported {entry['name']}: {mutant_id}")


if __name__ == "__main__":
    main()
