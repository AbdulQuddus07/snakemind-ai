"""SQLite persistence for games, algorithm runs, move events, presets, and achievements."""

from contextlib import closing
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any

DEFAULT_DB_PATH = os.path.join("data", "snakemind.db")

_SORT_COLUMNS: dict[str, str] = {
    "id": "id",
    "created_at": "created_at",
    "score": "score",
    "food_collected": "food_collected",
    "steps": "steps",
    "duration_ms": "duration_ms",
}

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    mode TEXT NOT NULL,
    algorithm TEXT NOT NULL,
    seed INTEGER,
    config_json TEXT NOT NULL,
    score INTEGER NOT NULL,
    food_collected INTEGER NOT NULL,
    steps INTEGER NOT NULL,
    result TEXT NOT NULL,
    duration_ms REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL,
    algorithm TEXT NOT NULL,
    nodes_explored INTEGER NOT NULL,
    path_length INTEGER NOT NULL,
    path_cost REAL NOT NULL,
    time_ms REAL NOT NULL,
    success INTEGER NOT NULL,
    FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL,
    step INTEGER NOT NULL,
    move TEXT NOT NULL,
    event_type TEXT NOT NULL,
    FOREIGN KEY (game_id) REFERENCES games(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS presets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    config_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS achievements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    unlocked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_game_id ON runs(game_id);
CREATE INDEX IF NOT EXISTS idx_events_game_id ON events(game_id);
CREATE INDEX IF NOT EXISTS idx_games_algo_score ON games(algorithm, score DESC);
"""


def _utc_now() -> str:
    """Return current UTC ISO-8601 timestamp string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """Thread-safe SQLite wrapper using parameterized queries only."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        """Create database directory/file if missing and initialize schema."""
        self.db_path = db_path
        parent = os.path.dirname(db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        """Open a SQLite connection with Row factory and foreign keys enabled."""
        conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        """Create required tables if they do not exist."""
        with self._lock, closing(self._connect()) as conn:
            with conn:
                conn.executescript(_SCHEMA_SQL)

    def save_game(
        self,
        *,
        mode: str,
        algorithm: str,
        seed: int | None,
        config: dict[str, Any],
        score: int,
        food_collected: int,
        steps: int,
        result: str,
        duration_ms: float,
        runs: list[dict[str, Any]] | None = None,
        events: list[dict[str, Any]] | None = None,
    ) -> int:
        """Persist a completed game, its run metrics, and move events atomically."""
        created_at = _utc_now()
        config_json = json.dumps(config, sort_keys=True)
        with self._lock, closing(self._connect()) as conn:
            with conn:
                cur = conn.execute(
                    """
                    INSERT INTO games (
                        created_at, mode, algorithm, seed, config_json,
                        score, food_collected, steps, result, duration_ms
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        created_at,
                        mode,
                        algorithm,
                        seed,
                        config_json,
                        score,
                        food_collected,
                        steps,
                        result,
                        round(duration_ms, 3),
                    ),
                )
                game_id = int(cur.lastrowid)
                self._insert_runs(conn, game_id, runs or [])
                self._insert_events(conn, game_id, events or [])
                return game_id

    def _insert_runs(
        self, conn: sqlite3.Connection, game_id: int, runs: list[dict[str, Any]]
    ) -> None:
        """Insert search run rows linked to game_id."""
        if not runs:
            return
        rows = [
            (
                game_id,
                str(r["algorithm"]),
                int(r["nodes_explored"]),
                int(r["path_length"]),
                float(r["path_cost"]),
                float(r["time_ms"]),
                1 if r["success"] else 0,
            )
            for r in runs
        ]
        conn.executemany(
            """
            INSERT INTO runs (
                game_id, algorithm, nodes_explored, path_length, path_cost, time_ms, success
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

    def _insert_events(
        self, conn: sqlite3.Connection, game_id: int, events: list[dict[str, Any]]
    ) -> None:
        """Insert compact move event rows linked to game_id."""
        if not events:
            return
        rows = [
            (game_id, int(e["step"]), str(e["move"]), str(e["event_type"]))
            for e in events
        ]
        conn.executemany(
            "INSERT INTO events (game_id, step, move, event_type) VALUES (?, ?, ?, ?)",
            rows,
        )

    def get_history(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        algorithm: str | None = None,
        mode: str | None = None,
        result: str | None = None,
        search: str | None = None,
        sort: str = "id",
        order: str = "DESC",
    ) -> dict[str, Any]:
        """Return paginated, filtered game records and total count."""
        where_sql, params = self._build_filters(algorithm, mode, result, search)
        col = _SORT_COLUMNS.get(sort, "id")
        direction = "ASC" if str(order).upper() == "ASC" else "DESC"
        safe_limit = max(1, min(int(limit), 200))
        safe_offset = max(0, int(offset))
        with self._lock, closing(self._connect()) as conn:
            total_row = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM games {where_sql}", params
            ).fetchone()
            rows = conn.execute(
                f"SELECT * FROM games {where_sql} ORDER BY {col} {direction} LIMIT ? OFFSET ?",
                [*params, safe_limit, safe_offset],
            ).fetchall()
        return {
            "total": int(total_row["cnt"]) if total_row else 0,
            "limit": safe_limit,
            "offset": safe_offset,
            "games": [self._row_to_game(row) for row in rows],
        }

    def _build_filters(
        self,
        algorithm: str | None,
        mode: str | None,
        result: str | None,
        search: str | None,
    ) -> tuple[str, list[Any]]:
        """Construct parameterized WHERE clause for game history queries."""
        clauses: list[str] = []
        params: list[Any] = []
        if algorithm:
            clauses.append("algorithm = ?")
            params.append(algorithm)
        if mode:
            clauses.append("mode = ?")
            params.append(mode)
        if result:
            clauses.append("result = ?")
            params.append(result)
        if search:
            clauses.append("(algorithm LIKE ? OR result LIKE ? OR CAST(seed AS TEXT) LIKE ?)")
            term = f"%{search}%"
            params.extend([term, term, term])
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return where_sql, params

    def _row_to_game(self, row: sqlite3.Row) -> dict[str, Any]:
        """Convert a games table row into a JSON-friendly dictionary."""
        item = dict(row)
        item["config"] = json.loads(item.pop("config_json"))
        return item

    def get_game_details(self, game_id: int) -> dict[str, Any] | None:
        """Return a game record along with its runs and events, or None if missing."""
        with self._lock, closing(self._connect()) as conn:
            row = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            if row is None:
                return None
            runs = conn.execute(
                "SELECT * FROM runs WHERE game_id = ? ORDER BY id ASC", (game_id,)
            ).fetchall()
            events = conn.execute(
                "SELECT * FROM events WHERE game_id = ? ORDER BY step ASC, id ASC",
                (game_id,),
            ).fetchall()
        game = self._row_to_game(row)
        game["runs"] = [dict(r) for r in runs]
        game["events"] = [dict(e) for e in events]
        return game

    def delete_game(self, game_id: int) -> bool:
        """Delete a game and its cascaded runs/events; return True if deleted."""
        with self._lock, closing(self._connect()) as conn:
            with conn:
                cur = conn.execute("DELETE FROM games WHERE id = ?", (game_id,))
                return cur.rowcount > 0

    def save_preset(self, name: str, config: dict[str, Any]) -> dict[str, Any]:
        """Insert or update a named board preset and return the stored record."""
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Preset name cannot be empty.")
        created_at = _utc_now()
        config_json = json.dumps(config, sort_keys=True)
        with self._lock, closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO presets (name, config_json, created_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(name) DO UPDATE SET
                        config_json = excluded.config_json,
                        created_at = excluded.created_at
                    """,
                    (clean_name, config_json, created_at),
                )
                row = conn.execute(
                    "SELECT * FROM presets WHERE name = ?", (clean_name,)
                ).fetchone()
        assert row is not None
        return self._row_to_preset(row)

    def list_presets(self) -> list[dict[str, Any]]:
        """Return all saved board presets ordered newest first."""
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM presets ORDER BY id DESC"
            ).fetchall()
        return [self._row_to_preset(row) for row in rows]

    def get_preset(self, preset_id: int) -> dict[str, Any] | None:
        """Return a single preset by id, or None if not found."""
        with self._lock, closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM presets WHERE id = ?", (preset_id,)
            ).fetchone()
        return self._row_to_preset(row) if row is not None else None

    def delete_preset(self, preset_id: int) -> bool:
        """Delete a preset by id; return True if a row was removed."""
        with self._lock, closing(self._connect()) as conn:
            with conn:
                cur = conn.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
                return cur.rowcount > 0

    def _row_to_preset(self, row: sqlite3.Row) -> dict[str, Any]:
        """Convert a presets table row into a JSON-friendly dictionary."""
        item = dict(row)
        item["config"] = json.loads(item.pop("config_json"))
        return item

    def list_tables(self) -> list[str]:
        """Return existing user table names in the database."""
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        return sorted(str(r["name"]) for r in rows)

    def get_analytics(self) -> dict[str, Any]:
        """Compute aggregate dashboard statistics directly from SQLite."""
        with self._lock, closing(self._connect()) as conn:
            summary = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_games,
                    COALESCE(MAX(score), 0) AS best_score,
                    SUM(CASE WHEN result IN ('won', 'board_full') THEN 1 ELSE 0 END) AS wins
                FROM games
                """
            ).fetchone()
            nodes_row = conn.execute(
                "SELECT COALESCE(AVG(nodes_explored), 0.0) AS avg_nodes FROM runs"
            ).fetchone()
            algo_rows = conn.execute(
                """
                SELECT
                    g.algorithm AS algorithm,
                    COUNT(*) AS games,
                    ROUND(AVG(g.score), 2) AS avg_score,
                    ROUND(AVG(g.food_collected), 2) AS avg_food,
                    ROUND(AVG(g.steps), 2) AS avg_steps,
                    ROUND(100.0 * SUM(CASE WHEN g.result IN ('won', 'board_full') THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_rate,
                    ROUND(AVG(g.duration_ms), 2) AS avg_duration_ms
                FROM games g
                GROUP BY g.algorithm
                ORDER BY avg_score DESC, games DESC
                """
            ).fetchall()
            recent_rows = conn.execute(
                """
                SELECT id, created_at, algorithm, score, food_collected, steps
                FROM games
                ORDER BY id DESC
                LIMIT 30
                """
            ).fetchall()

        total = int(summary["total_games"]) if summary else 0
        wins = int(summary["wins"] or 0) if summary else 0
        per_algo = [dict(r) for r in algo_rows]
        best_algo = per_algo[0]["algorithm"] if per_algo else None
        return {
            "total_games": total,
            "win_rate": round((100.0 * wins / total), 1) if total > 0 else 0.0,
            "best_score": int(summary["best_score"]) if summary else 0,
            "best_algorithm": best_algo,
            "avg_nodes_explored": round(float(nodes_row["avg_nodes"]), 2) if nodes_row else 0.0,
            "per_algorithm": per_algo,
            "games_over_time": [dict(r) for r in reversed(recent_rows)],
        }

    def get_leaderboard(self) -> dict[str, Any]:
        """Return the five SQLite-backed leaderboard rankings."""
        with self._lock, closing(self._connect()) as conn:
            top_score = conn.execute(
                "SELECT id, algorithm, mode, score, food_collected, steps, result, created_at "
                "FROM games ORDER BY score DESC, food_collected DESC, id DESC LIMIT 10"
            ).fetchall()
            top_food = conn.execute(
                "SELECT id, algorithm, mode, score, food_collected, steps, result, created_at "
                "FROM games ORDER BY food_collected DESC, score DESC, id DESC LIMIT 10"
            ).fetchall()
            top_survival = conn.execute(
                "SELECT id, algorithm, mode, score, food_collected, steps, result, created_at "
                "FROM games ORDER BY steps DESC, score DESC, id DESC LIMIT 10"
            ).fetchall()
            best_algo = conn.execute(
                """
                SELECT algorithm, COUNT(*) AS games, ROUND(AVG(score), 2) AS avg_score,
                       MAX(score) AS best_score, ROUND(AVG(food_collected), 2) AS avg_food
                FROM games
                GROUP BY algorithm
                ORDER BY avg_score DESC, best_score DESC
                """
            ).fetchall()
            human_vs_ai = conn.execute(
                """
                SELECT mode, COUNT(*) AS games, ROUND(AVG(score), 2) AS avg_score,
                       MAX(score) AS best_score, ROUND(AVG(food_collected), 2) AS avg_food,
                       ROUND(AVG(steps), 2) AS avg_steps
                FROM games
                GROUP BY mode
                ORDER BY mode ASC
                """
            ).fetchall()
        return {
            "highest_score": [dict(r) for r in top_score],
            "most_food": [dict(r) for r in top_food],
            "longest_survival": [dict(r) for r in top_survival],
            "best_algorithm": [dict(r) for r in best_algo],
            "human_vs_ai": [dict(r) for r in human_vs_ai],
        }

    def export_all_games(self) -> list[dict[str, Any]]:
        """Return all games ordered newest first for CSV/HTML reporting."""
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id, created_at, mode, algorithm, seed, score, food_collected, steps, result, duration_ms "
                "FROM games ORDER BY id DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_total_food_collected(self) -> int:
        """Return cumulative food collected across all saved games."""
        with self._lock, closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(food_collected), 0) AS total_food FROM games"
            ).fetchone()
        return int(row["total_food"]) if row else 0

    def unlock_achievement(self, name: str) -> dict[str, Any] | None:
        """Unlock a named achievement once; return record if newly unlocked else None."""
        clean = name.strip()
        if not clean:
            raise ValueError("Achievement name cannot be empty.")
        unlocked_at = _utc_now()
        with self._lock, closing(self._connect()) as conn:
            with conn:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO achievements (name, unlocked_at) VALUES (?, ?)",
                    (clean, unlocked_at),
                )
                if cur.rowcount == 0:
                    return None
                row = conn.execute(
                    "SELECT * FROM achievements WHERE name = ?", (clean,)
                ).fetchone()
        return dict(row) if row else None

    def list_achievements(self) -> list[dict[str, Any]]:
        """Return all unlocked achievements ordered chronologically."""
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM achievements ORDER BY id ASC"
            ).fetchall()
        return [dict(r) for r in rows]
