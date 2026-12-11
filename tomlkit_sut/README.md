# TOMLKit SUT

Run the shared fuzzing comparison against the bundled TOMLKit parser with:

```powershell
python run_fuzzing.py --sut tomlkit --repeats 1 --output-dir fuzzing_outputs/tomlkit
```

Generated mutants are mutmut snapshots of the bundled parser, loaded in
isolated module namespaces. The manifest records each mutant's mutmut ID,
mutation type, source file, function, training/held-out group, and
distinguishing witness. The handcrafted mutants are kept separately in
`tomlkit_mutants.py`.

The current set has 10 generated training and 42 generated held-out mutants.
Training covers eight measured files: `_compat.py`, `_utils.py`, `api.py`,
`container.py`, `exceptions.py`, `items.py`, `parser.py`, and `source.py`.
The 42 held-out mutants cover six of those files and 36 functions. They
contain four mutants for each of ten mutation types and two `if_expression`
mutants. The five handcrafted mutants are also held out, so the total held-out
score is out of 47 and the generated-only score is out of 42.

Some measured files have no exportable mutation groups with this mutmut
configuration: `__init__.py` contains imports and constants,
`toml_document.py` has no mutable methods, and `_types.py` defines its runtime
classes inside a conditional. `toml_file.py` is excluded from coverage.
We found only one witnessed candidate each in `_compat.py` and `api.py`;
both are in training, not held out. The training `_compat.py` mutant was killed
by every input in the short smoke run, so it provides no discrimination on
its own.

Candidates were generated with mutmut 3.10.0 and screened using a fixed set
of simple and edge-case TOML inputs. Each selected mutant must have a witness;
the witness class is a description of the input, not a proven difficulty level.
Candidates were shuffled with seed 39624; training file/type pairs were chosen
to cover the eight files, then held-out selection favored less-used functions
and files and a mix of witness classes within each type. Screening stopped
after at least 12 witnesses from four functions per file/type, or after
exhausting that file/type. Three functions are shared between the training and
held-out sets. The previous 27-mutant manifest was excluded from selection.

To reduce non-termination risk, candidates were tested with a 50 ms
per-input timeout on 1,720 unique inputs sampled from the earlier pilot
(up to 150 inputs from each run), used only for termination screening. Two
candidates that hung on fresh inputs were
replaced; the final replacement was screened against 5,655 inputs. The other
selected snapshots were also checked against a full 2,000-input coverage run
and 888 unique fresh smoke-run inputs with a 100 ms timeout. This is not a
proof of termination: the runner executes mutants in-process without a timeout.
Some mutants change exception behavior, which is treated as a kill by the
existing runner.

These are screened candidates, not a representative sample of real defects.
Requiring witnesses biases selection toward behavior distinguishable by the
screening inputs; it does not mean every mutant is killed by the initial seeds.
The results may not generalize to harder-to-reach or equivalent mutations.
Results with the previous 17 generated held-out mutants cannot be compared
directly with the new set. Witnesses are for verification, not fuzzing seeds.
The default TOMLKit comparison keeps the four original strategies. Use
`--strategies` to select other schedules and `--time-budget` for timed runs.
The results include total held-out kills (including handcrafted mutants) and
the separate `generated_heldout_mutants_killed` count.

The guided mutator also targets invalid namespace and inline-table conflicts,
incomplete statements, and TOML value, key, and table structures.

The bundled parser uses package-relative imports so the SUT, mutation tests, and
coverage reports all exercise `tomlkit_sut/sut/tomlkit`, not an installed
TOMLKit package.

## Unwitnessed survivor cohort

The separate `survivors` cohort selects 52 mutations that survived mutmut's
smoke tests and are visible in `mutmut browse` with shadowed mutants hidden.
The current selection has 10 training and 42 held-out mutants across 18
AST-derived mutation categories and all four source files with visible
survivors. The 5 handcrafted mutants remain held out as before, so experiment
reports score 47 held-out mutants in total.

Selection does not search for or record distinguishing inputs. Candidates are
categorized by their first differing Python AST node or field; one candidate
is reserved per category, then the remaining slots are allocated in proportion
to the category's remaining survivor count. Selection uses seed `39625` and
prefers candidates from functions not already represented. The counts and
selection details are in `generated_mutants_survivors/selection.json`.

To select and export a cohort from the current mutmut cache, run
`python select_survivor_mutants.py` from this directory, then run
`python -m tomlkit_sut.generate_mutants --cohort survivors` from the repository
root. The selector refuses to overwrite an existing cohort.

Run the fuzzers against this set with:

```powershell
python run_fuzzing.py --sut tomlkit --mutant-cohort survivors --repeats 1
```

By default this writes to `fuzzing_outputs/tomlkit_survivors`, leaving the
existing cohort's results untouched. The default `witnessed` cohort and its
original output directory are unchanged.

To regenerate mutmut's candidate set, run `mutmut run --max-children 1` from
this directory. This may take a long time. After selecting entries and recording
their witnesses in `generated_mutants/manifest.json`, export an individual
snapshot from the repository root with:

```sh
python -m tomlkit_sut.generate_mutants MUTANT_NAME
```

Omit the name to export all manifest entries into an empty
`generated_mutants/` directory. Existing snapshots are not overwritten.
