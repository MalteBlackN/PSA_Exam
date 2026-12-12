"""Shared helpers for screening mutmut candidates against TOML inputs."""

import json
import signal
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import libcst as cst
from mutmut.mutation import file_mutation
from mutmut.mutation.trampoline import get_mutant_under_test, set_mutant_under_test

from mutation_guided_runner import outputs_equal
from suts.generated_mutants import load_parser_package


SIMPLE_INPUTS = [
    "", "value = 1", "value = 0", "value = true", "value = false",
    "value = []", "value = [1]", "value = [1, 2]", "value = {}",
    "value = { key = 1 }", "value = 'a'", 'value = "hello"',
    'value = "a\\nb"', "a.b = 1", "[a]", "[a]\nx = 1",
    "value = 1 # comment", "value = 1.0", "value = 1979-05-27",
    "value = 07:32:00", "value = [", "value = {", "value =",
]


class WitnessTimeout(BaseException):
    pass


def build_catalog(source_dir: Path, package: str, filenames: tuple[str, ...]) -> list[dict[str, str]]:
    """Reconstruct mutmut IDs and operator types from the current source."""
    labels: dict[int, str] = {}
    original_create = file_mutation.MutationVisitor._create_mutations

    def labelled_create(visitor: Any, node: Any) -> None:
        operators = visitor._operators
        try:
            for operator in operators:
                visitor._operators = (operator,)
                before = len(visitor.mutations)
                original_create(visitor, node)
                for mutation in visitor.mutations[before:]:
                    labels[id(mutation)] = operator[1]
        finally:
            visitor._operators = operators

    catalog: list[dict[str, str]] = []
    file_mutation.MutationVisitor._create_mutations = labelled_create
    try:
        for filename in filenames:
            path = source_dir / f"{filename}.py"
            module, mutations, _, _ = file_mutation.create_mutations(
                str(path), path.read_text(encoding="utf-8")
            )
            groups = file_mutation.group_by_top_level_node(mutations)

            def add(function: cst.FunctionDef, class_name: str | None = None) -> None:
                mangled = file_mutation.mangle_function_name(
                    name=function.name.value, class_name=class_name
                )
                for index, mutation in enumerate(groups.get(function, []), 1):
                    catalog.append({
                        "mutmut_id": f"{package}.{filename}.{mangled}__mutmut_{index}",
                        "mutation_type": labels[id(mutation)],
                        "file": filename,
                        "function": f"{class_name}.{function.name.value}" if class_name else function.name.value,
                    })

            for statement in module.body:
                if isinstance(statement, cst.FunctionDef):
                    add(statement)
                elif isinstance(statement, cst.ClassDef) and isinstance(statement.body, cst.IndentedBlock):
                    for method in statement.body.body:
                        if isinstance(method, cst.FunctionDef):
                            add(method, statement.name.value)
    finally:
        file_mutation.MutationVisitor._create_mutations = original_create
    return catalog


def existing_ids(
    manifest_path: Path, catalog: list[dict[str, str]], prefixes: tuple[str, ...] = ()
) -> set[str]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_id = {entry["mutmut_id"]: entry["mutation_type"] for entry in catalog}
    excluded = set()
    for entry in manifest:
        mutant_id = entry["mutmut_id"]
        for prefix in prefixes:
            mutant_id = mutant_id.removeprefix(prefix)
        if by_id.get(mutant_id) != entry["mutation_type"]:
            raise ValueError(f"Manifest mutation does not match the current source: {entry['mutmut_id']}")
        excluded.add(mutant_id)
    return excluded


def load_cache(source_dir: Path, cache_dir: Path, filenames: tuple[str, ...], module_name: str):
    """Reject missing or stale instrumentation before screening any mutants."""
    for source in source_dir.glob("*.py"):
        cached = cache_dir / source.name
        if not cached.is_file():
            raise FileNotFoundError(f"Missing mutmut cache file: {cached}")
        code = source.read_text(encoding="utf-8")
        expected = (
            file_mutation.mutate_file_contents(str(source), code).code
            if source.stem in filenames else code
        )
        if cached.read_text(encoding="utf-8") != expected:
            raise ValueError(f"Mutmut cache does not match the current source: {cached}")
    return load_parser_package(cache_dir / "__init__.py", module_name)


def observe(parser: Callable[[str], Any], inp: str, parse_errors: tuple[type[BaseException], ...] = ()):
    try:
        return "return", parser(inp)
    except WitnessTimeout:
        return "timeout", None
    except parse_errors:
        return "return", None
    except Exception as error:
        return "raise", type(error).__name__


@contextmanager
def screening_context() -> Generator[None, None, None]:
    if not hasattr(signal, "setitimer") or not hasattr(signal, "SIGALRM"):
        raise RuntimeError("Screening requires a platform with SIGALRM and setitimer")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise RuntimeError("Cannot screen while another real-time alarm is active")
    previous_mutant = get_mutant_under_test()
    previous_handler = signal.getsignal(signal.SIGALRM)

    def timeout(_signum: int, _frame: Any) -> None:
        raise WitnessTimeout()

    signal.signal(signal.SIGALRM, timeout)
    try:
        set_mutant_under_test("")
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)
        set_mutant_under_test(previous_mutant)


def find_witness(
    parser: Callable[[str], Any],
    parse_errors: tuple[type[BaseException], ...],
    inputs: list[str],
    baseline: list[tuple[str, Any]],
    timeout_seconds: float,
    require_all: bool,
) -> int | None:
    if len(inputs) != len(baseline):
        raise ValueError("Inputs and baseline results must have the same length")
    first = None
    for index, (inp, original) in enumerate(zip(inputs, baseline)):
        try:
            signal.setitimer(signal.ITIMER_REAL, timeout_seconds)
            result = observe(parser, inp, parse_errors)
        except WitnessTimeout:
            return None
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        if result[0] == "timeout":
            return None
        if first is None and (original[0] != result[0] or not outputs_equal(original[1], result[1])):
            first = index
            if not require_all:
                break
    return first


def write_candidates(output: Path, candidates: list[dict[str, str]]) -> None:
    with output.open("x", encoding="utf-8") as file:
        json.dump(candidates, file, indent=2)
        file.write("\n")
