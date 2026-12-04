from typing import Any, Callable
from unittest.mock import patch

from toml_sut.sut.harness import toml_parser
from toml_sut.sut.tomli import _parser


def mutant_toml_parser(inp: str):
    original_parse_value = _parser.parse_value

    def parse_value_mutant(
        src: str, pos: int, parse_float: Callable[[str], Any], nest_lvl: int
    ) -> tuple[int, Any]:
        next_pos, value = original_parse_value(src, pos, parse_float, nest_lvl)
        if src.startswith("true", pos):
            return next_pos, False
        return next_pos, value

    with patch.object(_parser, "parse_value", parse_value_mutant):
        return toml_parser(inp)


def observe(parser: Callable[[str], Any], inp: str) -> tuple[str, Any]:
    try:
        return ("return", parser(inp))
    except Exception as error:
        return ("raise", (type(error).__qualname__, str(error)))


def kills_mutant(inp: str) -> bool:
    return observe(toml_parser, inp) != observe(mutant_toml_parser, inp)


if __name__ == "__main__":
    for sample in ("enabled = true", "enabled = false"):
        print(
            f"{sample!r}: "
            f"original={observe(toml_parser, sample)!r}, "
            f"mutant={observe(mutant_toml_parser, sample)!r}, "
            f"killed={kills_mutant(sample)}"
        )
