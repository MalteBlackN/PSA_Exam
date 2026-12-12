import unittest
from pathlib import Path

from fuzzingbook.fuzzingbook.Grammars import is_valid_grammar

from abnf_to_book import (
    ABNFGrammarFuzzer,
    TOML_CHARACTER_RANGES,
    TOML_GRAMMAR,
    abnf_to_fuzzingbook,
)


class AbnfToBookTests(unittest.TestCase):
    def test_toml_abnf_converts_to_valid_full_grammar(self):
        self.assertTrue(is_valid_grammar(TOML_GRAMMAR))
        for rule in (
            "<ml-basic-string>",
            "<ml-literal-string>",
            "<array-table>",
            "<inline-table>",
            "<offset-date-time>",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, TOML_GRAMMAR)

    def test_large_character_ranges_are_generated_without_enumeration(self):
        grammar, character_ranges = abnf_to_fuzzingbook(
            (Path(__file__).resolve().parents[2] / "toml.abnf").read_text(
                encoding="ascii"
            )
        )
        self.assertTrue(character_ranges)

        for symbol, (start, end) in character_ranges.items():
            generated = ABNFGrammarFuzzer(
                grammar,
                character_ranges,
                start_symbol=symbol,
            ).fuzz()
            self.assertEqual(len(generated), 1)
            self.assertLessEqual(start, ord(generated))
            self.assertLessEqual(ord(generated), end)

    def test_full_toml_grammar_generates_an_input(self):
        generated = ABNFGrammarFuzzer(
            TOML_GRAMMAR,
            TOML_CHARACTER_RANGES,
            min_nonterminals=3,
            max_nonterminals=10,
        ).fuzz()
        self.assertIsInstance(generated, str)


if __name__ == "__main__":
    unittest.main()
