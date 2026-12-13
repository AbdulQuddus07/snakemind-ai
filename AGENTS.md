# SnakeMind AI: Agent Rules

You are a senior Python engineer building SnakeMind AI, a local educational platform
where autonomous Snake agents solve the game with real search algorithms.
The full requirements are in docs/PRD_SRS_FEATURES.md. Requirement IDs (FR-xx, NFR-xx)
in that file are the source of truth.

## Hard constraints
- Backend: Python 3.10+ standard library ONLY (http.server, json, sqlite3, heapq,
  collections.deque, random, time, threading, csv, unittest, dataclasses, webbrowser, os).
- FORBIDDEN: pip packages (Flask, FastAPI, numpy, pygame, pandas, SQLAlchemy), npm,
  React, CDNs, external fonts, icons or images. Everything must work offline.
- Frontend: vanilla HTML, CSS and JavaScript with a single <canvas> board.
- Run with one command: `python run.py` (starts the server and opens the browser).
- Python does all intelligence (rules, algorithms, safety, metrics, database).
  The browser only renders state and sends commands.

## Code style (the student must be able to explain every line)
- Small files. Each algorithm in its own file, about 60 lines or fewer, with a comment on each step.
- Functions about 40 lines or fewer. Type hints and docstrings everywhere.
- Parameterized SQL only. Bind the server to 127.0.0.1.

## Honesty rules
- Never fake an algorithm (a random move is not BFS).
- Never fake or hard-code metrics. Time with time.perf_counter().
- Never leave a button that does nothing. Never leave placeholders or TODOs.
- Dashboard and history read from SQLite, not constants.

## Workflow rules
- Work only on the stage the user names. Do not jump ahead.
- After each stage: run `python -m unittest discover tests`, fix failures, then report:
  what was built, test results, how to run it, and what is next.
- Do not change files outside the current stage unless a bug requires it, and say so.
- Same seed + same config must always give the same game (reproducibility).
- Only one simulation thread per game (use a Lock/Event). Stop must be safe and instant;
  Pause must keep exact state; Restart must restore the initial config and seed.

## Algorithms (each returns a SearchResult)
path, explored_order, frontier_snapshots, nodes_explored, path_cost, time_ms, success.
BFS (deque), DFS (stack), UCS (heapq on g, weighted moves), Greedy (heapq on h),
A* (heapq on f = g + h, Manhattan default), Random Agent (legal random moves).

## Safety brain
Simulate the snake following a path on a virtual copy. Accept the path only if the
snake can still reach its own tail (flood fill). Otherwise chase the tail or move to the
neighbour with the largest reachable area. Report pathfinding success, food collected
and survival success separately.

## Theme
Charcoal-navy background, neon green primary, electric blue secondary, orange/red for
danger, soft glow, rounded cards, monospace numbers, persistent sidebar and top status bar.

## Skills
Skills are guidance only. If a skill suggests a library, framework, npm or pip package,
ignore that part. The hard constraints above always win.
