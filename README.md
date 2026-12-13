# SnakeMind AI

SnakeMind AI is an offline, local educational platform where autonomous Snake agents solve the game using classical AI search algorithms (**BFS, DFS, UCS, Greedy Best-First Search, A\***, and a **Random** baseline). Built with **Python 3.10+ standard library only** on the backend and **vanilla HTML, CSS, and JavaScript** on the frontend, it makes every search decision visible, measurable, and explainable line by line.

## Requirements
- **Python 3.10 or newer** (standard library only — zero `pip` packages, zero `npm`, zero CDNs, works 100% offline).
- Any modern web browser (Chrome, Edge, or Firefox).

## How to Run
```bash
python run.py
```
This starts the local `ThreadingHTTPServer` on `http://127.0.0.1:8000/`, creates `data/snakemind.db` automatically if missing, and opens your default browser.

Optional flags:
- `python run.py --port 8080` — use a custom port on `127.0.0.1`.
- `python run.py --no-browser` — start the server without opening a browser tab.

## How to Run Tests
```bash
cd C:\Temp
git clone https://github.com/AbdulQuddus07/snakemind-ai.git
cd snakemind-ai
python -m unittest discover tests
python run.py
```

## Project Structure
```text
AI-LAB-PROJECT-SnakeMindAI/
├── run.py                      # One-command launcher (server + webbrowser)
├── server.py                   # ThreadingHTTPServer, static serving, JSON & SSE API
├── simulation.py               # Single-thread Lock/Event controller & DB save hook
├── engine/
│   ├── state.py                # Point, DIRECTIONS, GameConfig, GameState, StepResult
│   └── game.py                 # GameEngine, step(), collisions, seeding, validation
├── algorithms/
│   ├── base.py                 # SearchResult and shared legal-neighbor helpers
│   ├── heuristics.py           # Selectable Manhattan, Euclidean, and Chebyshev
│   ├── bfs.py                  # Breadth-First Search (collections.deque)
│   ├── dfs.py                  # Depth-First Search (LIFO stack)
│   ├── ucs.py                  # Uniform Cost Search (heapq on g(n))
│   ├── greedy.py               # Greedy Best-First Search (heapq on h(n))
│   ├── astar.py                # A* Search (heapq on f(n) = g(n) + h(n))
│   ├── random_agent.py         # Random legal-move baseline
│   └── safety.py               # Virtual snake simulation, flood fill, tail fallback
├── analytics/
│   ├── race.py                 # Headless race, N-game benchmark, AI vs Human duel
│   └── reports.py              # CSV export, replay builder, printable HTML report
├── storage/
│   └── db.py                   # SQLite schema & parameterized queries
├── web/
│   ├── index.html              # Single-page dark neon interface
│   ├── styles.css              # Charcoal-navy & neon green/blue theme + print/present
│   ├── app.js                  # Arena canvas, X-ray scrubber, heatmap, tooltip, Why panel
│   ├── editor.js               # Drag-and-drop Level Editor & preset manager
│   ├── race.js                 # Algorithm Race, AI vs Human duel, Benchmark charts
│   ├── analytics.js            # Dashboard, History/Replay Theatre, Leaderboard, Reports
│   └── learn.js                # AI Lab cards & interactive Learn / PEAS explorer
├── docs/
│   ├── PRD_SRS_FEATURES.md     # Full PRD, SRS, and requirement IDs
│   ├── VIVA_GUIDE.md           # 25 viva Q&A for oral defense
│   └── DEMO_SCRIPT.md          # 2-minute live presentation script
└── tests/                      # Unit and integration tests (unittest)
```

## Key Features
- **Game Arena & Controls**: Manual mode (Arrows/WASD) and AI mode with Start, Pause, Resume, Stop, Step, Restart, Reset, live speed slider, and keyboard shortcuts (`Space`, `S`, `R`, `H`, `P`, `1`–`6`).
- **6 Real Search Algorithms + Safety Brain**: Virtual snake path simulation with flood-fill tail-reachability checks and tail-chase / largest-area fallbacks.
- **Search X-Ray & Explanations**: Expansion animation, frame-by-frame scrubber, expansion/f(n) heatmap, cell hover tooltips (`g`, `h`, `f`, `parent`, `order`), and plain-English `"Why This Move?"` + top-5 frontier queue.
- **Level Editor**: Click-to-place, drag-paint walls, atomic drag-to-move food/head, right-click erase, click-head rotate, Python-side validation, Random Board, Clear, Save/Load Presets, and Share Seed.
- **Race, Duel & Benchmark**: Up to 5 algorithms racing side-by-side on identical seeded boards, AI vs Human split-screen duel, and reproducible headless benchmarks (`seed+0..seed+N-1`).
- **Analytics, Replay & Reports**: SQLite-backed Dashboard, searchable/paginated History with Replay Theatre, 5-category Leaderboard, Achievements, CSV export, and printable HTML/PDF reports.
- **AI Lab & Learn / PEAS**: Per-algorithm complexity/pseudocode cards (`Run Once on This Board`), interactive PEAS concept map, Presentation mode (`P`), WebAudio beeps, particle bursts, and screen shake.
