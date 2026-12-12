from suts.tomlkit.sut.tomlkit import parse
from suts.tomlkit.sut.tomlkit.exceptions import ParseError, KeyAlreadyPresent


def tomlkit_parser(inp: str):
    """SUT entry point compatible with FuzzingBook runners and population_coverage."""
    if not isinstance(inp, str):
        inp = str(inp)
    try:
        return parse(inp).unwrap()
    except (ParseError, KeyAlreadyPresent):
        return None