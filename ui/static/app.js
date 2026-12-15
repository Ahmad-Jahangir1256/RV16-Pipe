// RV16-Pipe Workbench frontend state, time-travel playback, inspectors, and Logisim HW verifier

(() => {
  const REG_ABI = ["zero", "a0", "a1", "t0", "t1", "s0", "sp", "ra"];
  const BP_NAMES = ["00 SN", "01 WN", "10 WT", "11 ST"];

  const PLAY_SVG = `<svg width="12" height="12" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M4.5 3.2v9.6L12.2 8 4.5 3.2Z"/></svg><span>Play</span>`;
  const PAUSE_SVG = `<svg width="12" height="12" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><rect x="4" y="3" width="3" height="10" rx="0.6"/><rect x="9" y="3" width="3" height="10" rx="0.6"/></svg><span>Pause</span>`;

  const state = {
    presets: [],
    simData: null,
    cursor: 0,
    playing: false,
    timer: null,
    hz: 6,
  };

  const el = (id) => document.getElementById(id);

  function getConfig() {
    return {
      source: el("asmEditor").value,
      baseline_mode: el("cfgBaseline").value,
      forwarding: el("cfgFwd").checked,
      branch_mode: el("cfgBpMode").value,
      use_btb: el("cfgBtb").checked,
      hw_mul: el("cfgMul").checked,
      mul_cycles: 16,
      use_cache: el("cfgCache").checked,
      ram_latency: 4,
    };
  }

  async function loadPresets() {
    const res = await fetch("/api/presets");
    const data = await res.json();
    state.presets = [{id:"common", title:"Demo · Four-pass loop", source:`# Sum four groups of six
.text
    ADDI x1, x0, 4

loop:
    ADDI x5, x5, 6
    ADDI x1, x1, -1
    BNE  x1, x0, loop

# Store and read back
    SW   x5, 20(x0)
    LW   x2, 20(x0)
    HALT`}, ...data.presets];
    const sel = el("presetSelect");
    sel.innerHTML = "";
    state.presets.forEach((p, idx) => {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = p.title;
      if (idx === 0) opt.selected = true;
      sel.appendChild(opt);
    });
    if (!data.logisim_available) {
      el("btnVerifyHw").disabled = true;
      el("btnVerifyHw").title = "Logisim-evolution executable not detected";
    }
    if (state.presets.length > 0) {
      const saved = readDraft();
      if (saved) {
        selectDraft(saved.name, saved.source);
      } else {
        editor.value = state.presets[0].source;
      }
      if (!editor.value.trim()) { editor.dispatchEvent(new Event("input")); return; }
      await runSimulation("preview");
    }
  }

  async function runSimulation(mode = "reset") {
    const id = ++requestId;
    el("verdict").textContent = "Measuring…";
    el("speedBars").hidden = true;
    el("inspect").hidden = true;
    el("pipelineView").hidden = true;
    document.querySelector(".model").hidden = true;
    el("btnExportHex").disabled=true;
    el("hwVerifyBanner").className="hw-banner";
    el("hwVerifyBanner").textContent="Verify in Logisim compares the assembled program with the hardware circuits.";
    paintCode();
    el("sourceState").textContent = "Building…";
    pause();
    el("asmError").textContent = "";
    const cfg = getConfig();
    try {
      const res = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(cfg),
      });
      const data = await res.json();
      if (id !== requestId) return;
      if (!res.ok) {
        el("verdict").textContent = "Check code";
        el("asmError").textContent = data.detail || "Assembly error";
        el("sourceState").textContent = "Check code";
        return;
      }
      state.simData = data;
      el("pipelineView").hidden = false;
      el("inspect").hidden = false;
      document.querySelector(".model").hidden = false;
      const cycles = data.pipeline.cycles;
      el("verdict").textContent = cycles + " cycles" + (data.pipeline.halted ? "" : " · limit reached");
      if (undoSource !== null && applied && applied.source === cfg.source &&
          JSON.stringify({...cfg, source:undoSource}) === JSON.stringify(applied.config)) {
        showGain(applied.result);
      }
      state.config = cfg;
      el("btnExportHex").disabled=false;
      el("sourceState").textContent = "Assembled";
      const longest = Math.max(data.baseline.cycles,data.pipeline.cycles,1);
      for (const [key,core] of [["ref",data.baseline],["fast",data.pipeline]]) {
        el(key+"Cycles").textContent = core.cycles+" cycles";
        el(key+"Bar").style.width = core.cycles/longest*100+"%";
      }
      el("refName").textContent=cfg.baseline_mode==="multicycle"?"Multi-cycle":"Single-cycle";
      const saving=Math.round((1-data.pipeline.cycles/data.baseline.cycles)*100);
      el("ratio").textContent = saving ? Math.abs(saving)+"% "+(saving>0?"fewer":"more")+" pipeline cycles" : "Equal cycle counts";
      const maxIdx = Math.max(data.baseline.trace.length, data.pipeline.trace.length) - 1;
      state.cursor = mode === "preview" ? Math.min(5,data.pipeline.trace.length-1) : 0;
      el("cycleScrubber").max = Math.max(0, maxIdx);
      el("cycleScrubber").value = 0;

      renderListingTable();
      renderGantt();
      renderBenchmarks();
      renderFrame();
      if (mode === "play") {

        play();
      }
    } catch (err) {
      if(id!==requestId)return;
      el("sourceState").textContent="Failed";el("verdict").textContent="Run failed";
      el("asmError").textContent = String(err);
    }
  }

  function currentFrames() {
    if (!state.simData) return { base: null, pipe: null, prevPipe: null };
    const bTrace = state.simData.baseline.trace;
    const pTrace = state.simData.pipeline.trace;
    const bIdx = Math.min(state.cursor, Math.max(0, bTrace.length - 1));
    const pIdx = Math.min(state.cursor, Math.max(0, pTrace.length - 1));
    return {
      base: bTrace[bIdx] || null,
      prevBase: bIdx > 0 ? bTrace[bIdx - 1] : null,
      pipe: pTrace[pIdx] || null,
      prevPipe: pIdx > 0 ? pTrace[pIdx - 1] : null,
    };
  }

  function renderFrame() {
    if (!state.simData) return;
    const cfg = state.config;
    const { base, pipe, prevPipe } = currentFrames();
    const maxLen = duration();
    drawFlow(pipe);
    el("cycleScrubber").max=maxLen-1;

    el("cycleScrubber").value = state.cursor;
    el("cycleLabel").textContent = `Cycle ${state.cursor + 1} / ${maxLen}`;

    // 1. Baseline Panel
    el("baseTitle").textContent =
      cfg.baseline_mode === "singlecycle"
        ? "Single-cycle reference"
        : "Multi-cycle reference";
    if (base) {
      const bInst = base.instructions || 0;
      el("baseCyclePill").textContent = `Cycle: ${base.cycle}`;
      el("baseInstPill").textContent = `Retired: ${bInst}`;
      el("baseCpiPill").textContent = `CPI: ${bInst ? (base.cycle / bInst).toFixed(2) : "—"}`;
      el("basePcCode").textContent = `0x${(base.pc || 0).toString(16).toUpperCase().padStart(3, "0")}`;
      el("baseAsmCode").textContent = base.asm || "NOP";
      el("baseStatusCode").textContent = base.halted ? "HALTED" : "RUNNING";

      const steps =
        cfg.baseline_mode === "singlecycle"
          ? ["FETCH + DECODE + EXEC + MEM + WB (1 Cycle)"]
          : ["FETCH_1", "FETCH_2", "FETCH_3", "DECODE", "EXEC", "EXEC_MUL", "MEM", "WB"];
      el("baseMicroBar").innerHTML = steps
        .map((st) => `<span class="micro-pill ${(base.state === st || cfg.baseline_mode === "singlecycle") ? "active" : ""}">${st}</span>`)
        .join("");
    }
    el("baseSvgContainer").innerHTML = window.RV16Svg.renderBaselineSvg(base, cfg.baseline_mode);

    // 2. Pipeline Panel
    if (pipe) {
      const pInst = pipe.instructions || 0;
      const pCpi = pInst ? pipe.cycle / pInst : 0;
      const bTotalCyc = state.simData.baseline.cycles || 1;
      const pTotalCyc = state.simData.pipeline.cycles || 1;
      const speedup = (bTotalCyc / pTotalCyc).toFixed(2);

      el("pipeCyclePill").textContent = `Cycle: ${pipe.cycle}`;
      el("pipeInstPill").textContent = `Retired: ${pInst}`;
      el("pipeCpiPill").textContent = `CPI: ${pInst ? pCpi.toFixed(2) : "—"}`;
      el("speedupPill").textContent = `${speedup}× vs Base`;

      const cnt = pipe.counters || {};
      el("statStalls").textContent = `${(cnt.raw_stalls || 0) + (cnt.load_use_stalls || 0)}`;
      el("statMulStalls").textContent = `${cnt.mul_stalls || 0}`;
      el("statCacheStalls").textContent = `${cnt.cache_stalls || 0}`;
      el("statMisp").textContent = `${cnt.branch_mispredicts || 0}/${cnt.branch_count || 0}`;
      el("statHits").textContent = `${cnt.cache_read_hits || 0}/${cnt.cache_reads || 0}`;

      const evs = pipe.events && pipe.events.length ? pipe.events : ["STEADY_FLOW"];
      el("pipeEventStrip").innerHTML = evs
        .map((ev) => {
          let cls = "tag-idle";
          if (ev.startsWith("FWD")) cls = "tag-fwd";
          else if (ev.includes("STALL")) cls = "tag-stall";
          else if (ev.includes("FLUSH") || ev.includes("REDIRECT")) cls = "tag-flush";
          else if (ev.includes("MUL")) cls = "tag-mul";
          else if (ev.includes("CACHE") || ev.includes("MEM_BUSY")) cls = "tag-cache";
          else if (ev.startsWith("OUT=") || ev === "HALT") cls = "tag-out";
          return `<span class="event-tag ${cls}">${ev}</span>`;
        })
        .join("");
    }
    el("pipeSvgContainer").innerHTML = window.RV16Svg.renderPipelineSvg(pipe, cfg);

    // 3. Final architectural parity indicator
    const finalMatch =
      JSON.stringify(state.simData.baseline.regs) === JSON.stringify(state.simData.pipeline.regs);
    const sb = el("syncBadge");
    if (finalMatch) {
      sb.textContent = "Final registers match";
      sb.className = "sync-badge sync-ok";
    } else {
      sb.textContent = "State Differs";
      sb.className = "sync-badge sync-diff";
    }

    // 4. Inspectors & Listing
    renderRegistersAndMemory(base, pipe, prevPipe);
    renderBranchPredictor(pipe, cfg);
    renderCacheAndMul(pipe, cfg);
    highlightGanttColumn();
    highlightListingRows(pipe);
  }

  function renderRegistersAndMemory(base, pipe, prevPipe) {
    const pRegs = pipe ? pipe.regs : new Array(8).fill(0);
    const prevRegs = prevPipe ? prevPipe.regs : new Array(8).fill(0);
    const bRegs = base ? base.regs : new Array(8).fill(0);

    el("regsGrid").innerHTML = pRegs
      .map((val, i) => {
        const sVal = val & 0x8000 ? val - 0x10000 : val;
        const changed = val !== prevRegs[i];
        const hex = `0x${val.toString(16).toUpperCase().padStart(4, "0")}`;
        const bHex = `0x${bRegs[i].toString(16).toUpperCase().padStart(4, "0")}`;
        return `
          <div class="reg-box ${changed ? "changed" : ""}">
            <div class="reg-head"><strong>x${i} · ${REG_ABI[i]}</strong><span>Base ${bHex}</span></div>
            <div class="reg-val">${hex}</div>
            <div class="reg-sub"><span>dec ${sVal}</span><span>${changed ? "DELTA" : ""}</span></div>
          </div>`;
      })
      .join("");

    const outLog = pipe?.out_log || [];
    el("outPortConsole").innerHTML = outLog.length
      ? outLog
          .map((v, idx) => `<span class="out-chip">[#${idx}] ${v} (0x${v.toString(16).toUpperCase().padStart(4, "0")})</span>`)
          .join("")
      : `<span style="color:#64748b">No writes to 0xFFF yet.</span>`;

    const dmem = pipe?.dmem || {};
    const nzKeys = Object.keys(dmem).filter((k) => dmem[k] !== 0);
    el("dmemGrid").innerHTML = nzKeys.length
      ? nzKeys
          .map((k) => `<div class="mem-cell"><span>${k}</span><strong>${dmem[k]}</strong> <small style="color:#64748b">(0x${dmem[k].toString(16).toUpperCase().padStart(4, "0")})</small></div>`)
          .join("")
      : `<span style="color:#64748b">All active DMEM words are zero (${Object.keys(dmem).length} tracked).</span>`;
  }

  function renderBranchPredictor(pipe, cfg) {
    const cnt = pipe?.counters || {};
    const total = cnt.branch_count || 0;
    const misp = cnt.branch_mispredicts || 0;
    const acc = total > 0 ? (((total - misp) / total) * 100).toFixed(1) : "100.0";
    el("bpSummary").innerHTML = `
      <strong>Mode:</strong> ${cfg.branch_mode.toUpperCase()} ${cfg.use_btb ? "+ 8-Entry BTB" : "(ID Redirect)"} &nbsp;|&nbsp;
      <strong>Resolved:</strong> ${total} &nbsp;|&nbsp;
      <strong>Mispredictions:</strong> ${misp} &nbsp;|&nbsp;
      <strong>Accuracy:</strong> <span style="color:#007669;font-weight:700">${acc}%</span>`;

    const bpTable = pipe?.bp_table || new Array(8).fill(1);
    const btb = pipe?.btb || Array.from({ length: 8 }, () => ({ valid: false, tag: 0, target: 0 }));
    const activeIfIdx = pipe?.stages?.IF?.valid ? pipe.stages.IF.pc & 7 : -1;

    const tbody = el("bpTable").querySelector("tbody");
    tbody.innerHTML = bpTable
      .map((val, i) => {
        const stateText =
          cfg.branch_mode === "static_nt"
            ? "Static NT"
            : cfg.branch_mode === "one_bit"
            ? val ? "1 (Taken)" : "0 (Not-Taken)"
            : BP_NAMES[val] || String(val);
        const predTaken =
          cfg.branch_mode === "static_nt" ? false : cfg.branch_mode === "one_bit" ? val === 1 : val >= 2;
        const b = btb[i] || { valid: false, tag: 0, target: 0 };
        return `
          <tr class="${i === activeIfIdx ? "row-bp-if" : ""}">
            <td>${i} (${i.toString(2).padStart(3, "0")})</td>
            <td>${val}</td>
            <td>${stateText}</td>
            <td style="color:${predTaken ? "#007669" : "#64748b"};font-weight:${predTaken ? 600 : 400}">${predTaken ? "TAKEN" : "NOT-TAKEN"}</td>
            <td>${b.valid ? "1" : "0"}</td>
            <td>0x${b.tag.toString(16).toUpperCase().padStart(3, "0")}</td>
            <td>0x${b.target.toString(16).toUpperCase().padStart(3, "0")}</td>
          </tr>`;
      })
      .join("");
  }

  function renderCacheAndMul(pipe, cfg) {
    const ms = pipe?.mul_state || { active: false, step: 0, total: 16, a: 0, b: 0 };
    const pct = ms.active ? Math.round((ms.step / ms.total) * 100) : 0;
    const cnt = pipe?.counters || {};
    const reads = cnt.cache_reads || 0;
    const hits = cnt.cache_read_hits || 0;
    const hitRate = reads ? ((hits / reads) * 100).toFixed(1) : "—";

    el("mulBanner").innerHTML = `
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px">
        <span><strong>HW Shift-Add MUL:</strong> ${ms.active ? `Active (Step ${ms.step}/${ms.total} · A=${ms.a}, B=${ms.b})` : cfg.hw_mul ? "Idle (16-cyc EX unit ready)" : "Single-cycle mode"}</span>
        <span><strong>L1 D-Cache (${cfg.use_cache ? "ENABLED" : "BYPASSED"}):</strong> Reads=${reads}, Hits=${hits} (${hitRate}%), Miss Stalls=${cnt.cache_stalls || 0}</span>
      </div>
      <div class="mul-progress"><div class="mul-progress-bar" style="width:${pct}%"></div></div>
    `;

    const cache = pipe?.cache || [];
    const tbody = el("cacheTable").querySelector("tbody");
    tbody.innerHTML = cache
      .map((line, i) => `
        <tr>
          <td>${i} (0x${i.toString(16).toUpperCase()})</td>
          <td style="color:${line.valid ? "#007669" : "#94a3b8"};font-weight:${line.valid ? 600 : 400}">${line.valid ? "VALID" : "EMPTY"}</td>
          <td>0x${(line.tag || 0).toString(16).toUpperCase().padStart(2, "0")}</td>
          <td>0x${(line.data || 0).toString(16).toUpperCase().padStart(4, "0")} (${line.data || 0})</td>
        </tr>`)
      .join("");
  }

  function renderListingTable() {
    const tbody = el("listingTable").querySelector("tbody");
    const listing = state.simData?.listing || [];
    tbody.innerHTML = listing
      .map((item) => `
        <tr data-addr="${item.addr}">
          <td>${item.addr_hex}</td>
          <td>${item.hex}</td>
          <td>${item.bin.replace(/(.{4})/g, "$1 ").trim()}</td>
          <td>${item.fmt}</td>
          <td>${item.asm}</td>
        </tr>`)
      .join("");
  }

  function highlightListingRows(pipe) {
    const activePCs = new Set();
    if (pipe) {
      ["IF", "ID", "EX", "MEM", "WB"].forEach((st) => {
        if (pipe.stages[st]?.valid && pipe.stages[st].asm !== "NOP") activePCs.add(pipe.stages[st].pc);
      });
    }
    el("listingTable").querySelectorAll("tbody tr").forEach((tr) => {
      const addr = Number(tr.dataset.addr);
      tr.classList.toggle("row-highlight", activePCs.has(addr));
    });
  }

  function renderGantt() {
    const trace = state.simData?.pipeline?.trace || [];
    const first = Math.floor(Math.min(state.cursor,trace.length-1)/160)*160;
    state.timelineStart=first;
    const maxCols = Math.min(trace.length, first+160);
    const noteEl = el("ganttRangeNote");
    if (noteEl) {
      noteEl.textContent =
        trace.length > 160
          ? `Showing C1–C160 of ${trace.length} cycles · Scrub timeline above to inspect later cycles`
          : "Select a cycle heading to inspect that step";
    }

    const stageNames = ["IF", "ID", "EX", "MEM", "WB"];
    const cellClass = (slot, st) => {
      if (!slot.valid || slot.asm === "NOP") return "";
      if (slot.asm.startsWith("STALL")) return "leg stall";
      return `leg ${st.toLowerCase()}`;
    };

    let html = `<table class="gantt-table"><thead><tr><th class="row-label">Pipeline Stage</th>`;
    for (let c = first; c < maxCols; c++) {
      html += `<th data-cycle="${c}" title="Jump to Cycle ${c + 1}">C${c + 1}</th>`;
    }
    html += `</tr></thead><tbody>`;
    for (const st of stageNames) {
      html += `<tr><td class="row-label"><strong>${st}</strong></td>`;
      for (let c = first; c < maxCols; c++) {
        const slot = trace[c].stages[st];
        const cls = cellClass(slot, st);
        const label = slot.valid && slot.asm !== "NOP"
          ? (slot.asm.startsWith("STALL") ? "STL" : slot.asm.split(" ")[0])
          : "·";
        html += `<td data-cycle="${c}"><span class="${cls}">${label}</span></td>`;
      }
      html += `</tr>`;
    }
    html += `</tbody></table>`;
    const container = el("ganttContainer");
    container.innerHTML = html;
    container.querySelectorAll("th[data-cycle]").forEach((th) => {
      th.addEventListener("click", () => {
        pause();
        state.cursor = Number(th.dataset.cycle);
        renderFrame();
      });
    });
  }

  function highlightGanttColumn() {
    const c = Math.min(state.cursor,state.simData.pipeline.trace.length-1);
    if(Math.floor(c/160)*160!==state.timelineStart) renderGantt();
    el("ganttContainer").querySelectorAll("th[data-cycle]").forEach((th) => {
      th.classList.toggle("active-col", Number(th.dataset.cycle) === c);
    });
    const activeTh = el("ganttContainer").querySelector(`th[data-cycle="${c}"]`);
    if (activeTh) {
      const area=el("ganttContainer");
      if(activeTh.offsetLeft<area.scrollLeft+100 || activeTh.offsetLeft>area.scrollLeft+area.clientWidth-55)
        area.scrollLeft=activeTh.offsetLeft-area.clientWidth/2;
    }
  }

  function renderBenchmarks() {
    const benches = state.simData?.benchmarks || [];
    const tbody = el("benchTable").querySelector("tbody");
    tbody.innerHTML = benches
      .map((b) => `
        <tr>
          <td>${b.name}</td>
          <td class="num"><strong>${b.cycles}</strong></td>
          <td class="num">${b.instructions}</td>
          <td class="num" style="color:${b.cpi <= 1.35 ? "#007669" : b.cpi >= 4 ? "#b45309" : "#245bc5"};font-weight:700">${b.cpi.toFixed(3)}</td>
          <td class="num">${b.raw_stalls + b.load_use_stalls}</td>
          <td class="num">${b.mul_stalls}</td>
          <td class="num">${b.cache_stalls}</td>
          <td class="num">${b.branch_mispredicts}/${b.branch_count}</td>
        </tr>`)
      .join("");

    // Light-theme SVG CPI Comparison Chart
    if (!benches.length) return;
    const maxCpi = Math.max(...benches.map((b) => b.cpi), 2);
    const barW = 790;
    const rowH = 22;
    const svgH = benches.length * (rowH + 6) + 18;
    let bars = "";
    benches.forEach((b, idx) => {
      const y = 8 + idx * (rowH + 6);
      const w = Math.max(4, Math.round((b.cpi / maxCpi) * 330));
      const color =
        idx === 0 ? "#0284c7" : idx === 1 ? "#d97706" : b.name.includes("Cache") ? "#2563eb" : "#059669";
      bars += `
        <text x="6" y="${y + 14}" fill="#334155" font-size="10.5" font-family="monospace">${b.name.slice(0, 34)}</text>
        <rect x="262" y="${y + 3}" width="${w}" height="14" rx="3" fill="${color}"/>
        <text x="${269 + w}" y="${y + 14}" fill="#142d46" font-size="10.5" font-family="monospace" font-weight="600">${b.cpi.toFixed(3)} CPI (${b.cycles} cyc)</text>
      `;
    });
    el("benchChartArea").innerHTML = `<svg viewBox="0 0 ${barW} ${svgH}" style="width:100%;height:auto">${bars}</svg>`;
  }

  async function verifyInLogisim() {
    const btn = el("btnVerifyHw");
    const btnOrig = btn.innerHTML;
    const banner = el("hwVerifyBanner");
    btn.disabled = true;
    btn.textContent = "Running Logisim CLI…";
    banner.className = "hw-banner";
    banner.innerHTML = "Executing <code>logisim-evolution.exe --tty</code> across Single-Cycle and 5-Stage Pipelined circuits…";

    document.querySelector('[data-tab="bench"]').click();

    try {
      const cfg = getConfig();
      const res = await fetch("/api/verify-logisim", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(cfg),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Logisim verification error");
      const sc = data.single_cycle;
      const pp = data.pipelined;
      banner.className = `hw-banner ${data.all_matched ? "pass" : "fail"}`;
      banner.innerHTML = `
        <strong>${data.all_matched ? "LOGISIM HARDWARE VERIFIED — 100% EXACT MATCH" : "HARDWARE MISMATCH DETECTED"}</strong> (Toplevel: <code>${data.toplevel}</code>)<br/>
        <strong>Single-Cycle HW:</strong> Cycles=${sc.hw_cycles} (Sim=${sc.sim_cycles}), OutPort=${sc.hw_out_port}, Registers Match=${sc.matched}<br/>
        <strong>Pipelined HW:</strong> Cycles=${pp.hw_cycles} (Sim=${pp.sim_cycles}), Stalls=${pp.hw_stalls}, Mispredicts=${pp.hw_mispredicts} (Sim=${pp.sim_mispredicts}), Cache Hits/Miss=${pp.hw_cache_hits}/${pp.hw_cache_misses}, OutPort=${pp.hw_out_port}, Registers Match=${pp.matched}
      `;
    } catch (err) {
      banner.className = "hw-banner fail";
      banner.textContent = `Verification failed: ${err.message}`;
    } finally {
      btn.disabled = false;
      btn.innerHTML = btnOrig;
    }
  }

  function exportHex() {
    if (!state.simData) return;
    const blob = new Blob([state.simData.hex_v2_imem], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${el("presetSelect").value || "rv16_program"}_imem.hex`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  function play() {
    if (state.playing || !state.simData) return;
    const maxIdx = duration() - 1;
    if (state.cursor >= maxIdx) state.cursor = 0;
    state.playing = true;
    renderFrame();
    el("btnPlay").innerHTML = PAUSE_SVG;
    state.timer = setInterval(() => {
      if (state.cursor >= maxIdx) {
        pause();
        return;
      }
      state.cursor += 1;
      renderFrame();
    }, Math.round(1000 / state.hz));
  }

  function pause() {
    state.playing = false;
    if(state.simData) drawFlow(currentFrames().pipe);
    el("btnPlay").innerHTML = PLAY_SVG;
    if (state.timer) {
      clearInterval(state.timer);
      state.timer = null;
    }
  }

  // Event Bindings
  el("presetSelect").addEventListener("change", () => {
    const preset = el("presetSelect");
    if (preset.value === "draft") {
      const saved = readDraft();
      if (saved) { selectDraft(saved.name, saved.source); runSimulation(); }
      return;
    }
    const chosen = state.presets.find((p) => p.id === el("presetSelect").value);
    if (chosen) {
      el("asmEditor").value = chosen.source;
      el("asmEditor").scrollTop=el("asmEditor").scrollLeft=0;
      runSimulation();
    }
  });
  el("btnAssemble").addEventListener("click", () => runSimulation("play"));
  ["cfgBaseline", "cfgFwd", "cfgBpMode", "cfgBtb", "cfgMul", "cfgCache"].forEach((id) =>
    el(id).addEventListener("change", runSimulation)
  );
  el("btnReset").addEventListener("click", () => { pause(); state.cursor = 0; renderFrame(); });
  el("btnStepBack").addEventListener("click", () => { pause(); state.cursor = Math.max(0, state.cursor - 1); renderFrame(); });
  el("btnStepFwd").addEventListener("click", () => {
    pause();
    const maxIdx = duration() - 1;
    state.cursor = Math.min(maxIdx, state.cursor + 1);
    renderFrame();
  });
  el("btnRunEnd").addEventListener("click", () => {
    pause();
    const maxIdx = duration() - 1;
    state.cursor = maxIdx;
    renderFrame();
  });
  el("btnPlay").addEventListener("click", () => (state.playing ? pause() : play()));
  el("speedRange").addEventListener("input", () => {
    state.hz = Number(el("speedRange").value);
    el("speedVal").textContent = `${state.hz} Hz`;
    if (state.playing) { pause(); play(); }
  });
  el("cycleScrubber").addEventListener("input", () => {
    pause();
    state.cursor = Number(el("cycleScrubber").value);
    renderFrame();
  });
  el("btnVerifyHw").addEventListener("click", verifyInLogisim);
  el("btnExportHex").addEventListener("click", exportHex);

  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-pane").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      el(`tab-${btn.dataset.tab}`).classList.add("active");
      if(btn.dataset.tab==="gantt" && state.simData) highlightGanttColumn();
    });
  });
  document.querySelectorAll(".subtab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".subtab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".ed-pane").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      el(btn.dataset.edtab === "code" ? "edCodePane" : "edDecodePane").classList.add("active");
    });
  });

  let requestId=0;
  const duration=()=>!state.simData?1:Math.max(state.simData.pipeline.trace.length,el("both").hidden?1:state.simData.baseline.trace.length);
  const escapeHtml=v=>String(v).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
  const editor=el("asmEditor");
  const dialog = el("optDialog");
  const draftKey = "rv16.editor.v1";
  const presets = el("presetSelect");
  let draftName = "program.asm";
  let memoryDraft;
  function readDraft() {
    if (memoryDraft) return memoryDraft;
    try {
      const draft = JSON.parse(localStorage.getItem(draftKey));
      if (typeof draft?.source === "string" && typeof draft.name === "string") return draft;
    } catch {}
  }
  function selectDraft(name, source) {
    draftName = name;
    if (!presets.querySelector('option[value="draft"]')) presets.add(new Option("", "draft"));
    presets.value = "draft";
    presets.selectedOptions[0].textContent = "Draft · " + name;
    if (editor.value !== source) editor.value = source;
  }
  function saveDraft() {
    if (presets.value !== "draft") draftName = (presets.value || "program") + ".asm";
    selectDraft(draftName, editor.value);
    memoryDraft = {name:draftName, source:editor.value};
    try { localStorage.setItem(draftKey, JSON.stringify(memoryDraft)); } catch {
      el("sourceState").textContent = "Save manually";
    }
  }
  function replaceDraft(name, source) {
    const prior = readDraft();
    if (prior && prior.source.trim() && prior.source !== source &&
        !confirm("Replace your local draft? Use Save .asm first to keep a copy.")) return;
    selectDraft(name, source);
    document.querySelector('[data-edtab="code"]').click();
    editor.dispatchEvent(new Event("input"));
    editor.focus();
    if (source.trim()) runSimulation("preview");
  }
  function downloadAsm(code, suffix="") {
    const a = document.createElement("a");
    const name = presets.value === "draft" ? draftName : presets.value;
    a.download = name.replace(/\.(asm|s|txt)$/i,"") + suffix + ".asm";
    a.href = URL.createObjectURL(new Blob([code], {type:"text/plain"}));
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  el("newFile").onclick = () => replaceDraft("untitled.asm", "");
  el("openFile").onclick = () => el("fileInput").click();
  el("fileInput").onchange = async event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    if (file.size > 128000) { el("asmError").textContent="Choose a source file under 128 KB."; return; }
    replaceDraft(file.name, await file.text());
  };
  el("saveFile").onclick = () => downloadAsm(editor.value);
  el("saveOpt").onclick = () => {if (pending) downloadAsm(pending.source, "-optimized");};
  function showGain(result) {
    el("verdict").textContent = result.speedup.toFixed(2) + "× speedup";
    const bars = el("speedBars");
    bars.hidden = false;
    bars.replaceChildren();
    for (const [name, count] of [["Original",result.before],["Optimized",result.after]]) {
      const label = document.createElement("div");
      label.className = "barrow";
      label.textContent = name;
      const value = document.createElement("b");
      value.textContent = count + " cycles";
      label.append(value);
      const rail = document.createElement("div");
      rail.className = "rail";
      const fill = document.createElement("i");
      fill.style.width = (100 * count / result.before) + "%";
      rail.append(fill);
      bars.append(label,rail);
    }
  }
  function compareLines(target, code, other) {
    const remaining = new Map();
    for (const line of other.split("\n")) remaining.set(line.trim(), (remaining.get(line.trim()) || 0)+1);
    target.replaceChildren();
    for (const line of code.split("\n")) {
      const row = document.createElement("span");
      row.textContent = line || " ";
      const key = line.trim();
      if (remaining.get(key)) remaining.set(key,remaining.get(key)-1);
      else if (key) row.className = "different";
      target.append(row);
    }
  }
  let undoSource = null;
  let applied = null;
  let pending = null;
  let generation = 0;
  function forgetRewrite() {
    applied = null;
    undoSource = null;
    el("restoreCode").hidden = true;
  }
  editor.addEventListener("input", forgetRewrite);
  el("presetSelect").addEventListener("change", forgetRewrite);
  el("optimize").onclick = async () => {
    pause();
    const ticket = ++generation;
    const config = getConfig();
    pending = null;
    el("optMessage").textContent = "Checking the program against the reference simulator...";
    el("optMetric").textContent = "";
    el("optPreview").hidden = true;
    dialog.showModal();
    dialog.scrollTop = 0;
    try {
      const response = await fetch("/api/optimize", {
        method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(config)
      });
      const result = await response.json();
      if (ticket !== generation) return;
      if (!response.ok) throw new Error(result.detail || "Cannot optimize this program.");
      el("optMetric").textContent = result.speedup.toFixed(2) + "×   ·   " +
        result.before + " → " + result.after + " cycles";
      el("optMessage").textContent = result.reason;
      if (result.changed) {
        pending = {config, source:result.source, result};
        el("oldCycles").textContent = result.before+" cycles";
        el("newCycles").textContent = result.after+" cycles";
        compareLines(el("originalCode"),config.source,result.source);
        compareLines(el("newCode"),result.source,config.source);
        el("optPreview").hidden = false;
      }
    } catch (error) {
      if (ticket === generation) el("optMessage").textContent = error.message;
    }
  };
  el("applyCode").onclick = () => {
    if (!pending || JSON.stringify(pending.config) !== JSON.stringify(getConfig())) {
      dialog.close();
      return;
    }
    undoSource = editor.value;
    applied = pending;
    editor.value = pending.source;
    if (presets.value === "draft") saveDraft();
    document.querySelector('[data-edtab="code"]').click();
    el("restoreCode").hidden = false;
    dialog.close();
    runSimulation("play");
  };
  el("restoreCode").onclick = () => {
    if (undoSource === null) return;
    editor.value = undoSource;
    if (presets.value === "draft") saveDraft();
    forgetRewrite();
    runSimulation("preview");
  };
  function paintCode(){
    el("syntax").innerHTML=editor.value.split("\n").map(line=>escapeHtml(line).replace(/#.*|\.[a-z]+|\b[A-Z]{2,}\b|\bx[0-7]\b|-?\b(?:0x[0-9a-f]+|\d+)\b|\w+:/gi,v=>{
      const type=v.startsWith("#")?"comment":v.startsWith(".")||v.endsWith(":")?"directive":/^x\d$/i.test(v)?"register":/^-?\d/.test(v)?"number":"op";
      return `<span class="${type}">${v}</span>`;
    })).map(l=>`<div>${l||" "}</div>`).join("");
    syncScroll();
  }
  function syncScroll(){
    el("syntax").scrollTop=editor.scrollTop;
    el("syntax").scrollLeft=editor.scrollLeft;
  }
  editor.addEventListener("scroll",syncScroll);
  editor.addEventListener("input",()=>{++requestId;pause();paintCode();el("btnExportHex").disabled=true;el("hwVerifyBanner").textContent="Program edited. Verify again after assembly.";el("sourceState").textContent="Edited";el("asmError").textContent=""});
  editor.addEventListener("input", () => {
    saveDraft();
    el("verdict").textContent = "Ready to assemble";
    for (const id of ["pipelineView","speedBars","inspect"]) el(id).hidden = true;
    document.querySelector(".model").hidden = true;
  });
  const stages=[
    ["IF","Fetch","#245bc5","M4 4h22v20H4z M9 10h12M9 15h12M9 20h6"],
    ["ID","Decode","#6947b5","M3 6h24v7H3z M3 17h24v7H3z M8 9v1M8 20v1"],
    ["EX","Execute","#007669","M4 3l8 4v4h6V7l8-4v14l-11 10L4 17Z"],
    ["MEM","Memory","#a74c06","M4 6h22v18H4z M4 12h22M4 18h22M11 6v18M19 6v18"],
    ["WB","Writeback","#ae386c","M5 4v21h21M11 19 25 5M14 5h11v11"]
  ];
  function drawFlow(pipe){
    if(!pipe)return;
    const cnt=pipe.counters||{},atEnd=state.cursor>=state.simData.pipeline.trace.length-1;
    el("runStatus").textContent=atEnd?(pipe.halted?"Halted":"Trace end"):state.playing?"Playing":"Paused";
    const sources=[pipe.fwd_a,pipe.fwd_b];
    const fwd=sources.includes("EX_MEM")||sources.includes("MEM_WB");
    const short=fwd&&!sources.includes("MEM_WB");
    const cards=stages.map(([key,name,color,icon],i)=>{
      const slot=pipe.stages[key],valid=slot.valid&&slot.asm!=="NOP";
      const [instruction,...args]=valid?slot.asm.split(/\s+/):["—"];
      return `<div class="unit ${valid?"occupied":""}" style="--tone:${color}">
      <div class="unitHead"><svg width="24" height="24" viewBox="0 0 30 30" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linejoin="round"><path d="${icon}"/></svg>${key}</div>
      <strong>${name}</strong><div class="opcode">${escapeHtml(instruction)}</div>
      <div class="args">${valid?escapeHtml(args.join(" ")):"Idle"}</div>
      <small>${valid?"PC  0x"+slot.pc.toString(16).padStart(3,"0").toUpperCase():""}</small></div>`;
    }).join("");
    el("flow").innerHTML=`<div class="path topPath"><span>Branch redirect</span></div>
      <div class="units">${cards}</div>
      <div class="path feedback ${short?"short":""} ${fwd?"lit":""}"><span>${state.config.forwarding?(fwd?(short?"Bypass":"Forwarding active"):"Forwarding enabled"):"Forwarding off"}</span></div>`;
    el("readings").innerHTML=[["Retired",pipe.instructions||0],["CPI",pipe.instructions?(pipe.cycle/pipe.instructions).toFixed(2):"—"],["Data stalls",(cnt.raw_stalls||0)+(cnt.load_use_stalls||0)],["Mispredicts",cnt.branch_mispredicts||0],["PC","0x"+(pipe.pc||0).toString(16).padStart(3,"0").toUpperCase()]].map(([label,value])=>`<div><span>${label}</span><b>${value}</b></div>`).join("");
    el("cycleScrubber").style.setProperty("--progress",100*state.cursor/Math.max(1,duration()-1)+"%");
  }
  function switchView(compare){
    pause();
    el("live").hidden=compare;el("both").hidden=!compare;
    el("showBoth").setAttribute("aria-pressed",compare);
    el("showFlow").setAttribute("aria-pressed",!compare);
    state.cursor=Math.min(state.cursor,duration()-1);
    renderFrame();
  }
  el("showBoth").onclick=()=>switchView(true);
  el("showFlow").onclick=()=>switchView(false);
  el("settings").onclick=()=>{
    el("configs").hidden=!el("configs").hidden;
    el("settings").setAttribute("aria-expanded",!el("configs").hidden);
  };
  document.addEventListener("keydown",e=>{
    if(dialog.open)return;
    if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="s"){e.preventDefault();downloadAsm(editor.value);return}
    if(e.ctrlKey&&e.key==="Enter"){e.preventDefault();el("btnAssemble").click();return}
    if(e.target.closest("button,input,select,textarea")||e.altKey||e.ctrlKey||e.metaKey)return;
    const control={ArrowLeft:"btnStepBack",ArrowRight:"btnStepFwd"," ":"btnPlay"}[e.key];
    if(control){e.preventDefault();el(control).click()}
  });
  el("editToggle").onclick=()=>{
    const open=document.body.classList.toggle("editing");
    el("editToggle").setAttribute("aria-expanded",open);
    el("editToggle").textContent=open?"Hide editor":"Program";
  };
  loadPresets().catch(err=>{el("asmError").textContent="Unable to load programs. "+err.message});

})();
