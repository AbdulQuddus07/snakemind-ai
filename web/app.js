/* SnakeMind AI Stage 6 Frontend: Canvas, Search X-ray, Scrubber, Heatmap, Tooltip & Why Panel */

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
  showExplored: true,
  showPath: true,
  showFrontier: true,
  heatmap: false,
  heatmapMode: "order",
  muted: false,
};

const ALGO_COMPLEXITY = {
  bfs: "Time: O(V + E) = O(b^d)<br>Space: O(b^d) · Complete: Yes · Optimal: Yes (unweighted)",
  dfs: "Time: O(V + E) = O(b^m)<br>Space: O(b*m) · Complete: Yes (finite) · Optimal: No",
  ucs: "Time: O(b^(1 + C*/e))<br>Space: O(b^(1 + C*/e)) · Complete: Yes · Optimal: Yes",
  greedy: "Time: O(b^m) worst<br>Space: O(b^m) · Complete: Yes (visited) · Optimal: No",
  astar: "Time: O(b^d) typical<br>Space: O(b^d) · Complete: Yes · Optimal: Yes (admissible h)",
  random: "Time: O(1) per move<br>Space: O(1) · Complete: No · Optimal: No",
};

const fx = {
  trail: [],
  particles: [],
  prevSteps: -1,
  prevFood: -1,
  prevGameOver: false,
  knownAchievements: null,
  audioCtx: null,
};

const xray = {
  search: null,
  safety: null,
  frame: 0,
  playing: false,
  timer: null,
  stamp: "",
  rafId: null,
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
  tooltip: document.getElementById("cell-tooltip"),
  btnStart: document.getElementById("btn-start"),
  btnPause: document.getElementById("btn-pause"),
  btnResume: document.getElementById("btn-resume"),
  btnStop: document.getElementById("btn-stop"),
  btnStep: document.getElementById("btn-step"),
  btnRestart: document.getElementById("btn-restart"),
  btnReset: document.getElementById("btn-reset"),
  btnMute: document.getElementById("btn-mute"),
  btnPresent: document.getElementById("btn-present"),
  btnExitPresent: document.getElementById("btn-exit-present"),
  presAlgo: document.getElementById("pres-algo-name"),
  presComplexity: document.getElementById("pres-complexity"),
  pScore: document.getElementById("p-score"),
  pFood: document.getElementById("p-food"),
  pSteps: document.getElementById("p-steps"),
  pNodes: document.getElementById("p-nodes"),
  achToast: document.getElementById("achievement-toast"),
  btnModeAi: document.getElementById("btn-mode-ai"),
  btnModeManual: document.getElementById("btn-mode-manual"),
  algoSelect: document.getElementById("algo-select"),
  heurSelect: document.getElementById("heuristic-select"),
  toggleSafety: document.getElementById("toggle-safety"),
  speedSlider: document.getElementById("speed-slider"),
  speedValue: document.getElementById("speed-value"),
  toggleExplored: document.getElementById("toggle-explored"),
  togglePath: document.getElementById("toggle-path"),
  toggleFrontier: document.getElementById("toggle-frontier"),
  toggleHeatmap: document.getElementById("toggle-heatmap"),
  heatmapMode: document.getElementById("heatmap-mode"),
  xrayBack: document.getElementById("xray-back"),
  xrayPlay: document.getElementById("xray-play"),
  xrayFwd: document.getElementById("xray-fwd"),
  xrayScrubber: document.getElementById("xray-scrubber"),
  xrayCounter: document.getElementById("xray-counter"),
  whyText: document.getElementById("why-text"),
  whySafety: document.getElementById("why-safety"),
  pqList: document.getElementById("pq-list"),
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
    if (res.ok) renderSnapshot(await res.json());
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
        // Ignore keepalive frames.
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
  if (el.heurSelect && data.heuristic) el.heurSelect.value = data.heuristic;
  if (el.toggleSafety) el.toggleSafety.checked = Boolean(data.safety_enabled);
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
    setNotice("Simulation paused. Use X-ray scrubber or Step (S).");
  } else if (data.running) {
    setNotice(`Running ${data.algorithm.toUpperCase()} agent...`);
  } else {
    setNotice("Ready. Press Start (Space) or Step (S).");
  }
}

/* Search X-ray Scrubber & Playback */
function stopXrayPlayback() {
  xray.playing = false;
  if (xray.timer !== null) {
    clearInterval(xray.timer);
    xray.timer = null;
  }
  updateScrubberUI();
}

function startXrayPlayback(fromStart = false) {
  const total = xray.search ? xray.search.explored_order.length : 0;
  if (total === 0) return;
  stopXrayPlayback();
  if (fromStart || xray.frame >= total) {
    xray.frame = 1;
  }
  xray.playing = true;
  const intervalMs = Math.max(16, Math.min(70, Math.round(1400 / Math.max(total, 1))));
  updateScrubberUI();
  renderXrayDependentViews();
  xray.timer = setInterval(() => {
    if (xray.frame >= total) {
      stopXrayPlayback();
      return;
    }
    xray.frame += 1;
    updateScrubberUI();
    renderXrayDependentViews();
    if (xray.frame >= total) stopXrayPlayback();
  }, intervalMs);
}

function syncXrayFromSnapshot(data) {
  const search = data.last_search;
  xray.safety = data.last_safety;
  if (!search) {
    stopXrayPlayback();
    xray.search = null;
    xray.frame = 0;
    xray.stamp = "";
    updateScrubberUI();
    return;
  }
  const stamp = `${data.state.steps}|${search.algorithm}|${search.nodes_explored}|${search.time_ms}`;
  if (stamp === xray.stamp) return;
  xray.stamp = stamp;
  xray.search = search;
  const total = search.explored_order.length;
  const liveRunning = data.running && !data.paused;
  if (liveRunning || total === 0) {
    stopXrayPlayback();
    xray.frame = total;
  } else {
    startXrayPlayback(true);
  }
  updateScrubberUI();
}

function updateScrubberUI() {
  const total = xray.search ? xray.search.explored_order.length : 0;
  el.xrayScrubber.max = String(total);
  el.xrayScrubber.value = String(xray.frame);
  el.xrayCounter.textContent = `${xray.frame} / ${total}`;
  el.xrayBack.disabled = total === 0 || xray.frame <= 0;
  el.xrayFwd.disabled = total === 0 || xray.frame >= total;
  el.xrayPlay.disabled = total === 0;
  el.xrayPlay.textContent = xray.playing ? "❚❚ Pause" : "▶ Play";
}

function renderXrayDependentViews() {
  if (!latestSnapshot) return;
  drawBoard(latestSnapshot.state);
  updateWhyPanel();
}

/* Heatmap & Color Helpers */
function heatColor(norm) {
  const t = Math.max(0, Math.min(1, norm));
  let r;
  let g;
  let b;
  if (t < 0.5) {
    const k = t * 2;
    r = Math.round(30 + (250 - 30) * k);
    g = Math.round(144 + (204 - 144) * k);
    b = Math.round(255 + (21 - 255) * k);
  } else {
    const k = (t - 0.5) * 2;
    r = Math.round(250 + (255 - 250) * k);
    g = Math.round(204 + (65 - 204) * k);
    b = Math.round(21 + (45 - 21) * k);
  }
  return `rgba(${r}, ${g}, ${b}, 0.55)`;
}

function getFRange(explored) {
  if (!xray.search || !xray.search.node_info) return [0, 1];
  let minF = Infinity;
  let maxF = -Infinity;
  for (const [x, y] of explored) {
    const meta = xray.search.node_info[`${x},${y}`];
    if (!meta) continue;
    const val = meta.f !== null && meta.f !== undefined ? meta.f : meta.g;
    if (val === null || val === undefined) continue;
    if (val < minF) minF = val;
    if (val > maxF) maxF = val;
  }
  if (!Number.isFinite(minF) || maxF <= minF) return [0, 1];
  return [minF, maxF];
}

/* Canvas Board & Search X-ray Renderer */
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
  drawGrid(ctx, size, cols, rows, cellW, cellH);
  drawSearchOverlays(ctx, state, cellW, cellH);
  drawObstaclesAndFood(ctx, state, cellW, cellH);
  drawFinalPath(ctx, state, cellW, cellH);
  drawArenaFx(ctx, cellW, cellH);
  drawSnake(ctx, state, cellW, cellH);
  schedulePulseIfActive();
}

function drawGrid(ctx, size, cols, rows, cellW, cellH) {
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
}

function drawSearchOverlays(ctx, state, cellW, cellH) {
  const search = xray.search;
  if (!search || xray.frame <= 0) return;

  const explored = search.explored_order.slice(0, xray.frame);
  const total = Math.max(search.explored_order.length - 1, 1);

  if (uiPrefs.showExplored || uiPrefs.heatmap) {
    const [minF, maxF] = uiPrefs.heatmap && uiPrefs.heatmapMode === "f" ? getFRange(explored) : [0, 1];
    for (let i = 0; i < explored.length; i += 1) {
      const [ex, ey] = explored[i];
      if (uiPrefs.heatmap) {
        let norm = i / total;
        if (uiPrefs.heatmapMode === "f") {
          const meta = search.node_info && search.node_info[`${ex},${ey}`];
          const val = meta ? (meta.f !== null && meta.f !== undefined ? meta.f : meta.g) : null;
          norm = val !== null && val !== undefined && maxF > minF ? (val - minF) / (maxF - minF) : 0;
        }
        ctx.fillStyle = heatColor(norm);
      } else {
        const alpha = (0.14 + 0.36 * (i / Math.max(explored.length, 1))).toFixed(3);
        ctx.fillStyle = `rgba(56, 189, 248, ${alpha})`;
      }
      ctx.fillRect(ex * cellW + 1, ey * cellH + 1, cellW - 2, cellH - 2);
    }
  }

  if (uiPrefs.showFrontier && search.frontier_snapshots[xray.frame - 1]) {
    const frontier = search.frontier_snapshots[xray.frame - 1];
    ctx.save();
    ctx.shadowColor = "rgba(168, 85, 247, 0.65)";
    ctx.shadowBlur = 8;
    ctx.fillStyle = "rgba(168, 85, 247, 0.28)";
    ctx.strokeStyle = "#a855f7";
    ctx.lineWidth = 1.5;
    for (const [fx, fy] of frontier) {
      ctx.fillRect(fx * cellW + 2, fy * cellH + 2, cellW - 4, cellH - 4);
      ctx.strokeRect(fx * cellW + 2, fy * cellH + 2, cellW - 4, cellH - 4);
    }
    ctx.restore();
  }

  // Current expanding node pulses orange.
  const current = search.explored_order[xray.frame - 1];
  if (current && (uiPrefs.showExplored || uiPrefs.showFrontier || uiPrefs.heatmap)) {
    const pulse = 0.5 + 0.5 * Math.sin(performance.now() / 160);
    const [cx, cy] = current;
    ctx.save();
    ctx.shadowColor = "rgba(251, 146, 60, 0.9)";
    ctx.shadowBlur = 8 + 10 * pulse;
    ctx.fillStyle = `rgba(251, 146, 60, ${(0.45 + 0.35 * pulse).toFixed(2)})`;
    ctx.strokeStyle = "#fb923c";
    ctx.lineWidth = 2;
    ctx.fillRect(cx * cellW + 2, cy * cellH + 2, cellW - 4, cellH - 4);
    ctx.strokeRect(cx * cellW + 2, cy * cellH + 2, cellW - 4, cellH - 4);
    ctx.restore();
  }

  // Goal ring if recorded.
  if (search.goal && (uiPrefs.showPath || uiPrefs.showExplored)) {
    const [gx, gy] = search.goal;
    ctx.save();
    ctx.strokeStyle = "#ef4444";
    ctx.lineWidth = 2;
    ctx.strokeRect(gx * cellW + 2, gy * cellH + 2, cellW - 4, cellH - 4);
    ctx.restore();
  }
}

function drawObstaclesAndFood(ctx, state, cellW, cellH) {
  for (const [ox, oy] of state.obstacles) {
    const pad = Math.max(1.5, cellW * 0.08);
    ctx.fillStyle = "#475569";
    ctx.fillRect(ox * cellW + pad, oy * cellH + pad, cellW - 2 * pad, cellH - 2 * pad);
    ctx.strokeStyle = "#64748b";
    ctx.strokeRect(ox * cellW + pad, oy * cellH + pad, cellW - 2 * pad, cellH - 2 * pad);
  }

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
}

function drawFinalPath(ctx, state, cellW, cellH) {
  const search = xray.search;
  if (!uiPrefs.showPath || !search || !search.path.length) return;
  if (xray.frame < search.explored_order.length) return;

  const pts = [state.snake[0], ...search.path];
  ctx.save();
  ctx.strokeStyle = "#facc15";
  ctx.shadowColor = "rgba(250, 204, 21, 0.85)";
  ctx.shadowBlur = 12;
  ctx.lineWidth = Math.max(3, Math.min(cellW, cellH) * 0.18);
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.beginPath();
  for (let i = 0; i < pts.length; i += 1) {
    const [x, y] = pts[i];
    const cx = (x + 0.5) * cellW;
    const cy = (y + 0.5) * cellH;
    if (i === 0) {
      ctx.moveTo(cx, cy);
    } else {
      const [px, py] = pts[i - 1];
      const wrapped = Math.abs(x - px) > 1 || Math.abs(y - py) > 1;
      if (wrapped) ctx.moveTo(cx, cy);
      else ctx.lineTo(cx, cy);
    }
  }
  ctx.stroke();
  ctx.restore();
}

function playSound(kind) {
  if (uiPrefs.muted) return;
  const AudioCtor = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtor) return;
  try {
    if (!fx.audioCtx) fx.audioCtx = new AudioCtor();
    const ctx = fx.audioCtx;
    if (ctx.state === "suspended") ctx.resume().catch(() => {});
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    const now = ctx.currentTime;
    if (kind === "eat") {
      osc.type = "sine";
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.exponentialRampToValueAtTime(840, now + 0.09);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.11);
      osc.start(now);
      osc.stop(now + 0.12);
    } else if (kind === "win") {
      osc.type = "triangle";
      osc.frequency.setValueAtTime(523, now);
      osc.frequency.setValueAtTime(659, now + 0.09);
      osc.frequency.setValueAtTime(784, now + 0.18);
      gain.gain.setValueAtTime(0.09, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.3);
      osc.start(now);
      osc.stop(now + 0.31);
    } else {
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(210, now);
      osc.frequency.exponentialRampToValueAtTime(75, now + 0.24);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.26);
      osc.start(now);
      osc.stop(now + 0.27);
    }
  } catch (_err) {
    // Ignore audio context restrictions.
  }
}

function checkAchievements(list) {
  if (!Array.isArray(list)) return;
  const names = list.map((a) => a.name);
  if (fx.knownAchievements === null) {
    fx.knownAchievements = new Set(names);
    return;
  }
  const newly = names.filter((n) => !fx.knownAchievements.has(n));
  newly.forEach((n) => fx.knownAchievements.add(n));
  if (newly.length && el.achToast) {
    el.achToast.textContent = `Achievement Unlocked: ${newly.join(", ")}`;
    el.achToast.hidden = false;
    setTimeout(() => {
      el.achToast.hidden = true;
    }, 4000);
  }
}

function updateFxFromSnapshot(data) {
  const st = data.state;
  if (st.steps === 0) {
    fx.trail = [];
    fx.particles = [];
  } else if (st.steps !== fx.prevSteps && st.snake.length) {
    const tail = st.snake[st.snake.length - 1];
    fx.trail.push({ x: tail[0], y: tail[1], life: 1.0 });
    if (fx.trail.length > 10) fx.trail.shift();
  }
  if (fx.prevFood >= 0 && st.food_collected > fx.prevFood && st.snake.length) {
    const [hx, hy] = st.snake[0];
    for (let i = 0; i < 14; i += 1) {
      const angle = (Math.PI * 2 * i) / 14;
      const spd = 0.06 + Math.random() * 0.1;
      fx.particles.push({
        gx: hx + 0.5,
        gy: hy + 0.5,
        vx: Math.cos(angle) * spd,
        vy: Math.sin(angle) * spd,
        life: 1.0,
      });
    }
    playSound("eat");
  }
  if (st.game_over && !fx.prevGameOver) {
    if (st.won) {
      playSound("win");
    } else {
      playSound("crash");
      el.canvas.classList.remove("shake");
      void el.canvas.offsetWidth;
      el.canvas.classList.add("shake");
    }
  }
  fx.prevSteps = st.steps;
  fx.prevFood = st.food_collected;
  fx.prevGameOver = st.game_over;
  checkAchievements(data.achievements);
}

function drawArenaFx(ctx, cellW, cellH) {
  for (let i = fx.trail.length - 1; i >= 0; i -= 1) {
    const tr = fx.trail[i];
    tr.life *= 0.92;
    if (tr.life < 0.08) {
      fx.trail.splice(i, 1);
      continue;
    }
    ctx.fillStyle = `rgba(57, 255, 20, ${(tr.life * 0.16).toFixed(3)})`;
    ctx.fillRect(tr.x * cellW + 3, tr.y * cellH + 3, cellW - 6, cellH - 6);
  }

  for (let i = fx.particles.length - 1; i >= 0; i -= 1) {
    const p = fx.particles[i];
    p.gx += p.vx;
    p.gy += p.vy;
    p.life -= 0.05;
    if (p.life <= 0) {
      fx.particles.splice(i, 1);
      continue;
    }
    ctx.fillStyle = `rgba(250, 204, 21, ${p.life.toFixed(2)})`;
    ctx.beginPath();
    ctx.arc(p.gx * cellW, p.gy * cellH, Math.max(2, cellW * 0.1), 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawSnake(ctx, state, cellW, cellH) {
  const len = state.snake.length;
  for (let i = len - 1; i >= 1; i -= 1) {
    const [bx, by] = state.snake[i];
    const pad = Math.max(1.5, cellW * 0.1);
    const ratio = 1 - i / Math.max(len + 1, 2);
    ctx.fillStyle = `rgb(22, ${Math.round(135 + 65 * ratio)}, 74)`;
    ctx.fillRect(bx * cellW + pad, by * cellH + pad, cellW - 2 * pad, cellH - 2 * pad);
  }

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

function schedulePulseIfActive() {
  const total = xray.search ? xray.search.explored_order.length : 0;
  const active =
    fx.particles.length > 0 ||
    (xray.search &&
      xray.frame > 0 &&
      (xray.playing || xray.frame < total) &&
      (uiPrefs.showExplored || uiPrefs.showFrontier || uiPrefs.heatmap));
  if (active && xray.rafId === null) {
    xray.rafId = requestAnimationFrame(() => {
      xray.rafId = null;
      if (latestSnapshot && xray.search && xray.frame > 0) {
        drawBoard(latestSnapshot.state);
      }
    });
  }
}

/* Hover Tooltip (FR-42) */
function fmtNum(val) {
  return val === null || val === undefined ? "—" : Number(val).toFixed(Number.isInteger(val) ? 0 : 1);
}

function describeCellRole(x, y, state) {
  if (state.snake.length && state.snake[0][0] === x && state.snake[0][1] === y) return "Snake Head";
  if (state.snake.some((p, i) => i > 0 && p[0] === x && p[1] === y)) return "Snake Body";
  if (state.food.some((p) => p[0] === x && p[1] === y)) return "Food";
  if (state.obstacles.some((p) => p[0] === x && p[1] === y)) return "Obstacle";
  const search = xray.search;
  if (search && xray.frame > 0) {
    const explored = search.explored_order.slice(0, xray.frame);
    if (explored.some((p) => p[0] === x && p[1] === y)) return "Explored";
    const frontier = search.frontier_snapshots[xray.frame - 1] || [];
    if (frontier.some((p) => p[0] === x && p[1] === y)) return "Frontier";
  }
  return "Empty Cell";
}

function handleCanvasHover(evt) {
  if (!latestSnapshot) return;
  const state = latestSnapshot.state;
  const rect = el.canvas.getBoundingClientRect();
  const gx = Math.floor(((evt.clientX - rect.left) / rect.width) * state.width);
  const gy = Math.floor(((evt.clientY - rect.top) / rect.height) * state.height);
  if (gx < 0 || gx >= state.width || gy < 0 || gy >= state.height) {
    el.tooltip.hidden = true;
    return;
  }

  const meta = xray.search && xray.search.node_info ? xray.search.node_info[`${gx},${gy}`] : null;
  const role = describeCellRole(gx, gy, state);
  const parentStr = meta ? (meta.parent ? `(${meta.parent[0]}, ${meta.parent[1]})` : "Start") : "—";
  const orderStr = meta && meta.order ? `#${meta.order}` : "—";
  const gStr = meta ? fmtNum(meta.g) : "—";
  const hStr = meta ? fmtNum(meta.h) : "—";
  const fStr = meta ? fmtNum(meta.f) : "—";

  el.tooltip.innerHTML =
    `<div class="tt-head">(${gx}, ${gy}) · ${role}</div>` +
    `<div>g(n): ${gStr} | h(n): ${hStr} | f(n): ${fStr}</div>` +
    `<div>Parent: ${parentStr} | Order: ${orderStr}</div>`;
  el.tooltip.hidden = false;
  const left = Math.min(window.innerWidth - 210, evt.clientX + 14);
  const top = Math.min(window.innerHeight - 90, evt.clientY + 14);
  el.tooltip.style.left = `${Math.max(8, left)}px`;
  el.tooltip.style.top = `${Math.max(8, top)}px`;
}

/* "Why This Move?" Panel & Live Priority Queue (FR-43) */
function orderedFrontier(frontier, algo, nodeInfo) {
  const items = frontier.map((pt) => {
    const meta = (nodeInfo && nodeInfo[`${pt[0]},${pt[1]}`]) || {};
    return { pt, g: meta.g ?? null, h: meta.h ?? null, f: meta.f ?? null };
  });
  if (algo === "astar") {
    items.sort((a, b) => (a.f ?? 1e9) - (b.f ?? 1e9) || (a.h ?? 1e9) - (b.h ?? 1e9));
  } else if (algo === "ucs") {
    items.sort((a, b) => (a.g ?? 1e9) - (b.g ?? 1e9));
  } else if (algo === "greedy") {
    items.sort((a, b) => (a.h ?? 1e9) - (b.h ?? 1e9));
  } else if (algo === "dfs") {
    items.reverse();
  }
  return items;
}

function buildWhyExplanation(search, frameIdx, sortedQueue) {
  const algo = (search.algorithm || "search").toUpperCase();
  const pt = search.explored_order[frameIdx];
  const meta = (search.node_info && search.node_info[`${pt[0]},${pt[1]}`]) || {};
  const coord = `(${pt[0]},${pt[1]})`;
  const nextEntry = sortedQueue.find((e) => e.pt[0] !== pt[0] || e.pt[1] !== pt[1]);

  if (search.algorithm === "astar") {
    let msg = `A* chose ${coord} because f=${fmtNum(meta.f)} (g=${fmtNum(meta.g)} + h=${fmtNum(meta.h)}) was the lowest in the priority queue.`;
    if (nextEntry) msg += ` Next best: (${nextEntry.pt[0]},${nextEntry.pt[1]}) with f=${fmtNum(nextEntry.f)}.`;
    return msg;
  }
  if (search.algorithm === "ucs") {
    let msg = `UCS chose ${coord} because cumulative cost g=${fmtNum(meta.g)} was the lowest in the priority queue.`;
    if (nextEntry) msg += ` Next best: (${nextEntry.pt[0]},${nextEntry.pt[1]}) with g=${fmtNum(nextEntry.g)}.`;
    return msg;
  }
  if (search.algorithm === "greedy") {
    let msg = `Greedy chose ${coord} because heuristic h=${fmtNum(meta.h)} was the lowest in the priority queue.`;
    if (nextEntry) msg += ` Next best: (${nextEntry.pt[0]},${nextEntry.pt[1]}) with h=${fmtNum(nextEntry.h)}.`;
    return msg;
  }
  if (search.algorithm === "bfs") {
    return `BFS expanded ${coord} from the front of the FIFO queue at depth g=${fmtNum(meta.g)}.`;
  }
  if (search.algorithm === "dfs") {
    return `DFS expanded ${coord} from the top of the LIFO stack at depth g=${fmtNum(meta.g)}.`;
  }
  if (search.algorithm === "random") {
    return `Random Agent chose ${coord} randomly from ${sortedQueue.length || 1} legal neighbor(s).`;
  }
  return `${algo} expanded ${coord} at step #${frameIdx + 1}.`;
}

function updateWhyPanel() {
  const search = xray.search;
  const safety = xray.safety;
  if (!search || !search.explored_order.length || xray.frame <= 0) {
    el.whyText.textContent = "Step or start the AI to inspect its search decision.";
    el.whySafety.textContent = safety ? `Safety Brain: ${safety.strategy}` : "Safety Brain: —";
    el.pqList.innerHTML = '<li class="pq-item"><span>No active frontier</span><span>—</span></li>';
    return;
  }

  const idx = Math.min(xray.frame - 1, search.explored_order.length - 1);
  const rawFrontier = search.frontier_snapshots[idx] || [];
  const sorted = orderedFrontier(rawFrontier, search.algorithm, search.node_info);
  el.whyText.textContent = buildWhyExplanation(search, idx, sorted);

  if (safety) {
    const moveStr = safety.next_move ? `(${safety.next_move[0]},${safety.next_move[1]})` : "none";
    el.whySafety.textContent = `Safety Brain: ${safety.strategy} · next=${moveStr} · area=${safety.reachable_area}`;
  } else {
    el.whySafety.textContent = "Safety Brain: disabled";
  }

  const top5 = sorted.slice(0, 5);
  if (!top5.length) {
    el.pqList.innerHTML = '<li class="pq-item"><span>Frontier empty</span><span>—</span></li>';
    return;
  }
  el.pqList.innerHTML = top5
    .map((item, i) => {
      const cls = i === 0 ? "pq-item top" : "pq-item";
      const metrics =
        search.algorithm === "astar"
          ? `f=${fmtNum(item.f)} (g=${fmtNum(item.g)}+h=${fmtNum(item.h)})`
          : search.algorithm === "ucs"
            ? `g=${fmtNum(item.g)}`
            : search.algorithm === "greedy"
              ? `h=${fmtNum(item.h)}`
              : `g=${fmtNum(item.g)}`;
      return `<li class="${cls}"><span>(${item.pt[0]}, ${item.pt[1]})</span><span>${metrics}</span></li>`;
    })
    .join("");
}

const snapshotListeners = [];

function updatePresentationHud(data) {
  if (!el.presAlgo) return;
  const algo = data.algorithm || "astar";
  el.presAlgo.textContent = `${algo.toUpperCase()} SEARCH`;
  el.pScore.textContent = String(data.state.score);
  el.pFood.textContent = String(data.state.food_collected);
  el.pSteps.textContent = String(data.state.steps);
  el.pNodes.textContent = String(data.last_search ? data.last_search.nodes_explored : 0);
  el.presComplexity.innerHTML = ALGO_COMPLEXITY[algo] || "";
}

function togglePresentationMode() {
  const active = document.body.classList.toggle("presentation-mode");
  if (active) navigateTo("arena");
}

function renderSnapshot(data) {
  latestSnapshot = data;
  updateFxFromSnapshot(data);
  updateStatusBadge(data);
  updateControls(data);
  updateMetrics(data);
  updatePresentationHud(data);
  updateNoticeFromState(data);
  syncXrayFromSnapshot(data);
  renderXrayDependentViews();
  for (const fn of snapshotListeners) fn(data);
}

function navigateTo(target) {
  const buttons = document.querySelectorAll(".nav-btn");
  const pages = document.querySelectorAll(".page-view");
  buttons.forEach((b) => {
    const isActive = b.dataset.page === target;
    b.classList.toggle("active", isActive);
    if (isActive) el.pageTitle.textContent = b.textContent;
  });
  pages.forEach((p) => p.classList.toggle("active", p.id === `page-${target}`));
  if (target === "editor" && latestSnapshot) {
    for (const fn of snapshotListeners) fn(latestSnapshot);
  }
}

function bindNavigation() {
  const buttons = document.querySelectorAll(".nav-btn");
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => navigateTo(btn.dataset.page));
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
  if (el.heurSelect) {
    el.heurSelect.addEventListener("change", () => {
      apiPost("/api/config", { heuristic: el.heurSelect.value });
    });
  }
  if (el.toggleSafety) {
    el.toggleSafety.addEventListener("change", () => {
      apiPost("/api/config", { safety_enabled: el.toggleSafety.checked });
    });
  }
  el.speedSlider.addEventListener("input", () => {
    el.speedValue.textContent = `${el.speedSlider.value} ms`;
  });
  el.speedSlider.addEventListener("change", () => {
    apiPost("/api/config", { speed_ms: Number(el.speedSlider.value) });
  });

  el.toggleExplored.addEventListener("change", () => {
    uiPrefs.showExplored = el.toggleExplored.checked;
    renderXrayDependentViews();
  });
  el.togglePath.addEventListener("change", () => {
    uiPrefs.showPath = el.togglePath.checked;
    renderXrayDependentViews();
  });
  el.toggleFrontier.addEventListener("change", () => {
    uiPrefs.showFrontier = el.toggleFrontier.checked;
    renderXrayDependentViews();
  });
  el.toggleHeatmap.addEventListener("change", () => {
    uiPrefs.heatmap = el.toggleHeatmap.checked;
    renderXrayDependentViews();
  });
  el.heatmapMode.addEventListener("change", () => {
    uiPrefs.heatmapMode = el.heatmapMode.value;
    renderXrayDependentViews();
  });

  el.xrayBack.addEventListener("click", () => {
    stopXrayPlayback();
    xray.frame = Math.max(0, xray.frame - 1);
    updateScrubberUI();
    renderXrayDependentViews();
  });
  el.xrayFwd.addEventListener("click", () => {
    const total = xray.search ? xray.search.explored_order.length : 0;
    stopXrayPlayback();
    xray.frame = Math.min(total, xray.frame + 1);
    updateScrubberUI();
    renderXrayDependentViews();
  });
  el.xrayPlay.addEventListener("click", () => {
    if (xray.playing) stopXrayPlayback();
    else startXrayPlayback(false);
  });
  el.xrayScrubber.addEventListener("input", () => {
    stopXrayPlayback();
    xray.frame = Number(el.xrayScrubber.value);
    updateScrubberUI();
    renderXrayDependentViews();
  });

  el.canvas.addEventListener("mousemove", handleCanvasHover);
  el.canvas.addEventListener("mouseleave", () => {
    el.tooltip.hidden = true;
  });

  if (el.btnMute) {
    el.btnMute.addEventListener("click", () => {
      uiPrefs.muted = !uiPrefs.muted;
      el.btnMute.textContent = uiPrefs.muted ? "Muted" : "Sound On";
    });
  }
  if (el.btnPresent) el.btnPresent.addEventListener("click", togglePresentationMode);
  if (el.btnExitPresent) el.btnExitPresent.addEventListener("click", togglePresentationMode);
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
    if (evt.key.toLowerCase() === "p") {
      evt.preventDefault();
      togglePresentationMode();
      return;
    }
    const arenaActive = document.getElementById("page-arena")?.classList.contains("active");
    if (!arenaActive) return;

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
    } else if (lower === "v") {
      evt.preventDefault();
      const nextVis = !(uiPrefs.showExplored && uiPrefs.showPath && uiPrefs.showFrontier);
      uiPrefs.showExplored = nextVis;
      uiPrefs.showPath = nextVis;
      uiPrefs.showFrontier = nextVis;
      el.toggleExplored.checked = nextVis;
      el.togglePath.checked = nextVis;
      el.toggleFrontier.checked = nextVis;
      renderXrayDependentViews();
    } else if (lower === "h") {
      evt.preventDefault();
      uiPrefs.heatmap = !uiPrefs.heatmap;
      el.toggleHeatmap.checked = uiPrefs.heatmap;
      renderXrayDependentViews();
    } else if (ALGO_KEYS[key]) {
      evt.preventDefault();
      apiPost("/api/config", { algorithm: ALGO_KEYS[key] });
    }
  });
}

async function applySharedSeedFromUrl() {
  const params = new URLSearchParams(window.location.search);
  if (!params.has("seed")) return;
  const payload = { seed: Number(params.get("seed")) };
  if (params.has("width")) payload.width = Number(params.get("width"));
  if (params.has("height")) payload.height = Number(params.get("height"));
  if (params.has("obstacle_density")) payload.obstacle_density = Number(params.get("obstacle_density"));
  if (params.has("food_count")) payload.food_count = Number(params.get("food_count"));
  await apiPost("/api/new", payload);
}

window.SnakeApp = {
  apiPost,
  applySnapshot: renderSnapshot,
  checkAchievements,
  drawGrid,
  drawObstaclesAndFood,
  drawSnake,
  navigateTo,
  getSnapshot: () => latestSnapshot,
  onSnapshot: (fn) => snapshotListeners.push(fn),
};

bindNavigation();
bindControls();
bindKeyboardShortcuts();
applySharedSeedFromUrl().then(() => {
  fetchState();
  connectStream();
});
