"""Score generated inputs and measure coverage of the original SUT."""

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fuzzing_setup import SUTName, _sut_config
from mutation_guided_runner import MutationGuidedRunner


PROJECT_ROOT = Path(__file__).resolve().parent

# Data structures and functions for scoring fuzzing corpora and measuring coverage.
@dataclass(frozen=True)
class CorpusScore:
    input_count: int
    unique_input_count: int
    valid_input_count: int
    training_mutants_killed: int
    training_kill_events: int
    heldout_mutants_killed: int
    heldout_kill_events: int
    generated_heldout_mutants_killed: int

    # Percentage of valid inputs in the corpus.
    @property
    def validity_pct(self) -> float:
        if not self.input_count:
            return 0.0
        return 100 * self.valid_input_count / self.input_count

# Score a fuzzing corpus against training and held-out mutants.
def score_corpus(
    inputs: list[str],
    mutants: list[Any],
    training_mutant_count: int,
    sut: SUTName = "tomli",
) -> CorpusScore:
    """Compare every input with generated training and held-out mutants after fuzzing."""
    if not 0 < training_mutant_count < len(mutants):
        raise ValueError("Need at least one training mutant and one held-out mutant")

    # Initialize the parser for the SUT.
    parser = _sut_config(sut).parser
    # we use the mutation-guided runner so that we can track which mutants are killed by each input.
    runner = MutationGuidedRunner(parser, mutants)
    valid_input_count = 0
    killed_mutants: set[int] = set()
    # Keep running killed mutants to count all kill events, not just distinct kills.
    for inp in inputs:
        if parser(inp) is not None:
            valid_input_count += 1
        runner.run(inp)
        # Update the set of killed mutants with the coverage from this input.
        killed_mutants.update(runner.coverage())
    
    # Count the number of killed training and held-out mutants.
    training_killed = len(killed_mutants.intersection(range(training_mutant_count)))
    heldout_killed = len(killed_mutants) - training_killed
    training_kill_events = sum(
        runner.mutant_kill_scores[:training_mutant_count]
    )
    heldout_kill_events = sum(runner.mutant_kill_scores[training_mutant_count:])

    # Return the corpus score with all relevant metrics.
    return CorpusScore(
        input_count=len(inputs),
        unique_input_count=len(set(inputs)),
        valid_input_count=valid_input_count,
        training_mutants_killed=training_killed,
        training_kill_events=training_kill_events,
        heldout_mutants_killed=heldout_killed,
        heldout_kill_events=heldout_kill_events,
        generated_heldout_mutants_killed=heldout_killed,
    )

# Write the list of inputs that were used in the fuzzing experiment to a file.
def write_inputs(output_file: Path, inputs: list[str]) -> Path:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(
        "".join(f"{index}: {inp!r}\n" for index, inp in enumerate(inputs, 1)),
        encoding="utf-8",
    )
    return output_file

# Measure the line coverage of the SUT for a given input file.
def measure_line_coverage(
    input_file: Path,
    html_output_dir: Path | None = None,
    sut: SUTName = "tomli",
) -> float:
    """Measure only the original SUT in a separate coverage process."""
    coverage_source = _sut_config(sut).coverage_source
    with tempfile.TemporaryDirectory(prefix="toml-fuzz-coverage-") as directory:
        temporary_path = Path(directory)
        coverage_file = temporary_path / ".coverage"
        json_file = temporary_path / "coverage.json"
        environment = os.environ.copy()
        environment["COVERAGE_FILE"] = str(coverage_file)

        subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "run",
                f"--source={coverage_source}",
                str(PROJECT_ROOT / "measure_sut.py"),
                "--sut",
                sut,
                str(input_file.resolve()),
            ],
            check=True,
            cwd=PROJECT_ROOT,
            env=environment,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "coverage",
                "json",
                "--data-file",
                str(coverage_file),
                "-o",
                str(json_file),
            ],
            check=True,
            cwd=PROJECT_ROOT,
            env=environment,
        )
        report = json.loads(json_file.read_text(encoding="utf-8"))
        if html_output_dir is not None:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "coverage",
                    "html",
                    "--data-file",
                    str(coverage_file),
                    "--directory",
                    str(html_output_dir.resolve()),
                ],
                check=True,
                cwd=PROJECT_ROOT,
                env=environment,
            )
        return float(report["totals"]["percent_covered"])
