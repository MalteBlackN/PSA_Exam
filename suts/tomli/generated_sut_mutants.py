"""Load generated parser snapshots without sharing Python module state."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from suts.generated_mutants import load_parser_package


ROOT = Path(__file__).resolve().parent / "generated_mutants"


@dataclass(frozen=True)
class GeneratedMutant:
    name: str
    group: str
    parser: ModuleType

    def loads(self, inp: str) -> Any:
        try:
            return self.parser.loads(inp)
        except self.parser.TOMLDecodeError:
            return None


def load_generated_mutants() -> list[GeneratedMutant]:
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    mutants = []
    seen = set()
    for entry in manifest:
        name = entry["name"]
        group = entry["group"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError(f"Invalid generated mutant name: {name!r}")
        if name in seen:
            raise ValueError(f"Duplicate generated mutant name: {name}")
        if group not in ("training", "heldout"):
            raise ValueError(f"Invalid group for {name}: {group!r}")
        seen.add(name)

        package_file = ROOT / name / "tomli" / "__init__.py"
        parser = load_parser_package(package_file, f"_psa_generated_{name}")
        mutants.append(GeneratedMutant(name, group, parser))
    return mutants
