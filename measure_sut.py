import ast
import argparse
import sys
from pathlib import Path



def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sut", choices=("tomli", "tomlkit"), default="tomli")
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()

    if args.sut == "tomli":
        from suts.tomli.sut.harness import toml_parser

        parse = toml_parser
    else:
        from suts.tomlkit.sut.harness import tomlkit_parser

        parse = tomlkit_parser

    for filename in args.files:
        for record in filename.read_text(encoding="utf-8").splitlines():
            _, serialized_input = record.split(": ", 1)
            parse(ast.literal_eval(serialized_input))


if __name__ == "__main__":
    main()