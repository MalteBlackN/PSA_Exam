import unittest

from mutation_demo import kills_mutant
from sut.harness import toml_parser


class MutationDemoTests(unittest.TestCase):
    def test_true_input_kills_mutant(self):
        self.assertTrue(kills_mutant("enabled = true"))
        self.assertEqual(toml_parser("enabled = true"), {"enabled": True})

    def test_false_input_does_not_kill_mutant(self):
        self.assertFalse(kills_mutant("enabled = false"))


if __name__ == "__main__":
    unittest.main()
