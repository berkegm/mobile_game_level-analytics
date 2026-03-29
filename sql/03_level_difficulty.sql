-- =============================================================================
-- 03_level_difficulty.sql
-- Identify too-easy, balanced, and too-hard levels.
-- Key signals: completion rate, retry count, booster spend, time on level.
-- =============================================================================

-- 1. Per-level difficulty signals
WITH level_stats AS (
    SELECT
        la.level_id,
        COUNT(la.attempt_id)                                       AS total_attempts,
        COUNT(DISTINCT la.player_id)                               AS unique_players,
        SUM(la.success)                                            AS completions,
        ROUND(100.0 * SUM(la.success) / COUNT(la.attempt_id), 1)  AS completion_rate_pct,
        ROUND(AVG(la.time_spent_sec), 0)                          AS avg_time_sec,
        ROUND(AVG(la.moves_used), 1)                              AS avg_moves,
        ROUND(AVG(la.boosters_used), 2)                           AS avg_boosters,
        -- avg retries: (total attempts - first attempt) / unique players
        ROUND(
            1.0 * (COUNT(la.attempt_id) - COUNT(DISTINCT la.player_id))
                / NULLIF(COUNT(DISTINCT la.player_id), 0), 2
        )                                                          AS avg_retries_per_player
    FROM level_attempts la
    GROUP BY la.level_id
)
SELECT
    ls.*,
    l.difficulty_score,
    l.move_limit,
    ROUND(100.0 * ls.avg_moves / NULLIF(l.move_limit, 0), 0) AS move_utilisation_pct,
    CASE
        WHEN ls.completion_rate_pct >= 80 THEN 'too_easy'
        WHEN ls.completion_rate_pct BETWEEN 40 AND 79 THEN 'balanced'
        WHEN ls.completion_rate_pct BETWEEN 20 AND 39 THEN 'hard'
        ELSE 'too_hard'
    END AS difficulty_label
FROM level_stats ls
JOIN levels l ON l.level_id = ls.level_id
ORDER BY ls.completion_rate_pct;


-- =============================================================================
-- 2. Levels with the highest retry counts  (top 10 "frustration" levels)
-- =============================================================================
SELECT
    la.level_id,
    l.level_name,
    COUNT(la.attempt_id)                AS total_attempts,
    COUNT(DISTINCT la.player_id)        AS unique_players,
    ROUND(
        1.0 * COUNT(la.attempt_id) / NULLIF(COUNT(DISTINCT la.player_id), 0), 2
    )                                   AS avg_retries,
    ROUND(100.0 * SUM(la.success) / COUNT(la.attempt_id), 1) AS completion_rate_pct
FROM level_attempts la
JOIN levels l ON l.level_id = la.level_id
GROUP BY la.level_id, l.level_name
ORDER BY avg_retries DESC
LIMIT 10;


-- =============================================================================
-- 3. World-level aggregation — difficulty spread across worlds
-- =============================================================================
SELECT
    l.world,
    COUNT(DISTINCT l.level_id)                                  AS levels_in_world,
    ROUND(AVG(ls.completion_rate_pct), 1)                       AS avg_completion_pct,
    MIN(ls.completion_rate_pct)                                 AS min_completion_pct,
    MAX(ls.completion_rate_pct)                                 AS max_completion_pct,
    ROUND(AVG(ls.avg_retries_per_player), 2)                    AS avg_retries,
    SUM(CASE WHEN ls.difficulty_label = 'too_easy'  THEN 1 ELSE 0 END) AS too_easy,
    SUM(CASE WHEN ls.difficulty_label = 'balanced'  THEN 1 ELSE 0 END) AS balanced,
    SUM(CASE WHEN ls.difficulty_label = 'hard'      THEN 1 ELSE 0 END) AS hard,
    SUM(CASE WHEN ls.difficulty_label = 'too_hard'  THEN 1 ELSE 0 END) AS too_hard
FROM levels l
JOIN (
    SELECT
        la.level_id,
        ROUND(100.0 * SUM(la.success) / COUNT(la.attempt_id), 1) AS completion_rate_pct,
        ROUND(1.0 * (COUNT(*) - COUNT(DISTINCT la.player_id))
                  / NULLIF(COUNT(DISTINCT la.player_id), 0), 2)   AS avg_retries_per_player,
        CASE
            WHEN ROUND(100.0 * SUM(la.success) / COUNT(*), 1) >= 80 THEN 'too_easy'
            WHEN ROUND(100.0 * SUM(la.success) / COUNT(*), 1) BETWEEN 40 AND 79 THEN 'balanced'
            WHEN ROUND(100.0 * SUM(la.success) / COUNT(*), 1) BETWEEN 20 AND 39 THEN 'hard'
            ELSE 'too_hard'
        END AS difficulty_label
    FROM level_attempts la
    GROUP BY la.level_id
) ls ON ls.level_id = l.level_id
GROUP BY l.world
ORDER BY l.world;


-- =============================================================================
-- 4. Booster reliance by difficulty band
--    High booster use on hard levels may mean players are spending to progress
-- =============================================================================
SELECT
    CASE
        WHEN completion_rate_pct >= 80 THEN 'too_easy'
        WHEN completion_rate_pct BETWEEN 40 AND 79 THEN 'balanced'
        WHEN completion_rate_pct BETWEEN 20 AND 39 THEN 'hard'
        ELSE 'too_hard'
    END AS difficulty_band,
    COUNT(DISTINCT level_id)              AS num_levels,
    ROUND(AVG(avg_boosters), 2)           AS avg_boosters_per_attempt,
    ROUND(AVG(completion_rate_pct), 1)    AS avg_completion_pct
FROM (
    SELECT
        level_id,
        ROUND(100.0 * SUM(success) / COUNT(*), 1) AS completion_rate_pct,
        ROUND(AVG(boosters_used), 2)               AS avg_boosters
    FROM level_attempts
    GROUP BY level_id
) t
GROUP BY difficulty_band
ORDER BY avg_completion_pct DESC;


-- =============================================================================
-- 5. Player-segment vs level difficulty — do hardcore players clear hard levels?
-- =============================================================================
SELECT
    p.segment,
    CASE
        WHEN l.difficulty_score < 0.33 THEN 'easy'
        WHEN l.difficulty_score < 0.66 THEN 'medium'
        ELSE 'hard'
    END AS level_tier,
    COUNT(la.attempt_id)                                       AS attempts,
    ROUND(100.0 * SUM(la.success) / COUNT(la.attempt_id), 1)  AS completion_rate_pct,
    ROUND(AVG(la.boosters_used), 2)                            AS avg_boosters
FROM level_attempts la
JOIN players p ON p.player_id = la.player_id
JOIN levels  l ON l.level_id  = la.level_id
GROUP BY p.segment, level_tier
ORDER BY p.segment, level_tier;
