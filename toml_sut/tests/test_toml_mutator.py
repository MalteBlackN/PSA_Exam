import unittest
from unittest.mock import patch

from toml_sut.sut.harness import toml_parser
from toml_sut.sut.tomli import TOMLDecodeError, loads
from toml_sut.toml_mutator import (
    TOML_ARRAY_MUTATIONS,
    TOML_INLINE_TABLE_MUTATIONS,
    TOML_NUMBER_MUTATIONS,
    TOML_STRING_MUTATIONS,
    TomlMutator,
)


class TomlMutatorTests(unittest.TestCase):
    def setUp(self):
        self.mutator = TomlMutator()

    def test_value_templates_are_valid_toml(self):
        for value in (
            *TOML_NUMBER_MUTATIONS,
            *TOML_STRING_MUTATIONS,
            *TOML_ARRAY_MUTATIONS,
            *TOML_INLINE_TABLE_MUTATIONS,
        ):
            with self.subTest(value=value):
                self.assertIsNotNone(toml_parser(f"value = {value}\n"))

    def test_targeted_value_mutators_replace_only_complete_assignments(self):
        document = "array = [\n  1,\n  2,\n]\nvalue = 0\n"

        array_result = toml_parser(self.mutator.mutate_array(document))
        inline_result = toml_parser(self.mutator.mutate_inline_table(document))

        self.assertEqual(array_result["array"], [1, 2])
        self.assertIsInstance(array_result["value"], list)
        self.assertEqual(inline_result["array"], [1, 2])
        self.assertIsInstance(inline_result["value"], dict)

    def test_string_mutation_handles_extra_multiline_closing_quotes(self):
        examples = (
            ('"""hello""""', 'hello"'),
            ('"""hello"""""', 'hello""'),
            ("'''hello''''", "hello'"),
            ("'''hello'''''", "hello''"),
        )
        for value, expected in examples:
            with self.subTest(value=value):
                def choose(options):
                    if options and isinstance(options[0], tuple):
                        return options[0]
                    self.assertIn(value, options)
                    return value

                with patch("toml_sut.toml_mutator.random.choice", side_effect=choose):
                    mutated = self.mutator.mutate_string_escapes(
                        f"value = {value}\nafter = 1\n"
                    )

                self.assertEqual(toml_parser(mutated), {"value": expected, "after": 1})

    def test_boolean_mutation_flips_the_assignment_value(self):
        mutated = self.mutator.mutate_boolean("enabled = true\n")
        self.assertEqual(toml_parser(mutated), {"enabled": False})

    def test_table_mutation_adds_nested_tables_and_array_tables(self):
        parsed = toml_parser(
            self.mutator.mutate_table_structure("original = 1\n")
        )

        self.assertEqual(parsed["original"], 1)
        section_name = next(key for key in parsed if key.startswith("mutated_"))
        self.assertEqual(
            parsed[section_name]["items"],
            [{"id": 1}, {"id": 2}],
        )
        self.assertEqual(parsed[section_name]["nested"]["label"], "nested table")

    def test_key_mutation_adds_bare_quoted_literal_and_dotted_keys(self):
        parsed = toml_parser(self.mutator.mutate_key_styles("original = 1\n"))
        section_name = next(key for key in parsed if key.startswith("keys_"))

        self.assertEqual(parsed[section_name]["bare_key"], "bare")
        self.assertEqual(parsed[section_name]["quoted key"], 1)
        self.assertEqual(parsed[section_name]["literal.key"], 2)
        self.assertEqual(parsed[section_name]["dotted"]["key"], 3)

    def test_namespace_conflicts_reject_scalar_and_frozen_parents(self):
        for index, message in enumerate(
            ("Cannot overwrite a value", "Cannot overwrite a value", "Cannot mutate immutable namespace")
        ):
            with self.subTest(variant=index):
                with patch("toml_sut.toml_mutator.random.choice", side_effect=lambda options: options[index]):
                    mutated = self.mutator.mutate_namespace_conflict("[existing]\nvalue = 1")
                with self.assertRaises(TOMLDecodeError) as error:
                    loads(mutated)
                self.assertIn(message, error.exception.msg)
                self.assertTrue(mutated.startswith("[existing]\nvalue = 1\n"))

    def test_inline_table_conflicts_reject_scalar_and_frozen_parents(self):
        for index, message in enumerate(
            ("Cannot overwrite a value", "Cannot mutate immutable namespace")
        ):
            with self.subTest(variant=index):
                with patch("toml_sut.toml_mutator.random.choice", side_effect=lambda options: options[index]):
                    mutated = self.mutator.mutate_inline_table_conflict("original = 1\n")
                with self.assertRaises(TOMLDecodeError) as error:
                    loads(mutated)
                self.assertIn(message, error.exception.msg)
                self.assertTrue(mutated.startswith("original = 1\n"))

    def test_incomplete_statements_are_rejected_after_a_valid_prefix(self):
        for index in range(3):
            with self.subTest(variant=index):
                with patch("toml_sut.toml_mutator.random.choice", side_effect=lambda options: options[index]):
                    mutated = self.mutator.mutate_incomplete_statement("original = 1")
                self.assertTrue(mutated.startswith("original = 1\n"))
                with self.assertRaises(TOMLDecodeError):
                    loads(mutated)


if __name__ == "__main__":
    unittest.main()
