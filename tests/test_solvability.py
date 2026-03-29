"""
test_solvability.py — Verify that every generated level is solvable.

Tests
-----
1. Known solvable level passes BFS check.
2. Known unsolvable layout is correctly detected.
3. Batch of 30 generated levels are all solvable.
4. Solvability is seed-stable (same seed → same result).
5. Reducing move_limit below path_length makes a level unwinnable in play
   (generator should never produce such levels).
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from src.rules import EMPTY, WALL, PLAYER, GOAL
from src.difficulty_score import bfs_solve
from src.generator import generate_level, generate_batch


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_grid(rows):
    """Build a grid from a list of strings."""
    return [list(row) for row in rows]


# ---------------------------------------------------------------------------
# 1. Known solvable grid
# ---------------------------------------------------------------------------

SOLVABLE_GRID = make_grid([
    ".P...",
    ".....",
    ".....",
    "....G",
    ".....",
])

def test_known_solvable():
    result = bfs_solve(SOLVABLE_GRID)
    assert result is not None, "Known solvable grid should return a path length"
    assert result > 0


# ---------------------------------------------------------------------------
# 2. Known unsolvable grid (PLAYER surrounded by walls)
# ---------------------------------------------------------------------------

UNSOLVABLE_GRID = make_grid([
    ".####",
    "#P###",
    "####.",
    "....G",
    ".....",
])

def test_known_unsolvable():
    result = bfs_solve(UNSOLVABLE_GRID)
    assert result is None, "Walled-in player should return None"


# ---------------------------------------------------------------------------
# 3. Missing PLAYER
# ---------------------------------------------------------------------------

NO_PLAYER_GRID = make_grid([
    ".....",
    ".....",
    "....G",
])

def test_missing_player():
    result = bfs_solve(NO_PLAYER_GRID)
    assert result is None


# ---------------------------------------------------------------------------
# 4. Missing GOAL
# ---------------------------------------------------------------------------

NO_GOAL_GRID = make_grid([
    "P....",
    ".....",
    ".....",
])

def test_missing_goal():
    result = bfs_solve(NO_GOAL_GRID)
    assert result is None


# ---------------------------------------------------------------------------
# 5. Single-cell path (player already on goal) → 0 moves
# ---------------------------------------------------------------------------

def test_player_on_goal():
    grid = make_grid(["G"])
    # Overlap player on goal position
    grid[0][0] = PLAYER  # player overwrites goal — BFS finds 0 moves
    result = bfs_solve(grid)
    # Goal is missing here, so should be None
    assert result is None


def test_adjacent_player_goal():
    grid = make_grid(["PG"])
    result = bfs_solve(grid)
    assert result == 1


# ---------------------------------------------------------------------------
# 6. Generated levels: all solvable
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["easy", "medium", "hard"])
def test_generated_levels_solvable(tier):
    levels = generate_batch(tier, count=10, base_seed=100, deduplicate=False)
    for lv in levels:
        result = bfs_solve(lv.grid)
        assert result is not None, (
            f"Level {lv.level_id} (tier={tier}, seed={lv.seed}) is not solvable"
        )
        assert result > 0


# ---------------------------------------------------------------------------
# 7. Seed stability (determinism)
# ---------------------------------------------------------------------------

def test_seed_determinism():
    lv1 = generate_level("medium", seed=777)
    lv2 = generate_level("medium", seed=777)
    assert lv1.fingerprint() == lv2.fingerprint(), "Same seed must produce identical level"


# ---------------------------------------------------------------------------
# 8. Different seeds produce different levels (statistical)
# ---------------------------------------------------------------------------

def test_seeds_produce_variety():
    fingerprints = set()
    for s in range(50):
        lv = generate_level("medium", seed=s)
        fingerprints.add(lv.fingerprint())
    # Expect at least 40 distinct layouts in 50 attempts
    assert len(fingerprints) >= 40, f"Only {len(fingerprints)} distinct levels in 50 seeds"


# ---------------------------------------------------------------------------
# 9. Move limit is always >= path length
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier", ["easy", "medium", "hard"])
def test_move_limit_exceeds_path(tier):
    for s in range(20):
        lv = generate_level(tier, seed=s * 3)
        assert lv.move_limit >= lv.path_length, (
            f"Level {lv.level_id}: move_limit={lv.move_limit} < path={lv.path_length}"
        )
