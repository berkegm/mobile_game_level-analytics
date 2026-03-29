"""
difficulty_score.py — Compute a normalized 0-1 difficulty score for a level.

Formula weighs four factors:
  1. Optimal solution length  (longer path → harder)
  2. Wall density             (more walls → harder navigation / dead ends)
  3. Move limit slack         (tighter limit → more precision required)
  4. Grid area                (bigger grid → harder to orient)

Each factor is normalized to [0, 1] against its tier's expected range,
then combined with learned weights.
"""

from __future__ import annotations
import math
from collections import deque
from typing import List, Tuple, Optional

from src.rules import (
    EMPTY, WALL, PLAYER, GOAL,
    WALKABLE, TIERS, DifficultyTier,
    tier_from_difficulty_score,
)

# Factor weights (must sum to 1.0)
WEIGHTS = {
    "path_length":  0.40,
    "wall_density": 0.25,
    "move_slack":   0.25,
    "grid_area":    0.10,
}

assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9, "Weights must sum to 1"


# ---------------------------------------------------------------------------
# BFS solver (also used in solvability tests)
# ---------------------------------------------------------------------------
MOVES = [(-1, 0), (1, 0), (0, -1), (0, 1)]   # up, down, left, right


def bfs_solve(grid: List[List[str]]) -> Optional[int]:
    """
    BFS from PLAYER to GOAL.

    Returns the minimum number of moves, or None if unsolvable.
    """
    rows, cols = len(grid), len(grid[0])
    start = goal = None
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] == PLAYER:
                start = (r, c)
            elif grid[r][c] == GOAL:
                goal = (r, c)

    if start is None or goal is None:
        return None

    visited = {start}
    queue   = deque([(start, 0)])
    while queue:
        (r, c), dist = queue.popleft()
        if (r, c) == goal:
            return dist
        for dr, dc in MOVES:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in visited:
                cell = grid[nr][nc]
                if cell != WALL:
                    visited.add((nr, nc))
                    queue.append(((nr, nc), dist + 1))
    return None


# ---------------------------------------------------------------------------
# Individual factor scorers (each returns 0.0 – 1.0)
# ---------------------------------------------------------------------------

def _score_path_length(path_len: int, tier: DifficultyTier) -> float:
    lo = tier.min_solution_length
    hi = tier.max_solution_length
    return min(1.0, max(0.0, (path_len - lo) / max(hi - lo, 1)))


def _score_wall_density(grid: List[List[str]], tier: DifficultyTier) -> float:
    rows, cols = len(grid), len(grid[0])
    total = rows * cols
    walls = sum(1 for r in range(rows) for c in range(cols) if grid[r][c] == WALL)
    density = walls / total
    lo, hi = tier.min_wall_density, tier.max_wall_density
    return min(1.0, max(0.0, (density - lo) / max(hi - lo, 1e-6)))


def _score_move_slack(path_len: int, move_limit: int) -> float:
    """Tighter slack → higher score (harder)."""
    slack = move_limit - path_len
    # slack of 0 → score 1.0, slack of 15+ → score 0.0
    return min(1.0, max(0.0, 1.0 - slack / 15.0))


def _score_grid_area(rows: int, cols: int) -> float:
    from src.rules import MIN_ROWS, MAX_ROWS, MIN_COLS, MAX_COLS
    min_area = MIN_ROWS * MIN_COLS
    max_area = MAX_ROWS * MAX_COLS
    area = rows * cols
    return min(1.0, max(0.0, (area - min_area) / (max_area - min_area)))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def compute_difficulty(
    grid: List[List[str]],
    move_limit: int,
    tier_name: Optional[str] = None,
) -> dict:
    """
    Compute difficulty metrics for a level grid.

    Returns a dict with individual factor scores and a combined `score` (0–1).
    Also includes the inferred `tier` and `path_length`.
    """
    path_len = bfs_solve(grid)
    if path_len is None:
        return {
            "path_length":  None,
            "wall_density_score": 0.0,
            "move_slack_score":   0.0,
            "grid_area_score":    0.0,
            "path_length_score":  0.0,
            "score": 1.0,           # unsolvable → maximum difficulty
            "tier": "unsolvable",
            "solvable": False,
        }

    rows, cols = len(grid), len(grid[0])

    # Determine tier for normalisation
    if tier_name is None:
        rough = path_len / 35.0
        tier_name = tier_from_difficulty_score(min(rough, 0.99))
    tier = TIERS[tier_name]

    f_path  = _score_path_length(path_len, tier)
    f_wall  = _score_wall_density(grid, tier)
    f_slack = _score_move_slack(path_len, move_limit)
    f_area  = _score_grid_area(rows, cols)

    score = (
        WEIGHTS["path_length"]  * f_path  +
        WEIGHTS["wall_density"] * f_wall  +
        WEIGHTS["move_slack"]   * f_slack +
        WEIGHTS["grid_area"]    * f_area
    )

    return {
        "path_length":          path_len,
        "path_length_score":    round(f_path,  3),
        "wall_density_score":   round(f_wall,  3),
        "move_slack_score":     round(f_slack, 3),
        "grid_area_score":      round(f_area,  3),
        "score":                round(score,   3),
        "tier":                 tier_from_difficulty_score(score),
        "solvable":             True,
    }


def batch_statistics(scores: List[float]) -> dict:
    """Summary stats over a list of difficulty scores."""
    if not scores:
        return {}
    n = len(scores)
    mean = sum(scores) / n
    variance = sum((s - mean) ** 2 for s in scores) / n
    return {
        "count": n,
        "mean":  round(mean, 3),
        "std":   round(math.sqrt(variance), 3),
        "min":   round(min(scores), 3),
        "max":   round(max(scores), 3),
    }
