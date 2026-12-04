import unittest

from fuzzingbook.fuzzingbook.GreyboxFuzzer import (
    GreyboxFuzzer,
    MutationRaritySchedule,
    PowerSchedule,
    Seed,
)

from mutation_guided_runner import MutationGuidedRunner
from toml_sut.sut.harness import toml_parser
from toml_sut.tomli_mutants import MutantParser, load_mutants
from toml_sut.toml_mutator import TomlMutator


class MutationGuidedRunnerTests(unittest.TestCase):
    def setUp(self):
        self.runner = MutationGuidedRunner(toml_parser, load_mutants())

    def test_coverage_reports_kills_for_only_the_current_input(self):
        _, outcome = self.runner.run("enabled = true")
        self.assertEqual(outcome, self.runner.PASS)
        self.assertEqual(self.runner.coverage(), {0})

        self.runner.run("value = 1")
        self.assertEqual(self.runner.coverage(), {1})

        self.runner.run("message = ' text '")
        self.assertEqual(self.runner.coverage(), {2, 4})

    def test_greybox_fuzzer_accepts_mutation_guided_runner(self):
        fuzzer = GreyboxFuzzer(
            seeds=["enabled = true", "value = 1"],
            mutator=TomlMutator(),
            schedule=PowerSchedule(),
        )

        fuzzer.runs(self.runner, trials=3)

        self.assertEqual(self.runner.inputs_tested, 3)
        self.assertGreaterEqual(len(fuzzer.population), 2)

    def test_nan_values_do_not_kill_an_identical_parser(self):
        runner = MutationGuidedRunner(toml_parser, [MutantParser(toml_parser)])
        for inp in ("value = nan", "items = [nan, { value = nan }]"):
            with self.subTest(inp=inp):
                runner.run(inp)
                self.assertEqual(runner.coverage(), set())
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


if __name__ == "__main__":
    unittest.main()
