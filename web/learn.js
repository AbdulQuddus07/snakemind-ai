/* SnakeMind AI Stage 10: AI Lab Cards & Interactive Learn / PEAS Explorer */

(function initStage10LearnAndLab() {
  const app = window.SnakeApp;
  if (!app) return;

  const LAB_ALGOS = [
    {
      key: "bfs",
      name: "Breadth-First Search (BFS)",
      time: "O(b^d)",
      space: "O(b^d)",
      complete: "Yes",
      optimal: "Yes (unweighted)",
      pseudo: "queue.append(start)\nwhile queue:\n  u = queue.popleft()\n  if u == goal: return path\n  for v in neighbors(u): enqueue(v)",
    },
    {
      key: "dfs",
      name: "Depth-First Search (DFS)",
      time: "O(b^m)",
      space: "O(b * m)",
      complete: "Yes (finite)",
      optimal: "No",
      pseudo: "stack.append(start)\nwhile stack:\n  u = stack.pop()\n  if u == goal: return path\n  for v in neighbors(u): push(v)",
    },
    {
      key: "ucs",
      name: "Uniform Cost Search (UCS)",
      time: "O(b^(1+C*/e))",
      space: "O(b^(1+C*/e))",
      complete: "Yes",
      optimal: "Yes",
      pseudo: "pq.push((0, start))\nwhile pq:\n  g, u = pq.pop()\n  if u == goal: return path\n  relax(v, g + cost(u, v))",
    },
    {
      key: "greedy",
      name: "Greedy Best-First Search",
      time: "O(b^m) worst",
      space: "O(b^m)",
      complete: "Yes (visited)",
      optimal: "No",
      pseudo: "pq.push((h(start), start))\nwhile pq:\n  _, u = pq.pop()\n  if u == goal: return path\n  pq.push((h(v), v))",
    },
    {
      key: "astar",
      name: "A* Search (Manhattan)",
      time: "O(b^d) typical",
      space: "O(b^d)",
      complete: "Yes",
      optimal: "Yes (admissible h)",
      pseudo: "pq.push((h(start), start))\nwhile pq:\n  _, u = pq.pop()\n  if u == goal: return path\n  f = g(u)+1 + h(v); pq.push((f, v))",
    },
    {
      key: "random",
      name: "Random Baseline Agent",
      time: "O(1) / step",
      space: "O(1)",
      complete: "No",
      optimal: "No",
      pseudo: "moves = legal_neighbors(head)\nif not moves: fail\nreturn random.choice(moves)",
    },
  ];

  const CONCEPTS = [
    { id: "agent", label: "Agent", desc: "The autonomous Snake controller deciding the next direction each tick.", map: "Board highlight: Snake Head (green) executes the chosen action." },
    { id: "environment", label: "Environment", desc: "Deterministic, fully observable, discrete 2D grid with walls, obstacles, and food.", map: "Board highlight: Entire grid boundary & obstacle walls." },
    { id: "percepts", label: "Percepts", desc: "Current head, body segments, food coordinates, obstacles, and grid bounds.", map: "Board highlight: Sensor rays from head to food and nearby obstacles." },
    { id: "actions", label: "Actions", desc: "Four cardinal moves: UP, DOWN, LEFT, RIGHT (no 180-degree neck reversal).", map: "Board highlight: Legal adjacent moves around the head." },
    { id: "goal", label: "Goal", desc: "Reach food cells to grow and maximize score without colliding.", map: "Board highlight: Target food cell (glowing red/orange)." },
    { id: "peas", label: "PEAS", desc: "Performance (score, food, survival), Environment (grid), Actuators (step dir), Sensors (state).", map: "Board highlight: Agent + Environment + Goal + Action loop." },
    { id: "initial", label: "Initial State", desc: "Seeded starting configuration: snake segments, direction, obstacles, and food.", map: "Board highlight: Initial 3-segment snake and starting food." },
    { id: "goaltest", label: "Goal Test", desc: "Checks whether the candidate node coordinate equals a food coordinate.", map: "Board highlight: Target ring around food (head == food)." },
    { id: "transition", label: "Transition Model", desc: "step(state, action) produces the next GameState with updated snake, score, and collisions.", map: "Board highlight: Next candidate cell from head." },
    { id: "statespace", label: "State Space", desc: "All reachable board configurations / grid positions explored during search.", map: "Board highlight: Explored blue region across free cells." },
    { id: "pathcost", label: "Path Cost", desc: "Cumulative step cost g(n): 1 per move on unweighted grids, or directional weights in UCS.", map: "Board highlight: Numbered step sequence along yellow path." },
    { id: "heuristic", label: "Heuristic h(n)", desc: "Manhattan distance |x1-x2| + |y1-y2| estimating remaining steps to food.", map: "Board highlight: Dashed L-shaped Manhattan estimate to food." },
    { id: "admissible", label: "Admissibility", desc: "h(n) never overestimates true shortest cost h*(n), guaranteeing A* optimality.", map: "Board highlight: Manhattan (5) <= actual obstacle detour (7)." },
    { id: "complete_opt", label: "Completeness vs Optimality", desc: "Completeness guarantees finding a path if one exists; Optimality guarantees minimum cost.", map: "Board highlight: Suboptimal long DFS path vs optimal yellow A*/BFS path." },
  ];

  const labCanvas = document.getElementById("lab-canvas");
  const labStats = document.getElementById("lab-stats");
  const labCardsGrid = document.getElementById("lab-cards-grid");

  const learnCanvas = document.getElementById("learn-canvas");
  const learnConcepts = document.getElementById("learn-concepts");
  const learnTitle = document.getElementById("learn-title");
  const learnDesc = document.getElementById("learn-desc");
  const learnMapping = document.getElementById("learn-mapping");
  let activeConcept = "agent";

  function renderLabCards() {
    if (!labCardsGrid) return;
    labCardsGrid.innerHTML = LAB_ALGOS.map(
      (a) =>
        `<article class="lab-card">` +
        `<h4>${a.name}</h4>` +
        `<div class="lab-meta">Time: ${a.time} · Space: ${a.space}<br>Complete: ${a.complete} · Optimal: ${a.optimal}</div>` +
        `<pre class="lab-pseudo">${a.pseudo}</pre>` +
        `<button type="button" class="btn btn-primary" data-lab-algo="${a.key}">Run Once on This Board</button>` +
        `</article>`
    ).join("");

    labCardsGrid.querySelectorAll("[data-lab-algo]").forEach((btn) => {
      btn.addEventListener("click", () => runLabOnce(btn.dataset.labAlgo));
    });
  }

  function drawLabBoard(state, search) {
    if (!labCanvas || !state) return;
    const ctx = labCanvas.getContext("2d");
    const size = labCanvas.width;
    const cw = size / state.width;
    const ch = size / state.height;
    ctx.fillStyle = "#070b16";
    ctx.fillRect(0, 0, size, size);
    app.drawGrid(ctx, size, state.width, state.height, cw, ch);

    if (search && search.explored_order) {
      const total = Math.max(search.explored_order.length, 1);
      search.explored_order.forEach(([ex, ey], idx) => {
        ctx.fillStyle = `rgba(56, 189, 248, ${(0.16 + 0.36 * (idx / total)).toFixed(2)})`;
        ctx.fillRect(ex * cw + 1, ey * ch + 1, cw - 2, ch - 2);
      });
    }
    app.drawObstaclesAndFood(ctx, state, cw, ch);
    if (search && search.path && search.path.length) {
      const pts = [state.snake[0], ...search.path];
      ctx.save();
      ctx.strokeStyle = "#facc15";
      ctx.lineWidth = Math.max(3, cw * 0.16);
      ctx.beginPath();
      pts.forEach(([x, y], i) => {
        const cx = (x + 0.5) * cw;
        const cy = (y + 0.5) * ch;
        if (i === 0) ctx.moveTo(cx, cy);
        else ctx.lineTo(cx, cy);
      });
      ctx.stroke();
      ctx.restore();
    }
    app.drawSnake(ctx, state, cw, ch);
  }

  async function runLabOnce(algo) {
    const res = await fetch("/api/lab/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ algorithm: algo }),
    });
    if (!res.ok) return;
    const data = await res.json();
    const s = data.search;
    labStats.textContent = `${algo.toUpperCase()} · Nodes: ${s.nodes_explored} · Len: ${s.path.length} · Cost: ${s.path_cost} · ${s.time_ms.toFixed(2)} ms`;
    drawLabBoard(data.state, s);
  }

  function drawLearnBoard() {
    if (!learnCanvas) return;
    const ctx = learnCanvas.getContext("2d");
    const size = learnCanvas.width;
    const cols = 10;
    const cw = size / cols;
    const ch = size / cols;
    const demoState = {
      width: 10,
      height: 10,
      snake: [[2, 5], [1, 5], [0, 5]],
      direction: "RIGHT",
      food: [[7, 3]],
      obstacles: [[4, 2], [4, 3], [4, 4], [4, 5]],
    };

    ctx.fillStyle = "#070b16";
    ctx.fillRect(0, 0, size, size);
    app.drawGrid(ctx, size, cols, cols, cw, ch);

    if (activeConcept === "statespace" || activeConcept === "complete_opt") {
      for (let x = 0; x < 7; x += 1) {
        for (let y = 1; y < 8; y += 1) {
          ctx.fillStyle = "rgba(56, 189, 248, 0.16)";
          ctx.fillRect(x * cw + 1, y * ch + 1, cw - 2, ch - 2);
        }
      }
    }

    app.drawObstaclesAndFood(ctx, demoState, cw, ch);
    app.drawSnake(ctx, demoState, cw, ch);

    ctx.save();
    if (activeConcept === "agent" || activeConcept === "peas" || activeConcept === "initial") {
      ctx.strokeStyle = "#39ff14";
      ctx.lineWidth = 3;
      ctx.strokeRect(2 * cw + 2, 5 * ch + 2, cw - 4, ch - 4);
    }
    if (activeConcept === "environment") {
      ctx.strokeStyle = "#38bdf8";
      ctx.lineWidth = 4;
      ctx.strokeRect(2, 2, size - 4, size - 4);
    }
    if (activeConcept === "percepts" || activeConcept === "heuristic" || activeConcept === "admissible") {
      ctx.strokeStyle = "#a855f7";
      ctx.setLineDash([6, 4]);
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(2.5 * cw, 5.5 * ch);
      ctx.lineTo(7.5 * cw, 5.5 * ch);
      ctx.lineTo(7.5 * cw, 3.5 * ch);
      ctx.stroke();
    }
    if (activeConcept === "actions" || activeConcept === "transition") {
      ctx.strokeStyle = "#fb923c";
      ctx.lineWidth = 2.5;
      for (const [ax, ay] of [[3, 5], [2, 4], [2, 6]]) {
        ctx.strokeRect(ax * cw + 3, ay * ch + 3, cw - 6, ch - 6);
      }
    }
    if (activeConcept === "goal" || activeConcept === "goaltest" || activeConcept === "peas") {
      ctx.strokeStyle = "#ef4444";
      ctx.lineWidth = 3;
      ctx.strokeRect(7 * cw + 2, 3 * ch + 2, cw - 4, ch - 4);
    }
    if (activeConcept === "pathcost" || activeConcept === "admissible" || activeConcept === "complete_opt") {
      const optimal = [[2, 5], [2, 6], [3, 6], [4, 6], [5, 6], [5, 5], [5, 4], [5, 3], [6, 3], [7, 3]];
      ctx.strokeStyle = "#facc15";
      ctx.lineWidth = 3.5;
      ctx.beginPath();
      optimal.forEach(([x, y], i) => {
        if (i === 0) ctx.moveTo((x + 0.5) * cw, (y + 0.5) * ch);
        else ctx.lineTo((x + 0.5) * cw, (y + 0.5) * ch);
      });
      ctx.stroke();
    }
    ctx.restore();
  }

  function renderLearnConcepts() {
    if (!learnConcepts) return;
    learnConcepts.innerHTML = CONCEPTS.map(
      (c) => `<button type="button" class="btn concept-btn ${c.id === activeConcept ? "active" : ""}" data-concept="${c.id}">${c.label}</button>`
    ).join("");
    const current = CONCEPTS.find((c) => c.id === activeConcept) || CONCEPTS[0];
    learnTitle.textContent = current.label;
    learnDesc.textContent = current.desc;
    learnMapping.textContent = current.map;

    learnConcepts.querySelectorAll("[data-concept]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeConcept = btn.dataset.concept;
        renderLearnConcepts();
        drawLearnBoard();
      });
    });
  }

  app.onSnapshot((snap) => {
    const labPage = document.getElementById("page-lab");
    if (labPage && labPage.classList.contains("active")) {
      drawLabBoard(snap.state, null);
    }
  });

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.page === "lab" && app.getSnapshot()) {
        drawLabBoard(app.getSnapshot().state, null);
      } else if (btn.dataset.page === "learn") {
        drawLearnBoard();
      }
    });
  });

  renderLabCards();
  renderLearnConcepts();
  drawLearnBoard();
})();
