"""CSV export, printable HTML report, and replay frame reconstruction."""

import csv
import html
import io
from typing import Any

from engine.game import GameEngine
from engine.state import GameConfig
from storage.db import Database


def build_csv_export(db: Database) -> str:
    """Export all stored games from SQLite as a CSV string using csv.writer."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "created_at",
            "mode",
            "algorithm",
            "seed",
            "score",
            "food_collected",
            "steps",
            "result",
            "duration_ms",
        ]
    )
    for row in db.export_all_games():
        writer.writerow(
            [
                row["id"],
                row["created_at"],
                row["mode"],
                row["algorithm"],
                row["seed"],
                row["score"],
                row["food_collected"],
                row["steps"],
                row["result"],
                row["duration_ms"],
            ]
        )
    return output.getvalue()


def build_replay_payload(game: dict[str, Any]) -> dict[str, Any]:
    """Reconstruct exact initial board and per-step frames for Replay Theatre."""
    cfg_dict = dict(game.get("config") or {})
    allowed = {
        k: v
        for k, v in cfg_dict.items()
        if k in GameConfig.__dataclass_fields__
    }
    if game.get("seed") is not None:
        allowed["seed"] = game["seed"]
    engine = GameEngine(GameConfig(**allowed))
    frames = [engine.state.to_dict()]
    for ev in game.get("events", []):
        if engine.state.game_over:
            break
        engine.step(ev["move"])
        frames.append(engine.state.to_dict())
    return {
        **game,
        "initial_board": frames[0],
        "frames": frames,
    }


def build_printable_report_html(db: Database) -> str:
    """Generate a clean, print-friendly light HTML report from SQLite data."""
    stats = db.get_analytics()
    games = db.export_all_games()[:50]
    algo_rows = "".join(
        f"<tr><td>{html.escape(str(r['algorithm']).upper())}</td>"
        f"<td>{r['games']}</td><td>{r['avg_score']}</td>"
        f"<td>{r['avg_food']}</td><td>{r['win_rate']}%</td>"
        f"<td>{r['avg_duration_ms']}</td></tr>"
        for r in stats["per_algorithm"]
    )
    game_rows = "".join(
        f"<tr><td>{g['id']}</td><td>{html.escape(str(g['algorithm']).upper())}</td>"
        f"<td>{html.escape(str(g['mode']))}</td><td>{g['score']}</td>"
        f"<td>{g['food_collected']}</td><td>{g['steps']}</td>"
        f"<td>{html.escape(str(g['result']))}</td></tr>"
        for g in games
    )
    best_algo = html.escape(str(stats["best_algorithm"] or "—").upper())
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>SnakeMind AI — Performance Report</title>
  <style>
    body {{ font-family: system-ui, -apple-system, Segoe UI, sans-serif; color: #111827; margin: 32px; background: #fff; }}
    h1, h2 {{ margin: 0 0 10px; }}
    .sub {{ color: #4b5563; margin-bottom: 20px; }}
    .cards {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin-bottom: 24px; }}
    .card {{ border: 1px solid #d1d5db; border-radius: 8px; padding: 12px; }}
    .label {{ font-size: 12px; color: #6b7280; }}
    .val {{ font-size: 20px; font-weight: 700; margin-top: 4px; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 24px; font-size: 13px; }}
    th, td {{ border: 1px solid #d1d5db; padding: 7px 10px; text-align: left; }}
    th {{ background: #f3f4f6; }}
    .no-print {{ margin-bottom: 18px; }}
    @media print {{ .no-print {{ display: none; }} body {{ margin: 12px; }} }}
  </style>
</head>
<body>
  <div class="no-print">
    <button onclick="window.print()">Print / Save as PDF</button>
  </div>
  <h1>SnakeMind AI — Performance Report</h1>
  <p class="sub">Generated directly from local SQLite database</p>
  <div class="cards">
    <div class="card"><div class="label">Total Games</div><div class="val">{stats['total_games']}</div></div>
    <div class="card"><div class="label">Win Rate</div><div class="val">{stats['win_rate']}%</div></div>
    <div class="card"><div class="label">Best Score</div><div class="val">{stats['best_score']}</div></div>
    <div class="card"><div class="label">Best Algorithm</div><div class="val">{best_algo}</div></div>
    <div class="card"><div class="label">Avg Nodes Explored</div><div class="val">{stats['avg_nodes_explored']}</div></div>
  </div>
  <h2>Per-Algorithm Averages</h2>
  <table>
    <thead><tr><th>Algorithm</th><th>Games</th><th>Avg Score</th><th>Avg Food</th><th>Win Rate</th><th>Avg Duration (ms)</th></tr></thead>
    <tbody>{algo_rows or '<tr><td colspan="6">No games recorded yet.</td></tr>'}</tbody>
  </table>
  <h2>Recent Games (Up to 50)</h2>
  <table>
    <thead><tr><th>ID</th><th>Algorithm</th><th>Mode</th><th>Score</th><th>Food</th><th>Steps</th><th>Result</th></tr></thead>
    <tbody>{game_rows or '<tr><td colspan="7">No games recorded yet.</td></tr>'}</tbody>
  </table>
</body>
</html>"""
