/* SnakeMind AI Stage 9: Dashboard, Replay & History, Leaderboard & Reports */

(function initStage9Analytics() {
  const app = window.SnakeApp;
  if (!app) return;

  const hist = {
    offset: 0,
    limit: 10,
    total: 0,
  };

  const replay = {
    frames: [],
    frame: 0,
    playing: false,
    timer: null,
  };

  const el = {
    dashRefresh: document.getElementById("dash-refresh-btn"),
    dashEmpty: document.getElementById("dash-empty"),
    dTotal: document.getElementById("d-total"),
    dWinRate: document.getElementById("d-winrate"),
    dBestScore: document.getElementById("d-best-score"),
    dBestAlgo: document.getElementById("d-best-algo"),
    dAvgNodes: document.getElementById("d-avg-nodes"),
    dashLine: document.getElementById("dash-line-chart"),
    dashBar: document.getElementById("dash-bar-chart"),
    hSearch: document.getElementById("hist-search"),
    hAlgo: document.getElementById("hist-algo"),
    hMode: document.getElementById("hist-mode"),
    hResult: document.getElementById("hist-result"),
    hSort: document.getElementById("hist-sort"),
    hOrder: document.getElementById("hist-order"),
    hBtn: document.getElementById("hist-search-btn"),
    hBody: document.getElementById("hist-table-body"),
    hPrev: document.getElementById("hist-prev"),
    hNext: document.getElementById("hist-next"),
    hPageInfo: document.getElementById("hist-page-info"),
    rMeta: document.getElementById("replay-meta"),
    rCanvas: document.getElementById("replay-canvas"),
    rPlay: document.getElementById("replay-play"),
    rStep: document.getElementById("replay-step"),
    rRestart: document.getElementById("replay-restart"),
    rScrubber: document.getElementById("replay-scrubber"),
    rCounter: document.getElementById("replay-counter"),
    rSpeed: document.getElementById("replay-speed"),
    rSpeedVal: document.getElementById("replay-speed-val"),
    lbRefresh: document.getElementById("lb-refresh-btn"),
    lbScore: document.getElementById("lb-score"),
    lbFood: document.getElementById("lb-food"),
    lbSurvival: document.getElementById("lb-survival"),
    lbAlgo: document.getElementById("lb-algo"),
    lbHva: document.getElementById("lb-hva"),
    repCsv: document.getElementById("rep-export-csv"),
    repHtml: document.getElementById("rep-open-html"),
  };

  /* ---- Dashboard ---- */
  function drawLineChart(canvas, games) {
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    ctx.fillStyle = "#070b16";
    ctx.fillRect(0, 0, W, H);
    if (!games.length) {
      ctx.fillStyle = "#8ea0c2";
      ctx.font = "13px ui-monospace, Consolas, monospace";
      ctx.fillText("No game history yet", 24, H / 2);
      return;
    }
    const pad = 34;
    const plotW = W - pad * 2;
    const plotH = H - pad * 2;
    const maxScore = Math.max(...games.map((g) => g.score), 10);

    ctx.strokeStyle = "#1c2a4d";
    ctx.strokeRect(pad, pad, plotW, plotH);

    ctx.strokeStyle = "#39ff14";
    ctx.lineWidth = 2;
    ctx.beginPath();
    games.forEach((g, i) => {
      const x = pad + (games.length === 1 ? plotW / 2 : (i / (games.length - 1)) * plotW);
      const y = pad + plotH - (g.score / maxScore) * plotH;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();

    ctx.fillStyle = "#38bdf8";
    ctx.font = "11px ui-monospace, Consolas, monospace";
    ctx.fillText(`Max Score: ${maxScore}`, pad, 20);
  }

  function drawAlgoBarChart(canvas, algos) {
    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    ctx.fillStyle = "#070b16";
    ctx.fillRect(0, 0, W, H);
    if (!algos.length) {
      ctx.fillStyle = "#8ea0c2";
      ctx.font = "13px ui-monospace, Consolas, monospace";
      ctx.fillText("No algorithm stats yet", 24, H / 2);
      return;
    }
    const pad = 36;
    const plotW = W - pad * 2;
    const plotH = H - pad * 2;
    const maxVal = Math.max(...algos.map((a) => Number(a.avg_score || 0)), 1);
    const gap = 12;
    const barW = Math.max(20, (plotW - gap * (algos.length - 1)) / algos.length);

    algos.forEach((a, i) => {
      const val = Number(a.avg_score || 0);
      const bh = Math.max(3, (val / maxVal) * plotH);
      const bx = pad + i * (barW + gap);
      const by = pad + plotH - bh;
      ctx.fillStyle = "#38bdf8";
      ctx.fillRect(bx, by, barW, bh);
      ctx.fillStyle = "#e6edf7";
      ctx.font = "11px ui-monospace, Consolas, monospace";
      ctx.fillText(String(val), bx, Math.max(20, by - 4));
      ctx.fillStyle = "#8ea0c2";
      ctx.fillText(String(a.algorithm).toUpperCase(), bx, H - 14);
    });
  }

  async function loadDashboard() {
    const res = await fetch("/api/analytics", { cache: "no-store" });
    if (!res.ok) return;
    const data = await res.json();
    el.dashEmpty.hidden = data.total_games > 0;
    el.dTotal.textContent = String(data.total_games);
    el.dWinRate.textContent = `${data.win_rate}%`;
    el.dBestScore.textContent = String(data.best_score);
    el.dBestAlgo.textContent = data.best_algorithm ? data.best_algorithm.toUpperCase() : "—";
    el.dAvgNodes.textContent = String(data.avg_nodes_explored);
    drawLineChart(el.dashLine, data.games_over_time || []);
    drawAlgoBarChart(el.dashBar, data.per_algorithm || []);
  }

  /* ---- History & Replay Theatre ---- */
  function stopReplay() {
    replay.playing = false;
    if (replay.timer !== null) {
      clearInterval(replay.timer);
      replay.timer = null;
    }
    el.rPlay.textContent = "▶ Play";
  }

  function renderReplayFrame() {
    const total = Math.max(replay.frames.length - 1, 0);
    el.rScrubber.max = String(total);
    el.rScrubber.value = String(replay.frame);
    el.rCounter.textContent = `${replay.frame} / ${total}`;
    el.rPlay.disabled = replay.frames.length <= 1;
    el.rStep.disabled = replay.frames.length <= 1 || replay.frame >= total;
    el.rRestart.disabled = replay.frames.length <= 1;

    const st = replay.frames[replay.frame];
    if (!st) return;
    const ctx = el.rCanvas.getContext("2d");
    const size = el.rCanvas.width;
    const cw = size / st.width;
    const ch = size / st.height;
    ctx.fillStyle = "#070b16";
    ctx.fillRect(0, 0, size, size);
    app.drawGrid(ctx, size, st.width, st.height, cw, ch);
    app.drawObstaclesAndFood(ctx, st, cw, ch);
    app.drawSnake(ctx, st, cw, ch);
  }

  async function openReplay(gameId) {
    stopReplay();
    const res = await fetch(`/api/replay/${gameId}`, { cache: "no-store" });
    if (!res.ok) return;
    const data = await res.json();
    replay.frames = data.frames || [];
    replay.frame = 0;
    el.rMeta.textContent = `#${data.id} · ${String(data.algorithm).toUpperCase()} · Score ${data.score}`;
    renderReplayFrame();
  }

  async function deleteGame(gameId) {
    const res = await fetch(`/api/history/${gameId}`, { method: "DELETE" });
    if (res.ok) loadHistory();
  }

  async function loadHistory() {
    const params = new URLSearchParams({
      limit: String(hist.limit),
      offset: String(hist.offset),
      sort: el.hSort.value,
      order: el.hOrder.value,
    });
    if (el.hSearch.value.trim()) params.set("search", el.hSearch.value.trim());
    if (el.hAlgo.value) params.set("algorithm", el.hAlgo.value);
    if (el.hMode.value) params.set("mode", el.hMode.value);
    if (el.hResult && el.hResult.value) params.set("result", el.hResult.value);

    const res = await fetch(`/api/history?${params.toString()}`, { cache: "no-store" });
    if (!res.ok) return;
    const data = await res.json();
    hist.total = data.total;
    const page = Math.floor(hist.offset / hist.limit) + 1;
    const pages = Math.max(1, Math.ceil(hist.total / hist.limit));
    el.hPageInfo.textContent = `Page ${page} of ${pages} (${hist.total})`;
    el.hPrev.disabled = hist.offset <= 0;
    el.hNext.disabled = hist.offset + hist.limit >= hist.total;

    if (!data.games.length) {
      el.hBody.innerHTML = '<tr><td colspan="8" class="muted-cell">No matching games found.</td></tr>';
      return;
    }
    el.hBody.innerHTML = data.games
      .map(
        (g) =>
          `<tr><td>${g.id}</td><td>${String(g.algorithm).toUpperCase()}</td><td>${g.mode}</td>` +
          `<td>${g.score}</td><td>${g.food_collected}</td><td>${g.steps}</td><td>${g.result}</td>` +
          `<td><button type="button" class="btn" data-replay="${g.id}">Replay</button> ` +
          `<button type="button" class="btn btn-danger" data-del="${g.id}">Del</button></td></tr>`
      )
      .join("");

    el.hBody.querySelectorAll("[data-replay]").forEach((b) =>
      b.addEventListener("click", () => openReplay(Number(b.dataset.replay)))
    );
    el.hBody.querySelectorAll("[data-del]").forEach((b) =>
      b.addEventListener("click", () => deleteGame(Number(b.dataset.del)))
    );
  }

  /* ---- Leaderboard ---- */
  function fillBody(tbody, rows, cols, formatter) {
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="${cols}" class="muted-cell">No data yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = rows.map(formatter).join("");
  }

  async function loadLeaderboard() {
    const res = await fetch("/api/leaderboard", { cache: "no-store" });
    if (!res.ok) return;
    const data = await res.json();
    fillBody(
      el.lbScore,
      data.highest_score,
      5,
      (r, i) => `<tr><td>${i + 1}</td><td>${String(r.algorithm).toUpperCase()}</td><td>${r.mode}</td><td>${r.score}</td><td>${r.food_collected}</td></tr>`
    );
    fillBody(
      el.lbFood,
      data.most_food,
      5,
      (r, i) => `<tr><td>${i + 1}</td><td>${String(r.algorithm).toUpperCase()}</td><td>${r.mode}</td><td>${r.food_collected}</td><td>${r.score}</td></tr>`
    );
    fillBody(
      el.lbSurvival,
      data.longest_survival,
      5,
      (r, i) => `<tr><td>${i + 1}</td><td>${String(r.algorithm).toUpperCase()}</td><td>${r.steps}</td><td>${r.score}</td><td>${r.result}</td></tr>`
    );
    fillBody(
      el.lbAlgo,
      data.best_algorithm,
      5,
      (r) => `<tr><td>${String(r.algorithm).toUpperCase()}</td><td>${r.games}</td><td>${r.avg_score}</td><td>${r.best_score}</td><td>${r.avg_food}</td></tr>`
    );
    fillBody(
      el.lbHva,
      data.human_vs_ai,
      5,
      (r) => `<tr><td>${String(r.mode).toUpperCase()}</td><td>${r.games}</td><td>${r.avg_score}</td><td>${r.best_score}</td><td>${r.avg_food}</td></tr>`
    );
    renderAchievements(data.achievements || []);
  }

  function renderAchievements(unlocked) {
    const box = document.getElementById("lb-achievements");
    if (!box) return;
    const byName = new Map(unlocked.map((a) => [a.name, a.unlocked_at]));
    const catalog = [
      { name: "First Win", desc: "Complete and win a game (board full or no-respawn clear)." },
      { name: "50 Food", desc: "Collect 50 food items in a game or cumulatively across runs." },
      { name: "A* Beats BFS", desc: "Win or tie BFS with fewer nodes explored in an Algorithm Race." },
    ];
    box.innerHTML = catalog
      .map((item) => {
        const ts = byName.get(item.name);
        return (
          `<div class="ach-card ${ts ? "unlocked" : ""}">` +
          `<strong>${item.name}</strong>` +
          `<div style="font-size:0.8rem; color:var(--muted); margin:4px 0;">${item.desc}</div>` +
          `<div class="mono" style="font-size:0.74rem; color:${ts ? "var(--green)" : "var(--muted)"};">` +
          `${ts ? "Unlocked: " + ts : "Locked"}</div></div>`
        );
      })
      .join("");
  }

  /* ---- Bindings ---- */
  el.dashRefresh.addEventListener("click", loadDashboard);
  el.lbRefresh.addEventListener("click", loadLeaderboard);
  el.hBtn.addEventListener("click", () => {
    hist.offset = 0;
    loadHistory();
  });
  el.hPrev.addEventListener("click", () => {
    hist.offset = Math.max(0, hist.offset - hist.limit);
    loadHistory();
  });
  el.hNext.addEventListener("click", () => {
    hist.offset += hist.limit;
    loadHistory();
  });

  el.rPlay.addEventListener("click", () => {
    const total = Math.max(replay.frames.length - 1, 0);
    if (replay.playing) {
      stopReplay();
      return;
    }
    if (replay.frame >= total) replay.frame = 0;
    replay.playing = true;
    el.rPlay.textContent = "❚❚ Pause";
    const speed = Number(el.rSpeed.value) || 90;
    replay.timer = setInterval(() => {
      if (replay.frame >= total) {
        stopReplay();
        return;
      }
      replay.frame += 1;
      renderReplayFrame();
      if (replay.frame >= total) stopReplay();
    }, speed);
  });
  el.rStep.addEventListener("click", () => {
    stopReplay();
    const total = Math.max(replay.frames.length - 1, 0);
    replay.frame = Math.min(total, replay.frame + 1);
    renderReplayFrame();
  });
  el.rRestart.addEventListener("click", () => {
    stopReplay();
    replay.frame = 0;
    renderReplayFrame();
  });
  el.rScrubber.addEventListener("input", () => {
    stopReplay();
    replay.frame = Number(el.rScrubber.value);
    renderReplayFrame();
  });
  el.rSpeed.addEventListener("input", () => {
    el.rSpeedVal.textContent = `${el.rSpeed.value} ms`;
  });

  el.repCsv.addEventListener("click", () => {
    window.location.href = "/api/export.csv";
  });
  el.repHtml.addEventListener("click", () => {
    window.open("/api/report.html", "_blank", "noopener");
  });

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = btn.dataset.page;
      if (p === "dashboard") loadDashboard();
      else if (p === "history") loadHistory();
      else if (p === "leaderboard") loadLeaderboard();
    });
  });
})();
