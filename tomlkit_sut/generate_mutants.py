"""Export selected mutmut mutations into separate TOMLKit snapshots."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TOML_ROOT = Path(__file__).resolve().parent
OUTPUTS = {
    "witnessed": TOML_ROOT / "generated_mutants",
    "survivors": TOML_ROOT / "generated_mutants_survivors",
}
CACHE = TOML_ROOT / ".mutmut-cache"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cohort",
        choices=tuple(OUTPUTS),
        default="witnessed",
        help="Mutant cohort to export",
    )
    parser.add_argument("names", nargs="*", help="Manifest names to export (default: all)")
    args = parser.parse_args()
    output = OUTPUTS[args.cohort]
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    known = set()
    for entry in manifest:
        name = entry["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError(f"Invalid generated mutant name: {name!r}")
        if name in known:
            raise ValueError(f"Duplicate generated mutant name: {name}")
        if not isinstance(entry.get("mutmut_id"), str):
            raise ValueError(f"Missing mutmut_id for generated mutant: {name}")
        known.add(name)
    if args.names:
        unknown = set(args.names) - known
        if unknown:
            parser.error(f"Unknown mutant names: {', '.join(sorted(unknown))}")
        manifest = [entry for entry in manifest if entry["name"] in args.names]
    destinations = [output / entry["name"] for entry in manifest]
    for destination in destinations:
        if destination.exists():
            raise FileExistsError(f"Refusing to overwrite {destination}")
    if not (CACHE / "sut" / "tomlkit" / "parser.py").is_file():
        raise FileNotFoundError(
            "Run 'mutmut run' from tomlkit_sut to generate its mutation cache first"
        )

    with tempfile.TemporaryDirectory(prefix="mutmut-tomlkit-export-") as directory:
        workspace = Path(directory)
        shutil.copytree(CACHE, workspace / ".mutmut-cache")
        shutil.copy2(TOML_ROOT / "pyproject.toml", workspace / "pyproject.toml")

        for entry, destination in zip(manifest, destinations):
            shutil.copytree(
                TOML_ROOT / "sut",
                workspace / "sut",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            mutant_id = entry["mutmut_id"]
            subprocess.run(
                [sys.executable, "-m", "mutmut", "apply", mutant_id],
                cwd=workspace,
                check=True,
            )
            shutil.copytree(workspace / "sut" / "tomlkit", destination / "tomlkit")
            shutil.rmtree(workspace / "sut")
            printable_id = mutant_id.encode("ascii", "backslashreplace").decode("ascii")
            print(f"Exported {entry['name']}: {printable_id}")


if __name__ == "__main__":
    main()
