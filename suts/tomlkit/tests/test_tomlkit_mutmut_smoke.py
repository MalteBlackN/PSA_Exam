import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sut.tomlkit import parse


def test_tomlkit_parser_examples():
    assert parse("enabled = true").unwrap() == {"enabled": True}
    assert parse("number = 123").unwrap() == {"number": 123}
    assert parse("name = 'example'").unwrap() == {"name": "example"}
    assert parse("items = [1, 2]").unwrap() == {"items": [1, 2]}
    assert parse("[section]\nkey = 1").unwrap() == {"section": {"key": 1}}


def test_tomlkit_rejects_invalid_input():
    try:
        parse("invalid = [")
    except ValueError:
        return
    raise AssertionError("Invalid TOML was accepted")
