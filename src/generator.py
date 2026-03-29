"""
generator.py — Procedural puzzle level generator.

Algorithm
---------
1. Pick grid dimensions from tier constraints.
2. Place PLAYER and GOAL at random non-adjacent cells.
3. Carve a valid BFS path between them (guaranteed solvable).
4. Scatter random walls, ensuring the BFS path remains unblocked.
5. Compute difficulty score; if outside target range, retry (max N times).
6. Return a Level object with the grid and metadata.
"""

from __future__ import annotations

import random
from collections import deque
from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple

from src.rules import (
    EMPTY, WALL, PLAYER, GOAL,
    TIERS, DifficultyTier,
)
from src.difficulty_score import bfs_solve, compute_difficulty

MAX_RETRIES = 200   # retries per level before giving up


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Level:
    level_id:    int
    seed:        int
    tier:        str
    grid:        List[List[str]]
    rows:        int
    cols:        int
    move_limit:  int
    path_length: int
    score:       float

    def display(self) -> str:
        return "\n".join("".join(row) for row in self.grid)

    def wall_density(self) -> float:
        walls = sum(1 for row in self.grid for cell in row if cell == WALL)
        return walls / (self.rows * self.cols)

    def fingerprint(self) -> str:
        """Unique string for duplicate detection."""
        return self.display()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _random_position(rows: int, cols: int, rng: random.Random,
                     exclude: Set[Tuple[int, int]]) -> Tuple[int, int]:
    while True:
        r, c = rng.randint(0, rows - 1), rng.randint(0, cols - 1)
        if (r, c) not in exclude:
            return r, c


def _bfs_path(grid: List[List[str]], start: Tuple[int, int],
              goal: Tuple[int, int]) -> Optional[List[Tuple[int, int]]]:
    """Return list of cells (including start and goal) for BFS optimal path."""
    rows, cols = len(grid), len(grid[0])
    MOVES = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    parent = {start: None}
    queue  = deque([start])
    while queue:
        r, c = queue.popleft()
        if (r, c) == goal:
            # reconstruct
            path = []
            cur  = goal
            while cur is not None:
                path.append(cur)
                cur = parent[cur]
            return list(reversed(path))
        for dr, dc in MOVES:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and (nr, nc) not in parent:
                if grid[nr][nc] != WALL:
                    parent[(nr, nc)] = (r, c)
                    queue.append((nr, nc))
    return None


def _build_grid(rows: int, cols: int,
                player: Tuple[int, int],
                goal:   Tuple[int, int],
                walls:  Set[Tuple[int, int]]) -> List[List[str]]:
    grid = [[EMPTY] * cols for _ in range(rows)]
    for wr, wc in walls:
        grid[wr][wc] = WALL
    grid[player[0]][player[1]] = PLAYER
    grid[goal[0]][goal[1]]     = GOAL
    return grid


# ---------------------------------------------------------------------------
# Core generator
# ---------------------------------------------------------------------------

def _try_generate(tier: DifficultyTier, rng: random.Random) -> Optional[Level]:
    rows = rng.randint(tier.min_rows, tier.max_rows)
    cols = rng.randint(tier.min_cols, tier.max_cols)
    total = rows * cols

    player = _random_position(rows, cols, rng, set())
    goal   = _random_position(rows, cols, rng, {player})

    # Minimum Manhattan distance so levels aren't trivial
    if abs(player[0] - goal[0]) + abs(player[1] - goal[1]) < 3:
        return None

    # Start with empty grid, find base BFS path
    base_grid = _build_grid(rows, cols, player, goal, set())
    base_path = _bfs_path(base_grid, player, goal)
    if base_path is None:
        return None
    path_set = set(base_path)

    # Scatter walls
    target_density = rng.uniform(tier.min_wall_density, tier.max_wall_density)
    n_walls = int(total * target_density)
    forbidden = path_set | {player, goal}

    candidates = [(r, c) for r in range(rows) for c in range(cols)
                  if (r, c) not in forbidden]
    rng.shuffle(candidates)
    walls: Set[Tuple[int, int]] = set()

    for cell in candidates:
        if len(walls) >= n_walls:
            break
        trial_walls = walls | {cell}
        trial_grid  = _build_grid(rows, cols, player, goal, trial_walls)
        if bfs_solve(trial_grid) is not None:
            walls.add(cell)

    grid = _build_grid(rows, cols, player, goal, walls)
    path_len = bfs_solve(grid)
    if path_len is None:
        return None

    move_limit = path_len + tier.move_limit_slack

    diff = compute_difficulty(grid, move_limit, tier_name=tier.name)
    if not diff["solvable"]:
        return None

    # Check path length is within tier range
    if not (tier.min_solution_length <= path_len <= tier.max_solution_length):
        return None

    return Level(
        level_id=0,          # assigned by caller
        seed=0,              # assigned by caller
        tier=tier.name,
        grid=grid,
        rows=rows,
        cols=cols,
        move_limit=move_limit,
        path_length=path_len,
        score=diff["score"],
    )


def generate_level(tier_name: str, seed: int, level_id: int = 0) -> Level:
    """
    Generate a single validated level.

    Parameters
    ----------
    tier_name : "easy" | "medium" | "hard"
    seed      : reproducible random seed
    level_id  : identifier assigned to the returned Level

    Raises
    ------
    RuntimeError if MAX_RETRIES is exceeded without producing a valid level.
    """
    tier = TIERS[tier_name]
    rng  = random.Random(seed)

    for attempt in range(MAX_RETRIES):
        level = _try_generate(tier, rng)
        if level is not None:
            level.level_id = level_id
            level.seed     = seed
            return level

    raise RuntimeError(
        f"Could not generate a valid '{tier_name}' level after {MAX_RETRIES} retries "
        f"(seed={seed})."
    )


def generate_batch(
    tier_name:   str,
    count:       int,
    base_seed:   int = 0,
    deduplicate: bool = True,
) -> List[Level]:
    """
    Generate a batch of `count` levels at the given tier.

    If deduplicate=True, discards levels with identical wall layouts.
    """
    levels     = []
    seen_fps: Set[str] = set()
    seed       = base_seed

    while len(levels) < count:
        level = generate_level(tier_name, seed=seed, level_id=len(levels) + 1)
        seed += 1
        if deduplicate:
            fp = level.fingerprint()
            if fp in seen_fps:
                continue
            seen_fps.add(fp)
        levels.append(level)

    return levels


# ---------------------------------------------------------------------------
# CLI demo
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    tier = sys.argv[1] if len(sys.argv) > 1 else "medium"
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 42

    print(f"Generating {tier} level (seed={seed})...\n")
    lv = generate_level(tier, seed)
    print(lv.display())
    print(f"\nRows={lv.rows}  Cols={lv.cols}  MoveLimit={lv.move_limit}")
    print(f"OptimalPath={lv.path_length}  DifficultyScore={lv.score:.3f}")
    print(f"WallDensity={lv.wall_density():.2%}")
