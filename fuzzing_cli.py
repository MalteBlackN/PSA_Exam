"""Parse and validate the fuzzing experiment command line."""

import argparse
from pathlib import Path

from fuzzing_setup import (
    STRATEGY_CONFIGS,
    TOMLI_DEFAULT_STRATEGIES,
    TOMLKIT_DEFAULT_STRATEGIES,
    StrategyConfig,
)

# Parse and validate command-line arguments for the fuzzing experiment.
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare grammar-, coverage-, and mutation-guided TOML fuzzing."
    )
    parser.add_argument("--sut", choices=("tomli", "tomlkit"), default="tomli")
    parser.add_argument("--trials", type=int, default=2000)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--strategies", nargs="+", choices=tuple(STRATEGY_CONFIGS), metavar="NAME",
                        help="Existing named combinations; cannot be combined with component flags")
    parser.add_argument("--fuzzer", choices=("grammar", "coverage", "mutation"),
                        help="Run one fuzzer instead of the default comparison")
    parser.add_argument("--mutator", choices=("base", "toml"),
                        help="Guided-fuzzer mutator (default: toml)")
    parser.add_argument("--scheduler", choices=("power", "afl", "rarity", "score", "validity"),
                        help="Guided-fuzzer scheduler (default: afl for coverage, rarity for mutation)")
    args = parser.parse_args(argv)

    if args.strategies and (args.fuzzer or args.mutator or args.scheduler):
        parser.error("--strategies cannot be combined with --fuzzer, --mutator, or --scheduler")
    if not args.fuzzer and (args.mutator or args.scheduler):
        parser.error("--mutator and --scheduler require --fuzzer")
    if args.fuzzer == "grammar" and (args.mutator or args.scheduler):
        parser.error("grammar does not use a mutator or scheduler")

    if args.fuzzer:
        if args.fuzzer == "grammar":
            selected = StrategyConfig("grammar")
        else:
            selected = StrategyConfig(
                args.fuzzer,
                args.mutator or "toml",
                args.scheduler or ("afl" if args.fuzzer == "coverage" else "rarity"),
            )
        matches = [name for name, config in STRATEGY_CONFIGS.items() if config == selected]
        if not matches:
            parser.error(f"scheduler {selected.scheduler!r} is not compatible with {args.fuzzer}")
        args.strategies = (matches[0],)
    else:
        args.strategies = tuple(args.strategies) if args.strategies else (
            TOMLKIT_DEFAULT_STRATEGIES if args.sut == "tomlkit" else TOMLI_DEFAULT_STRATEGIES
        )
    args.output_dir = args.output_dir or Path(
        "fuzzing_outputs/tomlkit" if args.sut == "tomlkit" else "fuzzing_outputs/report_fresh"
    )
    return args
