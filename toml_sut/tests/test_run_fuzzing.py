import csv
import io
import json
import re
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from fuzzingbook.fuzzingbook.GreyboxFuzzer import MutationScoreSchedule

from run_fuzzing import (
    generate_initial_seeds,
    main,
    measure_line_coverage,
    run_experiments,
    run_strategy,
    score_corpus,
    write_inputs,
)
from mutation_guided_runner import MutationGuidedRunner
from toml_sut.generated_sut_mutants import load_generated_mutants
from toml_sut.sut.harness import toml_parser
from toml_sut.tomli_mutants import load_mutants


class FuzzingExperimentTests(unittest.TestCase):
    def test_default_cli_requests_three_repetitions(self):
        with patch("run_fuzzing.run_experiments") as run:
            main([])
        self.assertEqual(run.call_args.args[1], 3)

    def test_generated_mutants_are_isolated_and_have_witnesses(self):
        manifest_path = Path(__file__).resolve().parents[1] / "generated_mutants" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mutants = load_generated_mutants()
        self.assertEqual(sum(mutant.group == "training" for mutant in mutants), 10)
        self.assertEqual(sum(mutant.group == "heldout" for mutant in mutants), 17)
        self.assertEqual(len({entry["mutmut_id"] for entry in manifest}), len(manifest))
        type_counts = Counter(entry["mutation_type"] for entry in manifest)
        training_counts = Counter(
            entry["mutation_type"] for entry in manifest if entry["group"] == "training"
        )
        heldout_counts = Counter(
            entry["mutation_type"] for entry in manifest if entry["group"] == "heldout"
        )
        self.assertEqual(len(type_counts), 9)
        self.assertEqual(set(type_counts.values()), {3})
        self.assertEqual(set(training_counts), set(type_counts))
        self.assertEqual(set(heldout_counts), set(type_counts))
        self.assertEqual(sorted(training_counts.values()), [1] * 8 + [2])
        self.assertEqual(sorted(heldout_counts.values()), [1] + [2] * 8)
        for entry, mutant in zip(manifest, mutants):
            with self.subTest(mutant=mutant.name):
                self.assertEqual(toml_parser("value = 1"), {"value": 1})
                self.assertEqual(mutant.loads("invalid = ["), None)
                runner = MutationGuidedRunner(toml_parser, [mutant])
                runner.run(entry["witness"])
                self.assertEqual(runner.coverage(), {0})
                self.assertEqual(toml_parser("value = 1"), {"value": 1})

    def test_corpus_score_separates_training_and_heldout_mutants(self):
        inputs = [
            "enabled = true",
            "value = 1",
            "message = ' text '",
            "items = [1, 2]",
        ]

        score = score_corpus(inputs, load_mutants(), 3)

        self.assertEqual(score.input_count, 4)
        self.assertEqual(score.unique_input_count, 4)
        self.assertEqual(score.valid_input_count, 4)
        self.assertEqual(score.training_mutants_killed, 3)
        self.assertEqual(score.heldout_mutants_killed, 2)

    def test_mutation_guided_runs_are_reproducible_for_a_fixed_seed(self):
        mutants = load_mutants()
        seeds = generate_initial_seeds(17, count=3)

        for strategy in ("mutation", "mutation_score"):
            with self.subTest(strategy=strategy):
                first_inputs, _, first_retained = run_strategy(
                    strategy, seeds, run_seed=29, trials=10, training_mutants=mutants[:3]
                )
                second_inputs, _, second_retained = run_strategy(
                    strategy, seeds, run_seed=29, trials=10, training_mutants=mutants[:3]
                )

                self.assertEqual(first_inputs, second_inputs)
                self.assertEqual(first_retained, second_retained)

    def test_mutation_score_strategy_uses_training_mutant_count(self):
        mutants = load_mutants()[:3]
        with patch("run_fuzzing.MutationScoreSchedule", wraps=MutationScoreSchedule) as schedule:
            run_strategy(
                "mutation_score", ["value = 1"], run_seed=29,
                trials=2, training_mutants=mutants,
            )
        schedule.assert_called_once_with(len(mutants))

    def test_retained_population_is_reported_for_guided_strategies(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch("run_fuzzing.generate_initial_seeds", return_value=["x = 1"] * 2):
                with patch("run_fuzzing.run_strategy", wraps=run_strategy) as strategy:
                    with redirect_stdout(output):
                        results = run_experiments(2, 1, 123, Path(directory))

            self.assertEqual([row["retained_seed_count"] for row in results], [None, 1, 1, 1])
            self.assertEqual(results[0]["training_mutants"].count("generated_"), 10)
            self.assertNotIn("mutant_1", results[0]["training_mutants"])
            self.assertEqual(results[0]["heldout_mutants"].count("generated_"), 17)
            self.assertTrue(all(
                f"mutant_{index}" in results[0]["heldout_mutants"].split(";")
                for index in range(1, 6)
            ))
            for call in strategy.call_args_list:
                training_mutants = call.args[4]
                self.assertEqual(len(training_mutants), 10)
                self.assertTrue(all(
                    mutant.group == "training"
                    for mutant in training_mutants
                ))
            with (Path(directory) / "experiment_results.csv").open(newline="") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual([row["retained_seed_count"] for row in rows], ["", "1", "1", "1"])
            self.assertIn("retained-seeds=n/a", output.getvalue())
            self.assertEqual(output.getvalue().count("retained-seeds=1"), 3)

    def test_repetitions_use_distinct_seeds_paired_across_strategies(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("run_fuzzing.generate_initial_seeds", return_value=["x = 1"]):
                with patch("run_fuzzing.run_strategy", return_value=(["x = 1"], 0.0, None)):
                    with patch("run_fuzzing.measure_line_coverage", return_value=0.0):
                        with redirect_stdout(io.StringIO()):
                            results = run_experiments(1, 20, 12345, Path(directory))

        self.assertEqual(len(results), 80)
        for index in range(20):
            batch = results[index * 4 : (index + 1) * 4]
            self.assertEqual({row["run_seed"] for row in batch}, {12345 + index})
            self.assertEqual(
                [row["strategy"] for row in batch],
                ["grammar", "coverage", "mutation", "mutation_score"],
            )

    def test_line_coverage_writes_an_html_report_when_requested(self):
        inputs = ["enabled = true", "value = 1"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_file = write_inputs(root / "inputs.txt", inputs)
            html_dir = root / "coverage_html"

            coverage_pct = measure_line_coverage(input_file, html_dir)

            self.assertGreater(coverage_pct, 0)
            self.assertTrue((html_dir / "index.html").is_file())
            self.assertGreater(len(list(html_dir.glob("*.html"))), 1)
            index = (html_dir / "index.html").read_text(encoding="utf-8")
            text = re.sub(r"<[^>]+>", "", index).replace("\\", "/")
            self.assertIn("toml_sut/sut/tomli/_parser.py", text)
            self.assertNotIn("generated_mutants/", text)


if __name__ == "__main__":
    unittest.main()
