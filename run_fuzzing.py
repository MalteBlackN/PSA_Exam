import os
import random
import subprocess
import sys
from pathlib import Path
from fuzzingbook.fuzzingbook.GrammarFuzzer import GrammarFuzzer
from mutation_demo import kills_mutant
from toml_grammar import TOML_GRAMMAR_SUBSET 
from toml_mutator import TomlMutator
from fuzzingbook.fuzzingbook.MutationFuzzer import FunctionCoverageRunner

from fuzzingbook.fuzzingbook.Grammars import is_valid_grammar
from fuzzingbook.fuzzingbook.GreyboxFuzzer import (
    GreyboxFuzzer,
    Mutator,
    PowerSchedule,
)

from abnf_to_book import (
    ABNFGrammarFuzzer,
    TOML_CHARACTER_RANGES,
    TOML_GRAMMAR,
)
from mutation_guided_runner import MutationGuidedRunner
from sut.harness import toml_parser
from tomli_mutants import load_mutants

SEED_COUNT = 20 
TOTAL_TRIALS = 2000
OUTPUT_DIR = Path("fuzzing_outputs")
INPUT_PREVIEW_COUNT = 20

assert is_valid_grammar(TOML_GRAMMAR), "TOML grammar is not valid"


# class TomlMutator(Mutator):
#     """Extend character mutations with structure-preserving TOML mutations."""

#     TOML_VALUE_MUTATIONS = (
#         "[]",
#         "{}",
#         "[true, { nested = false }]",
#         "{ nested = [true, 0xdead_beef] }",
#         "nan",
#         "0xdead_beef",
#     )

#     def __init__(self):
#         super().__init__()
#         self.mutators.append(self.replace_toml_value)

#     def replace_toml_value(self, inp: str) -> str:
#         """Replace one simple assignment value without changing its key."""
#         lines = inp.splitlines(keepends=True)
#         candidates = [
#             index
#             for index, line in enumerate(lines)
#             if "=" in line
#             and line.lstrip()
#             and not line.lstrip().startswith("#")
#             and '"""' not in line
#             and "'''" not in line
#         ]
#         if not candidates:
#             return self.insert_random_character(inp)

#         line_index = random.choice(candidates)
#         line = lines[line_index]
#         prefix, line_ending = line.rstrip("\r\n"), line[len(line.rstrip("\r\n")) :]
#         key, _ = prefix.split("=", 1)
#         lines[line_index] = (
#             f"{key}= {random.choice(self.TOML_VALUE_MUTATIONS)}{line_ending}"
#         )
#         return "".join(lines)


def write_inputs(filename: str, inputs):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DIR / filename
    output_file.write_text(
        "".join(f"{index}: {repr(inp)}\n" for index, inp in enumerate(inputs, start=1)),
        encoding="utf-8",
    )
    return output_file


def print_input_preview(label: str, inputs):
    print(f"\n{label} ({len(inputs)} inputs)")
    for index, inp in enumerate(inputs[:INPUT_PREVIEW_COUNT], start=1):
        print(f"{index:4d}: {inp!r}")
    if len(inputs) > INPUT_PREVIEW_COUNT:
        print(f"... and {len(inputs) - INPUT_PREVIEW_COUNT} more")


def report_sut_line_coverage(label: str, input_file: Path) -> None:
    coverage_file = (OUTPUT_DIR / f".coverage.{label.lower()}").resolve()
    environment = os.environ.copy()
    environment["COVERAGE_FILE"] = str(coverage_file)
    project_root = Path(__file__).resolve().parent
    measure_script = project_root / "measure_sut.py"

    subprocess.run(
        [
            sys.executable,
            "-m",
            "coverage",
            "run",
            "--source=sut.tomli",
            str(measure_script),
            str(input_file.resolve()),
        ],
        check=True,
        cwd=project_root,
        env=environment,
    )
    print(f"\n{label} SUT-only line coverage:", flush=True)
    subprocess.run(
        [sys.executable, "-m", "coverage", "report", "-m"],
        check=True,
        cwd=project_root,
        env=environment,
    )


# -------------------------
# Shared initial seeds
# -------------------------
random.seed(12345)
grammar_fuzzer = ABNFGrammarFuzzer(
    TOML_GRAMMAR,
    TOML_CHARACTER_RANGES,  
    min_nonterminals=3,
    max_nonterminals=10,
)
initial_seeds = [grammar_fuzzer.fuzz() for _ in range(SEED_COUNT)]


# -------------------------
# 1. Grammar-only baseline
# -------------------------
random.seed(12345)
baseline_fuzzer = ABNFGrammarFuzzer(
    TOML_GRAMMAR,
    TOML_CHARACTER_RANGES,
    min_nonterminals=3,
    max_nonterminals=10,
)

# we use the baseline inputs 
baseline_inputs = [baseline_fuzzer.fuzz() for _ in range(TOTAL_TRIALS)]

# -------------------------
# 2. Greybox fuzzer (seeded)
# -------------------------
random.seed(12345)
runner = MutationGuidedRunner(toml_parser, load_mutants())
runner1 = FunctionCoverageRunner(toml_parser)
greybox_fuzzer = GreyboxFuzzer(
    seeds=initial_seeds,
    mutator=TomlMutator(),
    schedule=PowerSchedule(),
)
greybox_fuzzer.runs(runner, trials=TOTAL_TRIALS)
runner.report()

write_inputs("grammar_inputs.txt", baseline_inputs)
write_inputs("greybox_inputs.txt", greybox_fuzzer.inputs)

campaign_inputs = list(dict.fromkeys(baseline_inputs + greybox_fuzzer.inputs))
write_inputs("campaign_inputs.txt", campaign_inputs)

print_input_preview("Generated grammar inputs", baseline_inputs)
print_input_preview("Generated greybox inputs", greybox_fuzzer.inputs)

print("\nGrammar input file:", OUTPUT_DIR / "grammar_inputs.txt")
print("Greybox input file:", OUTPUT_DIR / "greybox_inputs.txt")
print("\nCampaign input file:", OUTPUT_DIR / "campaign_inputs.txt")

report_sut_line_coverage("Grammar", OUTPUT_DIR / "grammar_inputs.txt")
report_sut_line_coverage("Greybox", OUTPUT_DIR / "greybox_inputs.txt")
report_sut_line_coverage("Combined", OUTPUT_DIR / "campaign_inputs.txt")

for label, inputs in (
    ("Grammar", baseline_inputs),
    ("Greybox", greybox_fuzzer.inputs),
    ("Combined", campaign_inputs),
):
    killers = [inp for inp in inputs if kills_mutant(inp)]
    print(f"{label}: mutant {'killed' if killers else 'survived'}")
    if killers:
        print(f"  Example: {killers[0]!r}")