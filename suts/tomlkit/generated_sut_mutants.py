"""Load generated TOMLKit snapshots without sharing Python module state."""

import importlib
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
    mutation_type: str
    witness: str
    parser: ModuleType
    parse_errors: tuple[type[BaseException], ...]

    def loads(self, inp: str) -> Any:
        try:
            return self.parser.parse(inp).unwrap()
        except self.parse_errors:
            return None


def load_generated_mutants() -> list[GeneratedMutant]:
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    mutants = []
    seen = set()
    for entry in manifest:
        name = entry["name"]
        group = entry["group"]
        mutation_type = entry["mutation_type"]
        mutmut_id = entry["mutmut_id"]
        witness = entry["witness"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError(f"Invalid generated mutant name: {name!r}")
        if name in seen:
            raise ValueError(f"Duplicate generated mutant name: {name}")
        if group not in ("training", "heldout"):
            raise ValueError(f"Invalid group for {name}: {group!r}")
        if not isinstance(mutation_type, str) or not mutation_type:
            raise ValueError(f"Invalid mutation type for {name}: {mutation_type!r}")
        if not isinstance(mutmut_id, str) or not mutmut_id:
            raise ValueError(f"Invalid mutmut ID for {name}: {mutmut_id!r}")
        if not isinstance(witness, str):
            raise ValueError(f"Invalid witness for {name}: {witness!r}")
        seen.add(name)

        package_file = ROOT / name / "tomlkit" / "__init__.py"
        module_name = f"_psa_tomlkit_generated_{name}"
        parser = load_parser_package(package_file, module_name)

        exceptions = importlib.import_module(f"{module_name}.exceptions")
        mutants.append(
            GeneratedMutant(
                name,
                group,
                mutation_type,
                witness,
                parser,
                (exceptions.ParseError, exceptions.KeyAlreadyPresent),
            )
        )
    return mutants
