"""Replay saved baseline inputs and plot cumulative line coverage."""

import argparse
import ast
import io
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import coverage
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from plots.plot_results import ROOT, baseline_methods, compare_methods, load_fixed_results, results_sut


CHECKPOINTS = (1, 5, 10, 20, 50, 100, 200, 500, 1000, 2000)
NAMES = {
    "grammar": "Grammar",
    "coverage_base_uniform": "Coverage",
    "mutation_base_uniform": "Mutation",
    "coverage_uniform": "Coverage (Power, TOML mutator)",
    "mutation": "Mutation (Rarity, TOML mutator)",
}


def measure(input_file, sut="tomli"):
    from run_fuzzing import _sut_config

    parser = _sut_config(sut).parser

    cov = coverage.Coverage.current()
    if cov is None:
        raise RuntimeError("Run coverage measurement with coverage run")
    lines = input_file.read_text(encoding="utf-8").splitlines()
    if len(lines) < 20:
        raise ValueError(f"{input_file} has fewer than 20 inputs")
    checkpoints = {n for n in CHECKPOINTS if n <= len(lines)} | {len(lines)}
    points = []
    for index, line in enumerate(lines, 1):
        _, value = line.split(": ", 1)
        parser(ast.literal_eval(value))
        if index in checkpoints:
            points.append((index, cov.report(file=io.StringIO())))
    return points


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "results", nargs="?", type=Path,
        default=ROOT / "fuzzing_outputs/report_20/experiment_results.csv",
    )
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--measure", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--sut", choices=("tomli", "tomlkit"), default="tomli", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.measure:
        print(json.dumps(measure(args.measure, args.sut)))
        return

    results, _ = load_fixed_results(args.results)
    methods = baseline_methods(results)
    compare_methods(results, methods)
    baseline = results[results["strategy"].isin(methods)]
    sut = results_sut(results)
    source = "suts.tomli.sut.tomli" if sut == "tomli" else "suts.tomlkit.sut.tomlkit"
    if baseline["input_count"].nunique() != 1:
        raise ValueError("Coverage curves need the same input count in every run")
    output = args.output_dir or args.results.parent / "plots"
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(prefix="coverage-growth-") as directory:
        environment = os.environ.copy()
        environment["COVERAGE_FILE"] = str(Path(directory) / ".coverage")
        for row in baseline.itertuples():
            path = Path(row.inputs_file)
            if not path.is_absolute():
                path = ROOT / path
            completed = subprocess.run(
                [
                    sys.executable, "-m", "coverage", "run",
                    f"--source={source}", "-m", "plots.coverage_growth",
                    "--measure", str(path), "--sut", sut,
                ],
                cwd=ROOT, env=environment, stdout=subprocess.PIPE,
                text=True, check=True,
            )
            points = json.loads(completed.stdout)
            if points[-1][0] != row.input_count:
                raise ValueError(f"Input count differs from saved result for {path}")
            if not math.isclose(points[-1][1], row.line_coverage_pct, abs_tol=0.005):
                raise ValueError(f"Replayed coverage differs from saved result for {path}")
            for count, percentage in points:
                rows.append({
                    "strategy": row.strategy, "run_seed": row.run_seed,
                    "input_count": count, "line_coverage_pct": percentage,
                })

    data = pd.DataFrame(rows)
    data.to_csv(output / "coverage_growth.csv", index=False)
    figure, ax = plt.subplots(figsize=(7, 4))
    for strategy in methods:
        means = data[data["strategy"] == strategy].groupby("input_count")["line_coverage_pct"].mean()
        ax.plot(means.index, means.values, marker=".", label=f"{NAMES[strategy]} ({means.loc[20]:.2f}% at 20)")
    ax.axvline(20, color="grey", linestyle="--", linewidth=1)
    ax.set_xlim(0, int(data["input_count"].max()))
    ax.set_xlabel("Inputs executed")
    ax.set_ylabel("Cumulative line coverage (%)")
    ax.set_title("Baseline coverage growth")
    ax.legend()
    plt.tight_layout()
    figure.savefig(output / "coverage_growth.png", dpi=150)
    figure.savefig(output / "coverage_growth.pdf")
    plt.close(figure)
    print(f"Coverage curve and checkpoint data saved to {output}")


if __name__ == "__main__":
    main()
