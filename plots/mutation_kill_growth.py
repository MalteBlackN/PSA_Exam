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
from plots.plot_results import BASELINE, ROOT, compare_methods, load_fixed_results
from toml_sut.generated_sut_mutants import load_generated_mutants
from toml_sut.sut.harness import toml_parser


def measure(inputs, mutants):
    runner = MutationGuidedRunner(toml_parser, mutants)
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
    args = parser.parse_args()

    results, mutant_count = load_fixed_results(args.results)
    compare_methods(results, BASELINE)
    baseline = results[results["strategy"].isin(BASELINE)]
    if "sut" in baseline and not baseline["sut"].eq("tomli").all():
        raise ValueError("Mutation kill growth replay currently supports only TOMLI results")
    if baseline["input_count"].nunique() != 1 or baseline["input_count"].iloc[0] < 20:
        raise ValueError("Runs must have the same input count, with at least 20 inputs")

    mutants = [mutant for mutant in load_generated_mutants() if mutant.group == "heldout"]
    mutant_ids = {f"generated_{mutant.name}" for mutant in mutants}
    for value in baseline["heldout_mutants"]:
        if set(value.split(";")) != mutant_ids:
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
        counts = measure(inputs, mutants)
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
    data.to_csv(output / "mutation_kill_growth.csv", index=False)
    figure, ax = plt.subplots(figsize=(7, 4))
    for strategy in BASELINE:
        means = data[data["strategy"] == strategy].groupby("input_count")["mutants_killed"].mean()
        ax.plot(means.index, means.values, label=f"{NAMES[strategy]} ({means.loc[20]:.2f} at 20)")
        print(f"{NAMES[strategy]}: {means.loc[20]:.2f} at 20; {means.iloc[-1]:.2f} at {means.index[-1]}")
    ax.axvline(20, color="grey", linestyle="--", linewidth=1)
    ax.set_xlim(0, int(data["input_count"].max()))
    ax.set_ylim(0, mutant_count)
    ax.set_xlabel("Inputs executed")
    ax.set_ylabel(f"Distinct held-out mutants killed (/{mutant_count})")
    ax.set_title("Baseline mutant kill growth")
    ax.legend()
    plt.tight_layout()
    figure.savefig(output / "mutation_kill_growth.png", dpi=150)
    figure.savefig(output / "mutation_kill_growth.pdf")
    plt.close(figure)
    print(f"Kill curves and per-input data saved to {output}")


if __name__ == "__main__":
    main()
