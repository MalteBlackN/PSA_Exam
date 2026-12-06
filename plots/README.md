# Fuzzing experiment plots

Install the plotting dependencies and run the fixed-input experiment:

```sh
python -m pip install -r plots/requirements.txt
python run_fuzzing.py --trials 2000 --repeats 3 --seed 12345 \
  --output-dir fuzzing_outputs/report_fresh
python -m plots.plot_results
```

By default, the script reads `fuzzing_outputs/report_fresh/experiment_results.csv`
and writes the figures in its `plots/` directory. Pass a different CSV as the
first argument or use `--output-dir PATH` to change the figure directory.
All available paired seeds are included. The script checks that each compared
method has the same seeds and the same generated held-out mutant set.
If the CSV contains only the three baseline methods, the greybox and mutator
comparisons are skipped. A partially present comparison is still rejected.
Use `--no-time-budget` to skip the separate time-budget plot.

The figures use means of generated held-out kills, line coverage, and
`total_seconds` (fuzzing, scoring, and coverage reporting; initial seed
generation is excluded). Bar labels show means rounded to two decimal places;
the CSV contains the underlying run values. Truncated axes are labelled. The current 42-mutant
evaluation set differs from older results, which must not be mixed with it.
Each comparison contains two panels, with a separate runtime figure. Every
figure is saved as both PNG and vector PDF.
For TOMLKit, the baseline and greybox coverage panels use a shared zoomed
scale calculated from the displayed means. The title shows the truncated scale;
the current dataset uses 55–65%. The mutant panels remain unchanged.

- `baseline_comparison.png`: grammar, `coverage_base_uniform` with the
  ordinary `Mutator`, and `mutation_base_uniform` with the same `Mutator`.
  Both guided methods use `PowerSchedule` for TOMLI. For TOMLKit, this
  compares grammar with `coverage_uniform` and `mutation`, both using the
  TOMLKit `TomlMutator`; coverage uses `PowerSchedule` and mutation uses
  `MutationRaritySchedule`.
- `baseline_validity.png`: the mean percentage of inputs accepted by the TOML
  parser for the same three baseline methods, including repeated inputs.
- `greybox_comparison.png`: coverage with `PowerSchedule` or
  `AFLFastSchedule`, and mutation with `PowerSchedule`,
  `MutationRaritySchedule`, `MutationScoreSchedule`, or
  `MutationValiditySchedule`. All use `TomlMutator`.
- `mutator_comparison.png`: `mutation_base` versus `mutation`, both using
  `MutationRaritySchedule`; only the ordinary `Mutator` versus
  `TomlMutator` changes. This mutator comparison is generated for TOMLI only.

The CSV strategy names are kept for compatibility: `coverage` means
`AFLFastSchedule` with `TomlMutator`, `coverage_uniform` means
`PowerSchedule` with `TomlMutator`, and `coverage_base` means
`AFLFastSchedule` with `Mutator`; `coverage_base_uniform` uses `PowerSchedule`
with `Mutator`. Similarly, `mutation` means
`MutationRaritySchedule` with `TomlMutator`, `mutation_base` uses that same
schedule with `Mutator`, `mutation_uniform` uses `PowerSchedule` with
`TomlMutator`, and `mutation_base_uniform` uses `PowerSchedule` with `Mutator`.
The base `Mutator` also includes a simple TOML-value operator.

Existing results that lack `mutation_base_uniform` can use a separate run in
`mutation_base_uniform/experiment_results.csv` beside the main results. The
plotter checks that its seeds, input counts, and mutant sets match. The
supplementary baseline was run separately for the existing three- and
20-seed datasets, so its runtime may reflect different machine conditions.

## Coverage growth

Replay the saved baseline inputs and plot their cumulative line coverage:

```sh
python -m plots.coverage_growth fuzzing_outputs/report_20/experiment_results.csv
```

This writes `coverage_growth.png`, `coverage_growth.pdf`, and the per-run
checkpoint values in `coverage_growth.csv`. Points are measured by replaying
the saved inputs, not inferred from final coverage, and the final point is
checked against the saved result. TOMLI and TOMLKit CSVs are supported; each
replay uses the SUT recorded in the results. Lines connect measured checkpoints; the
x-axis is linear. Like the main coverage metric, the measurement includes
parser module initialization. For the existing 20-seed dataset, the three
methods share the same first 20 inputs for each seed; their coverage at that
point therefore describes the common starting corpus, not independent
performance of the three methods. TOMLKit growth plots use its custom-mutator
baseline rather than the ordinary-mutator baseline.

## Held-out mutant kill growth

Replay the saved baseline inputs against the current held-out mutants:

```sh
python -m plots.mutation_kill_growth fuzzing_outputs/report_20/experiment_results.csv
```

The script supports TOMLI and TOMLKit and saves `mutation_kill_growth.png`, `mutation_kill_growth.pdf`, and
per-input values in `mutation_kill_growth.csv`. It checks that mutant names and
final kill counts match the original results. Counts are cumulative distinct
held-out mutants, not kill events. The first 20 inputs are shared across the
three methods for each seed in the existing 20-seed dataset.

For TOMLI, compare grammar with the configurations selected by the separate
pilot (`coverage_uniform` and `mutation_uniform`, both with `TomlMutator`):

```sh
python -m plots.mutation_kill_growth fuzzing_outputs/report_20/experiment_results.csv \
  --best-configurations --output-dir fuzzing_outputs/report_20/vector_plots
```

This adds `best_mutation_kill_growth.png`, `.pdf`, and `.csv` without replacing
the ordinary-mutator baseline plot. The curves show mean distinct held-out
mutants found after each number of inputs, not elapsed time. Mutants not killed
within the budget have an unknown first-kill time. The legend and dashed line
show the mean at 500 inputs, or at the final input if the run has fewer than
500. The configurations are
pilot-selected, not proven universally best; the held-out set also has known
selection biases described in the mutant documentation.

## Fixed-time comparison

Before creating the new evaluation set, a separate two-second pilot ran the
then-existing eight coverage and mutation configurations using the previous 17 held-out
mutants and seeds 24680–24682. Within each family, configurations were ranked
by mean kills, with mean line coverage breaking ties. `coverage_uniform`
(15.67 kills) and `mutation_uniform` (16 kills) won; the latter tied the other
TOML-mutation schedules on kills but had the highest coverage. This is a small
exploratory pilot, not proof that these configurations are universally best.
The later-added `coverage_base_uniform` was also run with the same pilot budget,
seeds, and previous mutants; it averaged 7 kills and did not change the choice.
The original pilot data folders have been removed.

The following runs grammar and those two frozen configurations against the new
mutants using a separate set of seeds:

```sh
python run_fuzzing.py --time-budget 2 --repeats 3 --seed 12345 \
  --output-dir fuzzing_outputs/time_budget_fresh
python -m plots.plot_results
```

`time_budget_comparison.png` is skipped if the time CSV is absent. Use
`--time-budget PATH` with the plotting script to select another CSV; it must
contain grammar and exactly one coverage and one mutation configuration, with
paired seeds and one common positive budget. The fixed-input and fixed-time
CSVs must use the same held-out mutants.

The budget includes input generation and parser/feedback execution, but not
initial seed generation or offline scoring and coverage reporting. The final
input can finish after the deadline. The CSV records actual fuzzing time and
input counts; three runs remain exploratory.

## More repetitions

For 20 paired seeds, run both experiments into new directories:

```sh
python run_fuzzing.py --trials 2000 --repeats 20 --seed 12345 \
  --output-dir fuzzing_outputs/report_20
python run_fuzzing.py --time-budget 2 --repeats 20 --seed 12345 \
  --output-dir fuzzing_outputs/time_budget_20
python -m plots.plot_results fuzzing_outputs/report_20/experiment_results.csv \
  --time-budget fuzzing_outputs/time_budget_20/experiment_results.csv
```

These commands use seeds 12345–12364 and write the plots to
`fuzzing_outputs/report_20/plots/`. Choose unused output directories to avoid
overwriting an existing run. Fixed-input runs can take a long time, especially
the coverage `AFLFastSchedule` variant. More repetitions improve the estimate
of run-to-run variation but do not remove the mutant-set ceiling effect.

For the TOMLKit baseline and scheduler comparison with the same seeds and
input budget:

```sh
python run_fuzzing.py --sut tomlkit --trials 2000 --repeats 20 --seed 12345 \
  --strategies grammar coverage_uniform coverage mutation_uniform mutation mutation_score mutation_validity \
  --output-dir fuzzing_outputs/tomlkit_custom_schedulers
python -m plots.plot_results fuzzing_outputs/tomlkit_custom_schedulers/experiment_results.csv \
  --no-time-budget
python -m plots.coverage_growth fuzzing_outputs/tomlkit_custom_schedulers/experiment_results.csv
python -m plots.mutation_kill_growth fuzzing_outputs/tomlkit_custom_schedulers/experiment_results.csv
```

The TOMLKit baseline uses coverage/Power and mutation/rarity as chosen
configurations; they are not established as universally optimal. The greybox
comparison shows two coverage and four mutation schedulers, all with the
TOMLKit mutator. The TOMLKit kill-growth legend shows the mean at 500 inputs,
or at the final input if fewer than 500 were executed.

These commands do not impose a timeout on individual mutants. TOMLKit's five
handcrafted mutants are evaluated but excluded from the generated-mutant plots.
