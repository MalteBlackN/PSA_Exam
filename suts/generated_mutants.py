"""Load isolated parser packages for generated mutants."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def load_parser_package(package_file: Path, module_name: str) -> ModuleType:
    if not package_file.is_file():
        raise FileNotFoundError(f"Missing generated parser: {package_file}")
    parser = sys.modules.get(module_name)
    if parser is not None and Path(parser.__file__).resolve() != package_file.resolve():
        raise ImportError(f"Module name already in use: {module_name}")
    if parser is None:
        spec = importlib.util.spec_from_file_location(
            module_name, package_file, submodule_search_locations=[str(package_file.parent)]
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
    return parser
