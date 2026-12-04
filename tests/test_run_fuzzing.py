import tempfile
import unittest
from pathlib import Path

from run_fuzzing import (
    generate_initial_seeds,
    measure_line_coverage,
    run_strategy,
    score_corpus,
    write_inputs,
)
from tomli_mutants import load_mutants


class FuzzingExperimentTests(unittest.TestCase):
    def test_corpus_score_separates_training_and_heldout_mutants(self):
        inputs = [
            "enabled = true",
            "value = 1",
            "message = ' text '",
            "items = [1, 2]",
        ]

        score = score_corpus(inputs, load_mutants())

        self.assertEqual(score.input_count, 4)
        self.assertEqual(score.unique_input_count, 4)
        self.assertEqual(score.valid_input_count, 4)
        self.assertEqual(score.training_mutants_killed, 3)
        self.assertEqual(score.heldout_mutants_killed, 2)

    def test_mutation_guided_runs_are_reproducible_for_a_fixed_seed(self):
        mutants = load_mutants()
        seeds = generate_initial_seeds(17, count=3)

        first_inputs, _ = run_strategy(
            "mutation", seeds, run_seed=29, trials=10, training_mutants=mutants[:3]
        )
        second_inputs, _ = run_strategy(
            "mutation", seeds, run_seed=29, trials=10, training_mutants=mutants[:3]
        )

        self.assertEqual(first_inputs, second_inputs)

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


if __name__ == "__main__":
    unittest.main()
