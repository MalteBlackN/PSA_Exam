"""TOML-specific mutations for greybox fuzzing."""

import random
import re
from collections.abc import Callable

from fuzzingbook.fuzzingbook.GreyboxFuzzer import Mutator


TOML_NUMBER_MUTATIONS = (
    "0",
    "-0",
    "+42",
    "-17",
    "1_000",
    "0x0",
    "0xDEAD_BEEF",
    "0o755",
    "0b1010_1010",
    "0.0",
    "-0.01",
    "1_000.5_0",
    "5e+22",
    "1e-10",
    "nan",
    "+inf",
    "-inf",
)

TOML_STRING_MUTATIONS = (
    '""',
    '"hello"',
    r'"escaped \b\t\n\f\r\"\\\u0041\U0001F600"',
    '"""first line\nsecond line"""',
    '"""line one\\\n    line two"""',
    '"""hello""""',
    '"""hello"""""',
    "''",
    "'literal # string'",
    "'''first line\nsecond line'''",
    "'''hello''''",
    "'''hello'''''",
)

TOML_ARRAY_MUTATIONS = (
    "[]",
    "[1]",
    "[1, 2, 3,]",
    "[true, false, 1, 1.5, 'text']",
    "[[1, 2], [3, 4]]",
    "[\n  1,\n  2,\n]",
    "[\n  1, # comment inside array\n  2,\n]",
)

TOML_INLINE_TABLE_MUTATIONS = (
    "{}",
    "{ key = 1 }",
    '{ "quoted key" = "value", literal = { nested = true } }',
    "{ dotted.key = 1, values = [1, 2, 3] }",
)

TOML_VALUE_MUTATIONS = (
    "true",
    "false",
    *TOML_NUMBER_MUTATIONS,
    *TOML_STRING_MUTATIONS,
    *TOML_ARRAY_MUTATIONS,
    *TOML_INLINE_TABLE_MUTATIONS,
    "1979-05-27",
    "1979-05-27T07:32:00Z",
    "1979-05-27t07:32:00.999999-07:00",
    "07:32:00.5",
)

TOML_NUMBER_PATTERN = re.compile(
    r"(?:"
    r"[+-]?(?:0|[1-9](?:_?[0-9])*)(?:\.[0-9](?:_?[0-9])*)?"
    r"(?:[eE][+-]?[0-9](?:_?[0-9])*)?"
    r"|0x[0-9A-Fa-f](?:_?[0-9A-Fa-f])*"
    r"|0o[0-7](?:_?[0-7])*"
    r"|0b[01](?:_?[01])*"
    r"|[+-]?(?:inf|nan))"
)


class TomlMutator(Mutator):
    """Combine byte-level mutations with targeted TOML syntax mutations."""

    string_mutations = TOML_STRING_MUTATIONS
    value_mutations = TOML_VALUE_MUTATIONS
    allow_extra_multiline_quotes = True

    def __init__(self):
        super().__init__()
        self.mutators.extend(
            [
                self.mutate_toml_value,
                self.mutate_boolean,
                self.mutate_number_format,
                self.mutate_string_escapes,
                self.swap_string_formats,
                self.mutate_array,
                self.mutate_inline_table,
                self.mutate_table_structure,
                self.mutate_key_styles,
                self.mutate_namespace_conflict,
                self.mutate_inline_table_conflict,
                self.mutate_incomplete_statement,
            ]
        )

    @classmethod
    def _assignment_candidates(cls, lines: list[str]) -> list[tuple[int, int]]:
        candidates = []
        nesting = 0
        quote = None

        for line_index, line in enumerate(lines):
            starts_top_level = nesting == 0 and quote is None
            equals_index = None
            position = 0

            while position < len(line):
                if quote is not None:
                    if quote in {'"', '"""'} and line[position] == "\\":
                        position += 2
                        continue
                    if line.startswith(quote, position):
                        position += len(quote)
                        if cls.allow_extra_multiline_quotes and len(quote) == 3:
                            extra_quotes = 0
                            while (
                                extra_quotes < 2
                                and position < len(line)
                                and line[position] == quote[0]
                            ):
                                position += 1
                                extra_quotes += 1
                        quote = None
                        continue
                    position += 1
                    continue

                character = line[position]
                if character == "#":
                    break
                if character in {'"', "'"}:
                    quote = (
                        character * 3
                        if line.startswith(character * 3, position)
                        else character
                    )
                    position += len(quote)
                    continue
                if character == "=" and nesting == 0 and equals_index is None:
                    equals_index = position
                elif character in "[{":
                    nesting += 1
                elif character in "]}":
                    nesting = max(0, nesting - 1)
                position += 1

            if (
                starts_top_level
                and equals_index is not None
                and nesting == 0
                and quote is None
                and line[:equals_index].strip()
                and line[equals_index + 1 :].strip()
            ):
                candidates.append((line_index, equals_index))

        return candidates

    def _replace_assignment_value(
        self,
        inp: str,
        values: tuple[str, ...],
        matches: Callable[[str], bool] | None = None,
    ) -> str:
        lines = inp.splitlines(keepends=True)
        candidates = [
            (line_index, equals_index)
            for line_index, equals_index in self._assignment_candidates(lines)
            if matches is None
            or matches(lines[line_index][equals_index + 1 :].strip())
        ]
        if not candidates:
            return f"mutated_value = {random.choice(values)}\n"

        line_index, equals_index = random.choice(candidates)
        line = lines[line_index]
        line_ending = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        lines[line_index] = (
            f"{line[:equals_index + 1]} {random.choice(values)}{line_ending}"
        )
        return "".join(lines)

    @staticmethod
    def _unique_name(inp: str, prefix: str) -> str:
        while True:
            name = f"{prefix}_{random.getrandbits(32):08x}"
            if name not in inp:
                return name

    @staticmethod
    def _append_block(inp: str, block: str) -> str:
        separator = "" if not inp or inp.endswith(("\n", "\r")) else "\n"
        return f"{inp}{separator}{block}\n"

    def mutate_toml_value(self, inp: str) -> str:
        """Replace one complete assignment value with a TOML value."""
        return self._replace_assignment_value(inp, self.value_mutations)

    def mutate_boolean(self, inp: str) -> str:
        """Flip a complete boolean assignment without editing comments or strings."""
        lines = inp.splitlines(keepends=True)
        for line_index, equals_index in self._assignment_candidates(lines):
            line = lines[line_index]
            value = line[equals_index + 1 :].split("#", 1)[0].strip()
            if value in {"true", "false"}:
                replacement = "false" if value == "true" else "true"
                ending = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
                lines[line_index] = f"{line[:equals_index + 1]} {replacement}{ending}"
                return "".join(lines)
        return self._replace_assignment_value(inp, ("true", "false"))

    def mutate_number_format(self, inp: str) -> str:
        """Replace numeric assignments with boundary and radix variants."""
        return self._replace_assignment_value(
            inp,
            TOML_NUMBER_MUTATIONS,
            matches=lambda value: TOML_NUMBER_PATTERN.fullmatch(
                value.split("#", 1)[0].strip()
            )
            is not None,
        )

    def mutate_string_escapes(self, inp: str) -> str:
        """Use valid basic, escaped, and multiline string values."""
        return self._replace_assignment_value(inp, self.string_mutations)

    def swap_string_formats(self, inp: str) -> str:
        """Replace a value with another TOML string form."""
        return self._replace_assignment_value(
            inp,
            self.string_mutations,
            matches=lambda value: value.lstrip().startswith(('"', "'")),
        )

    def mutate_array(self, inp: str) -> str:
        """Exercise empty, nested, heterogeneous, commented, and trailing-comma arrays."""
        return self._replace_assignment_value(inp, TOML_ARRAY_MUTATIONS)

    def mutate_inline_table(self, inp: str) -> str:
        """Exercise inline tables with quoted, dotted, and nested keys."""
        return self._replace_assignment_value(inp, TOML_INLINE_TABLE_MUTATIONS)

    def mutate_table_structure(self, inp: str) -> str:
        """Add nested tables and repeated array-table entries."""
        name = self._unique_name(inp, "mutated")
        block = (
            f"[{name}]\n"
            "value = 1\n"
            f"[{name}.nested]\n"
            'label = "nested table"\n'
            f"[[{name}.items]]\n"
            "id = 1\n"
            f"[[{name}.items]]\n"
            "id = 2"
        )
        return self._append_block(inp, block)

    def mutate_key_styles(self, inp: str) -> str:
        """Add bare, quoted, literal, and dotted key forms in a fresh table."""
        name = self._unique_name(inp, "keys")
        block = (
            f"[{name}]\n"
            'bare_key = "bare"\n'
            '"quoted key" = 1\n'
            "'literal.key' = 2\n"
            "dotted.key = 3"
        )
        return self._append_block(inp, block)

    def mutate_namespace_conflict(self, inp: str) -> str:
        """Add conflicting scalar or frozen namespaces."""
        name = self._unique_name(inp, "conflict")
        block = random.choice(
            (
                f"[{name}]\nvalue = 1\nvalue.child = 2",
                f"[{name}]\nvalue = 1\n[{name}.value.child]",
                f"[{name}]\nvalue = {{ child = 1 }}\n[[{name}.value.child]]",
            )
        )
        return self._append_block(inp, block)

    def mutate_inline_table_conflict(self, inp: str) -> str:
        """Add an inline table that reuses a scalar or frozen namespace."""
        name = self._unique_name(inp, "conflict")
        value = random.choice(
            (
                "{ item = 1, item.child = 2 }",
                "{ item = { child = 1 }, item.child = 2 }",
            )
        )
        return self._append_block(inp, f"[{name}]\nvalue = {value}")

    def mutate_incomplete_statement(self, inp: str) -> str:
        """Add a truncated header or malformed multiline string escape."""
        name = self._unique_name(inp, "incomplete")
        ending = random.choice(
            ("[", f'{name} = """text\\ ', f'{name} = """text\\ x"""')
        )
        return self._append_block(inp, "") + ending
