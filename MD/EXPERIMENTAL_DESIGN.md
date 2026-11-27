# Experimental Design: Mutation-Guided Fuzzing vs Coverage-Guided vs Grammar Fuzzing

## 🎯 Research Question
**Can mutation-based fitness guidance outperform coverage-guided fuzzing and grammar fuzzing for input generation and mutant detection?**

---

## 📊 Three Fuzzing Strategies to Compare

### Strategy 1: Grammar Fuzzer (Baseline)
- **What it does**: Generates valid TOML from scratch using the grammar
- **No feedback loop** - generates blindly
- **Strongest point**: Maximum diversity in structure space
- **Weakness**: Doesn't target uncovered code

### Strategy 2: Coverage-Guided Greybox Fuzzer
- **What it does**: Mutates seeds, keeps inputs that increase code coverage
- **Feedback signal**: Code line coverage (which lines were executed)
- **Strongest point**: Targets unexplored branches
- **Weakness**: Coverage plateaus; doesn't distinguish between killing mutants

### Strategy 3: Mutation-Guided Greybox Fuzzer (Your Goal)
- **What it does**: Mutates seeds, keeps inputs that kill more mutants
- **Feedback signal**: Mutant kill count (how many mutants diverge from original)
- **Strongest point**: Should find more subtle bugs
- **Weakness**: More expensive (need to run all mutants for each input)

---

## 🔬 Hypotheses & Expected Outcomes

### H1: Grammar Fuzzer Scaling
**"Grammar fuzzer coverage increases with trial budget, but eventually plateaus"**

| Scenario | Expected Result | Why |
|----------|-----------------|-----|
| 500 trials (current) | 84% coverage | Explores structure diversity |
| 1000 trials | 85-86% coverage | Minor increases from edge cases |
| 5000 trials | 85-87% coverage | **Plateau** - grammar doesn't target uncovered code |
| Use full 248-rule ABNF | 83-85% coverage | Same coverage, possibly worse (bloat) |

**Key insight**: Grammar fuzzer hits a ceiling because it doesn't have feedback.

---

### H2: Coverage-Guided Greybox Scaling
**"Coverage-guided greybox improves with seed pool size and trials, potentially beats grammar fuzzer"**

| Factor | Low | Medium | High | Expected Trend |
|--------|-----|--------|------|-----------------|
| **Initial seeds** | 1 | 5 | 20 | ↗ Coverage increases |
| **Trials** | 500 | 1000 | 5000 | ↗↗ Bigger gains per trial |
| **Mutator quality** | Random chars | Generic Mutator | TomlMutator | ↗↗↗ Biggest impact |
| **Result at high end** | 69% → 82% (observed) → **90%?** | | | Plausible with all improvements |

**Key insight**: Smart mutations matter more than raw trials.

---

### H3: Mutation-Guided vs Coverage-Guided
**"Mutation-guided fuzzer finds more subtle bugs and kills more independent mutants"**

| Metric | Coverage-Guided | Mutation-Guided | Prediction |
|--------|-----------------|-----------------|-----------|
| **Line coverage** | 85-88% | 85-88% | Similar |
| **Mutants killed (training)** | 1-3 | 1-3 | Similar |
| **Mutants killed (independent)** | Unknown | **Should be higher** | Mutation guidance better |
| **Time cost** | 1x | 10-100x | Trade-off |
| **Input diversity** | High | Medium | Coverage explores more |

**Key insight**: The payoff is in independent mutant kills, not training coverage.

---

### H4: Mutator Impact
**"Mutator quality dominates fuzzer performance more than trial count"**

| Mutator | Coverage | Mutants Killed | Validity |
|---------|----------|----------------|----------|
| Random character (baseline) | 60-70% | Low | 10% |
| Generic Mutator | 69% | Low | 20% |
| TomlMutator v1 | 82% | Low-Medium | 90% |
| TomlMutator v2 (Phase 2) | 85-88% | Medium | 95% |
| TomlMutator v3 (Phase 3-4) | 88-92% | High | 98% |

**Key insight**: Custom mutation operators are worth more than 10x trial increase.

---

## 🧪 Experimental Design Matrix

### Core Experiment: Vary One Factor at a Time

```
BASE CONFIGURATION:
- Grammar: Simplified (35 rules)
- Seeds: 5 initial
- Trials: 500
- Mutator: TomlMutator
- Independent mutants: 10 (not used for guidance)
- Runs: 3 (average results)
```

### Experiment 1: Grammar Scaling
**Hypothesis H1 Test**

| Run | Grammar Size | Trials | Expected Coverage | Expected Kill Rate |
|-----|--------------|--------|-------------------|-------------------|
| 1.1 | Simplified (35 rules) | 500 | 84% | 1-3 mutants |
| 1.2 | Simplified (35 rules) | 1000 | 84-85% | 1-3 mutants |
| 1.3 | Simplified (35 rules) | 5000 | 85% | 2-4 mutants |
| 1.4 | Full ABNF (248 rules) | 500 | ??? | ??? |

**Measure**: Does trial count help? Does grammar complexity hurt?

---

### Experiment 2: Seed Pool & Trials (Coverage-Guided)
**Hypothesis H2 Test**

| Run | Seeds | Trials | Mutator | Expected Coverage |
|-----|-------|--------|---------|-------------------|
| 2.1 | 1 | 500 | Random | 65% |
| 2.2 | 5 | 500 | Generic | 72% |
| 2.3 | 5 | 500 | TomlMutator v1 | 82% |
| 2.4 | 10 | 500 | TomlMutator v1 | 83-84% |
| 2.5 | 20 | 500 | TomlMutator v1 | 84-85% |
| 2.6 | 5 | 1000 | TomlMutator v1 | 83-84% |
| 2.7 | 5 | 5000 | TomlMutator v1 | 84-86% |

**Measure**: Which factor (seeds vs trials vs mutator) has biggest impact?

---

### Experiment 3: Mutator Variants (The Core Innovation)
**Hypothesis H4 Test**

| Run | Mutator Version | Ops Count | Coverage | Kill Rate | Validity |
|-----|-----------------|-----------|----------|-----------|----------|
| 3.1 | v1 (baseline) | 5 ops | 82% | Low | 90% |
| 3.2 | v2 (Phase 2: more values) | 10 ops | 83-85% | Low-Med | 92% |
| 3.3 | v3 (Phase 3: structure) | 15 ops | 85-87% | Medium | 94% |
| 3.4 | v4 (Phase 4: feedback) | 15 ops + weighting | 86-88% | High | 94% |

**Measure**: Does richer mutations improve coverage and mutant kills?

---

### Experiment 4: Mutation-Guided vs Coverage-Guided (The Main Event)
**Hypothesis H3 Test**

| Strategy | Line Coverage | Train Mutants Killed | Test Mutants Killed | Time |
|----------|----------------|---------------------|---------------------|------|
| Grammar (500 trials) | 84% | 1-3 | 1-3 | 1x |
| Coverage-guided (500 trials, 5 seeds) | 82% | 1-2 | ??? | 2-5x |
| Mutation-guided (500 trials, 5 seeds) | 80-84% | 2-4 | **Should be higher** | 20-100x |

**Measure**: Does mutation guidance win on independent mutants despite lower coverage?

---

## 📈 Metrics to Track

### Primary Metrics
1. **Line coverage** (percent of _parser.py executed)
2. **Mutant kill rate** (percent of mutants diverged)
   - Training mutants (used for guidance)
   - Independent test mutants (not used for guidance)
3. **Time/cost** (seconds, mutant evaluations)

### Secondary Metrics
4. **Input validity** (percent generating valid TOML)
5. **Input diversity** (number of unique coverage profiles)
6. **Uncovered lines** (which code paths still unreached)
7. **Distinct mutant kills** (which mutant types killed)

### Derived Metrics
8. **Coverage/time** (lines per second)
9. **Kills/time** (mutants per second)
10. **Exploration efficiency** (new coverage per 10 inputs)

---

## 🛠️ Implementation Roadmap

### Phase 0: Baseline (Current ✓)
- [x] Grammar fuzzer: 84% coverage, 1-3 mutants killed
- [x] Coverage-guided greybox: 82% coverage, 1-2 mutants
- [x] TomlMutator v1 (5 operators): ~90% input validity
- **Output**: `run_fuzzing.py` with 3 strategies

### Phase 1: Mutation-Guided Fuzzer Implementation (NEXT)
**Goal**: Add mutant kill count feedback loop

Tasks:
1. Load mutant versions of tomli parser
2. For each input: run on original + all mutants
3. Track which mutants diverge (killed)
4. Keep inputs that kill mutants
5. Report independent mutant kill rate

**Complexity**: Medium (10-15 lines to add)
**Time cost**: High (each input → original + N mutants)

---

### Phase 2: Extend TomlMutator (Experiment 3)
**Goal**: Create v2 with 10+ mutation operators

Tasks:
1. Add more number formats (hex, octal, binary variants)
2. Add unicode escape sequences
3. Add whitespace mutations (tabs vs spaces vs newlines)
4. Add array/table structure mutations
5. Test validity improvement

**Expected impact**: +2-5% coverage

---

### Phase 3: Coverage-Aware Mutation (Experiment 2)
**Goal**: Track which mutations increase coverage, bias towards them

Tasks:
1. Log coverage delta per mutation type
2. Weight mutation selection by historical success
3. Create feedback loop: good mutations → used more often

**Expected impact**: Faster convergence, 1-2% more coverage

---

### Phase 4: Run Experiment Suite (All Tests)
**Goal**: Generate data for all 4 experiments

Create:
- `run_experiments.py` - orchestrates all test matrices
- Logs coverage, timing, mutant kills per run
- Generates CSV results for analysis

**Output**: Data for plotting & statistical tests

---

### Phase 5: Analysis & Comparison
**Goal**: Answer the research question

Compare:
- Grammar vs Coverage-guided: who covers more?
- Coverage-guided vs Mutation-guided: who kills more independent mutants?
- Cost-benefit analysis: is mutation guidance worth the runtime?

---

## 🎯 Expected Outcomes

### Best Case (Mutation guidance wins):
```
Grammar fuzzer:              84% coverage, kills 2 mutants, 1x time
Coverage-guided greybox:     88% coverage, kills 3 mutants, 5x time
Mutation-guided greybox:     85% coverage, kills 8 mutants (indep), 50x time
                                        → Better at finding subtle bugs
```

### Realistic Case (Trade-offs):
```
Grammar fuzzer:              84% coverage, kills 2 mutants, 1x time
Coverage-guided greybox:     88% coverage, kills 3 mutants, 5x time
Mutation-guided greybox:     84% coverage, kills 5 mutants (indep), 30x time
                                        → Slight edge if independent mutants matter
```

### Disappointing Case (Mutation expensive, not better):
```
Grammar fuzzer:              84% coverage, kills 2 mutants, 1x time
Coverage-guided greybox:     88% coverage, kills 4 mutants, 5x time
Mutation-guided greybox:     84% coverage, kills 3 mutants (indep), 50x time
                                        → Coverage-guided is Pareto optimal
```

---

## 📋 Checklist: Next Steps

### Immediate (This Week):
- [ ] Design mutation loading strategy (which mutants to use?)
- [ ] Implement Phase 1: mutation-guided fuzzer core
- [ ] Create independent mutant set (10-15 mutants not used for training)
- [ ] Run baseline mutation-guided test (500 trials)

### Short-term (Experiment 2-3):
- [ ] Extend TomlMutator v2 (Phase 2)
- [ ] Run Experiment 3: mutator variants
- [ ] Run Experiment 2: seed/trial scaling

### Medium-term (Full Suite):
- [ ] Implement Phase 3: coverage-aware weighting
- [ ] Run Experiment 4: main comparison
- [ ] Run Experiment 1: grammar scaling (optional, expensive)

### Analysis:
- [ ] Plot: coverage vs time for 3 strategies
- [ ] Plot: mutant kills vs time
- [ ] Bar chart: coverage by strategy
- [ ] Table: cost-benefit analysis
- [ ] Statistical significance tests (p-values)

---

## 🔑 Key Insights to Validate

1. **Is code coverage the right signal?** Coverage-guided fuzzing plateaus at 82-88%, but are those unmissed lines important for mutation killing?

2. **Does mutation guidance find different bugs?** The key test: on 10 independent mutants (not used for training), which strategy kills more?

3. **Is the cost worth it?** If mutation-guided costs 50x but kills 2x more bugs, is that a win? Depends on use case.

4. **Can we make it cheaper?** Could we:
   - Only run mutants whose code was exercised?
   - Cache mutant evaluation results?
   - Run mutations in parallel?
   - Use taint tracking to prune irrelevant mutants?

5. **Is input diversity important?** Does generating fewer, targeted mutations outperform generating many random ones?

