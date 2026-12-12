"""Plot fixed-input results and, if available, fixed-time results."""

import argparse
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
LABELS = {
    "grammar": "Grammar",
    "coverage_base_uniform": "Coverage\nPower\nSchedule\nMutator",
    "coverage_base": "Coverage\nAFLFast\nSchedule\nMutator",
    "coverage_uniform": "Coverage\nPower\nSchedule\nTomlMutator",
    "coverage": "Coverage\nAFLFast\nSchedule\nTomlMutator",
    "mutation_base": "Mutation\nRarity\nSchedule\nMutator",
    "mutation_base_uniform": "Mutation\nPower\nSchedule\nMutator",
    "mutation_uniform": "Mutation\nPower\nSchedule\nTomlMutator",
    "mutation": "Mutation\nRarity\nSchedule\nTomlMutator",
    "mutation_score": "Mutation\nScore\nSchedule\nTomlMutator",
    "mutation_validity": "Mutation\nValidity\nSchedule\nTomlMutator",
}
BASELINE = ("grammar", "coverage_base_uniform", "mutation_base_uniform")
TOMLKIT_BASELINE = ("grammar", "coverage_uniform", "mutation")
GREYBOX = (
    "coverage_uniform", "coverage", "mutation_uniform",
    "mutation", "mutation_score", "mutation_validity",
)
TOMLKIT_FUZZ_RUNTIME = (
    "coverage_uniform", "mutation_uniform", "mutation",
    "mutation_score", "mutation_validity",
)
MUTATOR = ("mutation_base", "mutation")
METRICS = ("line_coverage_pct", "generated_heldout_mutants_killed", "total_seconds")


def results_sut(results):
    if "sut" not in results:
        return "tomli"
    if results["sut"].isna().any() or results["sut"].nunique() != 1:
        raise ValueError("Results need one supported SUT")
    sut = results["sut"].iloc[0]
    if sut not in ("tomli", "tomlkit"):
        raise ValueError("Results need one supported SUT")
    return sut


def baseline_methods(results):
    return TOMLKIT_BASELINE if results_sut(results) == "tomlkit" else BASELINE


def get_mutant_count(df):
    sets = [
        frozenset(name for name in str(value).split(";") if name.startswith("generated_"))
        for value in df["heldout_mutants"]
    ]
    if not sets or not sets[0] or any(mutants != sets[0] for mutants in sets):
        raise ValueError("Runs must use the same generated held-out mutants")
    return len(sets[0])


def load_results(path, scores_path=None):
    df = pd.read_csv(path)
    if "generated_heldout_mutants_killed" not in df.columns:
        if scores_path is None or not scores_path.is_file():
            raise FileNotFoundError(
                f"Missing generated mutant scores for {path}; provide generated_heldout_results.csv "
                "or use results from the current runner"
            )
        scores = pd.read_csv(scores_path)
        df = df.merge(scores, on=["strategy", "run_seed"], how="left")

    df = df[df["strategy"].isin(LABELS)].copy()
    if df.duplicated(["strategy", "run_seed"]).any():
        raise ValueError("Each method must have one run per seed")
    for metric in METRICS:
        df[metric] = pd.to_numeric(df[metric], errors="raise")
        if df[metric].isna().any():
            raise ValueError(f"Missing or invalid {metric}")
    return df, get_mutant_count(df)


def compare_methods(results, methods, metrics=METRICS):
    seed_sets = [set(results.loc[results["strategy"] == method, "run_seed"]) for method in methods]
    if not seed_sets[0] or any(seeds != seed_sets[0] for seeds in seed_sets):
        raise ValueError(f"Methods must have the same seeds: {', '.join(methods)}")
    return results.groupby("strategy")[list(metrics)].mean().loc[list(methods)]


def load_fixed_results(path):
    results, _ = load_results(path, path.parent / "generated_heldout_results.csv")
    extra_path = path.parent / "mutation_base_uniform" / "experiment_results.csv"
    if "mutation_base_uniform" not in set(results["strategy"]) and extra_path.is_file():
        extra, _ = load_results(extra_path)
        extra = extra[extra["strategy"] == "mutation_base_uniform"]
        reference = results[results["strategy"] == "coverage_base_uniform"].set_index("run_seed")
        extra_by_seed = extra.set_index("run_seed")
        if set(reference.index) != set(extra_by_seed.index):
            raise ValueError("Supplementary baseline must use the same seeds")
        for column in ("trials", "input_count", "training_mutants", "heldout_mutants"):
            if not reference[column].sort_index().equals(extra_by_seed[column].sort_index()):
                raise ValueError(f"Supplementary baseline has different {column}")
        results = pd.concat([results, extra], ignore_index=True)
    return results, get_mutant_count(results)


def plot_comparison(means, mutant_count, output, metrics, time_budget=None, coverage_limits=None):
    figure, axes = plt.subplots(
        1, len(metrics), figsize=(max(5.5, 4.5 * len(metrics)), 4.5), squeeze=False
    )
    axes = axes[0]
    if time_budget is not None:
        figure.suptitle(f"{time_budget:g}-second fuzzing budget per run")

    for ax, metric in zip(axes, metrics):
        positions = range(len(means))
        ax.bar(positions, means[metric])
        ax.set_xticks(list(positions), [LABELS[m] for m in means.index])
        ax.set_xlabel("Method")
        ax.tick_params(axis="x", labelsize=6)

        if metric == "line_coverage_pct":
            if coverage_limits is not None:
                bottom, top = coverage_limits
            else:
                bottom, top = min(75, math.floor(means[metric].min() - 1)), 100
            ax.set_ylim(bottom, top)
            ax.set_title(f"Coverage ({bottom:g}–{top:g}% scale)")
            ax.set_ylabel("Code coverage (%)")
        elif metric == "generated_heldout_mutants_killed":
            bottom = max(0, min(mutant_count - 7, math.floor(means[metric].min() - 1)))
            ax.set_ylim(bottom, mutant_count)
            ax.set_title(f"Generated mutants ({bottom:g}–{mutant_count} scale)")
            ax.set_ylabel(f"Generated held-out mutants killed (/{mutant_count})")
        elif metric == "validity_pct":
            ax.set_ylim(0, 100)
            ax.set_title("Valid TOML inputs")
            ax.set_ylabel("Valid inputs (%)")
        elif metric == "fuzz_seconds":
            ax.set_title("Fuzzing runtime")
            ax.set_ylabel("Fuzzing time (seconds)")
        else:
            ax.set_title("Total runtime")
            ax.set_ylabel("Time (seconds)")

        lower, upper = ax.get_ylim()
        for position, value in enumerate(means[metric]):
            inside = value > upper - 0.08 * (upper - lower)
            ax.annotate(
                f"{value:.2f}", (position, value),
                xytext=(0, -3 if inside else 3), textcoords="offset points",
                ha="center", va="top" if inside else "bottom",
                color="white" if inside else "black", fontsize=8,
            )

    plt.tight_layout()
    figure.savefig(output, dpi=150)
    figure.savefig(output.with_suffix(".pdf"))
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "results", nargs="?", type=Path,
        default=ROOT / "fuzzing_outputs/report_fresh/experiment_results.csv",
    )
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument(
        "--fuzz-runtime-only", action="store_true",
        help="Plot fuzzing time only, excluding scoring and coverage reporting",
    )
    time_options = parser.add_mutually_exclusive_group()
    time_options.add_argument(
        "--time-budget", type=Path,
        default=ROOT / "fuzzing_outputs/time_budget_fresh/experiment_results.csv",
    )
    time_options.add_argument("--no-time-budget", action="store_true")
    args = parser.parse_args()
    output = args.output_dir or args.results.parent / "plots"

    results, mutant_count = load_fixed_results(args.results)
    output.mkdir(parents=True, exist_ok=True)
    sut = results_sut(results)
    if args.fuzz_runtime_only:
        results["fuzz_seconds"] = pd.to_numeric(results["fuzz_seconds"], errors="raise")
        if not results["fuzz_seconds"].map(lambda value: math.isfinite(value) and value >= 0).all():
            raise ValueError("fuzz_seconds must contain finite, non-negative values")
        methods = TOMLKIT_FUZZ_RUNTIME if sut == "tomlkit" else BASELINE
        means = compare_methods(results, methods, ("fuzz_seconds",))
        name = "greybox_fuzz_runtime.png" if sut == "tomlkit" else "baseline_fuzz_runtime.png"
        plot_comparison(means, mutant_count, output / name, ("fuzz_seconds",))
        print(means.to_string(float_format=lambda value: f"{value:.2f}"))
        print(f"Plots saved to {output}")
        return
    baseline_methods_used = baseline_methods(results)
    coverage_limits = None
    if sut == "tomlkit":
        shown = results[results["strategy"].isin(set(TOMLKIT_BASELINE + GREYBOX))]
        means = shown.groupby("strategy")["line_coverage_pct"].mean()
        coverage_limits = (
            max(0, 5 * math.floor((means.min() - 1) / 5)),
            min(100, 5 * math.ceil((means.max() + 1) / 5)),
        )

    comparisons = [("baseline", baseline_methods_used), ("greybox", GREYBOX)]
    if sut == "tomli":
        comparisons.append(("mutator", MUTATOR))
    for name, methods in comparisons:
        if not results["strategy"].isin(methods).any():
            print(f"No {name} results; skipping those plots.")
            continue
        means = compare_methods(results, methods)
        if name == "greybox":
            print("\nGreybox means:")
            print(means.to_string(float_format=lambda v: f"{v:.2f}"))
        plot_comparison(means, mutant_count, output / f"{name}_comparison.png", METRICS[:2],
                        coverage_limits=coverage_limits)
        plot_comparison(means, mutant_count, output / f"{name}_runtime.png", METRICS[2:])

    baseline = results[results["strategy"].isin(baseline_methods_used)].copy()
    baseline["validity_pct"] = pd.to_numeric(baseline["validity_pct"], errors="raise")
    if baseline["validity_pct"].isna().any() or not baseline["validity_pct"].between(0, 100).all():
        raise ValueError("Baseline validity_pct must be between 0 and 100")
    validity = compare_methods(baseline, baseline_methods_used, ("validity_pct",))
    plot_comparison(validity, mutant_count, output / "baseline_validity.png", ("validity_pct",))

    if args.no_time_budget:
        print("Skipping the time-budget plot.")
    elif args.time_budget.is_file():
        timed, timed_mutants = load_results(args.time_budget)
        methods = set(timed["strategy"])
        coverage = sorted(method for method in methods if method.startswith("coverage"))
        mutation = sorted(method for method in methods if method.startswith("mutation"))
        if "grammar" not in methods or len(coverage) != 1 or len(mutation) != 1:
            raise ValueError("Time-budget data must contain grammar and one coverage and mutation method")
        budgets = pd.to_numeric(timed["time_budget_seconds"], errors="raise")
        if budgets.nunique() != 1 or not all(math.isfinite(b) and b > 0 for b in budgets):
            raise ValueError("Time-budget runs must use one positive time_budget_seconds")
        if set(timed["heldout_mutants"]) != set(results["heldout_mutants"]):
            raise ValueError("Fixed-input and time-budget runs use different held-out mutants")
        timed_means = compare_methods(timed, ("grammar", coverage[0], mutation[0]))
        plot_comparison(
            timed_means, timed_mutants,
            output / "time_budget_comparison.png", METRICS[:2], float(budgets.iloc[0])
        )
    else:
        print(f"No time-budget CSV at {args.time_budget}; skipping that plot.")

    print(f"Plots saved to {output}")


if __name__ == "__main__":
    main()