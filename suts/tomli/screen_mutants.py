"""Screen unused TOMLI mutants for distinguishing witnesses."""

import argparse
import random
from collections import Counter
from pathlib import Path

from mutmut.mutation.trampoline import set_mutant_under_test

from suts.screening import (
    SIMPLE_INPUTS, build_catalog, existing_ids, find_witness, load_cache,
    observe, screening_context, write_candidates,
)
from suts.tomli.sut.harness import toml_parser


ROOT = Path(__file__).resolve().parents[2]
SUT = Path(__file__).resolve().parent
TYPES = ("if_expression", "string.lower", "string.upper", "string.method.swap")
EDGE_INPUTS = [
    'value = "\\u0041"', 'value = "\\U0010FFFF"', 'value = "\\uD800"',
    'value = "\\U00110000"', 'value = """a\\\n  b"""',
    "value = '''a\nb'''", 'value = """hello""""', "value = '''hello'''''",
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
]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New JSON output file")
    parser.add_argument("--mutation-type", choices=TYPES, help="Screen only this mutation type")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")

    source = SUT / "sut" / "tomli"
    catalog = build_catalog(source, "sut.tomli", ("_parser",))
    excluded = existing_ids(
        SUT / "generated_mutants" / "manifest.json", catalog, ("suts.tomli.", "toml_sut.")
    )
    cache_root = ROOT / ".mutmut-cache"
    cache_dirs = (
        cache_root / "suts/tomli/sut/tomli",
        cache_root / "toml_sut/sut/tomli",
        cache_root / "sut/tomli",
    )
    cache_dir = next((path for path in cache_dirs if (path / "_parser.py").is_file()), None)
    if cache_dir is None:
        raise FileNotFoundError("No TOMLI mutmut cache found; run mutmut from the repository root")

    inputs = SIMPLE_INPUTS + EDGE_INPUTS
    randomizer = random.Random(39624)
    selected: list[dict[str, str]] = []
    with screening_context():
        cache = load_cache(source, cache_dir, ("_parser",), "_screen_tomli")
        baseline = [observe(toml_parser, inp) for inp in inputs]
        for kind in (args.mutation_type,) if args.mutation_type else TYPES:
            available = [
                entry for entry in catalog
                if entry["mutation_type"] == kind and entry["mutmut_id"] not in excluded
            ]
            randomizer.shuffle(available)
            found = []
            for entry in available:
                set_mutant_under_test(entry["mutmut_id"].replace("sut.tomli", "_screen_tomli", 1))
                witness = find_witness(
                    cache.loads, (cache.TOMLDecodeError,), inputs, baseline, 0.05, require_all=True
                )
                if witness is not None:
                    found.append({
                        "mutmut_id": entry["mutmut_id"],
                        "mutation_type": kind,
                        "witness": inputs[witness],
                        "witness_class": "simple" if witness < len(SIMPLE_INPUTS) else "edge",
                    })
                if len(found) >= 70 and sum(item["witness_class"] == "edge" for item in found) >= 4:
                    break
            print(kind, "candidates", len(available), "witnessed", len(found),
                  "classes", dict(Counter(item["witness_class"] for item in found)), flush=True)
            selected.extend(found)

    write_candidates(args.output, selected)
    print(f"Saved {len(selected)} candidates to {args.output}")


if __name__ == "__main__":
    main()
