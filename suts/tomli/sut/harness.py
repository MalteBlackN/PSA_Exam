from suts.tomli.sut.tomli import TOMLDecodeError, loads as toml_loads


def toml_parser(inp: str):
    """SUT entry point compatible with FuzzingBook runners and population_coverage."""
    if not isinstance(inp, str):
        inp = str(inp)
    try:
        return toml_loads(inp)
    except TOMLDecodeError:
        return None