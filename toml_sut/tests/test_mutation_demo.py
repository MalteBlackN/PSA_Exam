import importlib
import unittest

from mutation_demo import kills_mutant
from toml_sut.sut.harness import toml_parser


class MutationDemoTests(unittest.TestCase):
    def test_true_input_kills_mutant(self):
        self.assertTrue(kills_mutant("enabled = true"))
        self.assertEqual(toml_parser("enabled = true"), {"enabled": True})

    def test_false_input_does_not_kill_mutant(self):
        self.assertFalse(kills_mutant("enabled = false"))

    def test_archived_mutant_harnesses_load_their_own_parsers(self):
        examples = {
            "accept_invalid_values": ("x = z", {"x": None}),
            "accept_unclosed_arrays": ("x = [1 ", {"x": [1]}),
            "allow_duplicate_inline_keys": ("x = {a = 1, a = 2}", {"x": {"a": 2}}),
            "allow_duplicate_tables": ("[a]\n[a]", {"a": {}}),
        }
        for name, (inp, expected) in examples.items():
            with self.subTest(mutant=name):
                harness = importlib.import_module(f"toml_sut.mutants.{name}.sut.harness")
                self.assertIsNone(toml_parser(inp))
                self.assertEqual(harness.toml_parser(inp), expected)


if __name__ == "__main__":
    unittest.main()
