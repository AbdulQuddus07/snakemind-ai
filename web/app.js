/* SnakeMind AI Stage 5 Frontend: Canvas Renderer, Controls, Manual Mode & SSE */

const ALGO_KEYS = {
  "1": "bfs",
  "2": "dfs",
  "3": "ucs",
  "4": "greedy",
  "5": "astar",
  "6": "random",
};

const MANUAL_DIRS = {
  ArrowUp: "UP",
  ArrowDown: "DOWN",
  ArrowLeft: "LEFT",
  ArrowRight: "RIGHT",
  w: "UP",
  s: "DOWN",
  a: "LEFT",
  d: "RIGHT",
};

const uiPrefs = {
  showExplored: false,
  showPath: false,
  showFrontier: false,
};

let latestSnapshot = null;
let pollTimer = null;
let eventSource = null;

const el = {
  pageTitle: document.getElementById("page-title"),
  seedPill: document.getElementById("seed-pill"),
  transportPill: document.getElementById("transport-pill"),
  statusPill: document.getElementById("status-pill"),
  canvas: document.getElementById("arena-canvas"),
  notice: document.getElementById("board-notice"),
  btnStart: document.getElementById("btn-start"),
  btnPause: document.getElementById("btn-pause"),
  btnResume: document.getElementById("btn-resume"),
  btnStop: document.getElementById("btn-stop"),
  btnStep: document.getElementById("btn-step"),
  btnRestart: document.getElementById("btn-restart"),
  btnReset: document.getElementById("btn-reset"),
  btnModeAi: document.getElementById("btn-mode-ai"),
  btnModeManual: document.getElementById("btn-mode-manual"),
  algoSelect: document.getElementById("algo-select"),
  speedSlider: document.getElementById("speed-slider"),
  speedValue: document.getElementById("speed-value"),
  toggleExplored: document.getElementById("toggle-explored"),
  togglePath: document.getElementById("toggle-path"),
  toggleFrontier: document.getElementById("toggle-frontier"),
  mScore: document.getElementById("m-score"),
  mLength: document.getElementById("m-length"),
  mFood: document.getElementById("m-food"),
  mSteps: document.getElementById("m-steps"),
  mNodes: document.getElementById("m-nodes"),
  mPathlen: document.getElementById("m-pathlen"),
  mTime: document.getElementById("m-time"),
  mSafety: document.getElementById("m-safety"),
};

async function apiPost(endpoint, body = {}) {
  try {
    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      setNotice(data.error || "Request failed.", "danger");
      return null;
    }
    renderSnapshot(data);
    return data;
  } catch (_err) {
    setNotice("Unable to reach server.", "danger");
    return null;
  }
}

async function fetchState() {
  try {
    const res = await fetch("/api/state", { cache: "no-store" });
    if (res.ok) {
      renderSnapshot(await res.json());
    }
  } catch (_err) {
    el.transportPill.textContent = "OFFLINE";
  }
}

function connectStream() {
  if (window.EventSource) {
    eventSource = new EventSource("/api/stream");
    eventSource.onopen = () => {
      el.transportPill.textContent = "SSE LIVE";
      stopPolling();
    };
    eventSource.onmessage = (evt) => {
      el.transportPill.textContent = "SSE LIVE";
      try {
        renderSnapshot(JSON.parse(evt.data));
      } catch (_err) {
        // Ignore keepalive or malformed frames.
      }
    };
    eventSource.onerror = () => {
      if (eventSource) {
        eventSource.close();
        eventSource = null;
      }
      startPolling();
    };
  } else {
    startPolling();
  }
}

function startPolling() {
  if (pollTimer !== null) return;
  el.transportPill.textContent = "POLL 200ms";
  fetchState();
  pollTimer = setInterval(fetchState, 200);
}

function stopPolling() {
  if (pollTimer !== null) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

function setNotice(text, tone = "") {
  el.notice.textContent = text;
  el.notice.className = tone ? `board-notice ${tone}` : "board-notice";
}

function updateStatusBadge(data) {
  const { running, paused, state } = data;
  el.statusPill.className = "pill";
  if (state.game_over) {
    el.statusPill.textContent = state.won ? "VICTORY" : "GAME OVER";
    el.statusPill.classList.add(state.won ? "pill-running" : "pill-gameover");
  } else if (running && paused) {
    el.statusPill.textContent = "PAUSED";
    el.statusPill.classList.add("pill-paused");
  } else if (running) {
    el.statusPill.textContent = "RUNNING";
    el.statusPill.classList.add("pill-running");
  } else {
    el.statusPill.textContent = "SYSTEM ONLINE";
    el.statusPill.classList.add("pill-online");
  }
}

function updateControls(data) {
  const { running, paused, state, mode, algorithm, speed_ms } = data;
  el.btnStart.disabled = running || state.game_over;
  el.btnPause.disabled = !running || paused;
  el.btnResume.disabled = !running || !paused;
  el.btnStop.disabled = !running;
  el.btnStep.disabled = state.game_over;

  el.btnModeAi.classList.toggle("active", mode === "ai");
  el.btnModeManual.classList.toggle("active", mode === "manual");
  el.algoSelect.value = algorithm;
  el.speedSlider.value = String(speed_ms);
  el.speedValue.textContent = `${speed_ms} ms`;
}

function updateMetrics(data) {
  const { state, config, last_search, last_safety } = data;
  el.seedPill.textContent = `SEED: ${config.seed ?? "—"}`;
  el.mScore.textContent = String(state.score);
  el.mLength.textContent = String(state.snake.length);
  el.mFood.textContent = String(state.food_collected);
  el.mSteps.textContent = String(state.steps);
  el.mNodes.textContent = String(last_search ? last_search.nodes_explored : 0);
  el.mPathlen.textContent = String(last_search ? last_search.path.length : 0);
  el.mTime.textContent = last_search ? `${last_search.time_ms.toFixed(2)} ms` : "0.00 ms";
  el.mSafety.textContent = last_safety ? last_safety.strategy : "—";
}

function updateNoticeFromState(data) {
  const { state, mode } = data;
  if (state.game_over) {
    const reason = (state.termination_reason || "finished").replace(/_/g, " ");
    setNotice(`Game finished: ${reason}. Press Restart (R) to play again.`, state.won ? "victory" : "danger");
  } else if (mode === "manual") {
    setNotice("Manual mode active: steer with Arrow keys or WASD.");
  } else if (data.running && data.paused) {
    setNotice("Simulation paused. Resume or Step (S) to inspect next move.");
  } else if (data.running) {
    setNotice(`Running ${data.algorithm.toUpperCase()} agent...`);
  } else {
    setNotice("Ready. Press Start (Space) or Step (S).");
  }
}

function drawBoard(state) {
  const canvas = el.canvas;
  const ctx = canvas.getContext("2d");
  const size = canvas.width;
  const cols = state.width;
  const rows = state.height;
  const cellW = size / cols;
  const cellH = size / rows;

  ctx.fillStyle = "#070b16";
  ctx.fillRect(0, 0, size, size);

  // Grid lines.
  ctx.strokeStyle = "#16213c";
  ctx.lineWidth = 1;
  for (let x = 0; x <= cols; x += 1) {
    const px = Math.round(x * cellW) + 0.5;
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, size);
    ctx.stroke();
  }
  for (let y = 0; y <= rows; y += 1) {
    const py = Math.round(y * cellH) + 0.5;
    ctx.beginPath();
    ctx.moveTo(0, py);
    ctx.lineTo(size, py);
    ctx.stroke();
  }

  // Obstacles.
  for (const [ox, oy] of state.obstacles) {
    const pad = Math.max(1.5, cellW * 0.08);
    ctx.fillStyle = "#475569";
    ctx.fillRect(ox * cellW + pad, oy * cellH + pad, cellW - 2 * pad, cellH - 2 * pad);
    ctx.strokeStyle = "#64748b";
    ctx.strokeRect(ox * cellW + pad, oy * cellH + pad, cellW - 2 * pad, cellH - 2 * pad);
  }

  // Food items with soft glow.
  ctx.save();
  ctx.shadowColor = "rgba(255, 85, 51, 0.75)";
  ctx.shadowBlur = 12;
  ctx.fillStyle = "#ff5533";
  for (const [fx, fy] of state.food) {
    const cx = (fx + 0.5) * cellW;
    const cy = (fy + 0.5) * cellH;
    const radius = Math.min(cellW, cellH) * 0.34;
    ctx.beginPath();
    ctx.arc(cx, cy, radius, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();

  // Snake body (drawn tail-to-neck so head sits on top).
  const len = state.snake.length;
  for (let i = len - 1; i >= 1; i -= 1) {
    const [bx, by] = state.snake[i];
    const pad = Math.max(1.5, cellW * 0.1);
    const ratio = 1 - i / Math.max(len + 1, 2);
    ctx.fillStyle = `rgb(22, ${Math.round(135 + 65 * ratio)}, 74)`;
    ctx.fillRect(bx * cellW + pad, by * cellH + pad, cellW - 2 * pad, cellH - 2 * pad);
  }

  // Snake head with neon glow and eyes oriented to direction.
  if (len > 0) {
    const [hx, hy] = state.snake[0];
    const pad = Math.max(1, cellW * 0.06);
    ctx.save();
    ctx.shadowColor = "rgba(57, 255, 20, 0.75)";
    ctx.shadowBlur = 14;
    ctx.fillStyle = "#39ff14";
    ctx.fillRect(hx * cellW + pad, hy * cellH + pad, cellW - 2 * pad, cellH - 2 * pad);
    ctx.restore();
    drawHeadEyes(ctx, hx, hy, cellW, cellH, state.direction);
  }
}

function drawHeadEyes(ctx, hx, hy, cellW, cellH, direction) {
  const cx = (hx + 0.5) * cellW;
  const cy = (hy + 0.5) * cellH;
  const r = Math.max(1.5, Math.min(cellW, cellH) * 0.09);
  const fwd = cellW * 0.16;
  const side = cellW * 0.18;
  let offsets = [[fwd, -side], [fwd, side]];
  if (direction === "LEFT") offsets = [[-fwd, -side], [-fwd, side]];
  else if (direction === "UP") offsets = [[-side, -fwd], [side, -fwd]];
  else if (direction === "DOWN") offsets = [[-side, fwd], [side, fwd]];

  ctx.fillStyle = "#080d1a";
  for (const [ox, oy] of offsets) {
    ctx.beginPath();
    ctx.arc(cx + ox, cy + oy, r, 0, Math.PI * 2);
    ctx.fill();
  }
}

function renderSnapshot(data) {
  latestSnapshot = data;
  updateStatusBadge(data);
  updateControls(data);
  updateMetrics(data);
  updateNoticeFromState(data);
  drawBoard(data.state);
}

function bindNavigation() {
  const buttons = document.querySelectorAll(".nav-btn");
  const pages = document.querySelectorAll(".page-view");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.page;
      buttons.forEach((b) => b.classList.toggle("active", b === btn));
      pages.forEach((p) => p.classList.toggle("active", p.id === `page-${target}`));
      el.pageTitle.textContent = btn.textContent;
    });
  });
}

function bindControls() {
  el.btnStart.addEventListener("click", () => apiPost("/api/start"));
  el.btnPause.addEventListener("click", () => apiPost("/api/pause"));
  el.btnResume.addEventListener("click", () => apiPost("/api/resume"));
  el.btnStop.addEventListener("click", () => apiPost("/api/stop"));
  el.btnStep.addEventListener("click", () => apiPost("/api/step"));
  el.btnRestart.addEventListener("click", () => apiPost("/api/restart"));
  el.btnReset.addEventListener("click", () => apiPost("/api/reset"));

  el.btnModeAi.addEventListener("click", () => apiPost("/api/config", { mode: "ai" }));
  el.btnModeManual.addEventListener("click", () => apiPost("/api/config", { mode: "manual" }));

  el.algoSelect.addEventListener("change", () => {
    apiPost("/api/config", { algorithm: el.algoSelect.value });
  });

  el.speedSlider.addEventListener("input", () => {
    el.speedValue.textContent = `${el.speedSlider.value} ms`;
  });
  el.speedSlider.addEventListener("change", () => {
    apiPost("/api/config", { speed_ms: Number(el.speedSlider.value) });
  });

  el.toggleExplored.addEventListener("change", () => {
    uiPrefs.showExplored = el.toggleExplored.checked;
  });
  el.togglePath.addEventListener("change", () => {
    uiPrefs.showPath = el.togglePath.checked;
  });
  el.toggleFrontier.addEventListener("change", () => {
    uiPrefs.showFrontier = el.toggleFrontier.checked;
  });
}

function handleManualMove(direction) {
  if (!latestSnapshot || latestSnapshot.state.game_over) return;
  if (latestSnapshot.running && !latestSnapshot.paused) {
    apiPost("/api/place", { type: "direction", direction });
  } else {
    apiPost("/api/step", { direction });
  }
}

function bindKeyboardShortcuts() {
  window.addEventListener("keydown", (evt) => {
    const tag = evt.target && evt.target.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;

    const key = evt.key;
    const lower = key.toLowerCase();

    if (latestSnapshot && latestSnapshot.mode === "manual") {
      const dir = MANUAL_DIRS[key] || MANUAL_DIRS[lower];
      if (dir) {
        evt.preventDefault();
        handleManualMove(dir);
        return;
      }
    }

    if (key === " ") {
      evt.preventDefault();
      if (!latestSnapshot) return;
      if (!latestSnapshot.running) apiPost("/api/start");
      else if (latestSnapshot.paused) apiPost("/api/resume");
      else apiPost("/api/pause");
    } else if (lower === "s") {
      evt.preventDefault();
      apiPost("/api/step");
    } else if (lower === "r") {
      evt.preventDefault();
      apiPost("/api/restart");
    } else if (ALGO_KEYS[key]) {
      evt.preventDefault();
      apiPost("/api/config", { algorithm: ALGO_KEYS[key] });
    }
  });
}

bindNavigation();
bindControls();
bindKeyboardShortcuts();
fetchState();
connectStream();
