import unittest

from toml_sut.sut.harness import toml_parser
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


if __name__ == "__main__":
    unittest.main()
