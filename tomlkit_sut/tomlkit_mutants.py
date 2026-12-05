"""Hand-crafted TOMLKit parser mutants."""

from collections.abc import Callable
from typing import Any
from unittest.mock import patch

from tomlkit_sut.sut.harness import tomlkit_parser
from tomlkit_sut.sut.tomlkit.items import item as make_item
from tomlkit_sut.sut.tomlkit.parser import Parser


class MutantParser:
    def __init__(self, name: str, transform: Callable[[Any], Any]):
        self.name = name
        self.transform = transform

    def loads(self, inp: str) -> Any:
        original_parse_value = Parser._parse_value
        transform = self.transform

        def parse_value_mutant(parser: Parser) -> Any:
            parsed = original_parse_value(parser)
            value = parsed.unwrap()
            return make_item(transform(value))

        with patch.object(Parser, "_parse_value", parse_value_mutant):
            return tomlkit_parser(inp)


def _flip_booleans(value: Any) -> Any:
    return not value if isinstance(value, bool) else value


def _negate_numbers(value: Any) -> Any:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return -value
    return value


def _uppercase_strings(value: Any) -> Any:
    return value.upper() if isinstance(value, str) else value


def _reverse_arrays(value: Any) -> Any:
    return list(reversed(value)) if isinstance(value, list) else value


def _strip_strings(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


def load_mutants() -> list[MutantParser]:
    return [
        MutantParser("boolean_flip", _flip_booleans),
        MutantParser("number_negate", _negate_numbers),
        MutantParser("string_upper", _uppercase_strings),
        MutantParser("array_reverse", _reverse_arrays),
        MutantParser("string_strip", _strip_strings),
    ]
