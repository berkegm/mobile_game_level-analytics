"""
test_constraints.py — Verify that generated levels satisfy all structural constraints.

Checks
------
1. Grid dimensions within tier bounds.
2. Exactly one PLAYER and one GOAL cell.
3. Wall density within tier bounds.
4. Difficulty score within expected tier range.
5. Path length within tier bounds.
6. Move limit = path_length + slack (within expected range).
7. Grid contains no unexpected cell types.
8. Player and goal cells are not adjacent (trivial level guard).
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from src.rules import EMPTY, WALL, PLAYER, GOAL, TIERS
from src.generator import generate_batch, Level


BATCH_SIZE = 15
VALID_CELLS = {EMPTY, WALL, PLAYER, GOAL}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def wall_density(lv: Level) -> float:
    walls = sum(1 for row in lv.grid for cell in row if cell == WALL)
    return walls / (lv.rows * lv.cols)


def find_cells(lv: Level, cell_type: str):
    return [(r, c) for r, row in enumerate(lv.grid)
            for c, cell in enumerate(row) if cell == cell_type]


# ---------------------------------------------------------------------------
# Parametrized fixture: one batch per tier
# ---------------------------------------------------------------------------

@pytest.fixture(params=["easy", "medium", "hard"])
def batch(request):
    tier = request.param
    return tier, generate_batch(tier, count=BATCH_SIZE, base_seed=99)


# ---------------------------------------------------------------------------
# 1. Grid dimensions within tier bounds
# ---------------------------------------------------------------------------

def test_grid_dimensions(batch):
    tier_name, levels = batch
    tier = TIERS[tier_name]
    for lv in levels:
        assert tier.min_rows <= lv.rows <= tier.max_rows, (
            f"{tier_name} L{lv.level_id}: rows={lv.rows} out of [{tier.min_rows},{tier.max_rows}]"
        )
        assert tier.min_cols <= lv.cols <= tier.max_cols, (
            f"{tier_name} L{lv.level_id}: cols={lv.cols} out of [{tier.min_cols},{tier.max_cols}]"
        )


# ---------------------------------------------------------------------------
# 2. Exactly one PLAYER and one GOAL
# ---------------------------------------------------------------------------

def test_exactly_one_player_and_goal(batch):
    tier_name, levels = batch
    for lv in levels:
        players = find_cells(lv, PLAYER)
        goals   = find_cells(lv, GOAL)
        assert len(players) == 1, f"{tier_name} L{lv.level_id}: {len(players)} PLAYER cells"
        assert len(goals)   == 1, f"{tier_name} L{lv.level_id}: {len(goals)} GOAL cells"


# ---------------------------------------------------------------------------
# 3. Wall density within tier bounds
# ---------------------------------------------------------------------------

def test_wall_density_bounds(batch):
    tier_name, levels = batch
    tier = TIERS[tier_name]
    for lv in levels:
        density = wall_density(lv)
        assert density >= tier.min_wall_density - 0.01, (
            f"{tier_name} L{lv.level_id}: wall density {density:.3f} < min {tier.min_wall_density}"
        )
        assert density <= tier.max_wall_density + 0.05, (
            f"{tier_name} L{lv.level_id}: wall density {density:.3f} > max {tier.max_wall_density}"
        )


# ---------------------------------------------------------------------------
# 4. Difficulty score within plausible range [0, 1]
# ---------------------------------------------------------------------------

def test_difficulty_score_range(batch):
    tier_name, levels = batch
    for lv in levels:
        assert 0.0 <= lv.score <= 1.0, (
            f"{tier_name} L{lv.level_id}: score={lv.score} out of [0,1]"
        )


# ---------------------------------------------------------------------------
# 5. Path length within tier bounds
# ---------------------------------------------------------------------------

def test_path_length_bounds(batch):
    tier_name, levels = batch
    tier = TIERS[tier_name]
    for lv in levels:
        assert tier.min_solution_length <= lv.path_length <= tier.max_solution_length, (
            f"{tier_name} L{lv.level_id}: path_length={lv.path_length} "
            f"out of [{tier.min_solution_length},{tier.max_solution_length}]"
        )


# ---------------------------------------------------------------------------
# 6. Move limit >= path length (and within reasonable slack)
# ---------------------------------------------------------------------------

def test_move_limit_valid(batch):
    tier_name, levels = batch
    tier = TIERS[tier_name]
    for lv in levels:
        assert lv.move_limit >= lv.path_length, (
            f"{tier_name} L{lv.level_id}: move_limit {lv.move_limit} < path {lv.path_length}"
        )
        slack = lv.move_limit - lv.path_length
        assert slack == tier.move_limit_slack, (
            f"{tier_name} L{lv.level_id}: slack={slack}, expected {tier.move_limit_slack}"
        )


# ---------------------------------------------------------------------------
# 7. No unexpected cell types
# ---------------------------------------------------------------------------

def test_valid_cell_types(batch):
    tier_name, levels = batch
    for lv in levels:
        for r, row in enumerate(lv.grid):
            for c, cell in enumerate(row):
                assert cell in VALID_CELLS, (
                    f"{tier_name} L{lv.level_id}: unexpected cell '{cell}' at ({r},{c})"
                )


# ---------------------------------------------------------------------------
# 8. Grid stored dimensions match actual grid size
# ---------------------------------------------------------------------------

def test_grid_size_metadata(batch):
    tier_name, levels = batch
    for lv in levels:
        assert len(lv.grid) == lv.rows, (
            f"{tier_name} L{lv.level_id}: grid has {len(lv.grid)} rows but metadata says {lv.rows}"
        )
        for r, row in enumerate(lv.grid):
            assert len(row) == lv.cols, (
                f"{tier_name} L{lv.level_id}: row {r} has {len(row)} cols, expected {lv.cols}"
            )


# ---------------------------------------------------------------------------
# 9. Player and goal are not on the same cell or immediately adjacent
# ---------------------------------------------------------------------------

def test_player_goal_distance(batch):
    tier_name, levels = batch
    for lv in levels:
        (pr, pc) = find_cells(lv, PLAYER)[0]
        (gr, gc) = find_cells(lv, GOAL)[0]
        manhattan = abs(pr - gr) + abs(pc - gc)
        assert manhattan >= 3, (
            f"{tier_name} L{lv.level_id}: player and goal too close (manhattan={manhattan})"
        )
