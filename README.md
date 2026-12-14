# Running the fuzzers

## Requirements

Install the requirements from the repository root:

```sh
pip install -r fuzzingbook/requirements.txt
pip install -r requirements.txt
```

```sh
# TOMLI: grammar fuzzer
python run_fuzzing.py --sut tomli --fuzzer grammar --trials 100 --repeats 1

# TOMLKit: mutation-guided fuzzer
python run_fuzzing.py --sut tomlkit --fuzzer mutation --mutator toml --scheduler rarity --trials 100 --repeats 1
```

Flags:

- `--sut`: `tomli` or `tomlkit` (default: `tomli`).
- `--fuzzer`: `grammar`, `coverage`, or `mutation`. Omit to run the SUT's default comparison.
- `--mutator`: `base` or `toml` (default: `toml`); guided fuzzers only.
- `--scheduler`: `power` or `afl` for coverage; `power`, `rarity`, `score`, or `validity` for mutation. Defaults: `afl` and `rarity`, respectively.
- `--trials`: inputs per run (default: 2000).
- `--repeats`: number of runs (default: 3).
- `--seed`: first random seed; each repeat increments it (default: 12345).
- `--output-dir`: results directory (defaults: `fuzzing_outputs/report_fresh` for TOMLI, `fuzzing_outputs/tomlkit` for TOMLKit).
- `--strategies`: run named configurations from [fuzzing_setup.py](fuzzing_setup.py); cannot be combined with `--fuzzer`, `--mutator`, or `--scheduler`.

Results, generated inputs, and coverage reports are saved in the output directory.
Shared SUT utilities are in [suts/](suts/), with TOMLI and TOMLKit in separate subfolders.
