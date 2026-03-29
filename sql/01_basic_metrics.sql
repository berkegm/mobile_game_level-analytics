-- =============================================================================
-- 01_basic_metrics.sql
-- High-level KPIs: DAU, session length, level coverage, payer share
-- =============================================================================

-- 1. Daily Active Users (DAU)
SELECT
    DATE(started_at)      AS day,
    COUNT(DISTINCT player_id) AS dau
FROM sessions
GROUP BY 1
ORDER BY 1;


-- 2. Average session length by device
SELECT
    device,
    COUNT(*)                          AS total_sessions,
    ROUND(AVG(duration_sec) / 60, 1) AS avg_session_min,
    ROUND(MIN(duration_sec) / 60, 1) AS min_session_min,
    ROUND(MAX(duration_sec) / 60, 1) AS max_session_min
FROM sessions
GROUP BY device;


-- 3. Player segment breakdown
SELECT
    segment,
    COUNT(*)                                          AS players,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct,
    SUM(is_payer)                                     AS payers,
    ROUND(100.0 * SUM(is_payer) / COUNT(*), 1)        AS payer_rate_pct
FROM players
GROUP BY segment
ORDER BY players DESC;


-- 4. Total attempts, completions, and overall completion rate per level
SELECT
    l.level_id,
    l.level_name,
    l.world,
    COUNT(la.attempt_id)                                    AS total_attempts,
    SUM(la.success)                                         AS completions,
    ROUND(100.0 * SUM(la.success) / COUNT(la.attempt_id), 1) AS completion_rate_pct,
    ROUND(AVG(la.time_spent_sec), 0)                        AS avg_time_sec,
    ROUND(AVG(la.moves_used), 1)                            AS avg_moves_used,
    ROUND(AVG(la.boosters_used), 2)                         AS avg_boosters
FROM levels l
LEFT JOIN level_attempts la ON l.level_id = la.level_id
GROUP BY l.level_id, l.level_name, l.world
ORDER BY l.level_id;


-- 5. Attempts per unique player (engagement depth)
SELECT
    CASE
        WHEN attempt_count = 1 THEN '1 attempt'
        WHEN attempt_count BETWEEN 2 AND 5  THEN '2-5 attempts'
        WHEN attempt_count BETWEEN 6 AND 20 THEN '6-20 attempts'
        ELSE '20+ attempts'
    END AS bucket,
    COUNT(*) AS players
FROM (
    SELECT player_id, COUNT(*) AS attempt_count
    FROM level_attempts
    GROUP BY player_id
) t
GROUP BY bucket
ORDER BY MIN(attempt_count);


-- 6. Country-level overview
SELECT
    p.country,
    COUNT(DISTINCT p.player_id)                             AS players,
    ROUND(AVG(s.duration_sec) / 60, 1)                     AS avg_session_min,
    ROUND(100.0 * SUM(la.success) / COUNT(la.attempt_id), 1) AS completion_rate_pct
FROM players p
LEFT JOIN sessions       s  ON p.player_id = s.player_id
LEFT JOIN level_attempts la ON p.player_id = la.player_id
GROUP BY p.country
ORDER BY players DESC;
