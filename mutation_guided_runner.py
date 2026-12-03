"""
Mutation-Guided Runner for GreyboxFuzzer

This runner provides each input's killed-mutant set as GreyboxFuzzer feedback
instead of source-code coverage.

Usage:
    runner = MutationGuidedRunner(original_parser, mutants)
    greybox = GreyboxFuzzer(seeds=seeds, mutator=mutator, schedule=schedule)
    greybox.runs(runner, trials=2000)
"""

import math
from typing import Any, Callable, Tuple
from fuzzingbook.fuzzingbook.Fuzzer import Runner


def outputs_equal(left: Any, right: Any) -> bool:
    if isinstance(left, float) and isinstance(right, float):
        if math.isnan(left) and math.isnan(right):
            return True
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            outputs_equal(left[key], right[key]) for key in left
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            outputs_equal(a, b) for a, b in zip(left, right)
        )
    return left == right


class MutationGuidedRunner(Runner):
    """
    Runner that uses the set of mutants killed by an input as feedback.
    
    Compatible with GreyboxFuzzer and PowerSchedule infrastructure.
    """
    
    PASS = "PASS"      # The input killed at least one mutant
    FAIL = "FAIL"      # The input killed no mutants
    
    def __init__(self, original_parser: Callable[[str], Any], mutants: list[Any]):
        """
        Initialize the mutation-guided runner.
        
        Args:
            original_parser: The original (non-mutant) parser (e.g., tomli.loads)
            mutants: List of mutant parser objects with .loads() method
        """
        super().__init__()
        self.original_parser = original_parser
        self.mutants = mutants
        self.inputs_tested = 0
        self.mutant_kill_counts = []  # Track kills per input
        self.mutant_kill_scores = [0] * len(mutants)  # Track which mutants get killed
        self._current_kills: set[int] = set()
    
    def run(self, inp: str) -> Tuple[str, str]:
        """
        Run input on original parser and all mutants.
        
        Returns:
            (inp, fitness_level) where fitness_level indicates mutant kill count
            
        Fitness levels:
            "PASS" if input successfully kills ≥1 mutant
            "FAIL" if input kills no mutants
        """
        self.inputs_tested += 1
        
        # Run on original parser
        try:
            original_output = self.original_parser(inp)
            original_error = None
        except Exception as e:
            original_output = None
            original_error = (type(e).__name__, str(e))
        
        # Run on each mutant and check for divergence
        kill_count = 0
        killed_mutants = set()
        
        for mutant_idx, mutant in enumerate(self.mutants):
            try:
                mutant_output = mutant.loads(inp)
                mutant_error = None
            except Exception as e:
                mutant_output = None
                mutant_error = (type(e).__name__, str(e))
            
            # Check divergence: input kills mutant if behavior differs
            diverged = False
            
            if original_error is None and mutant_error is not None:
                # Original succeeded, mutant failed → killed
                diverged = True
            elif original_error is not None and mutant_error is None:
                # Original failed, mutant succeeded → killed
                diverged = True
            elif original_error is not None and mutant_error is not None:
                # Both failed, but different errors → killed
                if original_error[0] != mutant_error[0]:
                    diverged = True
            else:
                # Both succeeded, compare outputs
                if not outputs_equal(original_output, mutant_output):
                    diverged = True
            
            if diverged:
                kill_count += 1
                killed_mutants.add(mutant_idx)
                self.mutant_kill_scores[mutant_idx] += 1
        
        # Track statistics
        self.mutant_kill_counts.append(kill_count)
        self._current_kills = killed_mutants
        
        # Return fitness: PASS if kills ≥1 mutant, FAIL otherwise
        fitness = self.PASS if kill_count >= 1 else self.FAIL
        return (inp, fitness)
    
    def coverage(self) -> set[int]:
        """
        Return mutant indices killed by the most recently tested input.

        GreyboxFuzzer treats this set like coverage and retains inputs that
        produce a previously unseen set of mutant kills.
        """
        return set(self._current_kills)
    
    def report(self):
        """Print summary statistics."""
        total_kills = sum(self.mutant_kill_counts)
        avg_kills = total_kills / max(1, len(self.mutant_kill_counts))
        kept_inputs = sum(1 for k in self.mutant_kill_counts if k >= 1)
        
        print("\n" + "=" * 70)
        print("MUTATION-GUIDED FUZZER REPORT")
        print("=" * 70)
        print(f"Inputs tested: {self.inputs_tested}")
        print(
            "Inputs that killed at least 1 mutant: "
            f"{kept_inputs} ({100 * kept_inputs / max(1, self.inputs_tested):.1f}%)"
        )
        print(f"Total mutant kill events: {total_kills}")
        print(f"Average kills per input: {avg_kills:.2f}")
        print(f"\nMutant kill distribution:")
        for i, score in enumerate(self.mutant_kill_scores, 1):
            kill_rate = 100 * score / max(1, len(self.mutant_kill_counts))
            print(f"  Mutant {i}: killed {score} times ({kill_rate:.1f}%)")
        print("=" * 70)
