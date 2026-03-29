"""
Generate realistic fake data for mobile puzzle game analytics.

Tables produced (saved as CSV + loaded into SQLite):
  players, sessions, levels, level_attempts, events
"""

import random
import sqlite3
import csv
import os
from datetime import datetime, timedelta

random.seed(42)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
N_PLAYERS   = 8_000
N_LEVELS    = 50
N_SESSIONS  = 60_000
N_ATTEMPTS  = 400_000

COUNTRIES   = ["TR", "US", "DE", "BR", "IN", "FR", "GB", "ID", "MX", "PL"]
DEVICES     = ["android", "ios"]
SEGMENTS    = ["casual", "mid-core", "hardcore"]
START_DATE  = datetime(2024, 1, 1)
END_DATE    = datetime(2024, 6, 30)

DB_PATH     = os.path.join(os.path.dirname(__file__), "game_data.db")
CSV_DIR     = os.path.join(os.path.dirname(__file__), "csv")
os.makedirs(CSV_DIR, exist_ok=True)


def rand_date(start=START_DATE, end=END_DATE):
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))


# ---------------------------------------------------------------------------
# Levels  (pre-defined difficulty so data is internally consistent)
# ---------------------------------------------------------------------------
def build_levels():
    levels = []
    for i in range(1, N_LEVELS + 1):
        # Difficulty increases with level number + some noise
        base_diff = i / N_LEVELS          # 0..1
        noise     = random.uniform(-0.08, 0.08)
        difficulty = max(0.05, min(0.98, base_diff + noise))

        # True completion rate driven by difficulty (harder → lower)
        true_completion = max(0.10, 1.0 - difficulty * 0.85)

        levels.append({
            "level_id":          i,
            "level_name":        f"Level {i:02d}",
            "world":             (i - 1) // 10 + 1,
            "grid_rows":         random.choice([6, 7, 8]),
            "grid_cols":         random.choice([6, 7, 8]),
            "target_count":      random.randint(1, 5),
            "move_limit":        random.randint(15, 60),
            "obstacle_density":  round(difficulty * 0.4, 3),
            "difficulty_score":  round(difficulty, 3),
            "true_completion":   round(true_completion, 3),   # internal ground truth
            "release_date":      (START_DATE + timedelta(days=i * 3)).strftime("%Y-%m-%d"),
        })
    return levels


# ---------------------------------------------------------------------------
# Players
# ---------------------------------------------------------------------------
def build_players():
    players = []
    for pid in range(1, N_PLAYERS + 1):
        reg_date = rand_date()
        segment  = random.choices(SEGMENTS, weights=[60, 30, 10])[0]
        players.append({
            "player_id":        pid,
            "country":          random.choice(COUNTRIES),
            "device":           random.choices(DEVICES, weights=[65, 35])[0],
            "segment":          segment,
            "registered_at":    reg_date.strftime("%Y-%m-%d %H:%M:%S"),
            "age_group":        random.choice(["13-17", "18-24", "25-34", "35-44", "45+"]),
            "is_payer":         1 if (segment == "hardcore" and random.random() < 0.4)
                                  or (segment == "mid-core" and random.random() < 0.15)
                                  else 0,
        })
    return players


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------
def build_sessions(players):
    sessions = []
    sid = 1
    player_dates = {p["player_id"]: datetime.strptime(p["registered_at"], "%Y-%m-%d %H:%M:%S")
                    for p in players}

    for _ in range(N_SESSIONS):
        pid      = random.randint(1, N_PLAYERS)
        reg_dt   = player_dates[pid]
        sess_dt  = rand_date(start=reg_dt)
        duration = random.randint(60, 1800)   # seconds
        sessions.append({
            "session_id":   sid,
            "player_id":    pid,
            "started_at":   sess_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "ended_at":     (sess_dt + timedelta(seconds=duration)).strftime("%Y-%m-%d %H:%M:%S"),
            "duration_sec": duration,
            "device":       random.choices(DEVICES, weights=[65, 35])[0],
        })
        sid += 1
    return sessions


# ---------------------------------------------------------------------------
# Level attempts
# ---------------------------------------------------------------------------
def build_attempts(players, levels, sessions):
    level_map   = {lv["level_id"]: lv for lv in levels}
    segment_map = {p["player_id"]: p["segment"] for p in players}
    session_ids = [s["session_id"] for s in sessions]
    session_dt  = {s["session_id"]: s["started_at"] for s in sessions}

    # Segment modifiers (hardcore players do better)
    seg_bonus = {"casual": -0.10, "mid-core": 0.0, "hardcore": 0.12}

    attempts = []
    aid = 1
    for _ in range(N_ATTEMPTS):
        pid     = random.randint(1, N_PLAYERS)
        lvl_id  = random.randint(1, N_LEVELS)
        level   = level_map[lvl_id]
        segment = segment_map.get(pid, "casual")

        comp_prob = min(0.95, max(0.05,
                    level["true_completion"] + seg_bonus[segment] + random.uniform(-0.05, 0.05)))
        success   = 1 if random.random() < comp_prob else 0

        moves_used = random.randint(
            int(level["move_limit"] * 0.5),
            int(level["move_limit"] * 1.1)
        ) if not success else random.randint(
            int(level["move_limit"] * 0.3),
            level["move_limit"]
        )
        time_spent = random.randint(20, 600)

        sess_id = random.choice(session_ids)
        attempts.append({
            "attempt_id":   aid,
            "player_id":    pid,
            "level_id":     lvl_id,
            "session_id":   sess_id,
            "started_at":   session_dt[sess_id],
            "success":      success,
            "moves_used":   moves_used,
            "time_spent_sec": time_spent,
            "boosters_used":  random.randint(0, 3) if not success else random.randint(0, 1),
        })
        aid += 1
    return attempts


# ---------------------------------------------------------------------------
# Events  (lightweight — just key events)
# ---------------------------------------------------------------------------
def build_events(attempts):
    events  = []
    eid     = 1
    ev_types = ["level_start", "level_complete", "level_fail",
                "booster_used", "ad_watched", "purchase"]

    for att in attempts[:100_000]:   # sample to keep file size manageable
        events.append({
            "event_id":   eid,
            "player_id":  att["player_id"],
            "session_id": att["session_id"],
            "event_type": "level_start",
            "level_id":   att["level_id"],
            "event_ts":   att["started_at"],
            "value":      None,
        })
        eid += 1
        result_type = "level_complete" if att["success"] else "level_fail"
        events.append({
            "event_id":   eid,
            "player_id":  att["player_id"],
            "session_id": att["session_id"],
            "event_type": result_type,
            "level_id":   att["level_id"],
            "event_ts":   att["started_at"],
            "value":      att["time_spent_sec"],
        })
        eid += 1
    return events


# ---------------------------------------------------------------------------
# Persist to CSV + SQLite
# ---------------------------------------------------------------------------
def save_csv(name, rows, fieldnames):
    path = os.path.join(CSV_DIR, f"{name}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"  Saved {len(rows):>8,} rows → {path}")


def save_sqlite(tables: dict):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    ddl = {
        "players": """CREATE TABLE players (
            player_id INTEGER PRIMARY KEY,
            country TEXT, device TEXT, segment TEXT,
            registered_at TEXT, age_group TEXT, is_payer INTEGER)""",
        "sessions": """CREATE TABLE sessions (
            session_id INTEGER PRIMARY KEY,
            player_id INTEGER, started_at TEXT, ended_at TEXT,
            duration_sec INTEGER, device TEXT)""",
        "levels": """CREATE TABLE levels (
            level_id INTEGER PRIMARY KEY,
            level_name TEXT, world INTEGER,
            grid_rows INTEGER, grid_cols INTEGER,
            target_count INTEGER, move_limit INTEGER,
            obstacle_density REAL, difficulty_score REAL,
            true_completion REAL, release_date TEXT)""",
        "level_attempts": """CREATE TABLE level_attempts (
            attempt_id INTEGER PRIMARY KEY,
            player_id INTEGER, level_id INTEGER, session_id INTEGER,
            started_at TEXT, success INTEGER,
            moves_used INTEGER, time_spent_sec INTEGER, boosters_used INTEGER)""",
        "events": """CREATE TABLE events (
            event_id INTEGER PRIMARY KEY,
            player_id INTEGER, session_id INTEGER,
            event_type TEXT, level_id INTEGER,
            event_ts TEXT, value REAL)""",
    }

    for tname, rows in tables.items():
        cur.execute(ddl[tname])
        if rows:
            cols = list(rows[0].keys())
            placeholders = ",".join(["?"] * len(cols))
            cur.executemany(
                f"INSERT INTO {tname} VALUES ({placeholders})",
                [tuple(r[c] for c in cols) for r in rows]
            )

    conn.commit()
    conn.close()
    print(f"\n  SQLite database → {DB_PATH}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("Generating data...")

    levels   = build_levels()
    players  = build_players()
    sessions = build_sessions(players)
    attempts = build_attempts(players, levels, sessions)
    events   = build_events(attempts)

    print("\nSaving CSVs:")
    save_csv("levels",         levels,   list(levels[0].keys()))
    save_csv("players",        players,  list(players[0].keys()))
    save_csv("sessions",       sessions, list(sessions[0].keys()))
    save_csv("level_attempts", attempts, list(attempts[0].keys()))
    save_csv("events",         events,   list(events[0].keys()))

    print("\nSaving SQLite:")
    save_sqlite({
        "levels":         levels,
        "players":        players,
        "sessions":       sessions,
        "level_attempts": attempts,
        "events":         events,
    })

    print("\nDone.")
