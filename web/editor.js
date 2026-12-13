/* SnakeMind AI Stage 7: Level Editor Canvas Interactions, Rules & Presets */

(function initLevelEditor() {
  const app = window.SnakeApp;
  const canvas = document.getElementById("editor-canvas");
  if (!app || !canvas) return;

  const ed = {
    feedback: document.getElementById("editor-feedback"),
    coord: document.getElementById("ed-coord"),
    toolBtns: document.querySelectorAll(".tool-btn"),
    btnRandom: document.getElementById("ed-random"),
    btnClear: document.getElementById("ed-clear"),
    btnPlayArena: document.getElementById("ed-play-arena"),
    presetName: document.getElementById("ed-preset-name"),
    btnSavePreset: document.getElementById("ed-save-preset"),
    presetSelect: document.getElementById("ed-preset-select"),
    btnLoadPreset: document.getElementById("ed-load-preset"),
    btnDeletePreset: document.getElementById("ed-delete-preset"),
    shareOutput: document.getElementById("ed-share-output"),
    btnShareSeed: document.getElementById("ed-share-seed"),
    width: document.getElementById("ed-width"),
    height: document.getElementById("ed-height"),
    seed: document.getElementById("ed-seed"),
    maxSteps: document.getElementById("ed-max-steps"),
    foodCount: document.getElementById("ed-food-count"),
    speed: document.getElementById("ed-speed"),
    obsDensity: document.getElementById("ed-obs-density"),
    obsVal: document.getElementById("ed-obs-val"),
    wallCol: document.getElementById("ed-wall-col"),
    obsCol: document.getElementById("ed-obs-col"),
    selfCol: document.getElementById("ed-self-col"),
    respawn: document.getElementById("ed-respawn"),
    btnApplyRules: document.getElementById("ed-apply-rules"),
  };

  let activeTool = "wall";
  let hoverCell = null;
  let dragObj = null; // { kind: "snake"|"food", fromX, fromY, curX, curY, moved }
  let paintOp = null; // { mode: "wall"|"erase", seen: Set<string> }

  function setFeedback(msg, tone = "") {
    ed.feedback.textContent = msg;
    ed.feedback.className = tone ? `board-notice ${tone}` : "board-notice";
  }

  function cellFromEvent(evt) {
    const snap = app.getSnapshot();
    if (!snap) return null;
    const rect = canvas.getBoundingClientRect();
    const gx = Math.floor(((evt.clientX - rect.left) / rect.width) * snap.state.width);
    const gy = Math.floor(((evt.clientY - rect.top) / rect.height) * snap.state.height);
    if (gx < 0 || gx >= snap.state.width || gy < 0 || gy >= snap.state.height) return null;
    return [gx, gy];
  }

  async function placeRequest(payload, okMsg) {
    try {
      const res = await fetch("/api/place", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        setFeedback(data.error || "Invalid placement rejected.", "danger");
        return null;
      }
      if (okMsg) setFeedback(okMsg, "victory");
      app.applySnapshot(data);
      return data;
    } catch (_err) {
      setFeedback("Failed to reach server.", "danger");
      return null;
    }
  }

  function drawEditorBoard(snap) {
    if (!snap) return;
    const state = snap.state;
    const ctx = canvas.getContext("2d");
    const size = canvas.width;
    const cellW = size / state.width;
    const cellH = size / state.height;

    ctx.fillStyle = "#070b16";
    ctx.fillRect(0, 0, size, size);
    app.drawGrid(ctx, size, state.width, state.height, cellW, cellH);

    if (hoverCell) {
      ctx.fillStyle = "rgba(56, 189, 248, 0.14)";
      ctx.fillRect(hoverCell[0] * cellW + 1, hoverCell[1] * cellH + 1, cellW - 2, cellH - 2);
    }
    app.drawObstaclesAndFood(ctx, state, cellW, cellH);
    app.drawSnake(ctx, state, cellW, cellH);

    if (dragObj && dragObj.moved) {
      ctx.save();
      ctx.strokeStyle = dragObj.kind === "snake" ? "#39ff14" : "#ff5533";
      ctx.setLineDash([4, 4]);
      ctx.lineWidth = 2;
      ctx.strokeRect(dragObj.curX * cellW + 2, dragObj.curY * cellH + 2, cellW - 4, cellH - 4);
      ctx.restore();
    }
  }

  function syncRuleInputs(snap) {
    if (!snap) return;
    const cfg = snap.config;
    if (document.activeElement !== ed.width) ed.width.value = String(cfg.width);
    if (document.activeElement !== ed.height) ed.height.value = String(cfg.height);
    if (document.activeElement !== ed.seed) ed.seed.value = cfg.seed !== null ? String(cfg.seed) : "";
    if (document.activeElement !== ed.maxSteps) {
      ed.maxSteps.value = cfg.max_steps !== null ? String(cfg.max_steps) : "";
    }
    if (document.activeElement !== ed.foodCount) ed.foodCount.value = String(cfg.food_count);
    if (document.activeElement !== ed.speed) ed.speed.value = String(snap.speed_ms);
    const pct = Math.round((cfg.obstacle_density || 0) * 100);
    ed.obsDensity.value = String(pct);
    ed.obsVal.textContent = `${pct}%`;
    ed.wallCol.checked = Boolean(cfg.wall_collision);
    ed.obsCol.checked = Boolean(cfg.obstacle_collision);
    ed.selfCol.checked = Boolean(cfg.self_collision);
    ed.respawn.checked = Boolean(cfg.respawn_food);
  }

  function collectRulePayload(overrideSeed = undefined) {
    const seedVal = overrideSeed !== undefined ? overrideSeed : (ed.seed.value.trim() ? Number(ed.seed.value) : null);
    const maxStepsVal = ed.maxSteps.value.trim() ? Number(ed.maxSteps.value) : null;
    return {
      width: Number(ed.width.value) || 20,
      height: Number(ed.height.value) || 20,
      seed: seedVal,
      max_steps: maxStepsVal,
      food_count: Number(ed.foodCount.value) || 1,
      speed_ms: Number(ed.speed.value) || 120,
      obstacle_density: Number(ed.obsDensity.value) / 100,
      wall_collision: ed.wallCol.checked,
      obstacle_collision: ed.obsCol.checked,
      self_collision: ed.selfCol.checked,
      respawn_food: ed.respawn.checked,
    };
  }

  async function refreshPresets() {
    try {
      const res = await fetch("/api/presets", { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      const presets = data.presets || [];
      ed.presetSelect.innerHTML = "";
      if (!presets.length) {
        const emptyOpt = document.createElement("option");
        emptyOpt.value = "";
        emptyOpt.textContent = "No presets saved";
        ed.presetSelect.appendChild(emptyOpt);
        return;
      }
      presets.forEach((p) => {
        const opt = document.createElement("option");
        opt.value = String(p.id);
        opt.textContent = `${p.name} (${p.config.width}x${p.config.height})`;
        ed.presetSelect.appendChild(opt);
      });
    } catch (_err) {
      // Ignore transient refresh failure.
    }
  }

  function bindCanvasEvents() {
    canvas.addEventListener("contextmenu", (evt) => evt.preventDefault());

    canvas.addEventListener("mousedown", (evt) => {
      const cell = cellFromEvent(evt);
      const snap = app.getSnapshot();
      if (!cell || !snap) return;
      const [x, y] = cell;

      if (evt.button === 2) {
        placeRequest({ type: "erase", x, y }, `Erased (${x}, ${y}).`);
        return;
      }
      if (evt.button !== 0) return;

      const head = snap.state.snake[0];
      const onHead = head && head[0] === x && head[1] === y;
      const onFood = snap.state.food.some((f) => f[0] === x && f[1] === y);

      if (onHead && activeTool !== "erase") {
        dragObj = { kind: "snake", fromX: x, fromY: y, curX: x, curY: y, moved: false };
      } else if (onFood && (activeTool === "food" || activeTool === "snake")) {
        dragObj = { kind: "food", fromX: x, fromY: y, curX: x, curY: y, moved: false };
      } else if (activeTool === "wall" || activeTool === "erase") {
        paintOp = { mode: activeTool, seen: new Set([`${x},${y}`]) };
        const verb = activeTool === "wall" ? "Placed wall" : "Erased";
        placeRequest({ type: activeTool, x, y }, `${verb} at (${x}, ${y}).`);
      } else {
        const label = activeTool === "snake" ? "snake head" : activeTool;
        placeRequest({ type: activeTool, x, y }, `Placed ${label} at (${x}, ${y}).`);
      }
    });

    canvas.addEventListener("mousemove", (evt) => {
      const cell = cellFromEvent(evt);
      hoverCell = cell;
      ed.coord.textContent = cell ? `Cell: (${cell[0]}, ${cell[1]})` : "Cell: —";
      if (!cell) {
        drawEditorBoard(app.getSnapshot());
        return;
      }
      const [x, y] = cell;
      if (dragObj) {
        if (x !== dragObj.fromX || y !== dragObj.fromY) dragObj.moved = true;
        dragObj.curX = x;
        dragObj.curY = y;
      } else if (paintOp) {
        const key = `${x},${y}`;
        if (!paintOp.seen.has(key)) {
          paintOp.seen.add(key);
          const verb = paintOp.mode === "wall" ? "Painted wall" : "Erased";
          placeRequest({ type: paintOp.mode, x, y }, `${verb} at (${x}, ${y}).`);
        }
      }
      drawEditorBoard(app.getSnapshot());
    });

    window.addEventListener("mouseup", () => {
      if (dragObj) {
        const d = dragObj;
        dragObj = null;
        if (d.moved) {
          if (d.kind === "snake") {
            placeRequest(
              { type: "move_snake", to_x: d.curX, to_y: d.curY },
              `Moved snake head to (${d.curX}, ${d.curY}).`
            );
          } else {
            placeRequest(
              { type: "move_food", from_x: d.fromX, from_y: d.fromY, to_x: d.curX, to_y: d.curY },
              `Moved food to (${d.curX}, ${d.curY}).`
            );
          }
        } else if (d.kind === "snake") {
          placeRequest({ type: "rotate_head" }, "Rotated snake direction.");
        }
      }
      paintOp = null;
    });

    canvas.addEventListener("mouseleave", () => {
      hoverCell = null;
      ed.coord.textContent = "Cell: —";
      drawEditorBoard(app.getSnapshot());
    });
  }

  function bindToolbarAndActions() {
    ed.toolBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTool = btn.dataset.tool;
        ed.toolBtns.forEach((b) => b.classList.toggle("active", b === btn));
        setFeedback(`Tool selected: ${btn.textContent}.`);
      });
    });

    ed.obsDensity.addEventListener("input", () => {
      ed.obsVal.textContent = `${ed.obsDensity.value}%`;
    });

    ed.btnRandom.addEventListener("click", async () => {
      const seed = Math.floor(Math.random() * 1000000000) + 1;
      const res = await app.apiPost("/api/new", collectRulePayload(seed));
      if (res) setFeedback(`Generated random board with seed ${res.config.seed}.`, "victory");
    });

    ed.btnClear.addEventListener("click", () => {
      placeRequest({ type: "clear" }, "Cleared all walls and food.");
    });

    ed.btnPlayArena.addEventListener("click", () => app.navigateTo("arena"));

    ed.btnApplyRules.addEventListener("click", async () => {
      const res = await app.apiPost("/api/new", collectRulePayload());
      if (res) setFeedback("Applied grid and rule settings.", "victory");
    });

    ed.btnSavePreset.addEventListener("click", async () => {
      const name = ed.presetName.value.trim();
      const res = await app.apiPost("/api/presets", { name });
      if (res) {
        ed.presetName.value = "";
        await refreshPresets();
        setFeedback(`Saved preset "${res.preset.name}".`, "victory");
      }
    });

    ed.btnLoadPreset.addEventListener("click", async () => {
      const id = Number(ed.presetSelect.value);
      if (!id) {
        setFeedback("Select a saved preset first.", "danger");
        return;
      }
      const res = await app.apiPost("/api/presets/load", { id });
      if (res) setFeedback("Loaded preset onto board.", "victory");
    });

    ed.btnDeletePreset.addEventListener("click", async () => {
      const id = Number(ed.presetSelect.value);
      if (!id) return;
      const res = await app.apiPost("/api/presets/delete", { id });
      if (res) {
        await refreshPresets();
        setFeedback("Deleted preset.");
      }
    });

    ed.btnShareSeed.addEventListener("click", async () => {
      const snap = app.getSnapshot();
      if (!snap) return;
      const cfg = snap.config;
      const params = new URLSearchParams({
        seed: String(cfg.seed),
        width: String(cfg.width),
        height: String(cfg.height),
        obstacle_density: String(cfg.obstacle_density),
        food_count: String(cfg.food_count),
      });
      const url = `${window.location.origin}/?${params.toString()}`;
      ed.shareOutput.value = url;
      ed.shareOutput.select();
      try {
        if (navigator.clipboard) await navigator.clipboard.writeText(url);
        setFeedback(`Seed ${cfg.seed} link copied to clipboard.`, "victory");
      } catch (_err) {
        setFeedback(`Share link ready for seed ${cfg.seed}.`, "victory");
      }
    });
  }

  app.onSnapshot((snap) => {
    drawEditorBoard(snap);
    syncRuleInputs(snap);
  });

  bindCanvasEvents();
  bindToolbarAndActions();
  refreshPresets();
  if (app.getSnapshot()) {
    drawEditorBoard(app.getSnapshot());
    syncRuleInputs(app.getSnapshot());
  }
})();
