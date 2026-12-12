import unittest
from types import SimpleNamespace

from fuzzingbook.fuzzingbook.GreyboxFuzzer import (
    GreyboxFuzzer,
    MutationRaritySchedule,
    MutationScoreSchedule,
    MutationValiditySchedule,
    PowerSchedule,
    Seed,
)

from mutation_guided_runner import MutationGuidedRunner
from suts.tomli.generated_sut_mutants import load_generated_mutants
from suts.tomli.sut.harness import toml_parser
from suts.toml_mutator import TomlMutator


class MutationGuidedRunnerTests(unittest.TestCase):
    def setUp(self):
        self.runner = MutationGuidedRunner(toml_parser, load_generated_mutants()[:3])

    def test_coverage_reports_kills_for_only_the_current_input(self):
        _, outcome = self.runner.run("value = []")
        self.assertEqual(outcome, self.runner.PASS)
        self.assertEqual(self.runner.coverage(), {0})

        self.runner.run("value = 1 # comment")
        self.assertEqual(self.runner.coverage(), {1})

        self.runner.run("[a]\n[a]")
        self.assertEqual(self.runner.coverage(), {2})

    def test_greybox_fuzzer_accepts_mutation_guided_runner(self):
        fuzzer = GreyboxFuzzer(
            seeds=["value = []", "value = 1 # comment"],
            mutator=TomlMutator(),
            schedule=PowerSchedule(),
        )

        fuzzer.runs(self.runner, trials=3)

        self.assertEqual(len(fuzzer.inputs), 3)
        self.assertGreaterEqual(len(fuzzer.population), 2)

    def test_nan_values_do_not_kill_an_identical_parser(self):
        runner = MutationGuidedRunner(toml_parser, [SimpleNamespace(loads=toml_parser)])
        for inp in ("value = nan", "items = [nan, { value = nan }]"):
            with self.subTest(inp=inp):
                runner.run(inp)
                self.assertEqual(runner.coverage(), set())

    def test_comparison_distinguishes_return_and_exception_types(self):
        def raises(error):
            def parser(_inp):
                raise error
            return parser

        original = raises(ValueError("original"))
        mutants = [
            SimpleNamespace(loads=raises(ValueError("different message"))),
            SimpleNamespace(loads=raises(TypeError("different type"))),
            SimpleNamespace(loads=lambda _inp: None),
        ]
        runner = MutationGuidedRunner(original, mutants)
        self.assertEqual(runner.run("input"), ("input", runner.PASS))
        self.assertEqual(runner.coverage(), {1, 2})
        self.assertEqual(runner.mutant_kill_scores, [0, 1, 1])

        runner = MutationGuidedRunner(lambda _inp: None, [mutants[0]])
        self.assertEqual(runner.run("input"), ("input", runner.PASS))
        self.assertEqual(runner.coverage(), {0})

    def test_rarity_schedule_favors_seeds_killing_rare_mutants(self):
        schedule = MutationRaritySchedule([99, 1])
        frequent_killer = Seed("frequent")
        frequent_killer.coverage = {0}
        rare_killer = Seed("rare")
        rare_killer.coverage = {1}
        no_kills = Seed("none")

        schedule.assignEnergy([frequent_killer, rare_killer, no_kills])

        self.assertGreater(rare_killer.energy, frequent_killer.energy)
        self.assertGreater(no_kills.energy, 0)

    def test_score_schedule_favors_seeds_killing_more_mutants(self):
        schedule = MutationScoreSchedule(4)
        no_kills = Seed("none")
        one_kill = Seed("one")
        one_kill.coverage = {0}
        two_kills = Seed("two")
        two_kills.coverage = {0, 1}

        schedule.assignEnergy([no_kills, one_kill, two_kills])

        self.assertAlmostEqual(no_kills.energy, 0.1)
        self.assertAlmostEqual(one_kill.energy, 0.35)
        self.assertAlmostEqual(two_kills.energy, 0.6)

    def test_score_schedule_rejects_empty_training_set(self):
        with self.assertRaises(ValueError):
            MutationScoreSchedule(0)

    def test_validity_schedule_boosts_valid_seeds_without_excluding_invalid(self):
        validity = {"valid": True, "invalid": False, "empty": False}
        schedule = MutationValiditySchedule(4, validity)
        valid = Seed("valid")
        valid.coverage = {0, 1}
        invalid = Seed("invalid")
        invalid.coverage = {0, 1}
        no_kills = Seed("empty")

        schedule.assignEnergy([valid, invalid, no_kills])

        self.assertAlmostEqual(valid.energy, 2 * invalid.energy)
        self.assertGreater(invalid.energy, no_kills.energy)
        self.assertGreater(no_kills.energy, 0)

    def test_validity_schedule_requires_recorded_validity(self):
        schedule = MutationValiditySchedule(1, {})
        with self.assertRaises(KeyError):
            schedule.assignEnergy([Seed("unrecorded")])


if __name__ == "__main__":
    unittest.main()
