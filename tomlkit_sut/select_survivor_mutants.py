"""Select a reproducible, stratified cohort from visible mutmut survivors."""

import ast
import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import libcst as cst
from mutmut.mutation.data import SourceFileMutationData
from mutmut.mutation.diff_apply import read_functions_from_index
from mutmut.utils.file_utils import walk_mutatable_files
from mutmut.utils.format_utils import orig_function_and_class_names_from_key


TOML_ROOT = Path(__file__).resolve().parent
OUTPUT = TOML_ROOT / "generated_mutants_survivors"
SEED = 39625
SAMPLE_SIZE = 52
TRAINING_SIZE = 10


@dataclass(frozen=True)
class Candidate:
    mutmut_id: str
    mutation_type: str
    source_file: str
    function: str

    @property
    def function_key(self) -> tuple[str, str]:
        return self.source_file, self.function


def _first_change(
    original: ast.AST,
    mutated: ast.AST,
    path: tuple[str, ...] = (),
) -> tuple[tuple[str, ...], Any, Any, str] | None:
    if type(original) is not type(mutated):
        return path, original, mutated, "node"

    if not isinstance(original, ast.AST):
        return None if original == mutated else (path, original, mutated, "value")

    for field in original._fields:
        old_value = getattr(original, field)
        new_value = getattr(mutated, field)
        field_path = path + (f"{type(original).__name__}.{field}",)

        if isinstance(old_value, ast.AST) and isinstance(new_value, ast.AST):
            change = _first_change(old_value, new_value, field_path)
            if change is not None:
                return change
        elif isinstance(old_value, list) and isinstance(new_value, list):
            if len(old_value) != len(new_value):
                return field_path, old_value, new_value, "list"

            for index, (old_item, new_item) in enumerate(zip(old_value, new_value)):
                item_path = field_path + (f"[{index}]",)
                if isinstance(old_item, ast.AST) and isinstance(new_item, ast.AST):
                    change = _first_change(old_item, new_item, item_path)
                elif old_item != new_item:
                    change = item_path, old_item, new_item, "value"
                else:
                    change = None
                if change is not None:
                    return change
        elif old_value != new_value:
            return field_path, old_value, new_value, "value"

    return None


def _literal_category(original: Any, mutated: Any) -> str:
    values = (original, mutated)
    if any(isinstance(value, bool) for value in values):
        return "literal.boolean"
    if any(value is None for value in values):
        return "literal.none"
    if any(isinstance(value, (int, float, complex)) for value in values):
        return "literal.number"
    if any(isinstance(value, (str, bytes)) for value in values):
        return "literal.string"
    return "literal.other"


def classify_change(
    change: tuple[tuple[str, ...], Any, Any, str],
) -> str:
    path, original, mutated, change_kind = change
    last_path = path[-1] if path else ""

    if last_path == "Constant.value":
        return _literal_category(original, mutated)
    if any(part.startswith("Compare.ops") for part in path):
        return "operator.comparison"
    if "BinOp.op" in path:
        return "operator.binary"
    if "UnaryOp.op" in path:
        return "operator.unary"
    if "BoolOp.op" in path:
        return "operator.boolean"
    if "AugAssign.op" in path:
        return "operator.augmented-assignment"
    if change_kind == "list" and last_path == "Call.args":
        return "call.arguments"
    if change_kind == "list" and last_path == "Call.keywords":
        return "call.keywords"
    if change_kind == "list" and last_path.endswith(
        ("arguments.args", "arguments.kwonlyargs")
    ):
        return "function.signature"
    if last_path in ("Name.id", "Attribute.attr"):
        return "name/reference"
    if isinstance(original, ast.operator) or isinstance(mutated, ast.operator):
        return "operator.other"
    if change_kind == "node" and (
        isinstance(original, ast.Constant) or isinstance(mutated, ast.Constant)
    ):
        return "expression-to-literal"
    if change_kind == "node" and (
        isinstance(original, ast.Call) or isinstance(mutated, ast.Call)
    ):
        return "call-expression-rewrite"
    if isinstance(original, (ast.Break, ast.Continue, ast.Return, ast.Raise)) or isinstance(
        mutated, (ast.Break, ast.Continue, ast.Return, ast.Raise)
    ):
        return "control-transfer"
    control_flow_nodes = (
        ast.If,
        ast.IfExp,
        ast.While,
        ast.For,
        ast.AsyncFor,
        ast.Try,
        ast.Match,
    )
    if change_kind == "node" and (
        isinstance(original, control_flow_nodes)
        or isinstance(mutated, control_flow_nodes)
    ):
        return "control-flow-rewrite"
    assignment_nodes = (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)
    if change_kind == "node" and (
        isinstance(original, assignment_nodes) or isinstance(mutated, assignment_nodes)
    ):
        return "assignment-rewrite"
    if last_path == "Subscript.slice":
        return "indexing"
    if isinstance(original, ast.stmt) or isinstance(mutated, ast.stmt):
        return "statement-rewrite"
    if isinstance(original, ast.AST) or isinstance(mutated, ast.AST):
        return "expression-rewrite"
    return "value/structure"


def allocate_quotas(capacities: dict[str, int], total: int) -> dict[str, int]:
    """Reserve category coverage, then allocate remaining slots by pool size."""
    if total < 0:
        raise ValueError("total must not be negative")
    available = {name: count for name, count in capacities.items() if count > 0}
    if total > sum(available.values()):
        raise ValueError("Requested more selections than available candidates")
    if total == 0:
        return {}

    active = sorted(available, key=lambda name: (-available[name], name))[:total]
    quotas = {name: 1 for name in active}
    remaining = total - len(active)

    while remaining:
        weights = {
            name: available[name] - quotas[name]
            for name in active
            if available[name] > quotas[name]
        }
        weight_total = sum(weights.values())
        if not weight_total:
            raise ValueError("Could not allocate all requested selections")

        shares = {
            name: remaining * weight / weight_total
            for name, weight in weights.items()
        }
        additions = {
            name: min(weights[name], int(share))
            for name, share in shares.items()
        }
        allocated = sum(additions.values())
        for name, count in additions.items():
            quotas[name] += count
        remaining -= allocated
        if not remaining:
            break

        ranked = sorted(
            (name for name in active if quotas[name] < available[name]),
            key=lambda name: (-(shares.get(name, 0) % 1), name),
        )
        for name in ranked:
            if not remaining:
                break
            quotas[name] += 1
            remaining -= 1

    return quotas


def _choose_by_category(
    candidates: list[Candidate],
    quotas: dict[str, int],
    rng: random.Random,
) -> dict[str, list[Candidate]]:
    grouped: dict[str, dict[tuple[str, str], list[Candidate]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for candidate in candidates:
        grouped[candidate.mutation_type][candidate.function_key].append(candidate)
    for functions in grouped.values():
        for pool in functions.values():
            rng.shuffle(pool)

    selected: dict[str, list[Candidate]] = defaultdict(list)
    function_use: Counter[tuple[str, str]] = Counter()
    remaining = dict(quotas)
    category_order = sorted(quotas)
    rng.shuffle(category_order)

    while any(remaining.values()):
        for category in category_order:
            if not remaining[category]:
                continue
            functions = grouped[category]
            available_functions = [
                key for key, pool in functions.items() if pool
            ]
            if not available_functions:
                raise ValueError(f"Not enough candidates in category {category}")
            least_used = min(function_use[key] for key in available_functions)
            choices = [
                key for key in available_functions if function_use[key] == least_used
            ]
            function_key = rng.choice(choices)
            candidate = functions[function_key].pop()
            selected[category].append(candidate)
            function_use[function_key] += 1
            remaining[category] -= 1

    return selected


def collect_candidates() -> tuple[list[Candidate], int]:
    if Path.cwd().resolve() != TOML_ROOT.resolve():
        raise RuntimeError("Run this selector from the tomlkit_sut directory")

    candidates = []
    shadowed_count = 0
    for path in sorted(walk_mutatable_files(), key=lambda item: item.as_posix()):
        if not path.as_posix().startswith("sut/tomlkit/"):
            continue
        data = SourceFileMutationData(path=path)
        data.load()
        shadowed = data.shadowed_by_key()
        for mutant_id, exit_code in data.exit_code_by_key.items():
            if exit_code != 0:
                continue
            if mutant_id in shadowed:
                shadowed_count += 1
                continue

            pair = read_functions_from_index(mutant_id, path)
            if pair is None:
                raise ValueError(f"Cannot classify mutant without source spans: {mutant_id}")
            original = ast.parse(cst.Module([pair[0]]).code).body[0]
            mutated = ast.parse(cst.Module([pair[1]]).code).body[0]
            change = _first_change(original, mutated)
            if change is None:
                raise ValueError(f"No AST difference found for mutant: {mutant_id}")
            function_name, class_name = orig_function_and_class_names_from_key(mutant_id)
            function = f"{class_name}.{function_name}" if class_name else function_name
            candidates.append(
                Candidate(
                    mutmut_id=mutant_id,
                    mutation_type=classify_change(change),
                    source_file=path.name,
                    function=function,
                )
            )

    if len({candidate.mutmut_id for candidate in candidates}) != len(candidates):
        raise ValueError("Mutmut cache contains duplicate mutant IDs")
    return candidates, shadowed_count


def select_cohort(
    candidates: list[Candidate],
    seed: int,
    sample_size: int = SAMPLE_SIZE,
    training_size: int = TRAINING_SIZE,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not 0 < training_size < sample_size:
        raise ValueError("Training size must be between zero and sample size")
    category_counts = Counter(candidate.mutation_type for candidate in candidates)
    quotas = allocate_quotas(dict(category_counts), sample_size)
    rng = random.Random(seed)
    by_category = _choose_by_category(candidates, quotas, rng)

    training_capacity = {
        category: len(items) - 1
        for category, items in by_category.items()
        if len(items) > 1
    }
    training_quotas = allocate_quotas(training_capacity, training_size)
    training_by_category = _choose_by_category(
        [
            candidate
            for items in by_category.values()
            for candidate in items
        ],
        training_quotas,
        rng,
    )
    training_ids = {
        candidate.mutmut_id
        for items in training_by_category.values()
        for candidate in items
    }

    selected = [
        candidate
        for items in by_category.values()
        for candidate in items
    ]
    selected.sort(key=lambda candidate: (candidate.mutmut_id not in training_ids,
                                         candidate.mutation_type, candidate.mutmut_id))
    entries = []
    for index, candidate in enumerate(selected, start=1):
        entries.append(
            {
                "name": f"survivor_{index:03d}",
                "group": "training" if candidate.mutmut_id in training_ids else "heldout",
                "mutation_type": candidate.mutation_type,
                "mutmut_id": candidate.mutmut_id,
                "source_file": candidate.source_file,
                "function": candidate.function,
                "witness": None,
                "mutmut_status": "survived",
            }
        )

    selected_counts = Counter(entry["mutation_type"] for entry in entries)
    training_counts = Counter(
        entry["mutation_type"] for entry in entries if entry["group"] == "training"
    )
    heldout_counts = Counter(
        entry["mutation_type"] for entry in entries if entry["group"] == "heldout"
    )
    metadata = {
        "seed": seed,
        "selection_policy": "one per category, then proportional to remaining visible survivors",
        "category_method": "first differing Python AST node/field",
        "witness_strategy_used": False,
        "visible_survivors": len(candidates),
        "shadowed_survivors_excluded": None,
        "sample_size": sample_size,
        "training_size": training_size,
        "heldout_size": sample_size - training_size,
        "available_by_category": dict(sorted(category_counts.items())),
        "selected_by_category": dict(sorted(selected_counts.items())),
        "training_by_category": dict(sorted(training_counts.items())),
        "heldout_by_category": dict(sorted(heldout_counts.items())),
    }
    return entries, metadata


def main() -> None:
    if OUTPUT.exists() and any(OUTPUT.iterdir()):
        raise FileExistsError(f"Refusing to overwrite existing cohort: {OUTPUT}")
    candidates, shadowed_count = collect_candidates()
    entries, metadata = select_cohort(candidates, SEED)
    metadata["shadowed_survivors_excluded"] = shadowed_count

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "manifest.json").write_text(
        json.dumps(entries, indent=2) + "\n",
        encoding="utf-8",
    )
    (OUTPUT / "selection.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Selected {len(entries)} visible survivors "
        f"({metadata['training_size']} training, {metadata['heldout_size']} held out)"
    )
    print(f"Manifest: {OUTPUT / 'manifest.json'}")


if __name__ == "__main__":
    main()
