"""Replay baseline inputs and plot cumulative held-out mutant kills."""

import argparse
import ast
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from mutation_guided_runner import MutationGuidedRunner
from plots.coverage_growth import NAMES
from plots.plot_results import ROOT, baseline_methods, compare_methods, load_fixed_results, results_sut
from run_fuzzing import _sut_config


BEST = ("grammar", "coverage_uniform", "mutation_uniform")
BEST_NAMES = {
    "grammar": "Grammar",
    "coverage_uniform": "Coverage (Power, TOML mutator)",
    "mutation_uniform": "Mutation (Power, TOML mutator)",
}


def measure(inputs, mutants, sut="tomli", mutant_cohort="witnessed"):
    runner = MutationGuidedRunner(_sut_config(sut, mutant_cohort).parser, mutants)
    killed = set()
    counts = [0]
    for inp in inputs:
        runner.run(inp)
        killed.update(runner.coverage())
        counts.append(len(killed))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "results", nargs="?", type=Path,
        default=ROOT / "fuzzing_outputs/report_20/experiment_results.csv",
    )
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument(
        "--best-configurations", action="store_true",
        help="Compare grammar with the coverage and mutation configurations selected in the TOMLI pilot",
    )
    parser.add_argument(
        "--mutant-cohort",
        choices=("witnessed", "survivors"),
        help="Generated TOMLKit cohort to replay when the results file does not record one",
    )
    args = parser.parse_args()

    results, mutant_count = load_fixed_results(args.results)
    sut = results_sut(results)
    recorded_cohort = None
    if sut == "tomlkit" and "mutant_cohort" in results:
        cohorts = results["mutant_cohort"].dropna().unique()
        if len(cohorts) != 1 or cohorts[0] not in ("witnessed", "survivors"):
            raise ValueError("Results must use exactly one supported TOMLKit mutant cohort")
        recorded_cohort = cohorts[0]
    if (
        args.mutant_cohort is not None
        and recorded_cohort is not None
        and args.mutant_cohort != recorded_cohort
    ):
        raise ValueError("Requested mutant cohort differs from the results file")
    mutant_cohort = args.mutant_cohort or recorded_cohort or "witnessed"

    if sut != "tomlkit" and mutant_cohort != "witnessed":
        raise ValueError("The survivors cohort is available only for TOMLKit")
    methods = BEST if args.best_configurations else baseline_methods(results)
    names = BEST_NAMES if args.best_configurations else NAMES
    filename = "best_mutation_kill_growth" if args.best_configurations else "mutation_kill_growth"
    compare_methods(results, methods)
    baseline = results[results["strategy"].isin(methods)]
    if args.best_configurations and sut != "tomli":
        raise ValueError("The best-configurations pilot selected methods for TOMLI, not TOMLKit")
    if baseline["input_count"].nunique() != 1 or baseline["input_count"].iloc[0] < 20:
        raise ValueError("Runs must have the same input count, with at least 20 inputs")

    mutants = [
        mutant
        for mutant in _sut_config(sut, mutant_cohort).load_generated_mutants()
        if mutant.group == "heldout"
    ]
    mutant_ids = {f"generated_{mutant.name}" for mutant in mutants}
    for value in baseline["heldout_mutants"]:
        if {name for name in value.split(";") if name.startswith("generated_")} != mutant_ids:
            raise ValueError("Saved held-out mutants do not match the current mutant set")

    rows = []
    for row in baseline.itertuples():
        path = Path(row.inputs_file)
        if not path.is_absolute():
            path = ROOT / path
        lines = path.read_text(encoding="utf-8").splitlines()
        inputs = [ast.literal_eval(line.split(": ", 1)[1]) for line in lines]
        if len(inputs) != row.input_count:
            raise ValueError(f"Input count differs from saved result for {path}")
        counts = measure(inputs, mutants, sut, mutant_cohort)
        if counts[-1] != row.generated_heldout_mutants_killed:
            raise ValueError(f"Replayed mutant kills differ from saved result for {path}")
        rows.extend(
            {"strategy": row.strategy, "run_seed": row.run_seed,
             "input_count": index, "mutants_killed": count}
            for index, count in enumerate(counts)
        )

    output = args.output_dir or args.results.parent / "plots"
    output.mkdir(parents=True, exist_ok=True)
    data = pd.DataFrame(rows)
    data.to_csv(output / f"{filename}.csv", index=False)
    figure, ax = plt.subplots(figsize=(7, 4))
    checkpoint = min(500, int(baseline["input_count"].iloc[0])) if args.best_configurations or sut == "tomlkit" else 20
    for strategy in methods:
        means = data[data["strategy"] == strategy].groupby("input_count")["mutants_killed"].mean()
        ax.plot(means.index, means.values, label=f"{names[strategy]} ({means.loc[checkpoint]:.2f} at {checkpoint})")
        print(f"{names[strategy]}: {means.loc[checkpoint]:.2f} at {checkpoint}; {means.iloc[-1]:.2f} at {means.index[-1]}")
    ax.axvline(checkpoint, color="grey", linestyle="--", linewidth=1)
    ax.set_xlim(0, int(data["input_count"].max()))
    ax.set_ylim(0, mutant_count)
    ax.set_xlabel("Inputs executed")
    ax.set_ylabel(f"Distinct held-out mutants killed (/{mutant_count})")
    ax.set_title("Held-out mutant kill growth" if args.best_configurations else "Baseline mutant kill growth")
    ax.legend()
    plt.tight_layout()
    figure.savefig(output / f"{filename}.png", dpi=150)
    figure.savefig(output / f"{filename}.pdf")
    plt.close(figure)
    print(f"Kill curves and per-input data saved to {output}")


if __name__ == "__main__":
    main()
