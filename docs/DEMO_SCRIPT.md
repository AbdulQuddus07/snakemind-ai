# SnakeMind AI — 2-Minute Live Demo Script

**Goal:** Demonstrate working AI search algorithms, Search X-ray transparency, safety-aware planning, custom board editing, fair races, and SQLite persistence in 2 minutes.

---

### 0:00 – 0:20 · One-Command Launch & Game Arena
1. Run `python run.py` in the terminal (browser opens automatically to `http://127.0.0.1:8000/`).
2. Point out the **dark neon UI**, persistent 9-page sidebar, live `SSE LIVE` / `SYSTEM ONLINE` top bar, and the seeded `<canvas>` board.
3. Press **`S`** (Step) once with **A\*** selected:
   - Watch the **Search X-ray** animate explored cells, purple frontier, pulsing orange current node, and glowing yellow optimal path.
   - Hover over an explored cell to show the tooltip (`g`, `h`, `f`, `parent`, `order`).
   - Point out the **"Why This Move?"** panel and the **Live Priority Queue (Top 5)**.

### 0:20 – 0:45 · Heatmap, Scrubber & Presentation Mode
1. Press **`H`** to toggle **Heatmap Mode** and switch between **By Expansion Order** and **By f(n) Cost**.
2. Drag the **X-ray Scrubber** back and forth to replay the algorithm's exact search frames.
3. Press **`Space`** to start continuous AI play, adjust the **Step Interval** slider live, then press **`P`** for **Presentation Mode** (large projector board + live complexity card) and **`P`** again to exit.

### 0:45 – 1:10 · Level Editor & Validation
1. Click **Level Editor** in the sidebar.
2. Drag-paint a few **Wall** cells, click **Food** on top of a wall to show instant Python-side rejection (`Cannot place food on obstacle`), then drag-move **Food** onto a free cell and click the **Snake Head** to rotate direction.
3. Click **Save Preset** (or **Play in Arena**).

### 1:10 – 1:40 · Algorithm Race & Benchmark
1. Click **Race & Compare** in the sidebar.
2. Keep `BFS`, `DFS`, `UCS`, `Greedy`, and `A*` checked and click **Run Race**.
3. Show the 5 mini boards replaying the identical seeded board side-by-side, the **Winner Banner**, comparison table, and 6 `<canvas>` bar charts (highlight how A\* matches BFS's score with far fewer nodes explored).
4. Switch briefly to the **Benchmark** sub-tab (`N=10` or `50`) or **AI vs Human** split-screen to show reproducible seeded runs.

### 1:40 – 2:00 · Dashboard, History, Replay & Learn / PEAS
1. Click **Replay & History** to show finished games stored in SQLite, then click **Replay** on a row to play it in Replay Theatre.
2. Click **Reports** to show **Export CSV** and **Open Printable Report** (`Print -> Save as PDF`).
3. Finish on **Learn / PEAS**, clicking **PEAS**, **Heuristic**, and **Admissibility** to highlight each classroom concept directly on the example board.
