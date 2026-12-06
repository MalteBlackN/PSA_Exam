# TOMLKit SUT

Run the shared fuzzing comparison against the bundled TOMLKit parser with:

```powershell
python run_fuzzing.py --sut tomlkit --repeats 1 --output-dir fuzzing_outputs/tomlkit
```

Generated mutants are mutmut snapshots of the bundled parser, loaded in
isolated module namespaces. The manifest records each mutant's mutmut ID,
mutation type, training/held-out group, and distinguishing witness. The
handcrafted mutants are kept separately in `tomlkit_mutants.py`.
The 27 generated mutants use the same nine mutmut operator types as TOMLI,
with three mutants per type and a 10/17 training/held-out split. The five
handcrafted parser mutants are held out.
The default TOMLKit comparison keeps the four original strategies. Use
`--strategies` to select other schedules and `--time-budget` for timed runs.
The results include total held-out kills (including handcrafted mutants) and
the separate `generated_heldout_mutants_killed` count.

The guided mutator also targets invalid namespace and inline-table conflicts,
incomplete statements, and TOML value, key, and table structures.

The bundled parser uses package-relative imports so the SUT, mutation tests, and
coverage reports all exercise `tomlkit_sut/sut/tomlkit`, not an installed
TOMLKit package.

To regenerate mutmut's candidate set, run `mutmut run --max-children 1` from
this directory. After selecting entries and recording their witnesses in
`generated_mutants/manifest.json`, export an individual snapshot with:

```powershell
python generate_mutants.py MUTANT_NAME
```

Omit the name to export all manifest entries into an empty
`generated_mutants/` directory. Existing snapshots are not overwritten.
