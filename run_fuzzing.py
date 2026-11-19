import random
from pathlib import Path

from fuzzingbook.fuzzingbook.GrammarFuzzer import GrammarFuzzer
from fuzzingbook.fuzzingbook.GreyboxFuzzer import (
    GreyboxFuzzer,
    Mutator,
    PowerSchedule,
)
from fuzzingbook.fuzzingbook.MutationFuzzer import FunctionCoverageRunner
from fuzzingbook.fuzzingbook.Coverage import Coverage, population_coverage

from toml_grammar import TOML_GRAMMAR
from sut.harness import toml_parser

SEED_COUNT = 20
TOTAL_TRIALS = 500
OUTPUT_DIR = Path("fuzzing_outputs")
INPUT_PREVIEW_COUNT = 20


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


def location_source(location):
    """Return a readable source reference for a coverage location."""
    function_name, line_number = location
    return f"{function_name}:{line_number}"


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


def coverage_by_input(inputs):
    """Return the coverage locations reached by each input."""
    locations_by_input = []
    for inp in inputs:
        with Coverage() as coverage:
            try:
                toml_parser(inp)
            except Exception:
                pass
        locations_by_input.append(coverage.coverage())
    return locations_by_input


def inputs_by_location(inputs, coverage_by_input_values):
    """Return one representative input and its index for each location."""
    result = {}
    for index, (inp, locations) in enumerate(
        zip(inputs, coverage_by_input_values),
        start=1,
    ):
        for location in locations:
            result.setdefault(location, (index, inp))
    return result


# -------------------------
# Shared initial seeds
# -------------------------
random.seed(12345)
grammar_fuzzer = GrammarFuzzer(
    TOML_GRAMMAR,
    min_nonterminals=3,
    max_nonterminals=10,
)
initial_seeds = [grammar_fuzzer.fuzz() for _ in range(SEED_COUNT)]


# -------------------------
# 1. Grammar-only baseline
# -------------------------
random.seed(12345)
baseline_fuzzer = GrammarFuzzer(
    TOML_GRAMMAR,
    min_nonterminals=3,
    max_nonterminals=10,
)

# we use the baseline inputs 
baseline_inputs = [baseline_fuzzer.fuzz() for _ in range(TOTAL_TRIALS)]
baseline_coverage, baseline_curve = population_coverage(
    baseline_inputs,
    toml_parser,
)

# -------------------------
# 2. Greybox fuzzer (seeded)
# -------------------------
random.seed(12345)
runner = FunctionCoverageRunner(toml_parser)
greybox_fuzzer = GreyboxFuzzer(
    seeds=initial_seeds,
    mutator=Mutator(),
    schedule=PowerSchedule(),
)
greybox_fuzzer.runs(runner, trials=TOTAL_TRIALS)
greybox_coverage, greybox_curve = population_coverage(
    greybox_fuzzer.inputs,
    toml_parser,
)

write_inputs("grammar_inputs.txt", baseline_inputs)
write_inputs("greybox_inputs.txt", greybox_fuzzer.inputs)

campaign_inputs = list(dict.fromkeys(baseline_inputs + greybox_fuzzer.inputs))
campaign_coverage, _ = population_coverage(campaign_inputs, toml_parser)
grammar_only_lines = baseline_coverage - greybox_coverage
greybox_only_lines = greybox_coverage - baseline_coverage

baseline_coverage_by_input = coverage_by_input(baseline_inputs)
greybox_coverage_by_input = coverage_by_input(greybox_fuzzer.inputs)
grammar_inputs_by_location = inputs_by_location(
    baseline_inputs,
    baseline_coverage_by_input,
)
greybox_inputs_by_location = inputs_by_location(
    greybox_fuzzer.inputs,
    greybox_coverage_by_input,
)

print_input_preview("Generated grammar inputs", baseline_inputs)
print_input_preview("Generated greybox inputs", greybox_fuzzer.inputs)

print("\nGrammar input file:", OUTPUT_DIR / "grammar_inputs.txt")
print("Greybox input file:", OUTPUT_DIR / "greybox_inputs.txt")

print("\nCampaign-wide coverage locations:", len(campaign_coverage))
print(
    "Grammar coverage:",
    f"{len(baseline_coverage)} locations "
    f"({len(baseline_coverage) / len(campaign_coverage) * 100:.2f}% "
    "of campaign-wide locations)",
)
print(
    "Greybox coverage:",
    f"{len(greybox_coverage)} locations "
    f"({len(greybox_coverage) / len(campaign_coverage) * 100:.2f}% "
    "of campaign-wide locations)",
)

comparison_lines = [
    "Coverage locations reached only by the grammar fuzzer:",
    f"{len(grammar_only_lines)}",
]
for location in sorted(grammar_only_lines):
    comparison_lines.append(f"{location_source(location)}")
    input_index, inp = grammar_inputs_by_location[location]
    comparison_lines.append(f"  input {input_index}: {inp!r}")

comparison_lines.extend(
    [
        "",
        "Coverage locations reached only by the greybox fuzzer:",
        f"{len(greybox_only_lines)}",
    ]
)
for location in sorted(greybox_only_lines):
    comparison_lines.append(f"{location_source(location)}")
    input_index, inp = greybox_inputs_by_location[location]
    comparison_lines.append(f"  input {input_index}: {inp!r}")

comparison_report = "\n".join(comparison_lines)
print(f"\n{comparison_report}")
comparison_file = OUTPUT_DIR / "coverage_differences.txt"
comparison_file.write_text(comparison_report + "\n", encoding="utf-8")
print("\nCoverage difference report:", comparison_file)