"""Configure and run individual TOML fuzzing strategies."""

import random
import time
from dataclasses import dataclass
from typing import Any, Callable, Literal

from fuzzingbook.fuzzingbook.GreyboxFuzzer import (
    AFLFastSchedule,
    CountingGreyboxFuzzer,
    GreyboxFuzzer,
    Mutator,
    MutationRaritySchedule,
    MutationScoreSchedule,
    MutationValiditySchedule,
    PowerSchedule,
)
from fuzzingbook.fuzzingbook.GrammarFuzzer import GrammarFuzzer
from fuzzingbook.fuzzingbook.MutationFuzzer import FunctionCoverageRunner

from abnf_to_book import TOML_GRAMMAR
from mutation_guided_runner import MutationGuidedRunner
from suts.tomli.generated_sut_mutants import load_generated_mutants
from suts.tomli.sut.harness import toml_parser
from suts.toml_mutator import TomlMutator


StrategyName = Literal[
    "grammar", "coverage", "coverage_uniform", "coverage_base", "coverage_base_uniform",
    "mutation", "mutation_uniform",
    "mutation_score", "mutation_validity", "mutation_base", "mutation_base_uniform",
    "mutation_base_score", "mutation_base_validity",
]

FuzzerName = Literal["grammar", "coverage", "mutation"]
MutatorName = Literal["base", "toml"]
SchedulerName = Literal["power", "afl", "rarity", "score", "validity"]
SUTName = Literal["tomli", "tomlkit"]


TOMLI_DEFAULT_STRATEGIES: tuple[StrategyName, ...] = (
    "grammar", "coverage", "coverage_uniform", "coverage_base", "coverage_base_uniform",
    "mutation", "mutation_uniform",
    "mutation_score", "mutation_validity", "mutation_base", "mutation_base_uniform",
)
TOMLKIT_DEFAULT_STRATEGIES: tuple[StrategyName, ...] = (
    "grammar", "coverage", "mutation", "mutation_score",
)
SEED_COUNT = 20


@dataclass(frozen=True)
class StrategyConfig:
    fuzzer: FuzzerName
    mutator: MutatorName | None = None
    scheduler: SchedulerName | None = None


# Strategy names are also stored in result CSVs and used by the plotting scripts.
STRATEGY_CONFIGS: dict[StrategyName, StrategyConfig] = {
    "grammar": StrategyConfig("grammar"),
    "coverage": StrategyConfig("coverage", "toml", "afl"),
    "coverage_uniform": StrategyConfig("coverage", "toml", "power"),
    "coverage_base": StrategyConfig("coverage", "base", "afl"),
    "coverage_base_uniform": StrategyConfig("coverage", "base", "power"),
    "mutation": StrategyConfig("mutation", "toml", "rarity"),
    "mutation_uniform": StrategyConfig("mutation", "toml", "power"),
    "mutation_score": StrategyConfig("mutation", "toml", "score"),
    "mutation_validity": StrategyConfig("mutation", "toml", "validity"),
    "mutation_base": StrategyConfig("mutation", "base", "rarity"),
    "mutation_base_uniform": StrategyConfig("mutation", "base", "power"),
    "mutation_base_score": StrategyConfig("mutation", "base", "score"),
    "mutation_base_validity": StrategyConfig("mutation", "base", "validity"),
}

# Configuration for the system under test (SUT).
@dataclass(frozen=True)
class SUTConfig:
    parser: Callable[[str], Any]
    mutator: Callable[[], Any]
    load_generated_mutants: Callable[[], list[Any]]
    coverage_source: str


def _sut_config(sut: SUTName) -> SUTConfig:
    if sut == "tomli":
        return SUTConfig(
            toml_parser,
            TomlMutator,
            load_generated_mutants,
            "suts.tomli.sut.tomli",
        )
    if sut == "tomlkit":
        from suts.tomlkit.generated_sut_mutants import (
            load_generated_mutants as load_tomlkit_generated,
        )
        from suts.tomlkit.sut.harness import tomlkit_parser
        from suts.tomlkit.toml_mutator import TomlMutator as TomlkitMutator
        return SUTConfig(
            tomlkit_parser,
            TomlkitMutator,
            load_tomlkit_generated,
            "suts.tomlkit.sut.tomlkit",
        )
    raise ValueError(f"Unknown SUT: {sut}")


def generate_initial_seeds(seed: int, count: int = SEED_COUNT) -> list[str]:
    """Generate the grammar seeds shared by guided fuzzers in one repetition."""
    random.seed(seed)
    fuzzer = GrammarFuzzer(
        TOML_GRAMMAR,
        min_nonterminals=3,
        max_nonterminals=10,
    )
    return [fuzzer.fuzz() for _ in range(count)]

# Run a fuzzing strategy with the given seeds, SUT, and configuration.
def run_strategy(
    strategy: StrategyName,
    seeds: list[str],
    run_seed: int,
    trials: int,
    training_mutants: list[Any],
    sut: SUTName = "tomli",
) -> tuple[list[str], float, int | None]:
    """Return inputs, fuzzing time, and final guided population size (if any).

    The population includes initial seeds retained for distinct feedback sets.
    """

    random.seed(run_seed)
    started = time.perf_counter()
    sut_config = _sut_config(sut)
    if strategy not in STRATEGY_CONFIGS:
        raise ValueError(f"Unknown strategy: {strategy}")
    config = STRATEGY_CONFIGS[strategy]

    # Determine the fuzzer type and configure it accordingly.
    if config.fuzzer == "grammar":
        fuzzer = GrammarFuzzer(
            TOML_GRAMMAR,
            min_nonterminals=3,
            max_nonterminals=10,
        )
        inputs = [fuzzer.fuzz() for _ in range(trials)]
        # For grammar-based fuzzing, we do not track retained seeds separately.
        retained_seed_count = None
    
    # For other fuzzing strategies, configure the mutator, runner, and schedule accordingly.
    else:
        mutator = Mutator() if config.mutator == "base" else sut_config.mutator()
        if config.fuzzer == "coverage":
            runner = FunctionCoverageRunner(sut_config.parser)
            schedule = PowerSchedule() if config.scheduler == "power" else AFLFastSchedule(2)
            fuzzer = CountingGreyboxFuzzer(
                seeds=seeds,
                mutator=mutator,
                schedule=schedule,
            )
        else:
            if config.scheduler == "validity":
                # If using the validity schedule, we need to track the validity of each input.
                input_validity: dict[str, bool] = {}

                # Define a parser that records the validity of each input.
                def recording_toml_parser(inp: str) -> Any:
                    # Record invalidity first so parser exceptions are also represented.
                    input_validity[inp] = False
                    result = sut_config.parser(inp)
                    input_validity[inp] = result is not None
                    return result

            
                runner = MutationGuidedRunner(recording_toml_parser, training_mutants)
                schedule = MutationValiditySchedule(len(training_mutants), input_validity)
            else:
                runner = MutationGuidedRunner(sut_config.parser, training_mutants)
                if config.scheduler == "score":
                    schedule = MutationScoreSchedule(len(training_mutants))
                elif config.scheduler == "power":
                    schedule = PowerSchedule()
                else:
                    schedule = MutationRaritySchedule(runner.mutant_kill_scores)
            fuzzer = GreyboxFuzzer(
                seeds=seeds,
                mutator=mutator,
                schedule=schedule,
            )

        # Run the fuzzer with the configured runner and schedule.
        fuzzer.runs(runner, trials=trials)
        inputs = list(fuzzer.inputs)
        retained_seed_count = len(fuzzer.population)

    # Return the generated inputs, the elapsed time, and the retained seed count (if applicable).
    return inputs, time.perf_counter() - started, retained_seed_count
