"""
test_diversity.py — Verify that generated batches are sufficiently varied.

A monotonous level set is bad UX. We check:
  1. No two levels in a batch share an identical fingerprint.
  2. Grid dimensions vary within a batch (not all the same size).
  3. Difficulty scores span a meaningful range within a tier.
  4. Wall counts differ across levels (layout variety).
  5. Solution lengths are distributed, not all bunched at one value.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import statistics
import pytest
from src.generator import generate_batch, generate_level


BATCH_SIZE = 20


# ---------------------------------------------------------------------------
# 1. No duplicate fingerprints when deduplicate=True
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["easy", "medium", "hard"])
def test_no_duplicate_fingerprints(tier):
    levels = generate_batch(tier, count=BATCH_SIZE, base_seed=0, deduplicate=True)
    fps = [lv.fingerprint() for lv in levels]
    assert len(fps) == len(set(fps)), f"{tier}: duplicate levels detected in batch"


# ---------------------------------------------------------------------------
# 2. Grid dimension variety (not all identical dimensions)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["easy", "medium", "hard"])
def test_grid_dimension_variety(tier):
    levels = generate_batch(tier, count=BATCH_SIZE, base_seed=10, deduplicate=True)
    sizes  = {(lv.rows, lv.cols) for lv in levels}
    # Expect at least 2 distinct (rows, cols) pairs in a 20-level batch
    assert len(sizes) >= 2, (
        f"{tier}: all {BATCH_SIZE} levels have identical dimensions {sizes}"
    )


# ---------------------------------------------------------------------------
# 3. Difficulty scores span a meaningful range per tier
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier,expected_range", [
    ("easy",   0.10),
    ("medium", 0.10),
    ("hard",   0.10),
])
def test_difficulty_score_spread(tier, expected_range):
    levels = generate_batch(tier, count=BATCH_SIZE, base_seed=20, deduplicate=True)
    scores = [lv.score for lv in levels]
    score_range = max(scores) - min(scores)
    assert score_range >= expected_range, (
        f"{tier}: difficulty score range={score_range:.3f} < {expected_range}"
    )


# ---------------------------------------------------------------------------
# 4. Wall counts differ across levels
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["easy", "medium", "hard"])
def test_wall_count_variety(tier):
    levels = generate_batch(tier, count=BATCH_SIZE, base_seed=30, deduplicate=True)

    def wall_count(lv):
        return sum(1 for row in lv.grid for cell in row if cell == '#')

    counts = [wall_count(lv) for lv in levels]
    unique_counts = set(counts)
    assert len(unique_counts) >= 3, (
        f"{tier}: only {len(unique_counts)} distinct wall counts in {BATCH_SIZE} levels"
    )


# ---------------------------------------------------------------------------
# 5. Solution lengths are distributed (not all identical)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["easy", "medium", "hard"])
def test_solution_length_variety(tier):
    levels = generate_batch(tier, count=BATCH_SIZE, base_seed=40, deduplicate=True)
    lengths = [lv.path_length for lv in levels]
    unique = set(lengths)
    assert len(unique) >= 4, (
        f"{tier}: only {len(unique)} distinct solution lengths: {sorted(unique)}"
    )


# ---------------------------------------------------------------------------
# 6. Cross-tier ordering: easy < medium < hard (on average)
# ---------------------------------------------------------------------------

def test_tier_ordering():
    easy_levels   = generate_batch("easy",   count=15, base_seed=50)
    medium_levels = generate_batch("medium", count=15, base_seed=50)
    hard_levels   = generate_batch("hard",   count=15, base_seed=50)

    easy_mean   = statistics.mean(lv.score for lv in easy_levels)
    medium_mean = statistics.mean(lv.score for lv in medium_levels)
    hard_mean   = statistics.mean(lv.score for lv in hard_levels)

    assert easy_mean < medium_mean, (
        f"Easy mean ({easy_mean:.3f}) not less than Medium ({medium_mean:.3f})"
    )
    assert medium_mean < hard_mean, (
        f"Medium mean ({medium_mean:.3f}) not less than Hard ({hard_mean:.3f})"
    )


# ---------------------------------------------------------------------------
# 7. No two consecutive levels in a batch are identical (even without dedup)
# ---------------------------------------------------------------------------

def test_consecutive_levels_differ():
    levels = generate_batch("medium", count=10, base_seed=60, deduplicate=False)
    for i in range(len(levels) - 1):
        assert levels[i].fingerprint() != levels[i + 1].fingerprint(), (
            f"Consecutive levels {i} and {i+1} are identical"
        )
