/* SnakeMind AI Stage 8: Multi-Board Race, AI vs Human Duel & Headless Benchmark */

(function initRaceModule() {
  const app = window.SnakeApp;
  const pageRace = document.getElementById("page-race");
  if (!app || !pageRace) return;

  const DIR_VEC = {
    UP: [0, -1],
    DOWN: [0, 1],
    LEFT: [-1, 0],
    RIGHT: [1, 0],
  };

  const ALGO_COLORS = {
    bfs: "#38bdf8",
    dfs: "#a855f7",
    ucs: "#fb923c",
    greedy: "#facc15",
    astar: "#39ff14",
    random: "#f472b6",
  };

  const race = {
    data: null,
    states: [],
    frame: 0,
    maxFrames: 0,
    playing: false,
    timer: null,
  };

  const duel = {
    playing: false,
    timer: null,
    inFlight: false,
    latest: null,
  };

  const el = {
    tabBtns: pageRace.querySelectorAll(".subtab-btn"),
    panels: pageRace.querySelectorAll(".subtab-panel"),
    raceAlgos: document.querySelectorAll("#race-algo-checks input[type='checkbox']"),
    raceSize: document.getElementById("race-size"),
    raceSeed: document.getElementById("race-seed"),
    raceObs: document.getElementById("race-obs"),
    raceMaxSteps: document.getElementById("race-max-steps"),
    raceSpeed: document.getElementById("race-speed"),
    raceSafety: document.getElementById("race-safety"),
    raceRunBtn: document.getElementById("race-run-btn"),
    raceReplayBtn: document.getElementById("race-replay-btn"),
    raceBanner: document.getElementById("race-winner-banner"),
    raceGrid: document.getElementById("race-boards-grid"),
    raceTable: document.getElementById("race-table-body"),
    raceCharts: document.getElementById("race-charts-canvas"),
    duelAlgo: document.getElementById("duel-algo"),
    duelSize: document.getElementById("duel-size"),
    duelSeed: document.getElementById("duel-seed"),
    duelObs: document.getElementById("duel-obs"),
    duelSpeed: document.getElementById("duel-speed"),
    duelNewBtn: document.getElementById("duel-new-btn"),
    duelPlayBtn: document.getElementById("duel-play-btn"),
    duelStepBtn: document.getElementById("duel-step-btn"),
    duelBanner: document.getElementById("duel-winner-banner"),
    duelHumanStats: document.getElementById("duel-human-stats"),
    duelAiStats: document.getElementById("duel-ai-stats"),
    duelHumanCanvas: document.getElementById("duel-human-canvas"),
    duelAiCanvas: document.getElementById("duel-ai-canvas"),
    benchAlgos: document.querySelectorAll("#bench-algo-checks input[type='checkbox']"),
    benchN: document.getElementById("bench-n"),
    benchSeed: document.getElementById("bench-seed"),
    benchSize: document.getElementById("bench-size"),
    benchObs: document.getElementById("bench-obs"),
    benchMaxSteps: document.getElementById("bench-max-steps"),
    benchSafety: document.getElementById("bench-safety"),
    benchRunBtn: document.getElementById("bench-run-btn"),
    benchStatus: document.getElementById("bench-status"),
    benchTable: document.getElementById("bench-table-body"),
    benchCharts: document.getElementById("bench-charts-canvas"),
  };

  async function postJson(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Request failed.");
    return data;
  }

  function renderSimpleBoard(canvas, state) {
    const ctx = canvas.getContext("2d");
    const size = canvas.width;
    const cw = size / state.width;
    const ch = size / state.height;
    ctx.fillStyle = "#070b16";
    ctx.fillRect(0, 0, size, size);
    app.drawGrid(ctx, size, state.width, state.height, cw, ch);
    app.drawObstaclesAndFood(ctx, state, cw, ch);
    app.drawSnake(ctx, state, cw, ch);
  }

  function drawBarChartsGrid(canvas, rows, metrics) {
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    ctx.fillStyle = "#070b16";
    ctx.fillRect(0, 0, W, H);
    if (!rows.length) return;

    const cols = 3;
    const cellW = W / cols;
    const cellH = H / 2;

    metrics.forEach((metric, idx) => {
      const gx = (idx % cols) * cellW;
      const gy = Math.floor(idx / cols) * cellH;
      const padL = 24;
      const padR = 16;
      const padT = 34;
      const padB = 34;
      const plotW = cellW - padL - padR;
      const plotH = cellH - padT - padB;

      ctx.strokeStyle = "#1c2a4d";
      ctx.strokeRect(gx + 8, gy + 8, cellW - 16, cellH - 16);
      ctx.fillStyle = "#38bdf8";
      ctx.font = "bold 12px ui-monospace, Consolas, monospace";
      ctx.fillText(metric.label, gx + padL, gy + 24);

      const vals = rows.map((r) => Number(r[metric.key] || 0));
      const maxVal = Math.max(...vals, 0.001);
      const barGap = 8;
      const barW = Math.max(12, (plotW - barGap * (rows.length - 1)) / rows.length);

      rows.forEach((r, i) => {
        const val = vals[i];
        const barH = Math.max(2, (val / maxVal) * plotH);
        const bx = gx + padL + i * (barW + barGap);
        const by = gy + padT + (plotH - barH);
        ctx.fillStyle = ALGO_COLORS[r.algorithm] || "#38bdf8";
        ctx.fillRect(bx, by, barW, barH);

        ctx.fillStyle = "#e6edf7";
        ctx.font = "10px ui-monospace, Consolas, monospace";
        const valText = Number.isInteger(val) ? String(val) : val.toFixed(1);
        ctx.fillText(valText, bx, Math.max(gy + padT + 9, by - 3));
        ctx.fillStyle = "#8ea0c2";
        ctx.fillText(r.algorithm.toUpperCase().slice(0, 5), bx, gy + cellH - 16);
      });
    });
  }

  /* ---- Algorithm Race ---- */
  function stopRaceTimer() {
    race.playing = false;
    if (race.timer !== null) {
      clearInterval(race.timer);
      race.timer = null;
    }
    el.raceReplayBtn.textContent = "Replay Race";
  }

  function cloneInitialBoard(board) {
    return {
      width: board.width,
      height: board.height,
      snake: board.snake.map((p) => [...p]),
      direction: board.direction,
      food: board.food.map((p) => [...p]),
      obstacles: board.obstacles.map((p) => [...p]),
      score: 0,
      food_collected: 0,
      steps: 0,
      status: "READY",
    };
  }

  function buildRaceBoardCards(data) {
    el.raceGrid.innerHTML = "";
    race.states = data.results.map((r) => {
      const card = document.createElement("div");
      card.className = "race-mini-card";
      card.dataset.algo = r.algorithm;
      card.innerHTML =
        `<div class="race-mini-head"><span>${r.algorithm.toUpperCase()}</span><span class="r-status">READY</span></div>` +
        `<canvas class="race-mini-canvas" width="240" height="240"></canvas>` +
        `<div class="race-mini-stats"><span class="r-score">Score: 0</span><span class="r-steps">Steps: 0</span></div>`;
      el.raceGrid.appendChild(card);
      const st = cloneInitialBoard(data.initial_board);
      const canvas = card.querySelector("canvas");
      renderSimpleBoard(canvas, st);
      return {
        algo: r.algorithm,
        result: r,
        state: st,
        card,
        canvas,
        statusEl: card.querySelector(".r-status"),
        scoreEl: card.querySelector(".r-score"),
        stepsEl: card.querySelector(".r-steps"),
      };
    });
  }

  function advanceRaceFrame() {
    const cfg = race.data.config;
    const k = race.frame;
    for (const item of race.states) {
      const log = item.result.move_log || [];
      if (k >= log.length) continue;
      const ev = log[k];
      const st = item.state;
      st.direction = ev.move;
      const crashed =
        ev.event_type === "wall_collision" ||
        ev.event_type === "obstacle_collision" ||
        ev.event_type === "self_collision";
      if (!crashed) {
        const [dx, dy] = DIR_VEC[ev.move];
        let nx = st.snake[0][0] + dx;
        let ny = st.snake[0][1] + dy;
        if (!cfg.wall_collision) {
          nx = (nx + st.width) % st.width;
          ny = (ny + st.height) % st.height;
        }
        const ate = ev.event_type === "eat" || ev.event_type === "win";
        st.snake = ate ? [[nx, ny], ...st.snake] : [[nx, ny], ...st.snake.slice(0, -1)];
        st.food = ev.food.map((p) => [...p]);
        st.score = ev.score;
        st.food_collected = ev.food_collected;
        st.steps = ev.step;
        st.status = ev.event_type === "win" ? "WON" : ev.event_type === "max_steps" ? "MAX STEPS" : "RUNNING";
      } else {
        st.status = ev.event_type.replace("_collision", "").toUpperCase();
      }
      renderSimpleBoard(item.canvas, st);
      item.statusEl.textContent = st.status;
      item.scoreEl.textContent = `Score: ${st.score} · Food: ${st.food_collected}`;
      item.stepsEl.textContent = `Steps: ${st.steps}`;
    }
    race.frame += 1;
    renderRaceTable(race.frame >= race.maxFrames);
    if (race.frame >= race.maxFrames) {
      finishRaceReplay();
    }
  }

  function finishRaceReplay() {
    stopRaceTimer();
    for (const item of race.states) {
      const isWin = item.algo === race.data.winner;
      item.card.classList.toggle("winner", isWin);
      item.statusEl.textContent = item.result.survival ? (item.result.termination_reason === "board_full" ? "WON" : "SURVIVED") : "CRASHED";
    }
    const winRes = race.data.results.find((r) => r.algorithm === race.data.winner);
    el.raceBanner.className = "winner-banner won";
    el.raceBanner.textContent = winRes
      ? `Winner: ${winRes.algorithm.toUpperCase()} · Score ${winRes.score} · Food ${winRes.food_collected} · Seed ${race.data.seed}`
      : `Race complete · Seed ${race.data.seed}`;
  }

  function renderRaceTable(finalMode) {
    const rows = race.states.map((item) => {
      const r = item.result;
      const st = item.state;
      return {
        algorithm: r.algorithm,
        score: finalMode ? r.score : st.score,
        food_collected: finalMode ? r.food_collected : st.food_collected,
        steps: finalMode ? r.steps : st.steps,
        survival: finalMode ? (r.survival ? "Yes" : "No") : st.status,
        collisions: finalMode ? r.collisions : "—",
        nodes_explored: finalMode ? r.nodes_explored : "—",
        path_length: finalMode ? r.path_length : "—",
        path_cost: finalMode ? r.path_cost : "—",
        time_ms: finalMode ? r.time_ms.toFixed(2) : "—",
      };
    });
    rows.sort((a, b) => b.score - a.score || b.food_collected - a.food_collected);
    el.raceTable.innerHTML = rows
      .map(
        (r) =>
          `<tr><td>${r.algorithm.toUpperCase()}</td><td>${r.score}</td><td>${r.food_collected}</td>` +
          `<td>${r.steps}</td><td>${r.survival}</td><td>${r.collisions}</td><td>${r.nodes_explored}</td>` +
          `<td>${r.path_length}</td><td>${r.path_cost}</td><td>${r.time_ms}</td></tr>`
      )
      .join("");
  }

  function startRaceReplay(reset = false) {
    if (!race.data) return;
    stopRaceTimer();
    if (reset || race.frame >= race.maxFrames) {
      race.frame = 0;
      buildRaceBoardCards(race.data);
    }
    if (race.maxFrames === 0) {
      finishRaceReplay();
      return;
    }
    race.playing = true;
    el.raceReplayBtn.disabled = false;
    el.raceReplayBtn.textContent = "Pause Replay";
    const speed = Math.max(20, Math.min(300, Number(el.raceSpeed.value) || 60));
    race.timer = setInterval(advanceRaceFrame, speed);
  }

  async function handleRunRace() {
    const selected = Array.from(el.raceAlgos)
      .filter((c) => c.checked)
      .map((c) => c.value);
    if (!selected.length || selected.length > 5) {
      el.raceBanner.className = "winner-banner danger";
      el.raceBanner.textContent = "Please select between 1 and 5 algorithms.";
      return;
    }
    el.raceRunBtn.disabled = true;
    el.raceBanner.className = "winner-banner";
    el.raceBanner.textContent = "Running headless race on identical seeded boards...";
    try {
      const size = Number(el.raceSize.value) || 15;
      const data = await postJson("/api/race", {
        algorithms: selected,
        width: size,
        height: size,
        seed: el.raceSeed.value.trim() ? Number(el.raceSeed.value) : null,
        obstacle_density: (Number(el.raceObs.value) || 0) / 100,
        max_steps: Number(el.raceMaxSteps.value) || 200,
        safety_enabled: el.raceSafety.checked,
      });
      race.data = data;
      if (data.achievements) app.checkAchievements(data.achievements);
      race.maxFrames = Math.max(...data.results.map((r) => (r.move_log || []).length), 0);
      drawBarChartsGrid(el.raceCharts, data.results, [
        { key: "time_ms", label: "Time (ms)" },
        { key: "nodes_explored", label: "Nodes Explored" },
        { key: "path_length", label: "Avg Path Length" },
        { key: "path_cost", label: "Avg Path Cost" },
        { key: "food_collected", label: "Food Collected" },
        { key: "score", label: "Score" },
      ]);
      startRaceReplay(true);
    } catch (err) {
      el.raceBanner.className = "winner-banner danger";
      el.raceBanner.textContent = err.message;
    } finally {
      el.raceRunBtn.disabled = false;
    }
  }

  /* ---- AI vs Human Split-Screen Duel ---- */
  function stopDuelLoop() {
    duel.playing = false;
    if (duel.timer !== null) {
      clearInterval(duel.timer);
      duel.timer = null;
    }
    el.duelPlayBtn.textContent = "Start Duel";
  }

  function renderDuel(data) {
    duel.latest = data;
    renderSimpleBoard(el.duelHumanCanvas, data.human);
    renderSimpleBoard(el.duelAiCanvas, data.ai);
    el.duelHumanStats.textContent = `Score: ${data.human.score} · Food: ${data.human.food_collected} · Steps: ${data.human.steps}`;
    el.duelAiStats.textContent = `Score: ${data.ai.score} · Food: ${data.ai.food_collected} · Nodes: ${data.ai_nodes}`;

    if (data.finished) {
      stopDuelLoop();
      el.duelBanner.className = data.winner === "human" ? "winner-banner won" : "winner-banner";
      const label =
        data.winner === "human"
          ? "HUMAN WINS!"
          : data.winner === "ai"
            ? `${data.algorithm.toUpperCase()} AI WINS!`
            : "TIE GAME!";
      el.duelBanner.textContent = `${label} Human: ${data.human.score} vs ${data.algorithm.toUpperCase()}: ${data.ai.score} (Seed ${data.seed})`;
    } else {
      el.duelBanner.className = "winner-banner";
      el.duelBanner.textContent = duel.playing
        ? `Duel live (Seed ${data.seed}) — steer Human with Arrows or WASD!`
        : `Duel ready (Seed ${data.seed}) — press Start Duel to race ${data.algorithm.toUpperCase()}.`;
    }
  }

  async function initNewDuel() {
    stopDuelLoop();
    const size = Number(el.duelSize.value) || 15;
    const data = await postJson("/api/duel/new", {
      algorithm: el.duelAlgo.value,
      width: size,
      height: size,
      seed: el.duelSeed.value.trim() ? Number(el.duelSeed.value) : null,
      obstacle_density: (Number(el.duelObs.value) || 0) / 100,
      speed_ms: Number(el.duelSpeed.value) || 160,
    });
    renderDuel(data);
  }

  async function tickDuel() {
    if (duel.inFlight) return;
    duel.inFlight = true;
    try {
      const data = await postJson("/api/duel/tick", {});
      renderDuel(data);
    } finally {
      duel.inFlight = false;
    }
  }

  /* ---- Headless Benchmark ---- */
  async function handleRunBenchmark() {
    const selected = Array.from(el.benchAlgos)
      .filter((c) => c.checked)
      .map((c) => c.value);
    if (!selected.length) {
      el.benchStatus.className = "winner-banner danger";
      el.benchStatus.textContent = "Select at least one algorithm.";
      return;
    }
    el.benchRunBtn.disabled = true;
    el.benchStatus.className = "winner-banner";
    el.benchStatus.textContent = "Running seeded benchmark games...";
    try {
      const size = Number(el.benchSize.value) || 15;
      const data = await postJson("/api/benchmark", {
        algorithms: selected,
        n: Number(el.benchN.value) || 50,
        seed: Number(el.benchSeed.value) || 1000,
        width: size,
        height: size,
        obstacle_density: (Number(el.benchObs.value) || 0) / 100,
        max_steps: Number(el.benchMaxSteps.value) || 150,
        safety_enabled: el.benchSafety.checked,
      });
      el.benchStatus.className = "winner-banner won";
      el.benchStatus.textContent = `Completed ${data.n} games/algorithm on seeds ${data.base_seed}..${data.base_seed + data.n - 1}.`;
      el.benchTable.innerHTML = data.results
        .map(
          (r) =>
            `<tr><td>${r.algorithm.toUpperCase()}</td><td>${r.games}</td><td>${r.avg_score}</td>` +
            `<td>${r.avg_food}</td><td>${r.avg_steps}</td><td>${r.survival_rate}%</td>` +
            `<td>${r.collision_rate}%</td><td>${r.avg_nodes_explored}</td>` +
            `<td>${r.avg_path_length}</td><td>${r.avg_path_cost}</td><td>${r.avg_time_ms.toFixed(2)}</td></tr>`
        )
        .join("");
      drawBarChartsGrid(el.benchCharts, data.results, [
        { key: "avg_score", label: "Avg Score" },
        { key: "avg_food", label: "Avg Food" },
        { key: "survival_rate", label: "Survival %" },
        { key: "avg_nodes_explored", label: "Avg Nodes" },
        { key: "avg_path_length", label: "Avg Path Length" },
        { key: "avg_time_ms", label: "Avg Time (ms)" },
      ]);
    } catch (err) {
      el.benchStatus.className = "winner-banner danger";
      el.benchStatus.textContent = err.message;
    } finally {
      el.benchRunBtn.disabled = false;
    }
  }

  /* ---- Bindings ---- */
  el.tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.subtab;
      el.tabBtns.forEach((b) => b.classList.toggle("active", b === btn));
      el.panels.forEach((p) => p.classList.toggle("active", p.id === `panel-${target}`));
      if (target === "race-duel" && !duel.latest) {
        initNewDuel().catch(() => {});
      }
    });
  });

  el.raceAlgos.forEach((chk) => {
    chk.addEventListener("change", () => {
      const count = Array.from(el.raceAlgos).filter((c) => c.checked).length;
      if (count > 5) {
        chk.checked = false;
        el.raceBanner.className = "winner-banner danger";
        el.raceBanner.textContent = "Maximum 5 algorithms allowed in a single race.";
      }
    });
  });

  el.raceRunBtn.addEventListener("click", handleRunRace);
  el.raceReplayBtn.addEventListener("click", () => {
    if (race.playing) stopRaceTimer();
    else startRaceReplay(race.frame >= race.maxFrames);
  });

  el.duelNewBtn.addEventListener("click", () => initNewDuel().catch(() => {}));
  el.duelStepBtn.addEventListener("click", () => tickDuel().catch(() => {}));
  el.duelPlayBtn.addEventListener("click", async () => {
    if (duel.playing) {
      stopDuelLoop();
      return;
    }
    if (!duel.latest || duel.latest.finished) {
      await initNewDuel();
    }
    duel.playing = true;
    el.duelPlayBtn.textContent = "Pause Duel";
    const speed = Math.max(60, Math.min(400, Number(el.duelSpeed.value) || 160));
    duel.timer = setInterval(() => tickDuel().catch(() => {}), speed);
  });

  window.addEventListener("keydown", (evt) => {
    if (!pageRace.classList.contains("active")) return;
    const duelPanel = document.getElementById("panel-race-duel");
    if (!duelPanel || !duelPanel.classList.contains("active")) return;
    const tag = evt.target && evt.target.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    const map = {
      ArrowUp: "UP",
      ArrowDown: "DOWN",
      ArrowLeft: "LEFT",
      ArrowRight: "RIGHT",
      w: "UP",
      s: "DOWN",
      a: "LEFT",
      d: "RIGHT",
    };
    const dir = map[evt.key] || map[evt.key.toLowerCase()];
    if (dir) {
      evt.preventDefault();
      postJson("/api/duel/steer", { direction: dir }).then(renderDuel).catch(() => {});
    }
  });

  el.benchRunBtn.addEventListener("click", handleRunBenchmark);
})();
