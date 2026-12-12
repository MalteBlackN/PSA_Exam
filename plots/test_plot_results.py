import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from plots.plot_results import (
    GREYBOX, LABELS, METRICS, compare_methods, load_fixed_results, load_results, main, plot_comparison,
)
from plots.mutation_kill_growth import measure
from plots.coverage_growth import main as coverage_growth_main
from plots.mutation_kill_growth import main as mutation_kill_growth_main
import matplotlib.pyplot as plt
from run_fuzzing import measure_line_coverage, score_corpus, write_inputs
from suts.tomli.generated_sut_mutants import load_generated_mutants


SEEDS = (12345, 12346, 12347)


class PlotResultsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.results = self.root / "experiment_results.csv"
        self.rows = [
            {
                "strategy": method, "run_seed": seed,
                "training_mutants": "generated_training",
                "heldout_mutants": "mutant_1;generated_a;generated_b;generated_c",
                "generated_heldout_mutants_killed": index + 1,
                "trials": 2000, "input_count": 2000, "line_coverage_pct": 80 + index,
                "total_seconds": 4 + index, "fuzz_seconds": 1 + index,
                "validity_pct": 20 + index,
            }
            for method in LABELS for index, seed in enumerate(SEEDS)
        ]
        pd.DataFrame(self.rows).to_csv(self.results, index=False)

    def test_plots_baseline_greybox_and_mutator_comparisons(self):
        results, mutant_count = load_results(self.results)
        self.assertEqual(mutant_count, 3)
        means = results.groupby("strategy")[list(METRICS)].mean()
        self.assertEqual(means.loc["coverage_uniform", "generated_heldout_mutants_killed"], 2)

        output = io.StringIO()
        argv = ["plot_results.py", str(self.results), "--time-budget", str(self.root / "missing.csv")]
        with patch("sys.argv", argv), redirect_stdout(output):
            with patch("plots.plot_results.plot_comparison", wraps=plot_comparison) as plot:
                main()
        self.assertEqual(list(plot.call_args_list[0].args[0].index),
                         ["grammar", "coverage_base_uniform", "mutation_base_uniform"])
        self.assertEqual(list(plot.call_args_list[2].args[0].index),
                         ["coverage_uniform", "coverage", "mutation_uniform", "mutation",
                          "mutation_score", "mutation_validity"])
        self.assertEqual(list(plot.call_args_list[4].args[0].index),
                         ["mutation_base", "mutation"])
        for name in ("baseline", "greybox", "mutator"):
            for suffix in ("png", "pdf"):
                self.assertTrue((self.root / f"plots/{name}_comparison.{suffix}").is_file())
                self.assertTrue((self.root / f"plots/{name}_runtime.{suffix}").is_file())
        self.assertTrue((self.root / "plots/baseline_validity.png").is_file())
        self.assertTrue((self.root / "plots/baseline_validity.pdf").is_file())
        self.assertFalse((self.root / "plots/time_budget_comparison.png").exists())
        self.assertIn("coverage_uniform", output.getvalue())
        self.assertIn("No time-budget CSV", output.getvalue())

    def test_fuzz_runtime_only_uses_tomlkit_schedules_and_fuzz_seconds(self):
        pd.DataFrame([dict(row, sut="tomlkit") for row in self.rows]).to_csv(
            self.results, index=False
        )
        argv = ["plot_results.py", str(self.results), "--fuzz-runtime-only"]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()), \
             patch("plots.plot_results.plot_comparison", wraps=plot_comparison) as plot:
            main()
        means = plot.call_args.args[0]
        self.assertEqual(list(means.index), [
            "coverage_uniform", "mutation_uniform", "mutation", "mutation_score", "mutation_validity"
        ])
        self.assertEqual(means["fuzz_seconds"].tolist(), [2] * 5)
        self.assertEqual(plot.call_args.args[3], ("fuzz_seconds",))
        for suffix in ("png", "pdf"):
            self.assertTrue((self.root / f"plots/greybox_fuzz_runtime.{suffix}").is_file())
        self.assertFalse((self.root / "plots/greybox_runtime.png").exists())

    def test_fuzz_runtime_only_uses_tomli_baselines(self):
        argv = ["plot_results.py", str(self.results), "--fuzz-runtime-only"]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()), \
             patch("plots.plot_results.plot_comparison", wraps=plot_comparison) as plot:
            main()
        self.assertEqual(
            list(plot.call_args.args[0].index),
            ["grammar", "coverage_base_uniform", "mutation_base_uniform"],
        )
        self.assertEqual(plot.call_args.args[0]["fuzz_seconds"].tolist(), [2] * 3)
        self.assertTrue((self.root / "plots/baseline_fuzz_runtime.pdf").is_file())

    def test_fuzz_runtime_only_rejects_invalid_times(self):
        pd.DataFrame([dict(row, fuzz_seconds=-1) for row in self.rows]).to_csv(
            self.results, index=False
        )
        with patch("sys.argv", ["plot_results.py", str(self.results), "--fuzz-runtime-only"]):
            with self.assertRaisesRegex(ValueError, "finite, non-negative"):
                main()

    def test_baseline_only_data_produces_baseline_plots(self):
        baseline = ("grammar", "coverage_base_uniform", "mutation_base_uniform")
        pd.DataFrame([row for row in self.rows if row["strategy"] in baseline]).to_csv(
            self.results, index=False
        )
        argv = ["plot_results.py", str(self.results), "--no-time-budget"]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()):
            main()
        self.assertTrue((self.root / "plots/baseline_comparison.pdf").is_file())
        self.assertTrue((self.root / "plots/baseline_validity.pdf").is_file())
        self.assertFalse((self.root / "plots/greybox_comparison.pdf").exists())

    def test_tomlkit_plots_compare_custom_mutator_and_schedules(self):
        methods = {"grammar", *GREYBOX}
        pd.DataFrame([
            dict(row, sut="tomlkit", line_coverage_pct=58.67 if row["strategy"] == "grammar" else 61.32)
            for row in self.rows if row["strategy"] in methods
        ]).to_csv(self.results, index=False)
        argv = ["plot_results.py", str(self.results), "--no-time-budget"]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()), \
             patch("plots.plot_results.plot_comparison", wraps=plot_comparison) as plot:
            main()
        self.assertEqual(list(plot.call_args_list[0].args[0].index),
                         ["grammar", "coverage_uniform", "mutation"])
        self.assertEqual(list(plot.call_args_list[2].args[0].index), list(GREYBOX))
        self.assertEqual(plot.call_args_list[0].kwargs["coverage_limits"], (55, 65))
        self.assertEqual(plot.call_args_list[2].kwargs["coverage_limits"], (55, 65))
        self.assertTrue((self.root / "plots/baseline_comparison.pdf").is_file())
        self.assertTrue((self.root / "plots/greybox_comparison.pdf").is_file())
        self.assertTrue((self.root / "plots/baseline_validity.pdf").is_file())
        self.assertFalse((self.root / "plots/mutator_comparison.pdf").exists())

    def test_tomlkit_zoomed_coverage_uses_labelled_bars(self):
        means = pd.DataFrame(
            {"line_coverage_pct": [58.67, 61.32],
             "generated_heldout_mutants_killed": [38.9, 41.2]},
            index=["grammar", "mutation"],
        )
        with patch("plots.plot_results.plt.close"):
            plot_comparison(means, 42, self.root / "zoom.png", METRICS[:2], coverage_limits=(55, 65))
            figure = plt.gcf()
        self.addCleanup(plt.close, figure)
        coverage, kills = figure.axes
        self.assertEqual(coverage.get_ylim(), (55, 65))
        self.assertIn("55–65% scale", coverage.get_title())
        self.assertEqual(len(coverage.patches), 2)
        self.assertEqual([text.get_text() for text in coverage.texts], ["58.67", "61.32"])
        self.assertEqual(len(kills.patches), 2)

    def test_baseline_validity_uses_seed_means_and_full_percentage_scale(self):
        baseline = pd.DataFrame([
            dict(row, validity_pct=value)
            for row in self.rows
            for value in [float(SEEDS.index(row["run_seed"]) * 20)]
            if row["strategy"] in ("grammar", "coverage_base_uniform", "mutation_base_uniform")
        ])
        means = compare_methods(
            baseline, ("grammar", "coverage_base_uniform", "mutation_base_uniform"), ("validity_pct",)
        )
        self.assertEqual(means["validity_pct"].tolist(), [20, 20, 20])
        with patch("plots.plot_results.plt.close"):
            plot_comparison(means, 3, self.root / "validity.png", ("validity_pct",))
            figure = plt.gcf()
        self.addCleanup(plt.close, figure)
        self.assertEqual(figure.axes[0].get_ylim(), (0, 100))
        self.assertEqual([text.get_text() for text in figure.axes[0].texts], ["20.00"] * 3)

    def test_baseline_validity_rejects_missing_or_out_of_range_values(self):
        for value in (None, 101):
            with self.subTest(value=value):
                rows = [dict(row) for row in self.rows]
                rows[0]["validity_pct"] = value
                pd.DataFrame(rows).to_csv(self.results, index=False)
                argv = ["plot_results.py", str(self.results), "--time-budget", str(self.root / "missing.csv")]
                with patch("sys.argv", argv), redirect_stdout(io.StringIO()):
                    with self.assertRaisesRegex(ValueError, "validity_pct"):
                        main()

    def test_time_budget_plot_requires_one_common_positive_budget(self):
        timed = pd.DataFrame([
            dict(row, time_budget_seconds=60)
            for row in self.rows
            if row["strategy"] in ("grammar", "coverage", "mutation_score")
        ])
        path = self.root / "time.csv"
        timed.to_csv(path, index=False)
        argv = ["plot_results.py", str(self.results), "--time-budget", str(path)]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()):
            main()
        self.assertTrue((self.root / "plots/time_budget_comparison.png").is_file())
        self.assertTrue((self.root / "plots/time_budget_comparison.pdf").is_file())

        timed.loc[0, "time_budget_seconds"] = 30
        timed.to_csv(path, index=False)
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "one positive time_budget_seconds"):
                main()

    def test_time_budget_plot_rejects_multiple_mutation_configurations(self):
        timed = pd.DataFrame([
            dict(row, time_budget_seconds=2)
            for row in self.rows
            if row["strategy"] in ("grammar", "coverage", "mutation_score", "mutation_uniform")
        ])
        path = self.root / "time.csv"
        timed.to_csv(path, index=False)
        argv = ["plot_results.py", str(self.results), "--time-budget", str(path)]
        with patch("sys.argv", argv), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "one coverage and mutation"):
                main()

    def test_old_csv_requires_complete_generated_score_replay(self):
        old = pd.DataFrame(self.rows)
        scores = old[["strategy", "run_seed", "generated_heldout_mutants_killed"]]
        old = old.drop(columns="generated_heldout_mutants_killed")
        old.to_csv(self.results, index=False)
        scores_path = self.root / "generated_heldout_results.csv"
        with self.assertRaisesRegex(FileNotFoundError, "Missing generated mutant scores"):
            load_results(self.results, scores_path)
        scores.iloc[:-1].to_csv(scores_path, index=False)
        with self.assertRaisesRegex(ValueError, "Missing or invalid"):
            load_results(self.results, scores_path)
        scores.to_csv(scores_path, index=False)
        self.assertEqual(len(load_results(self.results, scores_path)[0]), len(self.rows))

    def test_rejects_missing_seed(self):
        pd.DataFrame(self.rows[:-1]).to_csv(self.results, index=False)
        results, _ = load_results(self.results)
        with self.assertRaisesRegex(ValueError, "same seeds"):
            compare_methods(results, ("grammar", "mutation_validity"))

    def test_includes_additional_paired_seeds(self):
        extra = [dict(row, run_seed=12348, generated_heldout_mutants_killed=6)
                 for row in self.rows if row["run_seed"] == 12345]
        pd.DataFrame(self.rows + extra).to_csv(self.results, index=False)
        results, _ = load_results(self.results)
        means = compare_methods(results, ("grammar", "mutation_uniform"))
        self.assertEqual(means.loc["grammar", "generated_heldout_mutants_killed"], 3)

    def test_supplementary_baseline_requires_matching_experiment(self):
        extra = pd.DataFrame([row for row in self.rows if row["strategy"] == "mutation_base_uniform"])
        pd.DataFrame([row for row in self.rows if row["strategy"] != "mutation_base_uniform"]).to_csv(
            self.results, index=False
        )
        directory = self.root / "mutation_base_uniform"
        directory.mkdir()
        extra.to_csv(directory / "experiment_results.csv", index=False)
        results, _ = load_fixed_results(self.results)
        self.assertEqual(len(results), len(self.rows))

        extra.loc[0, "trials"] = 100
        extra.to_csv(directory / "experiment_results.csv", index=False)
        with self.assertRaisesRegex(ValueError, "different trials"):
            load_fixed_results(self.results)

    def test_bar_labels_show_means_even_at_axis_limits(self):
        means = pd.DataFrame(
            {
                "line_coverage_pct": [100.0, 92.123],
                "generated_heldout_mutants_killed": [42.0, 0.0],
                "total_seconds": [4.5, 0.0],
            },
            index=["grammar", "mutation_uniform"],
        )
        with patch("plots.plot_results.plt.close"):
            plot_comparison(means, 42, self.root / "labels.png", METRICS)
            figure = plt.gcf()
        self.addCleanup(plt.close, figure)
        figure.canvas.draw()
        renderer = figure.canvas.get_renderer()
        self.assertEqual(
            [[text.get_text() for text in ax.texts] for ax in figure.axes],
            [["100.00", "92.12"], ["42.00", "0.00"], ["4.50", "0.00"]],
        )
        for ax in figure.axes:
            for text in ax.texts:
                bounds = text.get_window_extent(renderer)
                self.assertGreaterEqual(bounds.y0, ax.bbox.y0)
                self.assertLessEqual(bounds.y1, ax.bbox.y1)

    def test_six_greybox_labels_do_not_overlap(self):
        means = pd.DataFrame(
            {metric: [80.0] * len(GREYBOX) for metric in METRICS}, index=list(GREYBOX)
        )
        for metrics in (METRICS[:2], METRICS[2:]):
            with self.subTest(metrics=metrics), patch("plots.plot_results.plt.close"):
                plot_comparison(means, 100, self.root / "spacing.png", metrics)
                figure = plt.gcf()
            self.addCleanup(plt.close, figure)
            figure.canvas.draw()
            for ax in figure.axes:
                boxes = [label.get_window_extent() for label in ax.get_xticklabels()]
                for left, right in zip(boxes, boxes[1:]):
                    self.assertLessEqual(left.x1, right.x0)

    def test_coverage_growth_matches_existing_coverage_measurements(self):
        inputs = ["value = 1"] * 20 + ["message = 'hello'", "items = [1, 2]"]
        path = write_inputs(self.root / "inputs.txt", inputs)
        first_twenty = write_inputs(self.root / "first_twenty.txt", inputs[:20])
        environment = os.environ.copy()
        environment["COVERAGE_FILE"] = str(self.root / ".coverage")
        completed = subprocess.run(
            [
                sys.executable, "-m", "coverage", "run",
                "--source=suts.tomli.sut.tomli", "-m", "plots.coverage_growth",
                "--measure", str(path),
            ],
            env=environment, check=True, stdout=subprocess.PIPE, text=True,
        )
        points = dict(json.loads(completed.stdout))
        self.assertAlmostEqual(points[20], measure_line_coverage(first_twenty))
        self.assertAlmostEqual(points[len(inputs)], measure_line_coverage(path))
        self.assertEqual(list(points), sorted(points))
        self.assertEqual(list(points.values()), sorted(points.values()))

    def test_mutation_growth_matches_scores_for_first_twenty_and_full_corpus(self):
        inputs = ["value = 1"] * 20 + ["message = 'hello'", "items = [1, 2]"]
        mutants = load_generated_mutants()
        training = [mutant for mutant in mutants if mutant.group == "training"]
        heldout = [mutant for mutant in mutants if mutant.group == "heldout"]
        counts = measure(inputs, heldout)
        self.assertEqual(counts[0], 0)
        self.assertEqual(counts, sorted(counts))
        for count in (20, len(inputs)):
            score = score_corpus(inputs[:count], training + heldout, len(training))
            self.assertEqual(counts[count], score.heldout_mutants_killed)

    def test_tomlkit_coverage_growth_matches_existing_measurements(self):
        inputs = ["value = 1"] * 20 + ["message = 'hello'", "items = [1, 2]"]
        path = write_inputs(self.root / "tomlkit_inputs.txt", inputs)
        first_twenty = write_inputs(self.root / "tomlkit_first_twenty.txt", inputs[:20])
        environment = os.environ.copy()
        environment["COVERAGE_FILE"] = str(self.root / ".tomlkit_coverage")
        completed = subprocess.run(
            [
                sys.executable, "-m", "coverage", "run",
                "--source=suts.tomlkit.sut.tomlkit", "-m", "plots.coverage_growth",
                "--measure", str(path), "--sut", "tomlkit",
            ],
            env=environment, check=True, stdout=subprocess.PIPE, text=True,
        )
        points = dict(json.loads(completed.stdout))
        self.assertAlmostEqual(points[20], measure_line_coverage(first_twenty, sut="tomlkit"))
        self.assertAlmostEqual(points[len(inputs)], measure_line_coverage(path, sut="tomlkit"))

    def test_tomlkit_mutation_growth_matches_generated_only_score(self):
        from suts.tomlkit.generated_sut_mutants import load_generated_mutants as load_tomlkit

        inputs = ["value = 1"] * 20 + ["enabled = true", "items = [1, 2]"]
        mutants = load_tomlkit()
        training = [item for item in mutants if item.group == "training"]
        heldout = [item for item in mutants if item.group == "heldout"]
        counts = measure(inputs, heldout, sut="tomlkit")
        for count in (20, len(inputs)):
            score = score_corpus(
                inputs[:count], training + heldout, len(training), sut="tomlkit",
            )
            self.assertEqual(counts[count], score.generated_heldout_mutants_killed)

    def test_best_mutation_growth_compares_pilot_selected_strategies(self):
        methods = ("grammar", "coverage_uniform", "mutation_uniform")
        config = SimpleNamespace(load_generated_mutants=lambda: [
            SimpleNamespace(name="a", group="heldout")
        ])
        for size, checkpoint in ((600, 500), (21, 21)):
            with self.subTest(size=size):
                input_path = write_inputs(self.root / "inputs.txt", ["value = 1"] * size)
                rows = [
                    dict(row, sut="tomli", input_count=size, inputs_file=str(input_path),
                         generated_heldout_mutants_killed=1, heldout_mutants="generated_a")
                    for row in self.rows if row["strategy"] in methods and row["run_seed"] == SEEDS[0]
                ]
                counts = [0] * checkpoint + [1] * (size - checkpoint + 1)
                argv = ["mutation_kill_growth", str(self.results), "--best-configurations"]
                with patch("sys.argv", argv), redirect_stdout(io.StringIO()), \
                     patch("plots.mutation_kill_growth.load_fixed_results", return_value=(pd.DataFrame(rows), 1)), \
                     patch("plots.mutation_kill_growth._sut_config", return_value=config), \
                     patch("plots.mutation_kill_growth.measure", return_value=counts), \
                     patch("plots.mutation_kill_growth.plt.close"):
                    mutation_kill_growth_main()
                    figure = plt.gcf()
                self.addCleanup(plt.close, figure)
                labels = [text.get_text() for text in figure.axes[0].get_legend().get_texts()]
                self.assertTrue(all(f"1.00 at {checkpoint}" in label for label in labels))
                self.assertEqual(list(figure.axes[0].lines[-1].get_xdata()), [checkpoint, checkpoint])
                data = pd.read_csv(self.root / "plots/best_mutation_kill_growth.csv")
                self.assertEqual(set(data.strategy), set(methods))
                self.assertEqual(len(data), 3 * (size + 1))
                self.assertTrue((self.root / "plots/best_mutation_kill_growth.pdf").is_file())
                self.assertFalse((self.root / "plots/mutation_kill_growth.pdf").exists())

    def test_growth_replays_reject_mixed_suts(self):
        pd.DataFrame([
            dict(row, sut="tomli" if row["strategy"] == "grammar" else "tomlkit")
            for row in self.rows
        ]).to_csv(
            self.results, index=False
        )
        for growth_main in (coverage_growth_main, mutation_kill_growth_main):
            with self.subTest(growth=growth_main.__module__):
                with patch("sys.argv", ["growth", str(self.results)]):
                    with self.assertRaisesRegex(ValueError, "one supported SUT"):
                        growth_main()


if __name__ == "__main__":
    unittest.main()
