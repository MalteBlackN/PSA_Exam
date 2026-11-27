# 🚀 Quick Reference Cheat Sheet

## Your Research in 30 Seconds

**Question**: Does mutation feedback (tracking mutant kills) beat coverage feedback for fuzzing?

**Setup**: 3 fuzzing strategies + 1 new mutation-guided strategy
- Grammar fuzzer (generates TOML from grammar)
- Coverage-guided (mutates seeds, keeps high coverage)
- Mutation-guided (mutates seeds, keeps mutant-killing inputs)
- Combined (best of all three)

**Payoff**: If mutation-guided kills more independent mutants, it's a win despite being slower.

---

## 🎯 Your 4 Main Hypotheses

### H1: Grammar Hits Ceiling
```
Trials: 500 → 5000
Coverage: 84% → 85% (plateaus)
Insight: No feedback loop = no learning
```

### H2: Custom Mutations >> Trial Count
```
Random chars: 60%
TomlMutator v1: 82%
TomlMutator v2: 88%
Insight: Mutator quality > brute force
```

### H3: Mutation-Guided Finds Different Bugs
```
Training mutants: Mutation-guided kills 4, Coverage kills 3
Independent mutants: Mutation-guided kills 5, Coverage kills 2
Insight: Better generalization to unseen bugs
```

### H4: Coverage Plateau = Exploration Done
```
Trials: 1 → 50 → 100 → 500
Coverage: 40% → 70% → 78% → 82% (diminishing returns)
Input diversity: Drops proportionally (less new paths)
```

---

## 📊 Metric Cheat Sheet

| Metric | Measures | Good | Bad |
|--------|----------|------|-----|
| **Line Coverage** | % of parser executed | 90% | 50% |
| **Mutant Kills** | Bugs found | 10+ | <2 |
| **Input Validity** | % syntactically correct | 95% | 10% |
| **Time/Trial** | Speed | <1s | 10s |
| **Coverage/Time** | Efficiency | 1% per second | 0.1% per second |

**Key**: Mutation-guided will be SLOW but (hopefully) find MORE BUGS

---

## 🧪 Experiment Quick Reference

### Experiment 1: Grammar Scaling (Optional, expensive)
```
VARY: Trial count (500 → 1000 → 5000)
FIX: Grammar, Seeds, Mutator
MEASURE: Coverage (expect plateau)
```

### Experiment 2: Mutation-Guided Baseline (DO THIS FIRST)
```
FIX: 500 trials, 5 seeds, TomlMutator v1
NEW: Add MutationGuidedFuzzer class
MEASURE: Coverage & mutant kills
OUTPUT: 4-way comparison table
```

### Experiment 3: Mutator Variants
```
VARY: Mutator (v1 → v2 → v3)
FIX: 500 trials, 5 seeds
MEASURE: Coverage, validity, kills
EXPECT: Richer mutations = higher coverage
```

### Experiment 4: Generalization (The Main One)
```
SPLIT: 5 training mutants (for guidance), 10 test mutants (independent)
RUN: All 3 strategies
MEASURE: Kills on training vs test
KEY: Does mutation-guided win on independent mutants?
```

---

## 🛠️ Implementation Checklist (Week 2)

- [ ] Read PHASE1_IMPLEMENTATION.md
- [ ] Create tomli_mutants.py (3 simple hand-crafted mutants)
  - Mutant 1: Skip one validation
  - Mutant 2: Flip one comparison
  - Mutant 3: Remove one error check
- [ ] Implement evaluate_input_on_mutants() function
- [ ] Implement MutationGuidedFuzzer class
- [ ] Add to run_fuzzing.py (copy from guide)
- [ ] Test with 50 trials (should work in <1 min)
- [ ] Run full 500 trials (should take 10-30 min)
- [ ] Collect results

---

## 📈 Expected Baseline Results (Week 2)

```
                Grammar  Coverage  Mutation  Combined
Coverage        84%      82%       80%       89%
Mutant Kills    2        1         3-5       3
Time (sec)      15       45        300       50
Input Count     500      500       ~400      500

KEY: Does Mutation kill more than Coverage? (Expected: YES)
```

---

## 🔧 Troubleshooting (Most Common Issues)

| Problem | Solution |
|---------|----------|
| "Mutant import error" | Add `sys.path` manipulation in tomli_mutants.py |
| "No inputs kill mutants" | Mutants not being triggered; try simpler mutants first |
| "Too slow" | EXPECTED! Mutation-guided is 20-50x slower. Run with 50 trials to test. |
| "Same coverage as grammar" | Coverage != kills; focus on independent mutant kills (Exp 4) |
| "Mutant produces same output every time" | That mutant might not reach tested code paths. Try different seeds. |

---

## 📁 File Structure After Phase 1

```
PSA_Exam/
├─ run_fuzzing.py              (main script, 4 strategies now)
├─ toml_mutator.py             (5 mutation operators) ✓
├─ tomli_mutants.py            (3-5 hand-crafted mutants) ← NEW
├─ sut/tomli/                  (system under test)
├─ fuzzing_outputs/            (results go here)
├─ EXPERIMENTAL_DESIGN.md      (all hypotheses & tests)
├─ PHASE1_IMPLEMENTATION.md    (step-by-step guide)
├─ RESEARCH_ROADMAP.md         (4-week timeline)
├─ PROJECT_OVERVIEW.md         (visual guides)
└─ CHEAT_SHEET.md             (this file)
```

---

## 🎓 Key Concepts Explained Simply

### Code Coverage (Why it's used)
"Which lines of code did we execute?"
- Metric: % of lines reached
- Good for: Finding obviously untested code
- Bad for: Distinguishing bug-finding ability

### Mutant Testing (Why it's better)
"Did we actually find bugs?"
- Metric: % of intentional bugs caught
- Good for: Measuring real bug-finding power
- Bad for: Expensive to run all mutants

### Mutation-Guided Fuzzing (Your Innovation)
"Use mutant kills as a feedback signal"
- Metric: Maximize mutants caught
- Good for: Finding subtle bugs
- Bad for: Slow (need to run all mutants each trial)

---

## 🎯 Success Indicators

### After Phase 1 (Week 2):
- ✅ MutationGuidedFuzzer runs without errors
- ✅ Produces all 4 strategies in one run
- ✅ Reports coverage & mutant kills
- ✅ Can compare results side-by-side

### After Phase 2 (Week 3):
- ✅ Hypothesis H2 validated (mutator quality matters)
- ✅ Hypothesis H4 validated (diminishing returns)
- ✅ Results collected in CSV
- ✅ Plots generated

### After Phase 3 (Week 4):
- ✅ Hypothesis H1 tested (grammar plateau)
- ✅ Hypothesis H3 tested (generalization)
- ✅ Statistical significance calculated
- ✅ Report written

---

## 🚀 Today's Action Items

**Pick ONE:**

1. **I want to understand the experiments better**
   → Read EXPERIMENTAL_DESIGN.md (20 min)

2. **I'm ready to code**
   → Read PHASE1_IMPLEMENTATION.md (10 min), then start typing

3. **I want the big picture**
   → Read PROJECT_OVERVIEW.md (15 min)

4. **I want a step-by-step timeline**
   → Read RESEARCH_ROADMAP.md (10 min)

---

## 💡 Remember

- **Mutation-guided will be SLOW** but potentially find MORE BUGS
- **Hand-crafted mutants first** (then mutmut if needed)
- **Independent mutants are key** (measure generalization)
- **Document as you go** (write down what each mutant does)
- **Test early, test often** (50 trial test before 500 trial run)

---

## 🏁 You Are Ready!

You have:
- ✅ Clear research question
- ✅ 4 detailed hypotheses
- ✅ Full experiment design
- ✅ Step-by-step implementation guide
- ✅ 4-week timeline
- ✅ Success metrics

**Next step**: Pick your starting file from the action items above, and let's make this research happen! 🚀

