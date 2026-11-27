import unittest

from fuzzingbook.fuzzingbook.GreyboxFuzzer import GreyboxFuzzer, PowerSchedule

from mutation_guided_runner import MutationGuidedRunner
from sut.harness import toml_parser
from tomli_mutants import load_mutants
from toml_mutator import TomlMutator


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


if __name__ == "__main__":
    unittest.main()
