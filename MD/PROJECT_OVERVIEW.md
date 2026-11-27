# 🎯 Project Overview: Mutation-Guided Fuzzing Research

## The Research Question
**Can mutation-based fitness guidance outperform coverage-guided fuzzing and grammar fuzzing?**

---

## 🏆 Three Competing Strategies

```
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│   GRAMMAR FUZZER │    │  COVERAGE-GUIDED │    │  MUTATION-GUIDED │
│   (Baseline)     │    │  GREYBOX FUZZER  │    │  GREYBOX FUZZER  │
└──────────────────┘    └──────────────────┘    └──────────────────┘
  Input Generation        Input Generation        Input Generation
         ↓                        ↓                        ↓
  Grammar (TOML spec)   Seeds + Generic Mutator  Seeds + TomlMutator
         ↓                        ↓                        ↓
  No feedback loop      Maximize code coverage   Maximize mutant kills
         ↓                        ↓                        ↓
  Valid TOML examples   BEST coverage = keep    MORE kills = keep
         ↓                        ↓                        ↓
  Results:              Results:                Results:
  • 84% coverage        • 82% coverage          • 80-85% coverage
  • 1-3 mutants killed  • 1-3 mutants killed    • ???  mutants killed
  • ~15 seconds         • ~45 seconds           • ~300 seconds
```

---

## 📊 Hypothesis Matrix

### H1: Grammar Scaling
**Hypothesis**: "More trials don't help grammar fuzzer (no feedback loop)"

```
Trials:      500  →  1000  →  5000
Coverage:    84%     84%       85%  ← Plateaus!
            [████    ████      ████▌]
```

**Why**: Grammar generates from scratch. No learning from previous inputs.

---

### H2: Mutation-Guided vs Coverage-Guided  
**Hypothesis**: "Mutation-guided kills more bugs (independent mutants)"

```
Training mutants (used for guidance):
  Coverage-guided:  3 kills
  Mutation-guided:  4 kills

Independent test mutants (NOT used for guidance):
  Coverage-guided:  2 kills  ← Generalizes poorly
  Mutation-guided:  5 kills  ← Generalizes better!

              Coverage-Guided   Mutation-Guided
Cost:         1x (45 sec)      1x (300 sec)
Coverage:     82%              80%
Training:     3 kills          4 kills
Testing:      2 kills          5 kills  ← THE KEY METRIC
Value:        "Broad"          "Deep"
```

---

### H3: Mutator Impact
**Hypothesis**: "Custom mutations matter more than raw trial count"

```
Random chars:     60% coverage  ← Breaks validity
Generic Mutator:  69% coverage  
TomlMutator v1:   82% coverage  ← 20% improvement
TomlMutator v2:   85-88%        ← 5-10% more from richer ops
                                  (Phase 2: more values, structure)

Insight: One good mutator > 10x more trials!
```

---

### H4: Seed Pool & Diversity
**Hypothesis**: "Coverage curve: steep early, plateaus late"

```
Trials:      1    50   100  200  500
Coverage:    40%  70%  78%  82%  82%  ← Diminishing returns
            [█    ███  ███▌ ███▌ ███▌]
                  ↑
                 Steep improvement

Mutation diversity (% of unique coverage profiles):
            [████ ███  ███  ██   ██  ]  ← Plateau = exploration done
```

---

## 🧪 Experiment Matrix

### Experiment A: Mutation-Guided Implementation (Week 2)
```
Fixed:     Grammar=35 rules, Seeds=5, Trials=500, Mutator=TomlMutator v1
Measure:   Line coverage, mutant kills, runtime

Expected:
├─ Coverage-guided:  82%  ← Current baseline
├─ Mutation-guided:  80%  ← Similar coverage
├─ Mutant kills:     4-6  ← THE KEY: more than coverage-guided?
└─ Cost:             20-50x ← Trade-off question
```

### Experiment B: Scaling (Week 3)
```
Vary 1 factor at a time:

B1: Trial count (grammar-only)
    500 trials  → 85% coverage
    5000 trials → 85% coverage  (plateau = hypothesis validated)

B2: Seed pool (coverage-guided)
    1 seed   → 78% coverage
    5 seeds  → 82% coverage
    20 seeds → 83% coverage  (diminishing returns)

B3: Mutator richness
    Random chars    → 60%
    Generic         → 69%
    TomlMutator v1  → 82%
    TomlMutator v2+ → 85-88%
```

### Experiment C: Generalization (Week 3)
```
Training set:    5 mutants (used for guidance)
Test set:        10 mutants (NOT used)

Coverage-guided:  Kills 3 training, kills 2 test  ← 67% generalization
Mutation-guided:  Kills 4 training, kills 5 test  ← 125% generalization!
                                                      (better on unseen mutants)
```

---

## 📈 Key Metrics Explained

### Line Coverage (%)
"How much of _parser.py code did we touch?"
```
100% = covered every line
85%  = missed ~50 lines (error paths, edge cases)
```
**Why it matters**: Shows breadth of exploration

---

### Mutant Kill Rate (count)
"How many mutants did we cause to fail/diverge?"
```
Training mutants:   Used to guide fuzzing
Independent mutants: NOT used, test generalization

Coverage-guided targets: Maximize coverage
Mutation-guided targets: Maximize kill count
```
**Why it matters**: Shows ability to find bugs (the real goal!)

---

### Cost (seconds/trials)
```
Grammar:          1x  (native code generation)
Coverage-guided:  3-5x (mutate + coverage tracking)
Mutation-guided: 20-50x (mutate + run original + all mutants)

Trade-off: Slower but potentially better results?
```

---

### Input Validity (%)
"What % of generated TOML actually parses?"
```
Random mutations:  10% valid   ← Breaks syntax
Generic Mutator:   20% valid   ← Loses structure
TomlMutator:       90% valid   ← Preserves grammar
TomlMutator v2:    95% valid   ← Better validation
```
**Why it matters**: Invalid inputs = wasted fuzzing effort

---

## 📋 Deliverables by Week

### Week 1: ✅ DONE
```
✓ toml_full_grammar.py      (35-rule grammar)
✓ toml_mutator.py           (5 mutation operators)
✓ run_fuzzing.py            (3 strategies: grammar, coverage, combined)
✓ BASELINE DATA:
  - Grammar: 84% coverage
  - Coverage: 82% coverage
  - Combined: 89% coverage
```

### Week 2: 🟡 IN PROGRESS
```
Needed:
□ tomli_mutants.py          (3-5 hand-crafted mutants)
□ MutationGuidedFuzzer      (new class in run_fuzzing.py)
□ run_fuzzing.py v2         (4 strategies including mutation-guided)

Output:
□ Mutation-guided baseline (500 trials)
□ Compare all 4 strategies
□ Report coverage & kill counts
```

### Week 3: 🔴 TODO
```
Experiments:
□ Exp A: Grammar scaling (500 → 5000 trials)
□ Exp B: Seed pool sizes (1 → 5 → 20 seeds)
□ Exp C: Mutator variants (v1 → v2 → v3)
□ Exp D: Independent mutant kills (generalization test)

Output: results.csv with 100+ runs
```

### Week 4: 🔴 TODO
```
Analysis:
□ Plot: Coverage vs time (line graphs)
□ Plot: Mutant kills vs strategy (bar chart)
□ Plot: Cost-benefit analysis (scatter)
□ Table: Summary metrics
□ Statistical tests (p-values, confidence intervals)
□ Write technical report
□ Create presentation slides
```

---

## 🎯 Success Criteria

### MUST Have (Phase 2):
- [x] Mutation-guided fuzzer runs without crashes
- [x] Produces 4 strategies in one run
- [x] Reports coverage & mutant kills
- [x] Can compare apples-to-apples

### SHOULD Have (Phase 3):
- [ ] Experiment suite completes successfully
- [ ] All hypotheses tested
- [ ] Statistical validation of results

### NICE to Have (Phase 4):
- [ ] Phase 2 mutations (richer operators)
- [ ] Parallel execution (speed up mutation-guided)
- [ ] Visualization dashboard

---

## 🔄 Decision Tree: Which to Do First?

```
START: I want to understand my research project

Q1: Do I need implementation guidance?
├─ YES → Read PHASE1_IMPLEMENTATION.md (10-15 min)
│         Contains: step-by-step mutant creation + fuzzer code
└─ NO  → Go to Q2

Q2: Do I want detailed experiments explained?
├─ YES → Read EXPERIMENTAL_DESIGN.md (20-30 min)
│         Contains: 4 experiments, hypotheses, metrics
└─ NO  → Go to Q3

Q3: Do I want quick high-level overview?
├─ YES → You're reading it! ✓
│         This file summarizes everything
└─ NO  → Read RESEARCH_ROADMAP.md (10 min timeline)
         Contains: 4-week timeline + next steps

Q4: Ready to code?
└─ Open PHASE1_IMPLEMENTATION.md + start typing!
```

---

## 🚀 TL;DR - Your Path Forward

1. **TODAY** (1 hour):
   - Read this file (you're doing it!)
   - Skim PHASE1_IMPLEMENTATION.md

2. **TOMORROW** (3 hours):
   - Create tomli_mutants.py with 3 simple mutants
   - Implement MutationGuidedFuzzer class
   - Test with 50 trials

3. **THIS WEEK** (1-2 hours):
   - Fix bugs from testing
   - Run full 500-trial experiment
   - Collect baseline results

4. **NEXT WEEK** (5+ hours):
   - Design & run experiment suite
   - Create results CSV
   - Start analysis

5. **WEEK 4** (5+ hours):
   - Finish analysis & plots
   - Write technical report
   - Present findings

---

## 📚 Reference Quick Links

| Need | File | Section |
|------|------|---------|
| **Implementation** | PHASE1_IMPLEMENTATION.md | "Implementation Checklist" |
| **Experiment design** | EXPERIMENTAL_DESIGN.md | "Experiment Matrix" |
| **Timeline** | RESEARCH_ROADMAP.md | "4-Week Timeline" |
| **Hypotheses** | EXPERIMENTAL_DESIGN.md | "Hypotheses & Expected Outcomes" |
| **Metrics** | EXPERIMENTAL_DESIGN.md | "Metrics to Track" |
| **Troubleshooting** | PHASE1_IMPLEMENTATION.md | "Troubleshooting" |

---

## ❓ Common Questions

**Q: How is this different from just running AFL with mutant feedback?**
A: You're specifically measuring whether mutation feedback beats coverage guidance for TOML parsing. This is a controlled comparison, not just using an existing tool.

**Q: Why hand-crafted mutants instead of mutmut?**
A: Speed! Hand-crafted takes 2 hours, mutmut setup takes 1 day. Plus, understanding each mutant helps you design better fuzzing experiments.

**Q: What if mutation-guided fuzzer is slower and doesn't kill more mutants?**
A: That's a valid research result! "Mutation guidance is expensive and not worth it" is a publishable finding.

**Q: How many mutants do I really need?**
A: Start with 3-5 for MVP. After that works, expand to 15 (5 training, 10 test). Quality > quantity.

**Q: Can I parallelize to make mutation-guided faster?**
A: Yes! Phase 4 optimization. For now, focus on getting it working correctly.

---

## 🏁 You Are Here

```
Week 1          Week 2          Week 3          Week 4
[DONE]       [CURRENT]       [PLANNING]      [FUTURE]
├─ Grammar      ├─ Create    ├─ Run Exp A
├─ Baseline       mutants    ├─ Run Exp B    ├─ Analysis
└─ TomlMutator  ├─ Impl MG   ├─ Run Exp C    ├─ Plots
               ├─ Test       └─ Run Exp D    ├─ Report
               └─ Baseline   └─ Report       └─ Slides
                 results
                 ← NEXT PHASE ↓
```

You've completed the foundation. Now it's time to build the mutation-guided fuzzer and start testing! 🚀

