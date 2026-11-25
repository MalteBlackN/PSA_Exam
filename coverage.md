
### Run to get html coverage report

```bash 
python -m coverage erase
python -m coverage run --source=sut.tomli measure_sut.py fuzzing_outputs/grammar_inputs.txt
python -m coverage report -m
python -m coverage html
```