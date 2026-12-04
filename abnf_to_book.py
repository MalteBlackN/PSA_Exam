import itertools
import random
import re
from pathlib import Path
from typing import Any

from abnf.parser import Rule

from fuzzingbook.fuzzingbook.GrammarFuzzer import GrammarFuzzer
from fuzzingbook.fuzzingbook.Grammars import Grammar, is_valid_grammar

CORE_RULES = {"alpha", "digit", "hexdig"}


def _rule_names(abnf_text: str) -> list[str]:
    return list(
        dict.fromkeys(
            match.group(1)
            for line in abnf_text.splitlines()
            if (match := re.match(r"^([A-Za-z][A-Za-z0-9-]*)\s*(?:=/|=)", line))
        )
    )


def _case_variants(value: str) -> list[str]:
    choices = [
        (character.lower(), character.upper())
        if character.isalpha()
        else (character,)
        for character in value
    ]
    return list(
        dict.fromkeys(
            "".join(variant) for variant in itertools.product(*choices)
        )
    )


def abnf_to_fuzzingbook(abnf_text: str) -> tuple[Grammar, dict[str, tuple[int, int]]]:
    """Convert RFC-style ABNF rules into a Fuzzingbook BNF grammar."""
    rule_names = _rule_names(abnf_text)
    core_definitions = re.compile(
        r"(?im)^(?:ALPHA|DIGIT|HEXDIG)\s*=.*(?:\r?\n|$)"
    )

    class TomlRule(Rule):
        pass

    TomlRule.load_grammar(core_definitions.sub("", abnf_text))

    grammar: Grammar = {
        "<alpha>": list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"),
        "<digit>": list("0123456789"),
        "<hexdig>": list("0123456789ABCDEFabcdef"),
    }
    character_ranges: dict[str, tuple[int, int]] = {}
    helper_counter = itertools.count()

    def lower(node: Any) -> list[str]:
        kind = type(node).__name__

        if isinstance(node, Rule):
            return [f"<{node.name.lower()}>"]

        if kind == "Literal":
            value = node.value
            if isinstance(value, tuple):
                start, end = (ord(character) for character in value)
                if end - start > 256:
                    helper = f"<abnf_range_{next(helper_counter)}>"
                    grammar[helper] = [chr(start)]
                    character_ranges[helper] = (start, end)
                    return [helper]
                return [chr(codepoint) for codepoint in range(start, end + 1)]
            if node.case_sensitive:
                return [value]
            return _case_variants(value)

        if kind == "Alternation":
            return list(
                dict.fromkeys(
                    expansion
                    for parser in node.parsers
                    for expansion in lower(parser)
                )
            )

        if kind == "Concatenation":
            expansions = [""]
            for parser in node.parsers:
                expansions = [
                    prefix + suffix
                    for prefix in expansions
                    for suffix in lower(parser)
                ]
            return expansions

        if kind == "Option":
            return list(dict.fromkeys([""] + lower(node.alternation)))

        if kind == "Repetition":
            element_expansions = lower(node.element)
            minimum, maximum = node.repeat.min, node.repeat.max
            if maximum is not None:
                return [
                    expansion
                    for count in range(minimum, maximum + 1)
                    for expansion in _repeat_exactly(element_expansions, count)
                ]

            helper = f"<abnf_repeat_{next(helper_counter)}>"
            grammar[helper] = [""]
            grammar[helper].extend(element + helper for element in element_expansions)
            return [
                prefix + helper
                for prefix in _repeat_exactly(element_expansions, minimum)
            ]

        raise TypeError(f"Unsupported ABNF parser node: {kind}")

    for name in rule_names:
        if name.lower() in CORE_RULES:
            continue
        rule = TomlRule.get(name)
        if rule is None:
            raise ValueError(f"ABNF rule {name!r} was not parsed")
        grammar[f"<{name.lower()}>"] = lower(rule.definition)

    if "<toml>" not in grammar:
        raise ValueError("ABNF grammar does not define the 'toml' start rule")
    grammar["<start>"] = ["<toml>"]
    if not is_valid_grammar(grammar):
        raise ValueError("Converted ABNF grammar is not a valid Fuzzingbook grammar")
    return grammar, character_ranges


def _repeat_exactly(expansions: list[str], count: int) -> list[str]:
    result = [""]
    for _ in range(count):
        result = [prefix + expansion for prefix in result for expansion in expansions]
    return result


class ABNFGrammarFuzzer(GrammarFuzzer):
    def __init__(
        self,
        grammar: Grammar,
        character_ranges: dict[str, tuple[int, int]],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        self.character_ranges = character_ranges
        super().__init__(grammar, *args, **kwargs)

    def expand_node(self, node):
        symbol, children = node
        if children is None and symbol in self.character_ranges:
            start, end = self.character_ranges[symbol]
            return symbol, [(chr(random.randint(start, end)), [])]
        return super().expand_node(node)


_GRAMMAR_PATH = Path(__file__).resolve().parent / "toml_sut" / "toml.abnf"
with _GRAMMAR_PATH.open(encoding="ascii") as grammar_file:
    TOML_GRAMMAR, TOML_CHARACTER_RANGES = abnf_to_fuzzingbook(grammar_file.read())
