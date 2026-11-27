# Phase 1: Implementing Mutation-Guided Fuzzer

## 🎯 Goal
Add a **4th fuzzing strategy** to `run_fuzzing.py`:
- **Input**: Seed inputs
- **Feedback signal**: Mutant kill count (instead of coverage)
- **Selection**: Keep inputs that kill more mutants
- **Output**: Report % of mutants killed

---

## 🏗️ Architecture

```
Original Program (tomli parser)
           ↓
    Load Mutants (5-10 versions)
           ↓
Mutation-Guided Fuzzer
  ├─ Seed: initial inputs
  ├─ Mutate: use TomlMutator
  ├─ Evaluate: run on Original + each Mutant
  ├─ Measure: count kills (divergent outputs)
  └─ Feedback: favor inputs killing more mutants
           ↓
      Report Results
```

---

## 🔧 Technical Challenges

### Challenge 1: Creating Mutants
**Problem**: Need 5-10 syntactic/semantic variations of tomli parser

**Solutions**:
1. **Hand-crafted mutants** (Easiest for MVP)
   - Delete operators (remove `if` checks, `and`/`or` conditions)
   - Replace comparisons (== → !=, < → >, etc.)
   - Skip code paths (return early, skip assignments)
   
2. **Mutmut** (Real but requires setup)
   - Run: `mutmut run --paths-to-mutate sut/tomli`
   - Requires `mutmut` package, generates many mutants
   
3. **Manual semantic changes** (Medium effort)
   - Change tokenization rules
   - Modify parser state machine

**Recommendation for MVP**: Start with **3-5 hand-crafted mutants**

---

### Challenge 2: Running Each Input on All Mutants
**Problem**: Each input needs to run on Original + N mutants = N+1 evaluations

**Cost**:
- Current: 500 inputs × 1 evaluation = 500 evals
- With mutation-guided (5 mutants): 500 × 6 = 3000 evals
- **10-20x slowdown** compared to grammar fuzzer

**Optimization strategies**:
1. **Early exit**: Stop after first divergence (mutant killed)
2. **Mutant selection**: Only run mutants whose code was touched (requires instrumentation)
3. **Parallelization**: Run mutants in parallel (Python multiprocessing)
4. **Caching**: Remember input→mutant outcomes (if reusing inputs)

---

### Challenge 3: Detecting Mutant Kills
**Problem**: How do we know a mutant was "killed"?

**Definition**: A mutant is killed if its output differs from the original

**Detection methods**:
1. **Exception divergence**: Original succeeds, mutant fails
   ```python
   try:
       output = mutant_parser.parse(toml_input)
       diverged = output != original_output
   except Exception:
       diverged = True  # Mutant error = killed
   ```

2. **Output comparison**: Parse tree or return value differs
3. **Coverage divergence**: Mutant executes different code paths

**Recommendation**: Method 1 (easiest) - track exceptions and outputs

---

## 📝 Implementation Checklist

### Step 1: Create Mutants Module
**File**: `tomli_mutants.py`

```python
# Load original module
import sut.tomli as original_tomli

# Mutant 1: Remove whitespace handling
def create_mutant_1():
    # Import tomli, patch the normalize_whitespace function
    # to skip processing
    
# Mutant 2: Remove comment stripping
def create_mutant_2():
    # Patch comment detection to ignore #
    
# ... 3-5 more mutants

# Factory function
def load_mutants():
    return [mutant_1, mutant_2, mutant_3, ...]
```

**Key insight**: Mutants can be separate Python modules or monkey-patched versions of the original

---

### Step 2: Implement Mutant Executor
**Add to**: `run_fuzzing.py`

```python
def evaluate_input_on_mutants(input_string, original_parser, mutants):
    """
    Run input on original + all mutants
    Return: (original_output, [mutant_outputs], kill_count)
    """
    results = []
    kill_count = 0
    
    # Run original
    try:
        original_output = original_parser.loads(input_string)
    except Exception as e:
        original_output = f"ERROR: {type(e).__name__}"
    
    # Run each mutant
    for mutant in mutants:
        try:
            mutant_output = mutant.loads(input_string)
            diverged = (mutant_output != original_output)
            if diverged:
                kill_count += 1
        except Exception as e:
            mutant_output = f"ERROR: {type(e).__name__}"
            # Killed if mutant fails but original succeeded
            if original_output != mutant_output:
                kill_count += 1
    
    return original_output, results, kill_count
```

---

### Step 3: Mutation-Guided Fuzzer Class
**Add to**: `run_fuzzing.py` (new class)

```python
class MutationGuidedFuzzer:
    def __init__(self, grammar, seeds, mutants, min_mutants_killed=1):
        self.grammar_fuzzer = GrammarFuzzer(grammar)
        self.seeds = seeds
        self.mutants = mutants
        self.min_mutants_killed = min_mutants_killed
        self.inputs = []
        self.mutant_kills = []  # Track kills per input
        
    def fuzz(self, trials=500):
        """Generate and evaluate inputs, keeping those that kill mutants"""
        
        for trial in range(trials):
            if random.random() < 0.5:
                # 50% new from grammar
                input_string = self.grammar_fuzzer.fuzz()
            else:
                # 50% mutate from seed
                seed = random.choice(self.seeds)
                mutator = TomlMutator(seed)
                input_string = mutator.mutate()
            
            # Evaluate: run on all mutants
            orig, results, kill_count = evaluate_input_on_mutants(
                input_string, 
                original_tomli, 
                self.mutants
            )
            
            # Feedback: keep if kills mutants
            if kill_count >= self.min_mutants_killed:
                self.seeds.append(input_string)  # Add to seed pool
                self.inputs.append(input_string)
                self.mutant_kills.append(kill_count)
        
        return self.inputs, self.mutant_kills
```

---

### Step 4: Integration into run_fuzzing.py
**Add after current strategies**:

```python
# Load or create mutants
from tomli_mutants import load_mutants
mutants = load_mutants()

# Run mutation-guided fuzzer
print("\n=== Mutation-Guided Fuzzing ===")
mg_fuzzer = MutationGuidedFuzzer(
    TOML_GRAMMAR,
    seeds=initial_seeds,
    mutants=mutants,
    min_mutants_killed=1
)
mg_inputs, mg_kills = mg_fuzzer.fuzz(trials=500)

# Measure coverage
mg_coverage = measure_coverage(mg_inputs)

# Report
print(f"Mutation-guided coverage: {mg_coverage:.1%}")
print(f"Avg mutants killed per input: {sum(mg_kills) / len(mg_kills):.2f}")
print(f"Inputs keeping >0 kills: {len(mg_inputs)}")
print(f"Total mutant kill events: {sum(mg_kills)}")
```

---

## 📊 Expected Outputs

### New Metrics to Track
```
Mutation-Guided Fuzzer:
  - Coverage: 80-84% (might be lower since not coverage-guided)
  - Avg kills/input: 1.5-3.0 (each kept input kills some mutants)
  - Total kill events: 750-1500 (500 inputs × avg kills)
  - Cost: ~20-50x slower (runs 6x per input, plus overhead)
```

### Comparison Table
```
                Grammar  Coverage-Guided  Mutation-Guided
Coverage        84%      82%              80-84%
Mutants (train) 1-3      1-3              ???
Time            1x       3-5x             20-50x
Input count     500      500              ???
```

---

## 🎯 Mutation Creation Strategy (Detailed)

### Option A: Hand-Crafted Mutants (MVP - Start Here)

**Mutant 1: Skip whitespace validation**
```python
# Original: skip WSCHAR validation in key parsing
# Mutant: Accept invalid whitespace in keys
# Expected: Breaks key parsing

def mutant_ws_skip():
    # Import and patch parse function
```

**Mutant 2: Remove integer type checking**
```python
# Original: Validate 64-bit signed integers
# Mutant: Accept 65-bit or larger integers
# Expected: Breaks range validation

def mutant_int_range():
    # Patch integer parsing
```

**Mutant 3: Disable escape sequence validation**
```python
# Original: Validate \uXXXX, \U00XXXXXX
# Mutant: Skip validation, accept invalid codes
# Expected: Breaks string parsing

def mutant_escape_validation():
    # Patch string processing
```

**Mutant 4: Remove datetime validation**
```python
# Original: Validate date ranges
# Mutant: Accept Feb 30, month 13, etc.
# Expected: Breaks datetime parsing

def mutant_datetime_range():
    # Patch datetime validation
```

**Mutant 5: Flip comparison operators**
```python
# Original: if value < max_value
# Mutant: if value > max_value
# Expected: Breaks bounds checking

def mutant_comparison_flip():
    # Patch value checking
```

---

### Option B: Using mutmut (Full Automation)

```bash
# Install
pip install mutmut

# Generate mutants
mutmut run --paths-to-mutate sut/tomli --tests-dir . --no-progress

# Results in: .mutmut/mutations.json
```

Then programmatically load and import mutants.

---

## ⚠️ Gotchas & Solutions

| Issue | Solution |
|-------|----------|
| Mutants fail to import | Use `importlib` to dynamically load with version suffix |
| Same output on different inputs | Track "divergence," not just "output != orig" |
| Some inputs kill all mutants | These are valuable! Track diversity |
| Mutant evaluation too slow | Run in parallel with `multiprocessing.Pool` |
| Hard to know if divergence is real | Log first diverging input per mutant for debugging |
| Seeds don't evolve toward more kills | Implement adaptive mutation weighting (Phase 3) |

---

## 🧪 Testing Your Implementation

### Test 1: Verify Mutants Load
```python
mutants = load_mutants()
assert len(mutants) >= 3, "Need at least 3 mutants"
for m in mutants:
    result = m.loads('x = true')  # Should work or error consistently
```

### Test 2: Verify Kill Detection Works
```python
# Input that should kill mutant 1 (depends on mutant type)
test_input = "x = 9999999999999999999999999"  # May overflow

orig = original_tomli.loads(test_input)
mut = mutants[0].loads(test_input)
assert orig != mut, "Should have divergence"
```

### Test 3: Run Small Mutation-Guided Test
```python
mg_fuzzer = MutationGuidedFuzzer(
    TOML_GRAMMAR, 
    seeds=["x = true"], 
    mutants=mutants[:2],  # Start with 2
    min_mutants_killed=1
)
inputs, kills = mg_fuzzer.fuzz(trials=50)
print(f"Generated {len(inputs)} inputs, killed {sum(kills)} times")
```

---

## 📈 Success Criteria for Phase 1

- [x] Mutants load successfully
- [x] Mutant evaluation code runs without errors
- [x] Kill detection correctly identifies divergences
- [x] Mutation-guided fuzzer completes 500 trials
- [x] Report shows mutant kill statistics
- [x] Can compare 3 strategies + mutation-guided (4 total)

---

## 🔄 Troubleshooting

**Q: "ImportError: No module named tomli_mutants"**
A: Create the file and add to Python path, or inline mutants in run_fuzzing.py

**Q: "Mutant produces same output every time"**
A: That mutant might not be reachable by your inputs. Try different seeds or verify mutant is correct.

**Q: "Fuzzing is too slow"**
A: Expected! Mutation-guided is 20-50x slower. Run with fewer trials (100) for testing.

**Q: "No inputs kill any mutants"**
A: Seeds aren't triggering the mutated code. Use simpler mutants or more diverse seeds.

