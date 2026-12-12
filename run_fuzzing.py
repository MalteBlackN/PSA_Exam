"""Run a reproducible comparison of TOML fuzzing strategies."""

import csv
import time
from pathlib import Path

from fuzzing_cli import parse_args
from fuzzing_evaluation import CorpusScore, measure_line_coverage, score_corpus, write_inputs
from fuzzing_setup import (
    SEED_COUNT,
    STRATEGY_CONFIGS,
    TOMLI_DEFAULT_STRATEGIES,
    TOMLKIT_DEFAULT_STRATEGIES,
    SUTName,
    StrategyConfig,
    StrategyName,
    _sut_config,
    generate_initial_seeds,
    run_strategy,
)


def run_experiments(
    trials: int,
    repeats: int,
    seed: int,
    output_dir: Path,
    strategies: tuple[StrategyName, ...] | None = None,
    sut: SUTName = "tomli",
) -> list[dict[str, object]]:
    """Run paired strategies, evaluate their corpora, and write the results."""
    if trials < 1:
        raise ValueError("trials must be positive")
    if repeats < 1:
        raise ValueError("repeats must be positive")
    if strategies is None:
        strategies = TOMLKIT_DEFAULT_STRATEGIES if sut == "tomlkit" else TOMLI_DEFAULT_STRATEGIES
    if not strategies or any(strategy not in STRATEGY_CONFIGS for strategy in strategies):
        raise ValueError("Choose at least one supported strategy")
    if len(set(strategies)) != len(strategies):
        raise ValueError("Strategies must not contain duplicates")


    # Load and categorize mutants for the experiment.
    sut_config = _sut_config(sut)
    generated = sut_config.load_generated_mutants()

    # Separate generated mutants into training and held-out sets.
    training_mutants = [mutant for mutant in generated if mutant.group == "training"]
    generated_heldout = [mutant for mutant in generated if mutant.group == "heldout"]
    
    if not training_mutants or not generated_heldout:
        raise ValueError("The experiment needs generated training and held-out mutants")
    
    # Held-out mutants are used for evaluation, not fuzzer feedback.
    heldout_mutants = generated_heldout
    mutants = training_mutants + heldout_mutants
    mutant_prefix = "generated_"
    training_ids = ";".join(
        f"{mutant_prefix}{mutant.name}" for mutant in training_mutants
    )
    heldout_ids = ";".join(f"{mutant_prefix}{mutant.name}" for mutant in heldout_mutants)

    # Prepare to run the experiment for each strategy and repeat.
    results: list[dict[str, object]] = []
    inputs_dir = output_dir / "experiment_inputs"

    # for each repeat and strategy, run the experiment and collect results.
    for repeat in range(repeats):
        run_seed = seed + repeat
        # All strategies in a repetition receive the same initial grammar seeds.
        initial_seeds = generate_initial_seeds(run_seed)

    
        for strategy in strategies:
            inputs, fuzz_seconds, retained_seed_count = run_strategy(
                strategy,
                initial_seeds,
                run_seed,
                trials,
                training_mutants,
                sut=sut,
            )

            # save the generated inputs to a file
            input_file = write_inputs(
                inputs_dir / f"{strategy}_seed-{run_seed}.txt",
                inputs,
            )

            # Score the generated inputs against the mutants and measure coverage.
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

            # Record the results of this strategy and repeat.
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
    # Save the experiment results to a CSV file.
    output_dir.mkdir(parents=True, exist_ok=True)
    results_file = output_dir / "experiment_results.csv"
    fieldnames = list(results[0])
    with results_file.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"Results: {results_file}")
    
    # Print a summary of the results for each strategy and repeat.
    for result in results:
        retained = result["retained_seed_count"]
        print(
            f"{result['strategy']:17} seed={result['run_seed']} "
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
    args = parse_args(argv)
    run_experiments(
        args.trials, args.repeats, args.seed, args.output_dir, args.strategies, sut=args.sut
    )


if __name__ == "__main__":
    main()
