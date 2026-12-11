"""Run a reproducible comparison of TOML fuzzing strategies."""

import argparse
import csv
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Callable, Literal

from fuzzingbook.fuzzingbook.GreyboxFuzzer import (
    AFLFastSchedule,
    CountingGreyboxFuzzer,
    GreyboxFuzzer,
    Mutator,
    MutationRaritySchedule,
    MutationScoreSchedule,
    MutationValiditySchedule,
    PowerSchedule,
)
from fuzzingbook.fuzzingbook.MutationFuzzer import FunctionCoverageRunner

from abnf_to_book import ABNFGrammarFuzzer, TOML_CHARACTER_RANGES, TOML_GRAMMAR
from toml_sut.generated_sut_mutants import load_generated_mutants
from mutation_guided_runner import MutationGuidedRunner
from toml_sut.sut.harness import toml_parser
from toml_sut.toml_mutator import TomlMutator
from toml_sut.tomli_mutants import load_mutants

Strategy = Literal[
    "grammar", "coverage", "coverage_uniform", "coverage_base", "coverage_base_uniform",
    "mutation", "mutation_uniform",
    "mutation_score", "mutation_validity", "mutation_base", "mutation_base_uniform",
]
STRATEGIES: tuple[Strategy, ...] = (
    "grammar", "coverage", "coverage_uniform", "coverage_base", "coverage_base_uniform",
    "mutation", "mutation_uniform",
    "mutation_score", "mutation_validity", "mutation_base", "mutation_base_uniform",
)
SUTName = Literal["tomli", "tomlkit"]
MutantCohort = Literal["witnessed", "survivors"]
TOMLKIT_STRATEGIES: tuple[Strategy, ...] = ("grammar", "coverage", "mutation", "mutation_score")
SEED_COUNT = 20
PROJECT_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class SUTConfig:
    parser: Callable[[str], Any]
    mutator: Callable[[], Any]
    load_manual_mutants: Callable[[], list[Any]]
    load_generated_mutants: Callable[[], list[Any]]
    coverage_source: str


def _sut_config(sut: SUTName, mutant_cohort: MutantCohort = "witnessed") -> SUTConfig:
    if sut == "tomli":
        if mutant_cohort != "witnessed":
            raise ValueError("The survivors cohort is available only for TOMLKit")
        return SUTConfig(
            toml_parser,
            TomlMutator,
            load_mutants,
            load_generated_mutants,
            "toml_sut.sut.tomli",
        )
    if sut == "tomlkit":
        from tomlkit_sut.generated_sut_mutants import (
            load_generated_mutants as load_tomlkit_generated,
        )
        from tomlkit_sut.sut.harness import tomlkit_parser
        from tomlkit_sut.toml_mutator import TomlMutator as TomlkitMutator
        from tomlkit_sut.tomlkit_mutants import load_mutants as load_tomlkit_manual

        return SUTConfig(
            tomlkit_parser,
            TomlkitMutator,
            load_tomlkit_manual,
            partial(load_tomlkit_generated, cohort=mutant_cohort),
            "tomlkit_sut.sut.tomlkit",
        )
    raise ValueError(f"Unknown SUT: {sut}")


@dataclass(frozen=True)
class CorpusScore:
    input_count: int
    unique_input_count: int
    valid_input_count: int
    training_mutants_killed: int
    training_kill_events: int
    heldout_mutants_killed: int
    heldout_kill_events: int
    generated_heldout_mutants_killed: int

    @property
    def validity_pct(self) -> float:
        if not self.input_count:
            return 0.0
        return 100 * self.valid_input_count / self.input_count


def generate_initial_seeds(seed: int, count: int = SEED_COUNT) -> list[str]:
    random.seed(seed)
    fuzzer = ABNFGrammarFuzzer(
        TOML_GRAMMAR,
        TOML_CHARACTER_RANGES,
        min_nonterminals=3,
        max_nonterminals=10,
    )
    return [fuzzer.fuzz() for _ in range(count)]


def run_strategy(
    strategy: Strategy,
    seeds: list[str],
    run_seed: int,
    trials: int,
    training_mutants: list[Any],
    time_budget_seconds: float | None = None,
    sut: SUTName = "tomli",
) -> tuple[list[str], float, int | None]:
    """Return inputs, fuzzing time, and final guided population size (if any).

    The population includes initial seeds retained for distinct feedback sets.
    """
    random.seed(run_seed)
    started = time.perf_counter()
    sut_config = _sut_config(sut)

    if strategy == "grammar":
        fuzzer = ABNFGrammarFuzzer(
            TOML_GRAMMAR,
            TOML_CHARACTER_RANGES,
            min_nonterminals=3,
            max_nonterminals=10,
        )
        if time_budget_seconds is None:
            inputs = [fuzzer.fuzz() for _ in range(trials)]
        else:
            inputs = []
            while time.perf_counter() - started < time_budget_seconds:
                inp = fuzzer.fuzz()
                sut_config.parser(inp)
                inputs.append(inp)
        retained_seed_count = None
    else:
        if strategy in ("coverage", "coverage_uniform", "coverage_base", "coverage_base_uniform"):
            runner = FunctionCoverageRunner(sut_config.parser)
            fuzzer = CountingGreyboxFuzzer(
                seeds=seeds,
                mutator=Mutator() if strategy in ("coverage_base", "coverage_base_uniform") else sut_config.mutator(),
                schedule=PowerSchedule() if strategy in ("coverage_uniform", "coverage_base_uniform") else AFLFastSchedule(2),
            )
        else:
            if strategy == "mutation_validity":
                input_validity: dict[str, bool] = {}

                def recording_toml_parser(inp: str) -> Any:
                    input_validity[inp] = False
                    result = sut_config.parser(inp)
                    input_validity[inp] = result is not None
                    return result

                runner = MutationGuidedRunner(recording_toml_parser, training_mutants)
                schedule = MutationValiditySchedule(len(training_mutants), input_validity)
            else:
                runner = MutationGuidedRunner(sut_config.parser, training_mutants)
                if strategy == "mutation_score":
                    schedule = MutationScoreSchedule(len(training_mutants))
                elif strategy in ("mutation_uniform", "mutation_base_uniform"):
                    schedule = PowerSchedule()
                else:
                    schedule = MutationRaritySchedule(runner.mutant_kill_scores)
            fuzzer = GreyboxFuzzer(
                seeds=seeds,
                mutator=Mutator() if strategy in ("mutation_base", "mutation_base_uniform") else sut_config.mutator(),
                schedule=schedule,
            )
    
        if time_budget_seconds is None:
            fuzzer.runs(runner, trials=trials)
        else:
            while time.perf_counter() - started < time_budget_seconds:
                fuzzer.run(runner)
        inputs = list(fuzzer.inputs)
        retained_seed_count = len(fuzzer.population)

    if time_budget_seconds is not None and not inputs:
        raise ValueError(f"No inputs completed within the time budget for {strategy}")
    return inputs, time.perf_counter() - started, retained_seed_count


def score_corpus(
    inputs: list[str],
    mutants: list[Any],
    training_mutant_count: int,
    sut: SUTName = "tomli",
    manual_mutant_count: int = 0,
) -> CorpusScore:
    if not 0 < training_mutant_count < len(mutants):
        raise ValueError("Need at least one training mutant and one held-out mutant")
    if not 0 <= manual_mutant_count < len(mutants) - training_mutant_count:
        raise ValueError("Need at least one generated held-out mutant")

    parser = _sut_config(sut).parser
    runner = MutationGuidedRunner(parser, mutants)
    valid_input_count = 0
    killed_mutants: set[int] = set()
    for inp in inputs:
        if parser(inp) is not None:
            valid_input_count += 1
        runner.run(inp)
        killed_mutants.update(runner.coverage())
    training_killed = len(killed_mutants.intersection(range(training_mutant_count)))
    heldout_killed = len(killed_mutants) - training_killed
    training_kill_events = sum(
        runner.mutant_kill_scores[:training_mutant_count]
    )
    heldout_kill_events = sum(runner.mutant_kill_scores[training_mutant_count:])

    return CorpusScore(
        input_count=len(inputs),
        unique_input_count=len(set(inputs)),
        valid_input_count=valid_input_count,
        training_mutants_killed=training_killed,
        training_kill_events=training_kill_events,
        heldout_mutants_killed=heldout_killed,
        heldout_kill_events=heldout_kill_events,
        generated_heldout_mutants_killed=sum(
            index >= training_mutant_count + manual_mutant_count for index in killed_mutants
        ),
    )


def write_inputs(output_file: Path, inputs: list[str]) -> Path:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        "".join(f"{index}: {inp!r}\n" for index, inp in enumerate(inputs, 1)),
        encoding="utf-8",
    )
    return output_file


def measure_line_coverage(
    input_file: Path,
    html_output_dir: Path | None = None,
    sut: SUTName = "tomli",
) -> float:
    coverage_source = _sut_config(sut).coverage_source
    with tempfile.TemporaryDirectory(prefix="toml-fuzz-coverage-") as directory:
        temporary_path = Path(directory)
        coverage_file = temporary_path / ".coverage"
        json_file = temporary_path / "coverage.json"
        environment = os.environ.copy()
        environment["COVERAGE_FILE"] = str(coverage_file)

        subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "run",
                f"--source={coverage_source}",
                str(PROJECT_ROOT / "measure_sut.py"),
                "--sut",
                sut,
                str(input_file.resolve()),
            ],
            check=True,
            cwd=PROJECT_ROOT,
            env=environment,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "json",
                "--data-file",
                str(coverage_file),
                "-o",
                str(json_file),
            ],
            check=True,
            cwd=PROJECT_ROOT,
            env=environment,
        )
        report = json.loads(json_file.read_text(encoding="utf-8"))
        if html_output_dir is not None:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "coverage",
                    "html",
                    "--data-file",
                    str(coverage_file),
                    "--directory",
                    str(html_output_dir.resolve()),
                ],
                check=True,
                cwd=PROJECT_ROOT,
                env=environment,
            )
        return float(report["totals"]["percent_covered"])


def run_experiments(
    trials: int,
    repeats: int,
    seed: int,
    output_dir: Path,
    strategies: tuple[Strategy, ...] | None = None,
    time_budget_seconds: float | None = None,
    sut: SUTName = "tomli",
    mutant_cohort: MutantCohort = "witnessed",
) -> list[dict[str, object]]:
    if trials < 1:
        raise ValueError("trials must be positive")
    if repeats < 1:
        raise ValueError("repeats must be positive")
    if time_budget_seconds is not None and (
        not math.isfinite(time_budget_seconds) or time_budget_seconds <= 0
    ):
        raise ValueError("Time budget must be a positive, finite number")
    if strategies is None:
        strategies = TOMLKIT_STRATEGIES if sut == "tomlkit" else STRATEGIES
    if not strategies or any(strategy not in STRATEGIES for strategy in strategies):
        raise ValueError("Choose at least one supported strategy")
    if len(set(strategies)) != len(strategies):
        raise ValueError("Strategies must not contain duplicates")

    sut_config = _sut_config(sut, mutant_cohort)
    manual_mutants = sut_config.load_manual_mutants() if sut == "tomlkit" else []
    generated = sut_config.load_generated_mutants()
    training_mutants = [mutant for mutant in generated if mutant.group == "training"]
    generated_heldout = [mutant for mutant in generated if mutant.group == "heldout"]
    if not training_mutants or not generated_heldout:
        raise ValueError("The experiment needs generated training and held-out mutants")
    heldout_mutants = manual_mutants + generated_heldout
    mutants = training_mutants + heldout_mutants
    mutant_prefix = "generated_"
    training_ids = ";".join(
        f"{mutant_prefix}{mutant.name}" for mutant in training_mutants
    )
    heldout_ids = ";".join(
        [f"mutant_{index}" for index in range(1, len(manual_mutants) + 1)]
        + [f"{mutant_prefix}{mutant.name}" for mutant in generated_heldout]
    )

    results: list[dict[str, object]] = []
    inputs_dir = output_dir / "experiment_inputs"

    for repeat in range(repeats):
        run_seed = seed + repeat
        initial_seeds = generate_initial_seeds(run_seed)

        for strategy in strategies:
            inputs, fuzz_seconds, retained_seed_count = run_strategy(
                strategy,
                initial_seeds,
                run_seed,
                trials,
                training_mutants,
                time_budget_seconds,
                sut=sut,
            )

            input_file = write_inputs(
                inputs_dir / f"{strategy}_seed-{run_seed}.txt",
                inputs,
            )

            started = time.perf_counter()
            score = score_corpus(inputs, mutants, len(training_mutants), sut, len(manual_mutants))
            scoring_seconds = time.perf_counter() - started
            started = time.perf_counter()
            coverage_html_dir = (
                output_dir / "coverage_html" / f"{strategy}_seed-{run_seed}"
            )
            line_coverage_pct = measure_line_coverage(
                input_file,
                html_output_dir=coverage_html_dir,
                sut=sut,
            )
            coverage_seconds = time.perf_counter() - started

            results.append(
                {
                    "sut": sut,
                    "mutant_cohort": mutant_cohort if sut == "tomlkit" else "not_applicable",
                    "run_seed": run_seed,
                    "strategy": strategy,
                    "trials": trials if time_budget_seconds is None else None,
                    "seed_count": SEED_COUNT,
                    "input_count": score.input_count,
                    "retained_seed_count": retained_seed_count,
                    "unique_input_count": score.unique_input_count,
                    "valid_input_count": score.valid_input_count,
                    "validity_pct": score.validity_pct,
                    "training_mutants": training_ids,
                    "training_mutants_killed": score.training_mutants_killed,
                    "training_kill_events": score.training_kill_events,
                    "heldout_mutants": heldout_ids,
                    "heldout_mutants_killed": score.heldout_mutants_killed,
                    "heldout_kill_events": score.heldout_kill_events,
                    "generated_heldout_mutants_killed": score.generated_heldout_mutants_killed,
                    "line_coverage_pct": line_coverage_pct,
                    "fuzz_seconds": fuzz_seconds,
                    "scoring_seconds": scoring_seconds,
                    "coverage_seconds": coverage_seconds,
                    "total_seconds": (
                        fuzz_seconds + scoring_seconds + coverage_seconds
                    ),
                    "inputs_file": str(input_file),
                    "coverage_html_file": str(coverage_html_dir / "index.html"),
                }
            )
            if time_budget_seconds is not None:
                results[-1]["time_budget_seconds"] = time_budget_seconds

    output_dir.mkdir(parents=True, exist_ok=True)
    results_file = output_dir / "experiment_results.csv"
    fieldnames = list(results[0])
    with results_file.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"Results: {results_file}")
    for result in results:
        retained = result["retained_seed_count"]
        timing = (
            f"fuzz-time={result['fuzz_seconds']:.2f}s total-time={result['total_seconds']:.2f}s"
            if time_budget_seconds is not None
            else f"time={result['total_seconds']:.2f}s"
        )
        print(
            f"{result['strategy']:17} seed={result['run_seed']} "
            f"coverage={result['line_coverage_pct']:.2f}% "
            f"training={result['training_mutants_killed']}/"
            f"{len(training_mutants)} "
            f"held-out={result['heldout_mutants_killed']}/"
            f"{len(heldout_mutants)} "
            f"validity={result['validity_pct']:.1f}% "
            f"retained-seeds={retained if retained is not None else 'n/a'} "
            f"{timing}"
        )
    return results


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Compare grammar-, coverage-, and mutation-guided TOML fuzzing."
    )
    parser.add_argument("--sut", choices=("tomli", "tomlkit"), default="tomli")
    parser.add_argument(
        "--mutant-cohort",
        choices=("witnessed", "survivors"),
        default="witnessed",
        help="Generated TOMLKit mutant set to use",
    )
    budget = parser.add_mutually_exclusive_group()
    budget.add_argument("--trials", type=int, default=2000)
    budget.add_argument("--time-budget", type=float, help="Fuzzing seconds per run")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--strategies", nargs="+", choices=STRATEGIES)
    args = parser.parse_args(argv)

    strategies = tuple(args.strategies) if args.strategies else (
        ("grammar", "coverage_uniform", "mutation_uniform")
        if args.time_budget is not None else (
            TOMLKIT_STRATEGIES if args.sut == "tomlkit" else STRATEGIES
        )
    )
    if args.output_dir is not None:
        output_dir = args.output_dir
    elif args.sut == "tomlkit":
        output_name = "tomlkit"
        if args.mutant_cohort == "survivors":
            output_name += "_survivors"
        if args.time_budget is not None:
            output_name += "_time_budget"
        output_dir = Path(f"fuzzing_outputs/{output_name}")
    else:
        output_dir = Path(
            "fuzzing_outputs/time_budget_fresh"
            if args.time_budget is not None
            else "fuzzing_outputs/report_fresh"
        )
    run_experiments(
        args.trials,
        args.repeats,
        args.seed,
        output_dir,
        strategies,
        args.time_budget,
        sut=args.sut,
        mutant_cohort=args.mutant_cohort,
    )


if __name__ == "__main__":
    main()
