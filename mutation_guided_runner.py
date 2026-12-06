"""Provide each input's killed-mutant set as greybox fuzzer feedback."""

import math
from typing import Any, Callable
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
    """Run an input against the original parser and each mutant."""

    def __init__(self, original_parser: Callable[[str], Any], mutants: list[Any]):
        super().__init__()
        self.original_parser = original_parser
        self.mutants = mutants
        self.mutant_kill_scores = [0] * len(mutants)
        self._current_kills: set[int] = set()

    def run(self, inp: str) -> tuple[str, str]:
        try:
            original_output = self.original_parser(inp)
            original_error = None
        except Exception as e:
            original_output = None
            original_error = (type(e).__name__, str(e))

        killed_mutants = set()
        for mutant_idx, mutant in enumerate(self.mutants):
            try:
                mutant_output = mutant.loads(inp)
                mutant_error = None
            except Exception as e:
                mutant_output = None
                mutant_error = (type(e).__name__, str(e))

            # Exception messages may differ between isolated parser snapshots.
            if original_error is None and mutant_error is not None:
                diverged = True
            elif original_error is not None and mutant_error is None:
                diverged = True
            elif original_error is not None and mutant_error is not None:
                diverged = original_error[0] != mutant_error[0]
            else:
                diverged = not outputs_equal(original_output, mutant_output)

            if diverged:
                killed_mutants.add(mutant_idx)
                self.mutant_kill_scores[mutant_idx] += 1

        self._current_kills = killed_mutants
        return inp, self.PASS if killed_mutants else self.FAIL

    def coverage(self) -> set[int]:
        """
        Return mutant indices killed by the most recently tested input.

        GreyboxFuzzer treats this set like coverage and retains inputs that
        produce a previously unseen set of mutant kills.
        """
        return set(self._current_kills)
