from suts.tomli.sut.harness import toml_parser


def test_toml_parser_examples():
    assert toml_parser("enabled = true") == {"enabled": True}
    assert toml_parser("number = 123") == {"number": 123}
    assert toml_parser("name = 'example'") == {"name": "example"}
    assert toml_parser("items = [1, 2]") == {"items": [1, 2]}
    assert toml_parser("[section]\nkey = 1") == {"section": {"key": 1}}
    assert toml_parser("invalid = [") is None
