-- =============================================================================
-- 02_funnel_analysis.sql
-- Drop-off funnel: which levels lose the most players for good?
-- "Drop" = player never attempts the next level after failing this one.
-- =============================================================================

-- 1. First attempt on each level per player
--    (we only count the first time they encounter a level)
WITH first_attempts AS (
    SELECT
        player_id,
        level_id,
        MIN(started_at) AS first_seen,
        MAX(success)    AS ever_completed   -- 1 if they eventually cleared it
    FROM level_attempts
    GROUP BY player_id, level_id
),

-- 2. For each player, determine the highest level they ever reached
player_max_level AS (
    SELECT player_id, MAX(level_id) AS max_level
    FROM first_attempts
    GROUP BY player_id
),

-- 3. Count unique players who reached each level
reach AS (
    SELECT level_id, COUNT(DISTINCT player_id) AS players_reached
    FROM first_attempts
    GROUP BY level_id
),

-- 4. Count unique players who completed each level
clear AS (
    SELECT level_id, COUNT(DISTINCT player_id) AS players_cleared
    FROM first_attempts
    WHERE ever_completed = 1
    GROUP BY level_id
)

SELECT
    l.level_id,
    l.level_name,
    l.world,
    COALESCE(r.players_reached, 0)  AS players_reached,
    COALESCE(c.players_cleared, 0)  AS players_cleared,
    ROUND(
        100.0 * COALESCE(c.players_cleared, 0)
              / NULLIF(r.players_reached, 0), 1
    )                               AS clear_rate_pct,
    -- Drop-off: players who reached but NEVER cleared AND whose max level = this level
    COALESCE(r.players_reached, 0)
        - COALESCE(c.players_cleared, 0) AS players_dropped,
    ROUND(
        100.0 * (COALESCE(r.players_reached, 0) - COALESCE(c.players_cleared, 0))
              / NULLIF(r.players_reached, 0), 1
    )                               AS drop_rate_pct
FROM levels l
LEFT JOIN reach r ON l.level_id = r.level_id
LEFT JOIN clear c ON l.level_id = c.level_id
ORDER BY drop_rate_pct DESC NULLS LAST;


-- =============================================================================
-- 5. Funnel step-over-step: how many players make it from level N to N+1?
-- =============================================================================
WITH cleared AS (
    SELECT level_id, COUNT(DISTINCT player_id) AS players_cleared
    FROM level_attempts
    WHERE success = 1
    GROUP BY level_id
)
SELECT
    c1.level_id                    AS from_level,
    c1.players_cleared             AS cleared_this,
    c2.players_cleared             AS cleared_next,
    ROUND(
        100.0 * COALESCE(c2.players_cleared, 0) / NULLIF(c1.players_cleared, 0), 1
    )                              AS step_over_step_pct
FROM cleared c1
LEFT JOIN cleared c2 ON c2.level_id = c1.level_id + 1
ORDER BY c1.level_id;


-- =============================================================================
-- 6. Session-level funnel: what % of sessions include at least one attempt
--    on levels 1, 10, 20, 30, 40, 50?
-- =============================================================================
SELECT
    milestone,
    COUNT(DISTINCT session_id)                             AS sessions_with_attempt,
    ROUND(
        100.0 * COUNT(DISTINCT session_id)
              / (SELECT COUNT(*) FROM sessions), 1
    )                                                      AS pct_of_all_sessions
FROM (
    SELECT session_id,
           CASE
               WHEN level_id = 1  THEN 'Level 01'
               WHEN level_id = 10 THEN 'Level 10'
               WHEN level_id = 20 THEN 'Level 20'
               WHEN level_id = 30 THEN 'Level 30'
               WHEN level_id = 40 THEN 'Level 40'
               WHEN level_id = 50 THEN 'Level 50'
           END AS milestone
    FROM level_attempts
    WHERE level_id IN (1, 10, 20, 30, 40, 50)
) m
WHERE milestone IS NOT NULL
GROUP BY milestone
ORDER BY milestone;
