"""Run a reproducible comparison of TOML fuzzing strategies."""

import argparse
import csv
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Literal

from fuzzingbook.fuzzingbook.GreyboxFuzzer import (
    AFLFastSchedule,
    CountingGreyboxFuzzer,
    GreyboxFuzzer,
    MutationRaritySchedule,
    MutationScoreSchedule,
)
from fuzzingbook.fuzzingbook.MutationFuzzer import FunctionCoverageRunner

from abnf_to_book import ABNFGrammarFuzzer, TOML_CHARACTER_RANGES, TOML_GRAMMAR
from toml_sut.generated_sut_mutants import load_generated_mutants
from mutation_guided_runner import MutationGuidedRunner
from toml_sut.sut.harness import toml_parser
from toml_sut.toml_mutator import TomlMutator
from toml_sut.tomli_mutants import load_mutants

Strategy = Literal["grammar", "coverage", "mutation", "mutation_score"]
SUTName = Literal["tomli", "tomlkit"]
STRATEGIES: tuple[Strategy, ...] = ("grammar", "coverage", "mutation", "mutation_score")
SEED_COUNT = 20
PROJECT_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class SUTConfig:
    parser: Callable[[str], Any]
    mutator: Callable[[], Any]
    load_manual_mutants: Callable[[], list[Any]]
    load_generated_mutants: Callable[[], list[Any]]
    coverage_source: str


def _sut_config(sut: SUTName) -> SUTConfig:
    if sut == "tomli":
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
            load_tomlkit_generated,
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
        inputs = [fuzzer.fuzz() for _ in range(trials)]
        retained_seed_count = None
    else:
        if strategy == "coverage":
            runner = FunctionCoverageRunner(sut_config.parser)
            fuzzer = CountingGreyboxFuzzer(
                seeds=seeds,
                mutator=sut_config.mutator(),
                schedule=AFLFastSchedule(2),
            )
        else:
            runner = MutationGuidedRunner(sut_config.parser, training_mutants)
            if strategy == "mutation_score":
                schedule = MutationScoreSchedule(len(training_mutants))
            else:
                schedule = MutationRaritySchedule(runner.mutant_kill_scores)
            fuzzer = GreyboxFuzzer(
                seeds=seeds,
                mutator=sut_config.mutator(),
                schedule=schedule,
            )
    
        fuzzer.runs(runner, trials=trials)
        inputs = list(fuzzer.inputs)
        retained_seed_count = len(fuzzer.population)
      
    return inputs, time.perf_counter() - started, retained_seed_count


def score_corpus(
    inputs: list[str],
    mutants: list[Any],
    training_mutant_count: int,
    sut: SUTName = "tomli",
) -> CorpusScore:
    if not 0 < training_mutant_count < len(mutants):
        raise ValueError("Need at least one training mutant and one held-out mutant")

    parser = _sut_config(sut).parser
    runner = MutationGuidedRunner(parser, mutants)
    valid_input_count = 0
    killed_mutants: set[int] = set()

    for inp in inputs:
        if parser(inp) is not None:
            valid_input_count += 1
        runner.run(inp)
        killed_mutants.update(runner.coverage())

    training_kill_events = sum(
        runner.mutant_kill_scores[:training_mutant_count]
    )
    heldout_kill_events = sum(runner.mutant_kill_scores[training_mutant_count:])

    return CorpusScore(
        input_count=len(inputs),
        unique_input_count=len(set(inputs)),
        valid_input_count=valid_input_count,
        training_mutants_killed=len(
            killed_mutants.intersection(range(training_mutant_count))
        ),
        training_kill_events=training_kill_events,
        heldout_mutants_killed=len(
            killed_mutants.difference(range(training_mutant_count))
        ),
        heldout_kill_events=heldout_kill_events,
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
    sut: SUTName = "tomli",
) -> list[dict[str, object]]:
    if trials < 1:
        raise ValueError("trials must be positive")
    if repeats < 1:
        raise ValueError("repeats must be positive")

    sut_config = _sut_config(sut)
    manual_mutants = sut_config.load_manual_mutants()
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

        for strategy in STRATEGIES:
            inputs, fuzz_seconds, retained_seed_count = run_strategy(
                strategy,
                initial_seeds,
                run_seed,
                trials,
                training_mutants,
                sut,
            )

            input_file = write_inputs(
                inputs_dir / f"{strategy}_seed-{run_seed}.txt",
                inputs,
            )

            started = time.perf_counter()
            score = score_corpus(inputs, mutants, len(training_mutants), sut)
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
                    "run_seed": run_seed,
                    "strategy": strategy,
                    "trials": trials,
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
        print(
            f"{result['strategy']:14} seed={result['run_seed']} "
            f"coverage={result['line_coverage_pct']:.2f}% "
            f"training={result['training_mutants_killed']}/"
            f"{len(training_mutants)} "
            f"held-out={result['heldout_mutants_killed']}/"
            f"{len(heldout_mutants)} "
            f"validity={result['validity_pct']:.1f}% "
            f"retained-seeds={retained if retained is not None else 'n/a'} "
            f"time={result['total_seconds']:.2f}s"
        )
    return results


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Compare grammar-, coverage-, and mutation-guided TOML fuzzing."
    )
    parser.add_argument("--sut", choices=("tomli", "tomlkit"), default="tomli")
    parser.add_argument("--trials", type=int, default=2000)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--output-dir", type=Path, default=Path("fuzzing_outputs"))
    args = parser.parse_args(argv)

    run_experiments(args.trials, args.repeats, args.seed, args.output_dir, args.sut)


if __name__ == "__main__":
    main()
