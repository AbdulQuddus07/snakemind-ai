# SnakeMind AI — PRD, SRS & Feature Specification

Version 1.0 · December 2026 · Artificial Intelligence Lab Project (3rd Semester)

## Part 1 — Product Requirements Document (PRD)

### 1.1 Product overview

SnakeMind AI is a local, offline educational platform in which autonomous Snake agents solve the game using classical search algorithms: BFS, DFS, Uniform Cost Search, Greedy Best-First Search and A*. Users can also play manually, design their own boards with drag and drop, watch exactly how each algorithm thinks, and compare algorithms on identical, seeded boards.

The product is built with **pure Python 3 (standard library only)** for the backend and **vanilla HTML, CSS and JavaScript** for the frontend. It starts with one command (`python run.py`) and needs no installation, internet connection or third-party package.

### 1.2 Problem statement

Students learn search algorithms from pseudocode and static diagrams, so they often cannot see why BFS is optimal, why DFS wanders, or how a heuristic changes A*. Existing visualizers are either too simple (a path on an empty grid) or too complex to explain in a viva because they hide logic inside frameworks.

SnakeMind AI closes that gap with a real game environment where every algorithm decision is visible, measurable and explainable line by line.

### 1.3 Goals and non-goals

**Goals**

- Demonstrate genuine, correctly implemented search algorithms inside a playable game.
- Make the internal behaviour of each algorithm visible (explored cells, frontier, g/h/f values).
- Produce real, reproducible performance data for fair algorithm comparison.
- Show that the shortest path is not always the safest path (collision-aware planning).
- Be fully explainable by the student: small files, standard library only, commented code.
- Look and feel like a polished product, suitable for a live demo.

**Non-goals**

- Online multiplayer, user accounts with passwords, or cloud hosting.
- Machine learning or reinforcement learning agents.
- Mobile-native apps.
- Use of any external library, CDN, font or image.

### 1.4 Target users

| Persona | Description | Main need |
|---|---|---|
| Student presenter | 3rd-semester student demonstrating the project | One-command start, impressive visuals, clear viva material |
| Teacher / examiner | Evaluates correctness and understanding | Genuine algorithms, measurable metrics, mapping to PEAS and state-space concepts |
| Classmate / learner | Explores algorithms interactively | Step-by-step mode, simple explanations, ability to build custom boards |

### 1.5 Success metrics

| Metric | Target |
|---|---|
| Startup | Running in the browser within 5 seconds of `python run.py` |
| Algorithm correctness | 100% of unit tests pass; BFS and A* path lengths match on uniform-cost boards |
| Reproducibility | Same seed and configuration always produce the identical game |
| Responsiveness | Board renders at 60 FPS on a 30×30 grid on a typical laptop |
| Explainability | Every algorithm file is under about 60 lines and fully commented |
| Demo readiness | A complete demo can be run in 2 minutes without errors |

### 1.6 Scope

**MVP (must have)**

- Game engine with snake, food, obstacles, collisions, scoring and seeded boards.
- BFS, DFS, UCS, Greedy Best-First, A* and Random Agent.
- Arena with Start, Stop, Pause, Resume, Step, Restart and Reset controls.
- Drag-and-drop level editor.
- Search visualization (explored cells, frontier, path).
- SQLite storage of games and metrics; history page.
- Algorithm comparison on identical boards.

**Version 1.1 (should have)**

- Algorithm race with up to five boards, AI vs AI vs Human.
- Heatmap mode, hover tooltips, "Why this move?" panel.
- Replay theatre, leaderboard, benchmark mode.
- CSV export and printable report.
- Learn / PEAS page and viva guide.

**Stretch (nice to have)**

- Presentation mode, sound effects, particles, achievements.

### 1.7 Assumptions and constraints

- Python 3.10 or newer and a modern browser (Chrome, Edge or Firefox) are installed.
- The application runs on `localhost` only.
- Only the Python standard library is allowed on the backend; no npm or pip packages.
- All intelligence (algorithms, rules, metrics, database) lives in Python; the browser only renders state and sends commands.

### 1.8 Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Server-Sent Events are unreliable on some setups | Live view stops updating | Fall back to short polling (200 ms) |
| Duplicate simulation loops after rapid clicks | Corrupted game state | One simulation thread per game guarded by a lock and an event |
| BFS path is unsafe for a long snake | Snake traps itself | Virtual-snake check and tail-reachability fallback |
| Scope too large for the deadline | Incomplete demo | Staged build order; MVP first, stretch last |
| Teacher asks about code the student cannot explain | Lower viva marks | Small files, comments, VIVA_GUIDE.md with 25 Q&A |

### 1.9 Milestones

| Stage | Deliverable |
|---|---|
| 1 | Game engine and unit tests |
| 2 | BFS, DFS, UCS, Greedy, A*, Random with tests |
| 3 | Safety logic (flood fill, tail check, fallback) |
| 4 | Server, SQLite storage, `run.py` |
| 5 | Canvas renderer, arena, controls |
| 6 | Search X-ray, heatmap, explanation panel |
| 7 | Drag-and-drop level editor |
| 8 | Race, AI vs Human, benchmark |
| 9 | History, replay, leaderboard, reports |
| 10 | Learn page, presentation mode, polish |
| 11 | Full test pass, README, viva guide, demo script |

## Part 2 — Software Requirements Specification (SRS)

### 2.1 Introduction

**Purpose.** This section defines the functional and non-functional requirements of SnakeMind AI so that it can be designed, built, tested and verified.

**Intended audience.** The student developer, the coding agent used to generate the code, and the evaluating teacher.

**Definitions.**

| Term | Meaning |
|---|---|
| State | Snake body positions, direction, food, obstacles and score at one moment |
| Frontier | Nodes discovered but not yet expanded |
| g(n) | Cost from the start node to node n |
| h(n) | Heuristic estimate from n to the goal |
| f(n) | g(n) + h(n), used by A* |
| SSE | Server-Sent Events, a one-way live stream from server to browser |
| Seed | Integer that makes random generation reproducible |

### 2.2 Overall description

**Product perspective.** A self-contained client–server application. The Python server owns all state and logic; the browser is a thin visual client. They communicate through JSON over HTTP, with an SSE stream for live updates.

**Architecture**

| Layer | Technology | Responsibility |
|---|---|---|
| Presentation | HTML, CSS, JavaScript, `<canvas>` | Rendering, input, charts |
| Application | `http.server` (ThreadingHTTPServer) | Routing, JSON API, SSE stream, simulation threads |
| Domain | `engine/`, `algorithms/` | Game rules, search algorithms, safety logic |
| Persistence | `sqlite3` | Games, runs, events, presets, achievements |
| Analytics | `analytics/` with `csv` | Statistics, CSV export, printable HTML report |

**Operating environment.** Windows, macOS or Linux; Python 3.10+; any modern browser; no internet required.

**Design constraints.** Standard library only; no CDN, external fonts or images; each function about 40 lines or fewer; type hints and docstrings throughout.

### 2.3 Functional requirements

Priority: **M** = must, **S** = should, **C** = could.

**Game engine**

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | The system shall maintain a configurable grid (width, height) with snake, food and obstacles. | M |
| FR-02 | The system shall advance the game one tick at a time through a single `step()` function. | M |
| FR-03 | The system shall detect wall, obstacle and self collisions, each individually switchable. | M |
| FR-04 | The system shall grow the snake and increase the score when food is eaten. | M |
| FR-05 | The system shall support multiple food items and optional respawn. | S |
| FR-06 | The system shall end the game on collision, full board, or maximum step count. | M |
| FR-07 | The system shall generate identical boards and food sequences for the same seed. | M |
| FR-08 | The system shall reject invalid placements (food on snake or wall, wall on snake). | M |

**Algorithms**

| ID | Requirement | Priority |
|---|---|---|
| FR-10 | The system shall implement BFS using a queue and return the shortest path on an unweighted grid. | M |
| FR-11 | The system shall implement DFS using a stack and return any valid path. | M |
| FR-12 | The system shall implement UCS using a priority queue ordered by g(n) with non-uniform move costs. | M |
| FR-13 | The system shall implement Greedy Best-First Search ordered by h(n). | M |
| FR-14 | The system shall implement A* ordered by f(n) = g(n) + h(n) with Manhattan distance as default. | M |
| FR-15 | The system shall implement a Random Agent that selects legal moves as a baseline. | M |
| FR-16 | Every algorithm shall return path, explored order, frontier snapshots, nodes explored, path cost, execution time and success flag. | M |
| FR-17 | Execution time shall be measured with `time.perf_counter()`; no metric may be hard-coded or fabricated. | M |
| FR-18 | The system shall allow the heuristic for Greedy and A* to be selected. | S |

**Safety (survival brain)**

| ID | Requirement | Priority |
|---|---|---|
| FR-20 | Before committing to a path, the system shall simulate the snake following it on a virtual copy. | M |
| FR-21 | The system shall accept a path only if the snake can still reach its own tail afterwards (flood-fill check). | M |
| FR-22 | If no safe path to food exists, the system shall fall back to tail-chasing or the move leading to the largest reachable area. | M |
| FR-23 | The system shall report pathfinding success, food collected and survival success as three separate results. | M |

**Simulation control**

| ID | Requirement | Priority |
|---|---|---|
| FR-30 | Start shall begin a simulation with the selected algorithm and configuration. | M |
| FR-31 | Pause shall preserve the exact state; Resume shall continue from it. | M |
| FR-32 | Stop shall terminate the simulation thread safely and immediately. | M |
| FR-33 | Step shall advance exactly one logical move. | M |
| FR-34 | Restart shall restore the initial configuration and seed; Reset shall restore default settings. | M |
| FR-35 | The system shall prevent more than one simulation loop per game. | M |
| FR-36 | The user shall be able to change speed while the simulation is running. | S |

**Visualization and editor**

| ID | Requirement | Priority |
|---|---|---|
| FR-40 | The UI shall draw the board on a canvas with distinct colours for head, body, food, obstacles, explored cells, frontier, current node, goal and final path, plus a legend. | M |
| FR-41 | The UI shall animate the search step by step with play, pause, step, back and a scrubber. | M |
| FR-42 | The UI shall provide a heatmap by expansion order or f(n) and hover tooltips showing g, h, f, parent and order. | S |
| FR-43 | The UI shall show a plain-English "Why this move?" explanation and live priority-queue contents. | S |
| FR-44 | The editor shall support placing food, walls and the snake head by click, drag-painting walls, dragging objects to move them, right-click erase, and setting direction. | M |
| FR-45 | The editor shall provide Random Board, Clear, Save Preset, Load Preset and Share Seed. | S |

**Modes, history and reporting**

| ID | Requirement | Priority |
|---|---|---|
| FR-50 | Manual mode shall accept arrow keys and WASD. | M |
| FR-51 | The race mode shall run up to five algorithms on an identical board and seed with a live scoreboard and winner banner. | S |
| FR-52 | AI vs Human mode shall show a split screen on the same seeded board. | S |
| FR-53 | Benchmark mode shall run N games per algorithm headlessly and display averaged real statistics with charts. | S |
| FR-54 | Each completed game shall be stored in SQLite with a compact move log. | M |
| FR-55 | The history page shall support search, filters, sorting, pagination, replay and delete. | M |
| FR-56 | The replay shall support speed control and a timeline scrubber. | S |
| FR-57 | The leaderboard shall rank highest score, most food, longest survival, best algorithm and human vs AI. | S |
| FR-58 | The system shall export CSV and a print-friendly HTML report usable with Print → Save as PDF. | S |
| FR-59 | The Learn page shall map PEAS, state space, initial state, goal test, transition model, path cost and heuristics to the game. | S |

### 2.4 Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Portability | Runs on Windows, macOS and Linux with Python 3.10+ only. |
| NFR-02 | Offline | Works with no internet; no CDN or external asset. |
| NFR-03 | Startup | One command: `python run.py`; the browser opens automatically. |
| NFR-04 | Performance | A single search on a 30×30 grid completes in under 50 ms; UI keeps 60 FPS. |
| NFR-05 | Reliability | Stop, pause and restart never deadlock or create duplicate loops; client disconnects are handled gracefully. |
| NFR-06 | Correctness | Algorithms are genuine implementations verified by unit tests; no fake metrics. |
| NFR-07 | Reproducibility | Identical seed and config produce identical results. |
| NFR-08 | Security | Local-only binding (127.0.0.1); parameterized SQL only; input validation on every endpoint. |
| NFR-09 | Maintainability | Small modules, type hints, docstrings, functions of about 40 lines or fewer. |
| NFR-10 | Usability | Keyboard shortcuts, consistent dark neon theme, responsive layout, clear error messages. |
| NFR-11 | Explainability | Each algorithm file is about 60 lines with line-level comments. |

### 2.5 External interface requirements

**HTTP API**

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/new` | Create a game from a configuration |
| POST | `/api/start`, `/api/stop`, `/api/pause`, `/api/resume`, `/api/step`, `/api/restart` | Simulation control |
| POST | `/api/config` | Apply game rules and settings |
| POST | `/api/place` | Place or erase food, walls and snake |
| POST | `/api/race` | Run an algorithm race |
| POST | `/api/benchmark` | Run headless benchmark |
| GET | `/api/state` | Current game state |
| GET | `/api/stream` | Live SSE updates |
| GET | `/api/history` | Paginated history with filters |
| GET | `/api/replay/<id>` | Move log of a past game |
| GET | `/api/analytics`, `/api/leaderboard` | Statistics |
| GET | `/api/export.csv` | CSV export |

**User interface.** Single-page application with a persistent sidebar (Dashboard, Game Arena, Level Editor, AI Lab, Race & Compare, Replay & History, Leaderboard, Reports, Learn / PEAS) and a top bar with live status.

**Keyboard shortcuts.** Space = start/pause, S = step, R = restart, 1–6 = algorithm, V = visualization, H = heatmap, P = presentation mode.

### 2.6 Data requirements

| Table | Key fields |
|---|---|
| `games` | id, created_at, mode, algorithm, seed, config_json, score, food_collected, steps, result, duration_ms |
| `runs` | id, game_id, algorithm, nodes_explored, path_length, path_cost, time_ms, success |
| `events` | id, game_id, step, move, event_type (compact move log for replay) |
| `presets` | id, name, config_json, created_at |
| `achievements` | id, name, unlocked_at |

All queries use parameters; foreign keys link `runs` and `events` to `games`.

### 2.7 Verification and acceptance

| Area | Acceptance test |
|---|---|
| BFS | Returns the shortest length on known grids and reports no-path correctly |
| A* | Path length equals BFS on uniform-cost grids; never expands more nodes than BFS on the same board in the sample set |
| DFS | Finds a valid path when one exists |
| UCS | Returns the minimum-cost path under weighted moves |
| Collision | Wall, obstacle and self collision toggles behave as configured |
| Safety | Snake never accepts a path that leaves it unable to reach its tail |
| Control | Pause, resume, stop, restart and step behave exactly as defined; no duplicate loops |
| Reproducibility | Same seed gives identical move log |
| Persistence | Games survive a server restart and appear in history |
| Demo | The 2-minute demo script runs without errors |

## Part 3 — Feature Specification

### 3.1 Feature catalogue

| # | Feature | Priority | Release |
|---|---|---|---|
| F1 | Game Arena with manual and AI modes | Must | MVP |
| F2 | Six algorithms (BFS, DFS, UCS, Greedy, A*, Random) | Must | MVP |
| F3 | Search X-ray visualization | Must | MVP |
| F4 | Drag-and-drop level editor | Must | MVP |
| F5 | Survival brain (collision-aware AI) | Must | MVP |
| F6 | Simulation controls (Start, Stop, Pause, Resume, Step, Restart, Reset) | Must | MVP |
| F7 | Game history and storage | Must | MVP |
| F8 | Heatmap and hover tooltips | Should | 1.1 |
| F9 | "Why this move?" explanation panel | Should | 1.1 |
| F10 | Algorithm race | Should | 1.1 |
| F11 | AI vs AI vs Human | Should | 1.1 |
| F12 | Replay theatre | Should | 1.1 |
| F13 | Benchmark mode | Should | 1.1 |
| F14 | Dashboard, leaderboard, reports | Should | 1.1 |
| F15 | Learn / PEAS page | Should | 1.1 |
| F16 | Presentation mode | Could | Stretch |
| F17 | Sound, particles, screen shake, achievements | Could | Stretch |

### 3.2 Feature details

**F1 — Game Arena**

- *User story:* As a student, I want to play manually or pick an AI so I can see how each approach behaves.
- *Behaviour:* A large canvas shows the board; manual mode uses arrow keys or WASD; AI mode shows the chosen algorithm, current target food, calculated route, explored cells and the next intended move; speed slider and toggles for explored cells, path, frontier and heatmap.
- *Acceptance:* Every control performs a real action; changing speed takes effect immediately; game-over is detected and stored.

**F2 — Search algorithms**

| Algorithm | Data structure | Ordering | Optimal? | Complete? | Time / Space |
|---|---|---|---|---|---|
| BFS | Queue (`deque`) | Depth level | Yes (unweighted) | Yes | O(b^d) / O(b^d) |
| DFS | Stack | Deepest first | No | Yes on finite grid | O(b^m) / O(bm) |
| UCS | Priority queue (`heapq`) | g(n) | Yes | Yes | O(b^(1+C*/ε)) |
| Greedy | Priority queue | h(n) | No | Yes on finite grid with visited set | O(b^m) worst case |
| A* | Priority queue | f(n) = g(n) + h(n) | Yes with admissible h | Yes | O(b^d) typical, heuristic-dependent |
| Random | None | Random legal move | No | No | O(1) per move |

Each run returns the path, explored order, frontier snapshots, nodes explored, path cost, execution time and success flag.

**F3 — Search X-ray**

- Explored cells fade in by expansion order, the frontier glows, the current node pulses orange, and the final path is drawn as a glowing yellow line.
- A scrubber with play, pause, step and back moves through the search frame by frame.
- *Acceptance:* Visualization matches the algorithm's actual expansion order, not a re-computation.

**F4 — Drag-and-drop level editor**

- Toolbox: snake head, food, wall, eraser.
- Click to place, drag to move, drag-paint walls, right-click to erase, click the head to rotate direction.
- Instant validation blocks food on the snake or walls and walls on the snake.
- Buttons: Random Board, Clear, Save Preset, Load Preset, Share Seed.
- *Rule settings:* grid size, speed, seed, max steps, wall collision, self collision, food count, obstacle density.

**F5 — Survival brain**

1. Compute a path to food with the selected algorithm.
2. Simulate the snake following the path on a virtual copy.
3. Run a flood fill from the new head; accept the path only if the tail is still reachable.
4. Otherwise, chase the tail or move to the neighbour with the largest reachable area.
5. Report pathfinding success, food collected and survival success separately.

**F6 — Simulation controls**

| Control | Behaviour |
|---|---|
| Start | Launch one simulation thread with the selected algorithm |
| Pause / Resume | Freeze and continue with exact state |
| Stop | Terminate the loop safely and instantly |
| Step | Advance one logical AI move |
| Restart | Restore initial configuration and seed |
| Reset | Restore default settings |

**F8 and F9 — Heatmap, tooltips and explanations**

- Heatmap colours cells by expansion order or f(n).
- Hover tooltip shows g, h, f, parent and order explored.
- Explanation example: "A* chose (4,7) because f = 9 (g = 5 + h = 4) was the lowest in the priority queue. The next best was (5,6) with f = 11." The live priority-queue contents are listed beside it.

**F10 — Algorithm race**

- Runs up to five algorithms on the identical board and seed in mini canvases.
- Live scoreboard (score, food, steps, nodes) and a winner banner.
- Comparison table and bar charts for time, nodes, path length, path cost, food, score, survival and collisions.

**F11 — AI vs AI vs Human**

- Split screen; the human uses arrow keys or WASD while one or two AIs play the same seeded board.

**F12 — Replay theatre**

- Every game stores a compact move log; replay with speed control and a timeline scrubber.

**F13 — Benchmark mode**

- Runs N seeded games per algorithm headlessly in Python and shows averaged real statistics.

**F14 — Dashboard, leaderboard and reports**

- Dashboard: total games, win rate, best score, best algorithm, average nodes explored, line and bar charts drawn with plain canvas.
- Leaderboard: highest score, most food, longest survival, best algorithm, human vs AI.
- Reports: CSV via the `csv` module and a print-friendly HTML report for Save as PDF.

**F15 — Learn / PEAS**

| Concept | In SnakeMind AI |
|---|---|
| Agent | Autonomous snake controller |
| Environment | Grid board with walls, obstacles and food |
| Percepts | Head, body, food, obstacle and boundary positions |
| Actions | Up, down, left, right |
| Goal | Collect food, maximize score, avoid collisions |
| Initial state | Configured snake, food and obstacles |
| Goal test | Head position equals a food position |
| Transition model | `step()` applies a move and returns the new state |
| Path cost | Number of moves, or weighted cost for UCS |
| Heuristic | Manhattan distance to food (admissible on a 4-direction grid) |

**F16 and F17 — Presentation mode and polish**

- Press P to hide clutter, enlarge the board, and show the algorithm name, big live stats and complexity card.
- Optional WebAudio beeps, glow trails, particle burst on eating, screen shake on crash, and achievements such as First Win, 50 Food and A* beats BFS.

### 3.3 Release plan

| Release | Features |
|---|---|
| MVP | F1–F7 |
| 1.1 | F8–F15 |
| Stretch | F16–F17 |

### 3.4 Definition of done

- All unit tests pass.
- Every visible button performs a real action.
- No stored or displayed metric is hard-coded.
- `python run.py` starts the app on a clean machine with no installation.
- README, `docs/VIVA_GUIDE.md` and a 2-minute demo script are included.
