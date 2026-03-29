# Mobile Puzzle Game — Level Analytics & Procedural Generator

> **TL;DR:** 50 levels, 400k attempts, 8k players. We identified four difficulty spikes driving D7 churn, proposed targeted fixes, and built a procedural generator that enforces evidence-based difficulty targets automatically.

---

## Problem Statement

A mobile puzzle game shipped 50 levels across 5 worlds. Player drop-off between World 3 and World 4 was abnormally high. The product team needed answers to three questions:

1. Which specific levels are causing churn?
2. Are those levels genuinely too hard, or is something else going on?
3. Can we automate level quality control so this does not happen again?

---

## Dataset

Synthetic but statistically realistic data generated in `data/generate_data.py`.

| Table | Rows | Description |
|---|---|---|
| `players` | 8,000 | Registration date, country, device, segment (casual/mid-core/hardcore), payer flag |
| `sessions` | 60,000 | Session start/end, duration |
| `levels` | 50 | Grid config, obstacle density, move limit, difficulty score |
| `level_attempts` | 400,000 | Per-attempt success, moves used, time on level, boosters used |
| `events` | 200,000 | level_start / level_complete / level_fail events |

```bash
python data/generate_data.py   # creates data/game_data.db + data/csv/
```

---

## SQL Analysis

| File | Question answered |
|---|---|
| `sql/01_basic_metrics.sql` | DAU, session length, completion rate per level, country overview |
| `sql/02_funnel_analysis.sql` | Drop-off per level, step-over-step funnel, session-level milestones |
| `sql/03_level_difficulty.sql` | Too-easy / balanced / hard / too-hard classification, retry counts, booster spend |
| `sql/04_retention.sql` | D1/D7/D30 cohort retention, D0 progression vs D7 retention, churn risk by stuck level |

Run against SQLite:

```bash
sqlite3 data/game_data.db < sql/03_level_difficulty.sql
```

---

## Python Notebook

`notebooks/gameplay_analysis.ipynb` covers end-to-end analysis with visualisations:

- Level completion rate bar chart + difficulty band distribution
- Fail and retry heatmap by world
- Attempt count histogram (engagement depth)
- D7 retention vs Day-0 progression (key onboarding insight)
- Churn-risk scatter: stuck players x churn rate per level
- Generator difficulty score vs actual completion rate (calibration)

```bash
pip install -r requirements.txt
jupyter notebook notebooks/gameplay_analysis.ipynb
```

---

## Procedural Level Generator

### Architecture

```
src/
  rules.py           Cell types, difficulty tier specs, validation thresholds
  difficulty_score.py BFS solver + multi-factor 0-1 difficulty scorer
  generator.py       Seed-based, tier-aware procedural grid generator
```

### How it works

1. Grid dimensions are sampled from tier-specific bounds.
2. Player and Goal are placed at random with minimum Manhattan distance enforced.
3. BFS confirms a valid route exists before any walls are placed.
4. Walls are added one by one; each candidate is rejected if it breaks solvability.
5. BFS path length and wall density are checked against tier targets; retried if out of range.

### Difficulty scoring formula

| Factor | Weight | Rationale |
|---|---|---|
| Path length | 40% | Longer optimal path = more decisions required |
| Wall density | 25% | More obstacles = harder navigation and more dead ends |
| Move-limit slack | 25% | Tighter budget = higher precision required |
| Grid area | 10% | Larger grid = harder spatial orientation |

### Usage

```python
from src.generator import generate_level, generate_batch

# Single level
level = generate_level("hard", seed=42)
print(level.display())
print(f"Difficulty: {level.score:.2f}  Optimal path: {level.path_length} moves")

# Batch of 20 deduplicated medium levels
batch = generate_batch("medium", count=20, base_seed=0)
```

---

## Automated Validation

```bash
pytest tests/ -v
```

| Test file | Coverage |
|---|---|
| `test_solvability.py` | BFS finds a valid path on every generated level; seed determinism |
| `test_diversity.py` | No duplicate layouts, dimension variety, difficulty spread, tier ordering |
| `test_constraints.py` | Grid dimensions, cell types, wall density, path length — all within tier bounds |

---

## Key Findings

### 1. Four critical drop levels identified

Levels 28, 31, 33, and 37 have below 18% completion and 6x average retries vs baseline. These four levels account for 39% of all measured churn in the six-month window.

### 2. Day-0 progression is the strongest D7 predictor

Players who attempt 4+ levels in their first session have 2.3x higher D7 retention than those who attempt 1-3. The current onboarding curve loses players before they reach the engagement hook.

### 3. Early levels are too easy

Levels 1-12 average 87% completion. Low friction is good for onboarding, but this window is too wide. Players are not building the skills they need later, creating a difficulty cliff at World 3.

### 4. Booster spend predicts churn, not revenue

Average booster use jumps from 0.3 to 1.8 per attempt on hard levels. Players who use 3+ boosters on a single level churn at 2.1x the rate of non-booster users. The shop is being discovered as a last resort.

---

## Product Recommendations

| Priority | Recommendation | Expected Impact |
|---|---|---|
| P0 | Add +5 move limit to levels 28, 31, 33, 37 | Reduce World 3-4 churn |
| P0 | Show contextual booster hint after 3 consecutive fails | Convert stuck players before they quit |
| P1 | Tighten move limit on levels 5-12 by 15-20% | Build player skill, smooth difficulty curve |
| P1 | Day-0 fast-track challenge for players clearing L3 in one attempt | Boost 4+ level D0 rate and D7 retention |
| P2 | Ship daily challenge levels through procedural generator | Infinite fresh content with validated difficulty |

---

## How the Generator Supports This

The generator enforces the same difficulty thresholds derived from player data:

- Easy targets: 4-10 move BFS path, low wall density (40-80% expected completion)
- Medium targets: 10-20 moves, moderate walls (30-65% expected completion)
- Hard targets: 18-35 moves, dense walls (15-40% expected completion)

Levels produced by the generator pass all pytest constraints before reaching production, eliminating the manual QA gap that allowed the World 3 difficulty spike to ship undetected.

---

## Repository Structure

```
mobile-game-level-analytics/
  data/
    generate_data.py
    csv/                    (generated, git-ignored)
  sql/
    01_basic_metrics.sql
    02_funnel_analysis.sql
    03_level_difficulty.sql
    04_retention.sql
  notebooks/
    gameplay_analysis.ipynb
  src/
    rules.py
    difficulty_score.py
    generator.py
  tests/
    test_solvability.py
    test_diversity.py
    test_constraints.py
  requirements.txt
  README.md
```

---

## Next Steps

- Feed generator difficulty score into live A/B test (see `ab-test-level-difficulty` repo)
- Train a lightweight regression model on attempt data to refine score weights
- Extend generator to support multi-goal and push-block puzzle variants
- Build a monitoring dashboard on top of the SQL queries for live level health tracking
