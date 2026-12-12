"""TOMLKit-specific variants of the shared TOML mutator."""

from suts.toml_mutator import TOML_STRING_MUTATIONS, TOML_VALUE_MUTATIONS, TomlMutator as BaseTomlMutator


_EXTRA_QUOTE_VALUES = {
    '"""hello""""',
    '"""hello"""""',
    "'''hello''''",
    "'''hello'''''",
}


class TomlMutator(BaseTomlMutator):
    string_mutations = tuple(value for value in TOML_STRING_MUTATIONS if value not in _EXTRA_QUOTE_VALUES)
    value_mutations = tuple(value for value in TOML_VALUE_MUTATIONS if value not in _EXTRA_QUOTE_VALUES)
    allow_extra_multiline_quotes = False
