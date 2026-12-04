"""
Hand-crafted mutants of the tomli TOML parser for mutation-guided fuzzing.
Uses monkey-patching (unittest.mock.patch) to inject bugs, same as mutation_demo.py
"""

from typing import Any, Callable
from unittest.mock import patch
from toml_sut.sut.harness import toml_parser
from toml_sut.sut.tomli import _parser


def observe(parser: Callable[[str], Any], inp: str):
    """Run parser and observe output or error."""
    try:
        return ("return", parser(inp))
    except Exception as error:
        return ("raise", (type(error).__qualname__, str(error)))


# =============================================================================
# MUTANT 1: Flip boolean parsing (true -> false, false -> true)
# =============================================================================

def mutant_1_toml_parser(inp: str):
    """Mutant 1: Flip all boolean values"""
    original_parse_value = _parser.parse_value

    def parse_value_mutant(src: str, pos: int, parse_float: Callable[[str], Any], nest_lvl: int):
        next_pos, value = original_parse_value(src, pos, parse_float, nest_lvl)
        # Flip boolean values
        if isinstance(value, bool):
            return next_pos, not value
        return next_pos, value

    with patch.object(_parser, "parse_value", parse_value_mutant):
        return toml_parser(inp)


# =============================================================================
# MUTANT 2: Negation of numeric values
# =============================================================================

def mutant_2_toml_parser(inp: str):
    """Mutant 2: Negate all numeric values"""
    original_parse_value = _parser.parse_value

    def parse_value_mutant(src: str, pos: int, parse_float: Callable[[str], Any], nest_lvl: int):
        next_pos, value = original_parse_value(src, pos, parse_float, nest_lvl)
        # Negate numeric values
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return next_pos, -value
        return next_pos, value

    with patch.object(_parser, "parse_value", parse_value_mutant):
        return toml_parser(inp)


# =============================================================================
# MUTANT 3: Uppercase all string values
# =============================================================================

def mutant_3_toml_parser(inp: str):
    """Mutant 3: Uppercase all string values"""
    original_parse_value = _parser.parse_value

    def parse_value_mutant(src: str, pos: int, parse_float: Callable[[str], Any], nest_lvl: int):
        next_pos, value = original_parse_value(src, pos, parse_float, nest_lvl)
        # Uppercase string values
        if isinstance(value, str):
            return next_pos, value.upper()
        return next_pos, value

    with patch.object(_parser, "parse_value", parse_value_mutant):
        return toml_parser(inp)


# =============================================================================
# MUTANT 4: Reverse array order
# =============================================================================

def mutant_4_toml_parser(inp: str):
    """Mutant 4: Reverse all arrays"""
    original_parse_value = _parser.parse_value

    def parse_value_mutant(src: str, pos: int, parse_float: Callable[[str], Any], nest_lvl: int):
        next_pos, value = original_parse_value(src, pos, parse_float, nest_lvl)
        # Reverse array values
        if isinstance(value, list):
            return next_pos, list(reversed(value))
        return next_pos, value

    with patch.object(_parser, "parse_value", parse_value_mutant):
        return toml_parser(inp)


# =============================================================================
# MUTANT 5: Modify string escape behavior
# =============================================================================

def mutant_5_toml_parser(inp: str):
    """Mutant 5: Strip leading/trailing spaces from all strings"""
    original_parse_value = _parser.parse_value

    def parse_value_mutant(src: str, pos: int, parse_float: Callable[[str], Any], nest_lvl: int):
        next_pos, value = original_parse_value(src, pos, parse_float, nest_lvl)
        # Strip strings
        if isinstance(value, str):
            return next_pos, value.strip()
        return next_pos, value

    with patch.object(_parser, "parse_value", parse_value_mutant):
        return toml_parser(inp)


# =============================================================================
# MUTANT LOADER
# =============================================================================

class MutantParser:
    """Wrapper to make mutant parsers look like modules"""
    
    def __init__(self, parser_func):
        self.parser_func = parser_func
    
    def loads(self, s: str):
        return self.parser_func(s)


def load_mutants():
    """Load all 5 mutants as parser objects"""
    return [
        MutantParser(mutant_1_toml_parser),
        MutantParser(mutant_2_toml_parser),
        MutantParser(mutant_3_toml_parser),
        MutantParser(mutant_4_toml_parser),
        MutantParser(mutant_5_toml_parser),
    ]


if __name__ == "__main__":
    # Test mutants
    mutants = load_mutants()
    test_input = "x = true"
    
    print(f"Test input: {test_input!r}\n")
    
    # Test original
    orig_obs = observe(toml_parser, test_input)
    print(f"Original: {orig_obs}")
    
    # Test each mutant
    for i, mutant in enumerate(mutants, 1):
        mutant_obs = observe(mutant.loads, test_input)
        killed = orig_obs != mutant_obs
        print(f"Mutant {i}: {mutant_obs} {'[KILLED]' if killed else ''}")
