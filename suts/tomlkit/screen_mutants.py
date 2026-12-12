"""Screen unused TOMLKit mutants for distinguishing witnesses."""

import argparse
import importlib
import random
from pathlib import Path

from mutmut.mutation.trampoline import set_mutant_under_test

from suts.screening import (
    SIMPLE_INPUTS, build_catalog, existing_ids, find_witness, load_cache,
    observe, screening_context, write_candidates,
)
from suts.tomlkit.sut.harness import tomlkit_parser


SUT = Path(__file__).resolve().parent
FILES = ("_compat", "_utils", "api", "container", "exceptions", "items", "parser", "source")
TYPES = (
    "string.wrap", "operator", "keyword", "operator.unary", "number",
    "assignment", "assignment.augmented", "argument.removal", "name",
    "string.upper", "if_expression",
)
EDGE_INPUTS = [
    'value = "\\u0041"', 'value = "\\U0010FFFF"', 'value = "\\uD800"',
    'value = """a\\\n  b"""', "value = '''a\nb'''",
    "a = [true, false]", "value = [1, 2,]", "value = [1,\n# hi\n2]",
    "value = { dotted.key = 1, nested = { x = 2 } }",
    '"a".b = 1', "'key name' = 1", "[a]\n[a]",
    "[a]\n[a.b]\nx = 1", "a = 1\na = 2", "a.b = 1\na = 2",
    "[[items]]\nvalue = 1\n[[items]]\nvalue = 2", "value = 1 # comment\n",
    "value = 1979-05-27T07:32:00Z", "value = 1979-05-27t07:32:00.999999-07:00",
    "value = 1e2", "value = nan", "value = -inf", "value = +1",
    "value = 0xFF", "value = 1_000", "value = 0o755", "value = 0b1010",
    "value = 2024-02-29", "value = 2023-02-29", "value = 23:59:59.999",
    'value = "\\e"', 'value = "bad\\q"', "a = { b = 1, b = 2 }",
    "a = { b.c = 1, b = 2 }", "a = 01", "a = truefalse",
    "x = 1\nx = 2", "x = [1, 'a']", "[x]\ny=1\n[x.y]\nz=2",
]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New JSON output file")
    parser.add_argument("--file", choices=FILES, help="Screen only this TOMLKit source file")
    parser.add_argument("--mutation-type", choices=TYPES, help="Screen only this mutation type")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")

    source = SUT / "sut" / "tomlkit"
    catalog = build_catalog(source, "sut.tomlkit", FILES)
    excluded = existing_ids(SUT / "generated_mutants" / "manifest.json", catalog)
    filenames = (args.file,) if args.file else FILES
    inputs = SIMPLE_INPUTS + EDGE_INPUTS
    randomizer = random.Random(39624)
    selected: list[dict[str, str]] = []

    with screening_context():
        cache = load_cache(source, SUT / ".mutmut-cache/sut/tomlkit", FILES, "_screen_tomlkit")
        errors = importlib.import_module("_screen_tomlkit.exceptions")
        parse_errors = (errors.ParseError, errors.KeyAlreadyPresent)
        baseline = [observe(tomlkit_parser, inp) for inp in inputs]
        for filename in filenames:
            for kind in (args.mutation_type,) if args.mutation_type else TYPES:
                choices = [
                    entry for entry in catalog
                    if entry["file"] == filename and entry["mutation_type"] == kind
                    and entry["mutmut_id"] not in excluded
                ]
                randomizer.shuffle(choices)
                found = []
                seen_functions = set()
                for entry in choices:
                    set_mutant_under_test(
                        entry["mutmut_id"].replace("sut.tomlkit", "_screen_tomlkit", 1)
                    )
                    witness = find_witness(
                        lambda text: cache.parse(text).unwrap(), parse_errors,
                        inputs, baseline, 0.1, require_all=False,
                    )
                    if witness is not None:
                        found.append(dict(
                            entry, witness=inputs[witness],
                            witness_class="simple" if witness < len(SIMPLE_INPUTS) else "edge",
                        ))
                        seen_functions.add(entry["function"])
                        if len(found) >= 12 and len(seen_functions) >= 4:
                            break
                print(filename, kind, "candidates", len(choices), "witnessed", len(found),
                      "functions", len(seen_functions), flush=True)
                selected.extend(found)

    write_candidates(args.output, selected)
    print(f"Saved {len(selected)} candidates to {args.output}")


if __name__ == "__main__":
    main()
