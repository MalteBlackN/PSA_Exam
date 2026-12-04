"""Load generated parser snapshots without sharing Python module state."""

import importlib.util
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any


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

        package_dir = ROOT / name / "tomli"
        package_file = package_dir / "__init__.py"
        if not package_file.is_file():
            raise FileNotFoundError(f"Missing generated parser: {package_file}")
        module_name = f"_psa_generated_{name}"
        parser = sys.modules.get(module_name)
        if parser is not None and Path(parser.__file__).resolve() != package_file.resolve():
            raise ImportError(f"Module name already in use: {module_name}")
        if parser is None:
            spec = importlib.util.spec_from_file_location(
                module_name, package_file, submodule_search_locations=[str(package_dir)]
            )
            if spec is None or spec.loader is None:
                raise ImportError(f"Cannot load generated parser: {package_file}")
            parser = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = parser
            loaded = False
            try:
                spec.loader.exec_module(parser)
                loaded = True
            finally:
                if not loaded:
                    for key in list(sys.modules):
                        if key == module_name or key.startswith(f"{module_name}."):
                            del sys.modules[key]
        mutants.append(GeneratedMutant(name, group, parser))
    return mutants
