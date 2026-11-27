"""
Mutation-Guided Runner for GreyboxFuzzer

This runner extends the GreyboxFuzzer by using mutant kills as the fitness
signal instead of code coverage. It tracks which inputs kill mutants and
returns a fitness score based on the number of mutants killed.

Usage:
    runner = MutationGuidedRunner(original_parser, mutants)
    greybox = GreyboxFuzzer(seeds=seeds, mutator=mutator, schedule=schedule)
    greybox.runs(runner, trials=2000)
"""

from typing import Any, List, Tuple, Callable
from fuzzingbook.fuzzingbook.Fuzzer import Runner
from sut.harness import toml_parser


class MutationGuidedRunner(Runner):
    """
    Runner that measures fitness as number of mutants killed by an input.
    
    Compatible with GreyboxFuzzer and PowerSchedule infrastructure.
    Returns mutant kill count as fitness metric.
    """
    
    PASS = "PASS"      # Input didn't crash
    FAIL = "FAIL"      # Input caused a crash
    
    def __init__(self, original_parser: Callable, mutants: List[Any]):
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
            original_output = self.original_parser.loads(inp)
            original_error = None
        except Exception as e:
            original_output = None
            original_error = (type(e).__name__, str(e))
        
        # Run on each mutant and check for divergence
        kill_count = 0
        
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
                if original_output != mutant_output:
                    diverged = True
            
            if diverged:
                kill_count += 1
                self.mutant_kill_scores[mutant_idx] += 1
        
        # Track statistics
        self.mutant_kill_counts.append(kill_count)
        
        # Return fitness: PASS if kills ≥1 mutant, FAIL otherwise
        fitness = self.PASS if kill_count >= 1 else self.FAIL
        return (inp, fitness)
    
    def coverage(self):
        """
        Return coverage metric compatible with PowerSchedule.
        
        PowerSchedule expects a coverage set/dict. We return the kill count
        so that inputs killing more mutants are weighted higher.
        
        Returns:
            Dict mapping mutant indices to kill counts (for PowerSchedule)
        """
        # Return kill distribution for schedule weighting
        return {f"mutant_{i}": score for i, score in enumerate(self.mutant_kill_scores)}
    
    def report(self):
        """Print summary statistics."""
        total_kills = sum(self.mutant_kill_counts)
        avg_kills = total_kills / max(1, len(self.mutant_kill_counts))
        kept_inputs = sum(1 for k in self.mutant_kill_counts if k >= 1)
        
        print("\n" + "=" * 70)
        print("MUTATION-GUIDED FUZZER REPORT")
        print("=" * 70)
        print(f"Inputs tested: {self.inputs_tested}")
        print(f"Inputs that killed ≥1 mutant: {kept_inputs} ({100*kept_inputs/max(1, self.inputs_tested):.1f}%)")
        print(f"Total mutant kill events: {total_kills}")
        print(f"Average kills per input: {avg_kills:.2f}")
        print(f"\nMutant kill distribution:")
        for i, score in enumerate(self.mutant_kill_scores, 1):
            kill_rate = 100 * score / max(1, len(self.mutant_kill_counts))
            print(f"  Mutant {i}: killed {score} times ({kill_rate:.1f}%)")
        print("=" * 70)
