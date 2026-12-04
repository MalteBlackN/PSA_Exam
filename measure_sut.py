import ast
import sys
from pathlib import Path

from toml_sut.sut.harness import toml_parser

for filename in sys.argv[1:]:
    for record in Path(filename).read_text(encoding="utf-8").splitlines():
        _, serialized_input = record.split(": ", 1)
        toml_parser(ast.literal_eval(serialized_input))