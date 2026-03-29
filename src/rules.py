"""
rules.py — Puzzle game constants and constraint definitions.

Game concept: grid-based puzzle where a player (P) navigates to a goal (G)
by moving up/down/left/right. Walls (#) block movement.
A level is solved when the player reaches the goal cell.
"""

from dataclasses import dataclass, field
from typing import Tuple

# ---------------------------------------------------------------------------
# Cell types
# ---------------------------------------------------------------------------
EMPTY  = "."
WALL   = "#"
PLAYER = "P"
GOAL   = "G"

WALKABLE = {EMPTY, GOAL}

# ---------------------------------------------------------------------------
# Grid size bounds
# ---------------------------------------------------------------------------
MIN_ROWS, MAX_ROWS = 5, 12
MIN_COLS, MAX_COLS = 5, 12

# ---------------------------------------------------------------------------
# Difficulty tiers and their target parameter ranges
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DifficultyTier:
    name: str
    min_rows: int
    max_rows: int
    min_cols: int
    max_cols: int
    min_wall_density: float   # fraction of total cells
    max_wall_density: float
    min_solution_length: int  # BFS optimal moves
    max_solution_length: int
    move_limit_slack: int     # move_limit = solution_length + slack


TIERS = {
    "easy": DifficultyTier(
        name="easy",
        min_rows=5, max_rows=7,
        min_cols=5, max_cols=7,
        min_wall_density=0.05, max_wall_density=0.15,
        min_solution_length=4,  max_solution_length=10,
        move_limit_slack=8,
    ),
    "medium": DifficultyTier(
        name="medium",
        min_rows=7, max_rows=9,
        min_cols=7, max_cols=9,
        min_wall_density=0.15, max_wall_density=0.25,
        min_solution_length=10, max_solution_length=20,
        move_limit_slack=6,
    ),
    "hard": DifficultyTier(
        name="hard",
        min_rows=9, max_rows=12,
        min_cols=9, max_cols=12,
        min_wall_density=0.25, max_wall_density=0.38,
        min_solution_length=18, max_solution_length=35,
        move_limit_slack=4,
    ),
}

# ---------------------------------------------------------------------------
# Validation thresholds
# ---------------------------------------------------------------------------
# A level is "too easy" if BFS solution is shorter than this
MIN_MEANINGFUL_PATH = 3

# A level is "too hard / unsolvable" if BFS cannot find a path
# (handled separately as unsolvable)

# Minimum distinct levels in a batch before we consider it diverse
MIN_DIVERSITY_BATCH = 5

# Maximum fraction of identical wall patterns allowed in a batch
MAX_DUPLICATE_FRACTION = 0.20

# Booster spend: if avg boosters per attempt > this on a level → flag as hard
BOOSTER_ALERT_THRESHOLD = 1.5

# Completion-rate bands used in analytics
COMPLETION_BANDS = {
    "too_easy": (80, 100),
    "balanced": (40, 79),
    "hard":     (20, 39),
    "too_hard": (0,  19),
}


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
def tier_from_difficulty_score(score: float) -> str:
    """Map a continuous 0-1 difficulty score to a tier name."""
    if score < 0.33:
        return "easy"
    if score < 0.66:
        return "medium"
    return "hard"


def completion_band(rate_pct: float) -> str:
    for band, (lo, hi) in COMPLETION_BANDS.items():
        if lo <= rate_pct <= hi:
            return band
    return "unknown"
