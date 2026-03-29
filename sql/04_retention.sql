-- =============================================================================
-- 04_retention.sql
-- D1 / D7 / D30 retention and its relationship to level progression.
-- =============================================================================

-- 1. Cohort table: each player's registration day
WITH cohorts AS (
    SELECT
        player_id,
        DATE(registered_at)  AS reg_day
    FROM players
),

-- 2. Activity by day
activity AS (
    SELECT DISTINCT
        player_id,
        DATE(started_at) AS active_day
    FROM sessions
),

-- 3. Days since registration for each active day
days_since AS (
    SELECT
        c.player_id,
        c.reg_day,
        CAST(JULIANDAY(a.active_day) - JULIANDAY(c.reg_day) AS INTEGER) AS day_n
    FROM cohorts c
    JOIN activity a ON a.player_id = c.player_id
    WHERE JULIANDAY(a.active_day) >= JULIANDAY(c.reg_day)
)

-- D1 / D7 / D30 retention per registration cohort (weekly buckets)
SELECT
    STRFTIME('%Y-W%W', reg_day)                            AS cohort_week,
    COUNT(DISTINCT player_id)                              AS cohort_size,
    COUNT(DISTINCT CASE WHEN day_n = 1  THEN player_id END) AS retained_d1,
    COUNT(DISTINCT CASE WHEN day_n = 7  THEN player_id END) AS retained_d7,
    COUNT(DISTINCT CASE WHEN day_n = 30 THEN player_id END) AS retained_d30,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN day_n = 1  THEN player_id END)
                / COUNT(DISTINCT player_id), 1)            AS d1_pct,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN day_n = 7  THEN player_id END)
                / COUNT(DISTINCT player_id), 1)            AS d7_pct,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN day_n = 30 THEN player_id END)
                / COUNT(DISTINCT player_id), 1)            AS d30_pct
FROM days_since
GROUP BY cohort_week
ORDER BY cohort_week;


-- =============================================================================
-- 2. Retention vs. how far a player got on Day 1
--    Hypothesis: players who complete more levels on D0 have higher D7 retention.
-- =============================================================================
WITH d0_progress AS (
    SELECT
        la.player_id,
        COUNT(DISTINCT la.level_id) AS levels_attempted_d0,
        MAX(la.level_id)            AS max_level_d0
    FROM level_attempts la
    JOIN players p ON p.player_id = la.player_id
    WHERE DATE(la.started_at) = DATE(p.registered_at)
    GROUP BY la.player_id
),
d7_activity AS (
    SELECT DISTINCT s.player_id
    FROM sessions s
    JOIN players p ON p.player_id = s.player_id
    WHERE CAST(JULIANDAY(DATE(s.started_at)) - JULIANDAY(DATE(p.registered_at)) AS INTEGER) = 7
)
SELECT
    CASE
        WHEN d0.levels_attempted_d0 = 0 THEN '0 levels'
        WHEN d0.levels_attempted_d0 BETWEEN 1 AND 3 THEN '1-3 levels'
        WHEN d0.levels_attempted_d0 BETWEEN 4 AND 7 THEN '4-7 levels'
        ELSE '8+ levels'
    END                                     AS d0_progress_bucket,
    COUNT(DISTINCT d0.player_id)            AS players,
    COUNT(DISTINCT d7.player_id)            AS retained_d7,
    ROUND(100.0 * COUNT(DISTINCT d7.player_id)
               / COUNT(DISTINCT d0.player_id), 1) AS d7_retention_pct
FROM d0_progress d0
LEFT JOIN d7_activity d7 ON d7.player_id = d0.player_id
GROUP BY d0_progress_bucket
ORDER BY MIN(d0.levels_attempted_d0);


-- =============================================================================
-- 3. Churn risk by "stuck level" — players who failed the same level 5+ times
--    and never came back after that point.
-- =============================================================================
WITH repeat_fails AS (
    SELECT
        player_id,
        level_id,
        COUNT(*) AS fail_count
    FROM level_attempts
    WHERE success = 0
    GROUP BY player_id, level_id
    HAVING COUNT(*) >= 5
),
last_seen AS (
    SELECT player_id, MAX(DATE(started_at)) AS last_active
    FROM sessions
    GROUP BY player_id
)
SELECT
    rf.level_id,
    l.level_name,
    COUNT(DISTINCT rf.player_id)   AS stuck_players,
    -- "churned" = last active more than 14 days before the analysis end date
    COUNT(DISTINCT CASE
        WHEN JULIANDAY('2024-06-30') - JULIANDAY(ls.last_active) > 14
        THEN rf.player_id
    END)                           AS likely_churned,
    ROUND(100.0 *
        COUNT(DISTINCT CASE
            WHEN JULIANDAY('2024-06-30') - JULIANDAY(ls.last_active) > 14
            THEN rf.player_id
        END) / NULLIF(COUNT(DISTINCT rf.player_id), 0), 1) AS churn_rate_pct
FROM repeat_fails rf
JOIN levels l     ON l.level_id     = rf.level_id
JOIN last_seen ls ON ls.player_id   = rf.player_id
GROUP BY rf.level_id, l.level_name
ORDER BY likely_churned DESC
LIMIT 15;


-- =============================================================================
-- 4. Segment-level retention comparison
-- =============================================================================
WITH cohorts AS (
    SELECT player_id, DATE(registered_at) AS reg_day, segment
    FROM players
),
activity AS (
    SELECT DISTINCT player_id, DATE(started_at) AS active_day
    FROM sessions
),
days_since AS (
    SELECT c.player_id, c.segment,
           CAST(JULIANDAY(a.active_day) - JULIANDAY(c.reg_day) AS INTEGER) AS day_n
    FROM cohorts c JOIN activity a ON a.player_id = c.player_id
)
SELECT
    segment,
    COUNT(DISTINCT player_id)                               AS cohort_size,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN day_n=1  THEN player_id END)
               / COUNT(DISTINCT player_id), 1)              AS d1_pct,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN day_n=7  THEN player_id END)
               / COUNT(DISTINCT player_id), 1)              AS d7_pct,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN day_n=30 THEN player_id END)
               / COUNT(DISTINCT player_id), 1)              AS d30_pct
FROM days_since
GROUP BY segment
ORDER BY d7_pct DESC;
