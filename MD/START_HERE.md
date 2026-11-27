# 🎯 START HERE: Your Mutation-Guided Fuzzing Research Project

## ⚡ 60-Second Version

**Question**: Does tracking mutant kills (instead of code coverage) lead to better bug detection?

**Your Goal**: Build a mutation-guided fuzzer and compare it against:
- Grammar fuzzer (generates TOML from scratch)
- Coverage-guided fuzzer (mutates seeds, maximizes coverage)

**Timeline**: 4 weeks

**Next Step**: Pick your starting point below ↓

---

## 🛣️ Choose Your Path

### Path A: "I want to understand the research"
**Time**: 15-30 minutes
1. Read [CHEAT_SHEET.md](CHEAT_SHEET.md) (5 min) - Quick facts
2. Read [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) (15 min) - Visual guides
3. Read [RESEARCH_SUMMARY.txt](RESEARCH_SUMMARY.txt) (10 min) - Complete overview

**Outcome**: You understand the research question, hypotheses, and experiments

---

### Path B: "I'm ready to code"
**Time**: 3-5 hours total (spread over 2-3 days)
1. Read [PHASE1_IMPLEMENTATION.md](PHASE1_IMPLEMENTATION.md) (10 min)
2. Create `tomli_mutants.py` with 3 mutants (2 hours)
3. Add `MutationGuidedFuzzer` class to `run_fuzzing.py` (1-2 hours)
4. Test with 50 trials to verify it works (5 min)
5. Run full 500 trials and collect results (20-30 min)

**Outcome**: Working mutation-guided fuzzer + baseline comparison

---

### Path C: "I want the complete picture"
**Time**: 45 minutes
1. Read [RESEARCH_SUMMARY.txt](RESEARCH_SUMMARY.txt) (10 min) - Overview
2. Read [EXPERIMENTAL_DESIGN.md](EXPERIMENTAL_DESIGN.md) (20 min) - Hypotheses & metrics
3. Read [RESEARCH_ROADMAP.md](RESEARCH_ROADMAP.md) (10 min) - 4-week timeline
4. Skim [PHASE1_IMPLEMENTATION.md](PHASE1_IMPLEMENTATION.md) (5 min)

**Outcome**: Deep understanding of research question + implementation plan

---

## 📚 All Documentation Files

| File | Purpose | Read Time | Use When |
|------|---------|-----------|----------|
| **CHEAT_SHEET.md** | Quick facts & reference | 5 min | Need quick reminder |
| **PROJECT_OVERVIEW.md** | Visual guides & decision trees | 15 min | Want big picture |
| **RESEARCH_SUMMARY.txt** | Complete project structure | 10 min | Need full context |
| **EXPERIMENTAL_DESIGN.md** | Hypotheses, metrics, experiments | 20-30 min | Planning experiments |
| **PHASE1_IMPLEMENTATION.md** | Step-by-step coding guide | 15-20 min | Ready to implement |
| **RESEARCH_ROADMAP.md** | 4-week timeline & next steps | 10 min | Need timeline |

---

## 🎯 Your Research Question (The Core)

**"Can mutation-based fitness guidance outperform coverage-guided fuzzing?"**

In plain English:
- Currently, fuzzing strategies use **code coverage** as feedback
  - "Which lines did I execute?" → Keep inputs that hit new lines
- Your idea: Use **mutant kills** as feedback instead
  - "Which bugs did I find?" → Keep inputs that expose bugs
- Question: Which signal (coverage vs mutant kills) leads to better bug detection?

---

## 🧪 The Three Competing Strategies

```
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│   GRAMMAR FUZZER │    │  COVERAGE-GUIDED │    │  MUTATION-GUIDED │
│   (Baseline)     │    │  GREYBOX FUZZER  │    │  GREYBOX FUZZER  │
├──────────────────┤    ├──────────────────┤    ├──────────────────┤
│ Generate TOML    │    │ Mutate seeds     │    │ Mutate seeds     │
│ from grammar     │    │ Keep high cov.   │    │ Keep mutant kills│
│ No feedback      │    │ Feedback: lines  │    │ Feedback: kills  │
├──────────────────┤    ├──────────────────┤    ├──────────────────┤
│ 84% coverage     │    │ 82% coverage     │    │ 80-85% coverage  │
│ 1-3 kills        │    │ 1-3 kills        │    │ 4-6+ kills?      │
│ 1x time          │    │ 5x time          │    │ 50x time         │
└──────────────────┘    └──────────────────┘    └──────────────────┘
      (Works)              (Better coverage)      (Better bugs?)
```

**Key question**: Does mutation-guided kill MORE independent mutants (better generalization)?

---

## 📊 Your 4 Main Hypotheses

| # | Hypothesis | Expected Result | Why It Matters |
|---|-----------|-----------------|----------------|
| **H1** | Grammar plateaus with more trials | 500→5000 trials: 84%→85% | No feedback = no learning |
| **H2** | Custom mutations >> raw trials | TomlMutator: 20% better than random | Quality > quantity |
| **H3** | Mutation finds different bugs | Kills 5 independent vs coverage kills 2 | Real bug detection |
| **H4** | Coverage plateau = exploration done | Diversity & coverage plateau together | Input space exhausted |

---

## 🗓️ Your 4-Week Timeline

| Week | What | Effort | Status |
|------|------|--------|--------|
| **Week 1** | Grammar, baseline metrics, TomlMutator | Done | ✅ |
| **Week 2** | Mutation-guided implementation, baseline | 5-6 hours | 🟡 NOW |
| **Week 3** | Run all experiments, collect data | 10+ hours | 🔴 NEXT |
| **Week 4** | Analysis, plots, report writing | 5-10 hours | 🔴 AFTER |

---

## ✅ Week 2 Deliverables (What You Need to Do)

By end of this week, you should have:

- [ ] `tomli_mutants.py` - File with 3-5 hand-crafted mutants
- [ ] `MutationGuidedFuzzer` class - Added to `run_fuzzing.py`
- [ ] Baseline results - All 4 strategies compared (table)
- [ ] Evidence - Shows mutation-guided runs & produces mutant kills

**Example output**:
```
                Grammar  Coverage  Mutation  Combined
Coverage        84%      82%       81%       89%
Mutant Kills    2        1         3-5       3
Time (sec)      15       45        300       50
```

---

## 🚀 Your Immediate Next Steps

### TODAY (30 minutes):
1. Read this file (you're doing it!)
2. Pick a path above (A, B, or C)
3. Start reading the first document in your path

### TOMORROW (2-3 hours):
1. Create `tomli_mutants.py` with 3 simple mutants
   - Easiest: Flip one comparison operator (5 lines)
   - Easy: Skip one validation check (10 lines)  
   - Medium: Remove one error path (15 lines)
2. Test mutants load individually

### THIS WEEK (3-4 hours):
1. Implement `MutationGuidedFuzzer` class
2. Integrate into `run_fuzzing.py`
3. Run 50-trial test to verify
4. Run 500-trial full test
5. Collect results

---

## 💡 Key Insight: Why This Matters

**Current Practice**: Fuzzing uses code coverage as feedback
- Measure: "Did we hit a new line?"
- Result: Finds obvious bugs in uncovered code

**Your Innovation**: Use mutation testing as feedback
- Measure: "Did we kill a mutant (find a bug)?"
- Result: Might find subtle bugs that coverage misses

**The Payoff**: If true, mutation-guided fuzzing is a new research direction!

---

## ⚠️ What to Expect

### Mutation-Guided Will Be SLOW
- Grammar fuzzer: 15 seconds for 500 trials
- Mutation-guided: 300-900 seconds (20-50x slower)
- Why: Must run each input on original + all mutants

### But Hopefully Worth It
- If mutation-guided kills 2x more independent mutants
- Then speed trade-off is worth it for bug-finding research

### Realistic Outcomes
- Best case: Mutation-guided finds more bugs ✅
- Realistic: Similar bugs but slower (trade-off analysis) ⚠️
- Worst case: Coverage already optimal (valid negative result) 🔴

**All outcomes are publishable research!**

---

## 🎓 What You'll Learn

1. **Mutation testing fundamentals** - How to create/detect mutants
2. **Fuzzing architecture** - Feedback loops, fitness functions
3. **Experimental design** - Controlled comparisons, baselines
4. **Python advanced** - Dynamic imports, state management
5. **Research methodology** - Hypothesis testing, statistical validation

---

## 📞 Quick Reference

**Lost? Use this:**
- "I need quick facts" → CHEAT_SHEET.md
- "I need visuals" → PROJECT_OVERVIEW.md  
- "I need to code" → PHASE1_IMPLEMENTATION.md
- "I need timeline" → RESEARCH_ROADMAP.md
- "I need everything" → RESEARCH_SUMMARY.txt

**All files are in the same directory (PSA_Exam/)**

---

## 🏁 You're Ready!

You have:
- ✅ Clear research question
- ✅ Working baselines (grammar + coverage fuzzer)
- ✅ Detailed implementation guide
- ✅ Full experimental framework
- ✅ 4-week timeline

**All you need to do**: Pick a path above and start! 🚀

---

## Questions?

Refer to the appropriate documentation:
- **What do I do?** → RESEARCH_ROADMAP.md
- **How do I code it?** → PHASE1_IMPLEMENTATION.md
- **Why are we doing this?** → EXPERIMENTAL_DESIGN.md
- **Quick reminder?** → CHEAT_SHEET.md

You've got this! 💪
