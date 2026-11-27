# 🎯 Your Research Roadmap: Mutation-Guided Fuzzing Study

## The Big Picture

You're investigating: **Can mutation-based fitness guidance outperform coverage-guided and grammar fuzzing?**

```
Current State (Week 1):
├─ Grammar Fuzzer: 84% coverage (baseline)
├─ Coverage-Guided Greybox: 82% coverage (improvement with custom mutations)
└─ TomlMutator: 5 specialized mutation operators (domain-specific)

Goal (Week 3-4):
├─ Mutation-Guided Fuzzer: Tracks mutant kills instead of coverage
├─ Comprehensive experiments: Test all hypotheses
└─ Research paper: Compare cost vs. benefit of mutation guidance
```

---

## 📚 Key Research Papers & Concepts

1. **"Guiding Greybox Fuzzing with Mutation Testing"** (ISSTA 2023)
   - Your inspiration: use mutant kills as fitness signal
   - Key insight: mutation score ≠ coverage, can find different bugs

2. **"Coverage-Guided Fuzzing"** (AFL, LibFuzzer)
   - Current practice: maximize code coverage
   - Limitation: plateaus, doesn't distinguish mutant detection ability

3. **"GrammarFuzzer"** (Fuzzingbook)
   - Generates valid inputs from grammar
   - Strongest: explores structure diversity
   - Weakness: no feedback loop

---

## 🗓️ Your 4-Week Timeline

### Week 1: Foundation (✓ Complete)
- [x] Convert TOML ABNF to Python grammar
- [x] Implement basic grammar fuzzer
- [x] Create TOML-specific mutator (TomlMutator v1)
- [x] Establish baseline metrics

**Current state**: 
```
run_fuzzing.py runs 3 strategies:
  1. Grammar (84% coverage)
  2. Coverage-guided (82% coverage)
  3. (Nothing yet - for mutation-guided)
```

---

### Week 2: Mutation-Guided Implementation (← YOU ARE HERE)
- [ ] Create 3-5 hand-crafted mutants of tomli parser
- [ ] Implement mutant loading & execution
- [ ] Build MutationGuidedFuzzer class
- [ ] Integrate into run_fuzzing.py
- [ ] Run baseline mutation-guided test (500 trials)

**Deliverable**: 
```
run_fuzzing.py reports 4 strategies:
  1. Grammar: 84% coverage, kills X mutants
  2. Coverage-guided: 82% coverage, kills X mutants
  3. Mutation-guided: Y% coverage, kills X mutants
  4. Combined: Z% coverage, kills X mutants
```

**Expected time**: 2-3 days if using hand-crafted mutants

---

### Week 3: Experiments (Hypothesis Testing)
Run controlled experiments to validate hypotheses:

**Experiment 1**: Grammar scaling (optional, expensive)
- Vary: 500 → 1000 → 5000 trials
- Measure: Does coverage increase? Plateau?

**Experiment 2**: Mutation-Guided vs Coverage-Guided (MAIN)
- Same: 500 trials, 5 seeds, TomlMutator
- Measure: Who kills more independent mutants?

**Experiment 3**: Mutator variants (Phase 2 mutations)
- Extend TomlMutator with 10+ operators
- Measure: Does richer mutation help?

**Deliverable**: Data matrix (CSV)
```
strategy     | coverage | mutants_killed | time_sec | validity
grammar_500  | 84.0     | 2              | 15       | 100.0
coverage_500 | 82.0     | 1              | 45       | 95.0
mutation_500 | 83.0     | 4              | 300      | 92.0
...
```

**Expected time**: 1 week (mostly computer time, not yours)

---

### Week 4: Analysis & Writeup
- [ ] Plot results (coverage vs time, kills vs strategy)
- [ ] Statistical significance tests
- [ ] Cost-benefit analysis
- [ ] Write technical report
- [ ] Create presentation slides

**Deliverable**: 
- 3-5 figures comparing strategies
- Table: metrics by strategy
- Conclusion: "Mutation-guided is [better/worse/trade-off] because..."

---

## 🎯 Critical Success Metrics

### Must Achieve:
1. **Mutation-guided fuzzer works** without crashing
2. **Runs all 4 strategies** in one script
3. **Independent mutant kills**: Test on mutants NOT used for training
4. **Statistical soundness**: 3+ runs per configuration, report averages

### Nice to Have:
5. Grammar scaling analysis (expensive, optional)
6. Phase 2 mutations (richer operators)
7. Coverage-aware weighting (Phase 3)
8. Performance optimization (parallel execution)

---

## 📊 Hypothesis Summary

| Hypothesis | Prediction | Test Method | Expected Outcome |
|-----------|-----------|------------|------------------|
| **H1**: Grammar plateaus with trials | Coverage stops improving after 2000 trials | Vary trials 500→5000 | 84% → 85% (plateau) |
| **H2**: Custom mutators matter more than trials | Mutator type > trial count | Compare TomlV1 vs V2 vs random | TomlV2 coverage +3-5% |
| **H3**: Mutation-guided kills more bugs (trade-off) | 50% of cost, same kills, OR full cost but 2x kills | Compare independent mutant kills | Mutation kills 5+ vs coverage kills 3 |
| **H4**: Diversity improves with mutations | Seed pool evolution helps | Coverage curve over time | Steep early, plateaus late |

---

## 🛠️ Next Steps (Priority Order)

### IMMEDIATE (Do First - 1 day):
1. **Read** PHASE1_IMPLEMENTATION.md completely
2. **Choose** hand-crafted vs mutmut approach
3. **Create** `tomli_mutants.py` with 3 simple mutants
   - Easiest: Flip one comparison operator
   - Easy: Skip one validation check
   - Medium: Remove one error path
4. **Test** mutants load and run individually

### SHORT-TERM (Do Next - 2 days):
5. **Implement** `evaluate_input_on_mutants()` function
6. **Build** `MutationGuidedFuzzer` class
7. **Integrate** into run_fuzzing.py (copy-paste from PHASE1_IMPLEMENTATION.md)
8. **Run** test with 50-100 trials to verify it works
9. **Debug** any import or execution errors

### MEDIUM-TERM (Do After - 3-5 days):
10. **Run** full mutation-guided experiment (500 trials)
11. **Collect** baseline results (all 4 strategies)
12. **Begin** Experiment 2 (mutant variants)
13. **Create** results CSV with all metrics

### LONGER-TERM (Optimization):
14. Implement Phase 3 mutations
15. Add coverage-aware weighting
16. Parallelize mutant evaluation
17. Write technical report

---

## 💡 Key Design Decisions You Need to Make

### Decision 1: Which Mutant Creation Approach?
- **Hand-crafted** (3-5 mutants): 
  - ✅ Fast to implement (2 hours)
  - ✅ Easy to understand what changed
  - ❌ May miss important mutation types
  - **Recommendation**: Start here

- **mutmut** (automated, 10-50+ mutants):
  - ✅ Comprehensive (all syntactic mutations)
  - ❌ Slower to implement (requires setup)
  - ❌ Harder to debug which mutant kills inputs
  - **Recommendation**: Do after hand-crafted works

### Decision 2: Independent Mutant Set?
- **Use same mutants for training & testing?**
  - ❌ No: Introduces bias (fuzzer overfits to these mutants)
  
- **Split: 5 for training, 10 for testing?**
  - ✅ Yes: Measure generalization
  - Shows if mutation-guided finds *different* bugs
  
**Recommendation**: Create 15 total mutants: 5 for training (passed to fuzzer), 10 held-out for final evaluation

### Decision 3: What counts as a "kill"?
- **Any divergence** (output differs):
  - Pro: Clear definition
  - Con: May catch unrelated changes
  
- **Specific divergence** (mutant output *wrong*, original output *correct*):
  - Pro: Only counts true bug detection
  - Con: Need oracle (ground truth)
  
**Recommendation**: Any divergence (simpler, sufficient)

---

## 📈 Expected Timeline & Effort

| Task | Time | Effort | Blocker? |
|------|------|--------|----------|
| Read PHASE1_IMPLEMENTATION.md | 30 min | Low | No |
| Create mutants (hand-crafted) | 2 hours | Medium | No |
| Implement MutationGuidedFuzzer | 2 hours | Medium | Needs mutants |
| Integrate + debug | 1 hour | Medium | Needs MG class |
| Run test (50 trials) | 5 min | Low | Needs integration |
| Run full (500 trials) | 10-30 min | Low | Test must work |
| **Total Phase 1-2** | **5.5 hours** | **Medium** | Go! |

---

## 🎓 Learning Opportunities

### What You'll Learn
1. **Mutation testing fundamentals**: How to create and detect mutant kills
2. **Fuzzing architecture**: Seed selection, feedback loops, fitness functions
3. **Experimental design**: Controlling variables, baseline comparisons
4. **Python advanced**: Dynamic module loading, state management, instrumentation
5. **Research methodology**: Hypothesis testing, metrics, statistical analysis

### What You'll Contribute
1. **Proof-of-concept**: Mutation-guided fuzzing implementation
2. **Benchmark data**: 4-way comparison (grammar vs coverage vs mutation vs combined)
3. **Practical insights**: When mutation guidance is worth the cost
4. **Reproducible experiments**: Well-designed, documented test suite

---

## ✅ Verification Checklist

Before running experiments, verify:

- [ ] Grammar fuzzer generates valid TOML (spot-check a few)
- [ ] Coverage-guided fuzzer increases coverage over baseline
- [ ] TomlMutator produces valid TOML (>90% validity)
- [ ] Mutants load without import errors
- [ ] Each mutant can parse at least one input
- [ ] Kill detection correctly identifies divergences
- [ ] MutationGuidedFuzzer completes without crashing
- [ ] Can compare all 4 strategies in one run

---

## 🤔 Research Questions to Explore

After completing Phase 1-2, you can explore:

1. **Cost-effectiveness**: Is mutation guidance worth 20-50x time cost?
2. **Generalization**: Do mutations trained on 5 mutants kill new 10 mutants?
3. **Input diversity**: Does mutation-guided explore different grammar regions?
4. **Mutant type**: Which mutant types are easiest to kill? Hardest?
5. **Scalability**: Does mutation guidance scale to larger programs?
6. **Hybrid approach**: Could we do 10% mutation-guided + 90% coverage-guided?

---

## 📞 Quick Reference

| File | Purpose | Status |
|------|---------|--------|
| EXPERIMENTAL_DESIGN.md | Full experimental framework | ✅ Ready |
| PHASE1_IMPLEMENTATION.md | Step-by-step implementation guide | ✅ Ready |
| run_fuzzing.py | Main fuzzing orchestrator | 🟡 Needs Phase 1 addition |
| toml_mutator.py | TOML-aware mutations | ✅ Ready (v1) |
| tomli_mutants.py | Mutant definitions | 🔴 To create |
| results.csv | Experiment results | 🔴 To generate |

---

## 🚀 You're Ready!

You have:
- ✅ Clear research question
- ✅ Hypothesis framework
- ✅ Experimental design
- ✅ Implementation guide
- ✅ Success criteria

**Next move**: Read PHASE1_IMPLEMENTATION.md, create mutants, start coding! 🎯

Questions? Use this roadmap to stay focused, and refer back to EXPERIMENTAL_DESIGN.md for detailed metrics definitions.

