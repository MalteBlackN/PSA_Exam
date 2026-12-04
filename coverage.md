
### Inspect SUT line coverage

Each experiment run writes an HTML coverage report per strategy and seed:

```text
fuzzing_outputs/coverage_html/<strategy>_seed-<seed>/index.html
```

Open the relevant `index.html` to inspect executed and missed lines in the SUT.
The report path is also recorded in `experiment_results.csv` as
`coverage_html_file`.

To generate a standalone report from an existing input corpus:

```powershell
python -m coverage erase
python -m coverage run --source=toml_sut.sut.tomli measure_sut.py fuzzing_outputs/greybox_inputs.txt
python -m coverage report -m
python -m coverage html --directory .\htmlcov
Start-Process .\htmlcov\index.html
```

Run these commands from the repository root. The standalone report is written
to `htmlcov\index.html`; `coverage.py` adds an ignore file inside `htmlcov`,
so the generated report may not appear in Git's file list.