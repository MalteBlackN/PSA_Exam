import csv
import io
import json
import re
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fuzzingbook.fuzzingbook.GreyboxFuzzer import (
    AFLFastSchedule,
    CountingGreyboxFuzzer,
    GreyboxFuzzer,
    Mutator,
    MutationRaritySchedule,
    MutationScoreSchedule,
    MutationValiditySchedule,
    PowerSchedule,
)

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
from suts.generated_mutants import load_parser_package
from suts.tomli import generate_mutants
from suts.tomli.generated_sut_mutants import load_generated_mutants
from suts.tomli.sut.harness import toml_parser
from suts.toml_mutator import TomlMutator


class FuzzingExperimentTests(unittest.TestCase):
    def test_failed_snapshot_import_removes_partial_module(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / "__init__.py"
            package.write_text("raise RuntimeError('broken snapshot')\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "broken snapshot"):
                load_parser_package(package, "_test_failed_snapshot")
            self.assertNotIn("_test_failed_snapshot", sys.modules)

    def test_mutant_exporter_accepts_new_and_legacy_cache_paths(self):
        for source_dir, expected_id in (
            ("suts/tomli/sut", "suts.tomli.sut.tomli._parser.x_test__mutmut_1"),
            ("toml_sut/sut", "toml_sut.sut.tomli._parser.x_test__mutmut_1"),
            ("sut", "sut.tomli._parser.x_test__mutmut_1"),
        ):
            with self.subTest(source_dir=source_dir), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                sut_root = root / "source"
                (sut_root / "sut" / "tomli").mkdir(parents=True)
                (sut_root / "sut" / "tomli" / "__init__.py").write_text("", encoding="utf-8")
                output = root / "output"
                output.mkdir()
                (output / "manifest.json").write_text(json.dumps([{
                    "name": "example", "mutmut_id": "sut.tomli._parser.x_test__mutmut_1",
                }]), encoding="utf-8")
                cache = root / ".mutmut-cache"
                cached_parser = cache / source_dir / "tomli" / "_parser.py"
                cached_parser.parent.mkdir(parents=True)
                cached_parser.write_text("", encoding="utf-8")
                (cache / "pyproject.toml").write_text("", encoding="utf-8")
                (root / "pyproject.toml").write_text("", encoding="utf-8")

                with patch.object(generate_mutants, "ROOT", root), \
                     patch.object(generate_mutants, "TOML_ROOT", sut_root), \
                     patch.object(generate_mutants, "OUTPUT", output), \
                     patch("sys.argv", ["generate_mutants.py", "example"]), \
                     patch("suts.tomli.generate_mutants.subprocess.run") as apply, \
                     redirect_stdout(io.StringIO()):
                    generate_mutants.main()

                self.assertEqual(apply.call_args.args[0][-1], expected_id)
                self.assertTrue((output / "example/tomli/__init__.py").is_file())

    def test_default_cli_requests_three_repetitions(self):
        with patch("run_fuzzing.run_experiments") as run:
            main([])
        self.assertEqual(run.call_args.args[1], 3)
        self.assertEqual(run.call_args.args[3], Path("fuzzing_outputs/report_fresh"))

    def test_cli_rejects_removed_time_budget(self):
        with patch("sys.stderr", new_callable=io.StringIO), \
             patch("run_fuzzing.run_experiments") as run:
            with self.assertRaises(SystemExit) as error:
                main(["--time-budget", "10"])
            self.assertEqual(error.exception.code, 2)
            run.assert_not_called()

    def test_component_flags_select_one_compatible_strategy(self):
        examples = (
            (["--fuzzer", "grammar"], "grammar"),
            (["--fuzzer", "coverage"], "coverage"),
            (["--fuzzer", "coverage", "--mutator", "base", "--scheduler", "power"],
             "coverage_base_uniform"),
            (["--fuzzer", "coverage", "--mutator", "toml", "--scheduler", "power"],
             "coverage_uniform"),
            (["--fuzzer", "mutation"], "mutation"),
            (["--fuzzer", "mutation", "--mutator", "base", "--scheduler", "score"],
             "mutation_base_score"),
            (["--fuzzer", "mutation", "--mutator", "base", "--scheduler", "validity"],
             "mutation_base_validity"),
        )
        for arguments, expected in examples:
            with self.subTest(arguments=arguments), patch("run_fuzzing.run_experiments") as run:
                main(["--sut", "tomlkit", *arguments])
                self.assertEqual(run.call_args.args[4], (expected,))
                self.assertEqual(run.call_args.kwargs["sut"], "tomlkit")

    def test_component_flags_reject_incompatible_or_ambiguous_options(self):
        examples = (
            ["--mutator", "base"],
            ["--fuzzer", "grammar", "--scheduler", "power"],
            ["--fuzzer", "coverage", "--scheduler", "rarity"],
            ["--fuzzer", "mutation", "--scheduler", "afl"],
            ["--strategies", "grammar", "--fuzzer", "grammar"],
        )
        for arguments in examples:
            with self.subTest(arguments=arguments), redirect_stdout(io.StringIO()), \
                 patch("sys.stderr", new_callable=io.StringIO), \
                 patch("run_fuzzing.run_experiments") as run:
                with self.assertRaises(SystemExit) as error:
                    main(arguments)
                self.assertEqual(error.exception.code, 2)
                run.assert_not_called()

    def test_new_base_mutator_scheduler_combinations_are_used(self):
        mutants = load_generated_mutants()[:3]
        for strategy, schedule_type in (
            ("mutation_base_score", MutationScoreSchedule),
            ("mutation_base_validity", MutationValiditySchedule),
        ):
            with self.subTest(strategy=strategy):
                with patch("fuzzing_setup.GreyboxFuzzer", wraps=GreyboxFuzzer) as fuzzer:
                    run_strategy(strategy, ["value = 1"], 29, 2, mutants)
                self.assertIs(type(fuzzer.call_args.kwargs["mutator"]), Mutator)
                self.assertIs(type(fuzzer.call_args.kwargs["schedule"]), schedule_type)

    def test_generated_mutants_are_isolated_and_have_witnesses(self):
        manifest_path = Path(__file__).resolve().parents[1] / "generated_mutants" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mutants = load_generated_mutants()
        self.assertEqual(sum(mutant.group == "training" for mutant in mutants), 10)
        self.assertEqual(sum(mutant.group == "heldout" for mutant in mutants), 42)
        self.assertEqual(len({entry["mutmut_id"] for entry in manifest}), len(manifest))
        type_counts = Counter(entry["mutation_type"] for entry in manifest)
        training_counts = Counter(
            entry["mutation_type"] for entry in manifest if entry["group"] == "training"
        )
        heldout_counts = Counter(
            entry["mutation_type"] for entry in manifest if entry["group"] == "heldout"
        )
        self.assertEqual(len(type_counts), 11)
        self.assertTrue(set(training_counts) < set(type_counts))
        self.assertEqual(set(heldout_counts), set(type_counts))
        self.assertEqual(sorted(training_counts.values()), [1] * 8 + [2])
        self.assertEqual(heldout_counts.pop("if_expression"), 1)
        self.assertEqual(heldout_counts.pop("number"), 5)
        self.assertEqual(set(heldout_counts.values()), {4})
        for mutation_type in list(heldout_counts) + ["number"]:
            classes = Counter(
                entry["witness_class"] for entry in manifest
                if entry["group"] == "heldout" and entry["mutation_type"] == mutation_type
                and entry.get("selection") != "pilot_challenge"
            )
            self.assertEqual(classes, {"simple": 2, "edge": 2})
        for entry, mutant in zip(manifest, mutants):
            with self.subTest(mutant=mutant.name):
                self.assertEqual(toml_parser("value = 1"), {"value": 1})
                self.assertIsNone(toml_parser("invalid = ["))
                runner = MutationGuidedRunner(toml_parser, [mutant])
                runner.run(entry["witness"])
                self.assertEqual(runner.coverage(), {0})
                self.assertEqual(toml_parser("value = 1"), {"value": 1})

    def test_corpus_score_separates_training_and_heldout_mutants(self):
        inputs = ["value = []", "value = []", "value = 1 # comment", "[a]\n[a]"]

        score = score_corpus(inputs, load_generated_mutants()[:3], 2)

        self.assertEqual(score.input_count, 4)
        self.assertEqual(score.unique_input_count, 3)
        self.assertEqual(score.valid_input_count, 3)
        self.assertEqual(score.training_mutants_killed, 2)
        self.assertEqual(score.training_kill_events, 3)
        self.assertEqual(score.heldout_mutants_killed, 1)
        self.assertEqual(score.heldout_kill_events, 1)
        self.assertEqual(score.generated_heldout_mutants_killed, 1)

    def test_selected_strategy_runs_without_other_variants(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("run_fuzzing.generate_initial_seeds", return_value=["x = 1"]):
                with patch("run_fuzzing.run_strategy", return_value=(["x = 1"], 0.1, 1)):
                    with patch("run_fuzzing.measure_line_coverage", return_value=80.0):
                        with redirect_stdout(io.StringIO()):
                            results = run_experiments(
                                1, 1, 12345, Path(directory), ("coverage_uniform",)
                            )
            self.assertEqual([row["strategy"] for row in results], ["coverage_uniform"])
            self.assertFalse((Path(directory) / "experiment_curves.csv").exists())

    def test_coverage_baselines_differ_only_in_schedule(self):
        for strategy, mutator_type, schedule_type in (
            ("coverage", TomlMutator, AFLFastSchedule),
            ("coverage_uniform", TomlMutator, PowerSchedule),
            ("coverage_base", Mutator, AFLFastSchedule),
            ("coverage_base_uniform", Mutator, PowerSchedule),
        ):
            with self.subTest(strategy=strategy):
                with patch("fuzzing_setup.CountingGreyboxFuzzer", wraps=CountingGreyboxFuzzer) as fuzzer:
                    run_strategy(strategy, ["value = 1"], 29, 2, [])
                self.assertIs(type(fuzzer.call_args.kwargs["mutator"]), mutator_type)
                self.assertIs(type(fuzzer.call_args.kwargs["schedule"]), schedule_type)

    def test_mutation_guided_runs_are_reproducible_for_a_fixed_seed(self):
        mutants = load_generated_mutants()
        seeds = generate_initial_seeds(17, count=3)

        for strategy in (
            "mutation", "mutation_uniform", "mutation_score",
            "mutation_validity", "mutation_base", "mutation_base_uniform",
        ):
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
        mutants = load_generated_mutants()[:3]
        with patch("fuzzing_setup.MutationScoreSchedule", wraps=MutationScoreSchedule) as schedule:
            run_strategy(
                "mutation_score", ["value = 1"], run_seed=29,
                trials=2, training_mutants=mutants,
            )
        schedule.assert_called_once_with(len(mutants))

    def test_baselines_change_only_schedule_or_mutator(self):
        mutants = load_generated_mutants()[:3]
        for strategy, mutator_type, schedule_type in (
            ("mutation", TomlMutator, MutationRaritySchedule),
            ("mutation_uniform", TomlMutator, PowerSchedule),
            ("mutation_base", Mutator, MutationRaritySchedule),
            ("mutation_base_uniform", Mutator, PowerSchedule),
        ):
            with self.subTest(strategy=strategy):
                with patch("fuzzing_setup.GreyboxFuzzer", wraps=GreyboxFuzzer) as fuzzer:
                    run_strategy(strategy, ["value = 1"], 29, 2, mutants)
                self.assertIs(type(fuzzer.call_args.kwargs["mutator"]), mutator_type)
                self.assertIs(type(fuzzer.call_args.kwargs["schedule"]), schedule_type)

    def test_validity_strategy_records_parser_results_and_keeps_kill_set_retention(self):
        mutants = [SimpleNamespace(loads=toml_parser)]
        seeds = ["", "invalid = [", "value = 1"]
        with patch("fuzzing_setup.MutationValiditySchedule", wraps=MutationValiditySchedule) as schedule:
            inputs, _, retained = run_strategy(
                "mutation_validity", seeds, run_seed=29, trials=3, training_mutants=mutants
            )

        self.assertEqual(inputs, seeds)
        self.assertEqual(retained, 1)
        self.assertEqual(schedule.call_args.args[0], 1)
        self.assertEqual(
            schedule.call_args.args[1],
            {"": True, "invalid = [": False, "value = 1": True},
        )

    def test_validity_strategy_records_parser_exceptions_as_invalid(self):
        mutants = [SimpleNamespace(loads=toml_parser)]
        with patch("fuzzing_setup.toml_parser", side_effect=RecursionError("too deep")):
            with patch("fuzzing_setup.MutationValiditySchedule", wraps=MutationValiditySchedule) as schedule:
                run_strategy(
                    "mutation_validity", ["x"], run_seed=29, trials=2,
                    training_mutants=mutants,
                )
        self.assertIs(schedule.call_args.args[1]["x"], False)

    def test_retained_population_is_reported_for_guided_strategies(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch("run_fuzzing.generate_initial_seeds", return_value=["x = 1"] * 2):
                with patch("run_fuzzing.run_strategy", wraps=run_strategy) as strategy:
                    with redirect_stdout(output):
                        results = run_experiments(2, 1, 123, Path(directory))

            self.assertEqual([row["retained_seed_count"] for row in results], [None] + [1] * 10)
            self.assertEqual(results[0]["training_mutants"].count("generated_"), 10)
            self.assertNotIn("mutant_1", results[0]["training_mutants"])
            self.assertEqual(results[0]["heldout_mutants"].count("generated_"), 42)
            self.assertTrue(all(
                name.startswith("generated_") for name in results[0]["heldout_mutants"].split(";")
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
            self.assertEqual([row["retained_seed_count"] for row in rows], [""] + ["1"] * 10)
            self.assertTrue(all(
                row["generated_heldout_mutants_killed"] == row["heldout_mutants_killed"]
                for row in rows
            ))
            self.assertIn("retained-seeds=n/a", output.getvalue())
            self.assertEqual(output.getvalue().count("retained-seeds=1"), 10)

    def test_repetitions_use_distinct_seeds_paired_across_strategies(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("run_fuzzing.generate_initial_seeds", return_value=["x = 1"]):
                with patch("run_fuzzing.run_strategy", return_value=(["x = 1"], 0.0, None)):
                    with patch("run_fuzzing.measure_line_coverage", return_value=0.0):
                        with redirect_stdout(io.StringIO()):
                            results = run_experiments(1, 20, 12345, Path(directory))

        self.assertEqual(len(results), 220)
        for index in range(20):
            batch = results[index * 11 : (index + 1) * 11]
            self.assertEqual({row["run_seed"] for row in batch}, {12345 + index})
            self.assertEqual(
                [row["strategy"] for row in batch],
                [
                    "grammar", "coverage", "coverage_uniform", "coverage_base", "coverage_base_uniform",
                    "mutation", "mutation_uniform",
                    "mutation_score", "mutation_validity", "mutation_base", "mutation_base_uniform",
                ],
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
            self.assertIn("suts/tomli/sut/tomli/_parser.py", text)
            self.assertNotIn("generated_mutants/", text)


if __name__ == "__main__":
    unittest.main()
