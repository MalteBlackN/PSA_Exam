import ast
import io
import json
import re
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mutation_guided_runner import MutationGuidedRunner
from run_fuzzing import (
    main,
    measure_line_coverage,
    run_experiments,
    run_strategy,
    score_corpus,
    write_inputs,
)
from tomlkit_sut.generated_sut_mutants import load_generated_mutants
from tomlkit_sut.select_survivor_mutants import allocate_quotas, classify_change
from tomlkit_sut.sut.harness import tomlkit_parser
from tomlkit_sut.toml_mutator import TomlMutator
from tomlkit_sut.tomlkit_mutants import load_mutants


class TomlkitMutationTests(unittest.TestCase):
    def test_local_parser_implementation_is_used(self):
        from tomlkit_sut.sut.tomlkit import api, parser

        self.assertIs(api.Parser, parser.Parser)
        self.assertTrue(api.Parser.__module__.startswith("tomlkit_sut.sut.tomlkit"))
        self.assertEqual(tomlkit_parser("value = 1"), {"value": 1})

    def test_manifest_spreads_mutants_across_files_and_types(self):
        manifest_path = Path(__file__).resolve().parents[1] / "generated_mutants" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mutants = load_generated_mutants()
        self.assertEqual(len(mutants), 52)
        self.assertEqual(len({item["mutmut_id"] for item in manifest}), 52)
        training_counts = Counter(
            item["mutation_type"] for item in manifest if item["group"] == "training"
        )
        heldout_counts = Counter(
            item["mutation_type"] for item in manifest if item["group"] == "heldout"
        )
        self.assertEqual(sorted(training_counts.values()), [1] * 8 + [2])
        self.assertEqual(sorted(heldout_counts.values()), [2] + [4] * 10)
        self.assertEqual(sum(mutant.group == "training" for mutant in mutants), 10)
        self.assertEqual(sum(mutant.group == "heldout" for mutant in mutants), 42)
        training_files = {
            item["source_file"] for item in manifest if item["group"] == "training"
        }
        self.assertEqual(training_files, {
            "_compat.py", "_utils.py", "api.py", "container.py",
            "exceptions.py", "items.py", "parser.py", "source.py",
        })
        self.assertGreaterEqual(
            len({item["source_file"] for item in manifest if item["group"] == "heldout"}), 6
        )

    def test_each_mutant_has_a_distinguishing_witness(self):
        mutants = load_generated_mutants()
        for mutant in mutants:
            with self.subTest(mutant=mutant.name):
                self.assertIsNotNone(mutant.witness)
                runner = MutationGuidedRunner(tomlkit_parser, [mutant])
                runner.run(mutant.witness)
                self.assertEqual(runner.coverage(), {0})

    def test_survivor_cohort_is_unwitnessed_and_category_diverse(self):
        mutants = load_generated_mutants(cohort="survivors")
        self.assertEqual(len(mutants), 52)
        self.assertEqual(sum(mutant.group == "training" for mutant in mutants), 10)
        self.assertEqual(sum(mutant.group == "heldout" for mutant in mutants), 42)
        self.assertTrue(all(mutant.witness is None for mutant in mutants))
        self.assertGreaterEqual(len({mutant.mutation_type for mutant in mutants}), 10)

    def test_survivor_selection_covers_rare_categories_and_weights_common_ones(self):
        quotas = allocate_quotas({"common": 80, "less_common": 4, "rare": 1}, 6)
        self.assertEqual(sum(quotas.values()), 6)
        self.assertTrue(all(quotas[category] >= 1 for category in quotas))
        self.assertGreater(quotas["common"], quotas["less_common"])
        self.assertEqual(quotas["rare"], 1)

    def test_mutation_categories_follow_ast_changes(self):
        comparison_change = (
            ("Compare.ops", "[0]"),
            ast.Is(),
            ast.IsNot(),
            "node",
        )
        self.assertEqual(classify_change(comparison_change), "operator.comparison")
        literal_change = (("Constant.value",), 1, 2, "value")
        self.assertEqual(classify_change(literal_change), "literal.number")

    def test_each_snapshot_changes_its_declared_source_file_only(self):
        root = Path(__file__).resolve().parents[1]
        original = root / "sut" / "tomlkit"
        for cohort_dir in ("generated_mutants", "generated_mutants_survivors"):
            manifest = json.loads((root / cohort_dir / "manifest.json").read_text())
            for entry in manifest:
                with self.subTest(cohort=cohort_dir, mutant=entry["name"]):
                    snapshot = root / cohort_dir / entry["name"] / "tomlkit"
                    changed = [
                        path.name for path in original.glob("*.py")
                        if path.read_bytes() != (snapshot / path.name).read_bytes()
                    ]
                    self.assertEqual(changed, [entry["source_file"]])

    def test_handcrafted_mutants_change_parser_behavior(self):
        witnesses = (
            "enabled = true",
            "number = 2",
            'name = "hello"',
            "items = [1, 2, 3]",
            'name = " hello "',
        )
        mutants = load_mutants()
        self.assertEqual(len(mutants), len(witnesses))
        for mutant, witness in zip(mutants, witnesses):
            with self.subTest(mutant=mutant.name):
                runner = MutationGuidedRunner(tomlkit_parser, [mutant])
                runner.run(witness)
                self.assertEqual(runner.coverage(), {0})

    def test_experiment_keeps_handcrafted_mutants_held_out(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch(
                "run_fuzzing.generate_initial_seeds",
                return_value=["enabled = true"],
            ):
                with patch(
                    "run_fuzzing.run_strategy",
                    return_value=(["enabled = true"], 0.0, None),
                ):
                    with patch("run_fuzzing.measure_line_coverage", return_value=0.0):
                        with redirect_stdout(io.StringIO()):
                            rows = run_experiments(
                                1,
                                1,
                                42,
                                Path(directory),
                                sut="tomlkit",
                            )

        self.assertEqual(len(rows), 4)
        training_ids = rows[0]["training_mutants"].split(";")
        heldout_ids = rows[0]["heldout_mutants"].split(";")
        self.assertEqual(len(training_ids), 10)
        self.assertEqual(len(heldout_ids), 47)
        self.assertEqual(heldout_ids[:5], [f"mutant_{index}" for index in range(1, 6)])
        self.assertLessEqual(rows[0]["generated_heldout_mutants_killed"], 42)

    def test_experiment_can_load_survivor_cohort(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch(
                "run_fuzzing.generate_initial_seeds",
                return_value=["enabled = true"],
            ):
                with patch(
                    "run_fuzzing.run_strategy",
                    return_value=(["enabled = true"], 0.0, None),
                ):
                    with patch("run_fuzzing.measure_line_coverage", return_value=0.0):
                        with redirect_stdout(io.StringIO()):
                            rows = run_experiments(
                                1,
                                1,
                                42,
                                Path(directory),
                                sut="tomlkit",
                                mutant_cohort="survivors",
                            )

        self.assertEqual(rows[0]["mutant_cohort"], "survivors")
        self.assertEqual(len(rows[0]["training_mutants"].split(";")), 10)
        heldout_ids = rows[0]["heldout_mutants"].split(";")
        self.assertEqual(len(heldout_ids), 47)
        self.assertEqual(sum(name.startswith("generated_") for name in heldout_ids), 42)
        self.assertLessEqual(rows[0]["generated_heldout_mutants_killed"], 42)

    def test_generated_heldout_count_excludes_manual_mutants(self):
        generated = load_generated_mutants()
        training = [item for item in generated if item.group == "training"]
        heldout = [item for item in generated if item.group == "heldout"]
        manual = load_mutants()
        inputs = ["enabled = true", heldout[0].witness]
        score = score_corpus(inputs, training + manual + heldout, len(training),
                             sut="tomlkit", manual_mutant_count=len(manual))
        runner = MutationGuidedRunner(tomlkit_parser, heldout)
        killed = set()
        for inp in inputs:
            runner.run(inp)
            killed.update(runner.coverage())
        self.assertEqual(score.generated_heldout_mutants_killed, len(killed))
        self.assertGreater(score.heldout_mutants_killed, score.generated_heldout_mutants_killed)

    def test_tomlkit_cli_preserves_defaults_and_supports_time_budget(self):
        with patch("run_fuzzing.run_experiments") as run:
            main(["--sut", "tomlkit"])
        self.assertEqual(run.call_args.args[3], Path("fuzzing_outputs/tomlkit"))
        self.assertEqual(run.call_args.args[4], ("grammar", "coverage", "mutation", "mutation_score"))
        self.assertEqual(run.call_args.kwargs["sut"], "tomlkit")
        with patch("run_fuzzing.run_experiments") as run:
            main(["--sut", "tomlkit", "--time-budget", "1"])
        self.assertEqual(run.call_args.args[4], ("grammar", "coverage_uniform", "mutation_uniform"))
        self.assertEqual(run.call_args.args[5], 1)
        self.assertEqual(run.call_args.kwargs["sut"], "tomlkit")

    def test_tomlkit_cli_selects_survivor_cohort_and_separate_output(self):
        with patch("run_fuzzing.run_experiments") as run:
            main(["--sut", "tomlkit", "--mutant-cohort", "survivors"])
        self.assertEqual(run.call_args.args[3], Path("fuzzing_outputs/tomlkit_survivors"))
        self.assertEqual(run.call_args.kwargs["mutant_cohort"], "survivors")

    def test_tomlkit_schedules_use_selected_parser_and_mutator(self):
        training = [item for item in load_generated_mutants() if item.group == "training"]
        with patch("tomlkit_sut.sut.harness.tomlkit_parser", wraps=tomlkit_parser) as parser:
            with patch("run_fuzzing.GreyboxFuzzer") as fuzzer:
                instance = fuzzer.return_value
                instance.inputs = []
                instance.population = []
                run_strategy("mutation_validity", ["value = 1"], 31, 1, training, sut="tomlkit")
            self.assertIsInstance(fuzzer.call_args.kwargs["mutator"], TomlMutator)
            runner = instance.runs.call_args.args[0]
            runner.run("value = 1")
            parser.assert_called_once_with("value = 1")
        self.assertTrue(fuzzer.call_args.kwargs["schedule"].input_validity["value = 1"])

    def test_tomlkit_fuzzing_strategy_and_corpus_scoring(self):
        mutants = load_generated_mutants()
        training = [item for item in mutants if item.group == "training"]
        heldout = [item for item in mutants if item.group == "heldout"]
        manual = load_mutants()
        evaluation_set = training + manual + heldout
        inputs, _, retained_count = run_strategy(
            "mutation",
            ["enabled = true", "value = 1"],
            run_seed=31,
            trials=3,
            training_mutants=training,
            sut="tomlkit",
        )
        score = score_corpus(inputs, evaluation_set, len(training), sut="tomlkit")

        self.assertEqual(len(inputs), 3)
        self.assertIsNotNone(retained_count)
        self.assertEqual(score.input_count, 3)

    def test_line_coverage_reports_the_bundled_parser(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_file = write_inputs(root / "inputs.txt", ["value = 1"])
            html_dir = root / "coverage_html"

            percentage = measure_line_coverage(input_file, html_dir, sut="tomlkit")

            index = (html_dir / "index.html").read_text(encoding="utf-8")
            text = re.sub(r"<[^>]+>", "", index).replace("\\", "/")
            self.assertGreater(percentage, 0)
            self.assertIn("tomlkit_sut/sut/tomlkit/parser.py", text)

    def test_error_path_mutators_create_rejected_toml(self):
        mutator = TomlMutator()
        for name in (
            "mutate_namespace_conflict",
            "mutate_inline_table_conflict",
            "mutate_incomplete_statement",
        ):
            with self.subTest(mutator=name):
                mutated = getattr(mutator, name)("seed = 1")
                self.assertIsNone(tomlkit_parser(mutated))


if __name__ == "__main__":
    unittest.main()
