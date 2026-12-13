// Crisp Light-Theme Technical Schematic SVG Renderers (High Legibility & Clean Whitespace)

window.RV16Svg = (() => {
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");

  const shortAsm = (asm, max = 16) => {
    if (!asm) return "NOP";
    return asm.length > max ? asm.slice(0, max - 1) + "…" : asm;
  };

  const hex3 = (v) => `0x${(v || 0).toString(16).toUpperCase().padStart(3, "0")}`;

  function renderBaselineSvg(frame, mode) {
    const pc = frame ? hex3(frame.pc) : "0x000";
    const asm = frame ? shortAsm(frame.asm, 20) : "IDLE";
    const st = frame?.state || (mode === "singlecycle" ? "ALL_IN_1_CYCLE" : "FETCH_1");

    const isFetch = st.startsWith("FETCH");
    const isDec = st === "DECODE";
    const isExec = st.startsWith("EXEC");
    const isMem = st === "MEM";
    const isWb = st === "WB";
    const allActive = mode === "singlecycle" && frame && !frame.halted;

    const stageTheme = (active, accent, tint) =>
      active || allActive
        ? { fill: tint, stroke: accent, sw: 1.8, title: accent, ink: "#142d46", sub: "#334155" }
        : { fill: "#ffffff", stroke: "#cbd5e1", sw: 1.2, title: "#64748b", ink: "#475569", sub: "#94a3b8" };

    const cFetch = stageTheme(isFetch, "#245bc5", "#eef4ff");
    const cDec = stageTheme(isDec, "#6947b5", "#f4efff");
    const cExec = stageTheme(isExec, st === "EXEC_MUL" ? "#7e22ce" : "#007669", st === "EXEC_MUL" ? "#faf5ff" : "#e6f7f2");
    const cMem = stageTheme(isMem, "#a74c06", "#fff3e6");
    const cWb = stageTheme(isWb, "#ae386c", "#fff0f6");

    const busColor = (on) => (on ? "#b45309" : "#cbd5e1");
    const busMark = (on) => (on ? "url(#arrBaseOn)" : "url(#arrBaseOff)");

    return `
      <svg viewBox="0 0 640 230" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <pattern id="gridBase" width="16" height="16" patternUnits="userSpaceOnUse">
            <circle cx="1.5" cy="1.5" r="0.8" fill="#e2e8f0"/>
          </pattern>
          <marker id="arrBaseOff" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#94a3b8"/>
          </marker>
          <marker id="arrBaseOn" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#b45309"/>
          </marker>
        </defs>
        <rect width="640" height="230" fill="url(#gridBase)" rx="6"/>

        <!-- Control FSM Banner -->
        <rect x="145" y="14" width="350" height="40" rx="6" fill="#ffffff" stroke="${frame?.halted ? "#007669" : "#d97706"}" stroke-width="1.5"/>
        <text x="320" y="30" text-anchor="middle" fill="#475569" font-size="10" font-weight="700" letter-spacing="0.4">
          ${mode === "singlecycle" ? "COMBINATIONAL CONTROL (1.0 CPI)" : `MICROPROGRAM FSM · ${esc(st)}`}
        </text>
        <text x="320" y="46" text-anchor="middle" fill="#142d46" font-size="11" font-family="monospace" font-weight="700">
          ${esc(asm)} @ ${pc}
        </text>

        <!-- Buses -->
        <line x1="122" y1="126" x2="144" y2="126" stroke="${busColor(allActive || isDec)}" stroke-width="1.8" marker-end="${busMark(allActive || isDec)}"/>
        <line x1="252" y1="126" x2="274" y2="126" stroke="${busColor(allActive || isExec)}" stroke-width="1.8" marker-end="${busMark(allActive || isExec)}"/>
        <line x1="382" y1="126" x2="404" y2="126" stroke="${busColor(allActive || isMem)}" stroke-width="1.8" marker-end="${busMark(allActive || isMem)}"/>
        <line x1="512" y1="126" x2="531" y2="126" stroke="${busColor(allActive || isWb)}" stroke-width="1.8" marker-end="${busMark(allActive || isWb)}"/>

        <!-- Stage Boxes -->
        <g>
          <rect x="16" y="80" width="106" height="92" rx="7" fill="${cFetch.fill}" stroke="${cFetch.stroke}" stroke-width="${cFetch.sw}"/>
          <text x="69" y="102" text-anchor="middle" fill="${cFetch.title}" font-size="11" font-weight="700">FETCH</text>
          <text x="69" y="123" text-anchor="middle" fill="${cFetch.ink}" font-size="10.5" font-family="monospace" font-weight="600">PC: ${pc}</text>
          <text x="69" y="143" text-anchor="middle" fill="${cFetch.sub}" font-size="9.5">IMEM 4K×16</text>
          <text x="69" y="159" text-anchor="middle" fill="#64748b" font-size="9">${mode === "singlecycle" ? "1 cycle" : "MAR→MDR→IR"}</text>
        </g>

        <g>
          <rect x="146" y="80" width="106" height="92" rx="7" fill="${cDec.fill}" stroke="${cDec.stroke}" stroke-width="${cDec.sw}"/>
          <text x="199" y="102" text-anchor="middle" fill="${cDec.title}" font-size="11" font-weight="700">DECODE</text>
          <text x="199" y="123" text-anchor="middle" fill="${cDec.ink}" font-size="10.5" font-weight="600">8×16 RegFile</text>
          <text x="199" y="143" text-anchor="middle" fill="${cDec.sub}" font-size="9.5" font-family="monospace">A ← R[rs1]</text>
          <text x="199" y="159" text-anchor="middle" fill="#64748b" font-size="9" font-family="monospace">B ← R[rs2]</text>
        </g>

        <g>
          <rect x="276" y="80" width="106" height="92" rx="7" fill="${cExec.fill}" stroke="${cExec.stroke}" stroke-width="${cExec.sw}"/>
          <text x="329" y="102" text-anchor="middle" fill="${cExec.title}" font-size="11" font-weight="700">EXECUTE</text>
          <text x="329" y="123" text-anchor="middle" fill="${cExec.ink}" font-size="10.5" font-weight="600">16-bit ALU</text>
          <text x="329" y="143" text-anchor="middle" fill="${cExec.sub}" font-size="9.5">${st === "EXEC_MUL" ? "Shift-Add MUL" : "ALUOut / Br"}</text>
          <text x="329" y="159" text-anchor="middle" fill="#64748b" font-size="9">Z / LT flags</text>
        </g>

        <g>
          <rect x="406" y="80" width="106" height="92" rx="7" fill="${cMem.fill}" stroke="${cMem.stroke}" stroke-width="${cMem.sw}"/>
          <text x="459" y="102" text-anchor="middle" fill="${cMem.title}" font-size="11" font-weight="700">MEMORY</text>
          <text x="459" y="123" text-anchor="middle" fill="${cMem.ink}" font-size="10.5" font-weight="600">DMEM 4K×16</text>
          <text x="459" y="143" text-anchor="middle" fill="${cMem.sub}" font-size="9.5">MDR ↔ RAM</text>
          <text x="459" y="159" text-anchor="middle" fill="#64748b" font-size="9">0xFFF OutPort</text>
        </g>

        <g>
          <rect x="533" y="80" width="91" height="92" rx="7" fill="${cWb.fill}" stroke="${cWb.stroke}" stroke-width="${cWb.sw}"/>
          <text x="578" y="102" text-anchor="middle" fill="${cWb.title}" font-size="11" font-weight="700">WB</text>
          <text x="578" y="124" text-anchor="middle" fill="${cWb.ink}" font-size="10.5" font-family="monospace" font-weight="600">R[rd] ← Val</text>
          <text x="578" y="145" text-anchor="middle" fill="#64748b" font-size="9">x0 fixed 0</text>
        </g>

        <!-- Writeback Feedback Bus -->
        <path d="M578,172 L578,202 L199,202 L199,175" fill="none" stroke="${allActive || isWb ? "#ae386c" : "#cbd5e1"}" stroke-width="1.6" stroke-dasharray="4 3"/>
        <text x="389" y="216" text-anchor="middle" fill="${allActive || isWb ? "#ae386c" : "#94a3b8"}" font-size="9.5" font-weight="600">Writeback Feedback → Register File</text>
      </svg>
    `;
  }

  function renderPipelineSvg(frame, cfg) {
    const stages = frame?.stages || {
      IF: { valid: false, pc: 0, asm: "NOP" },
      ID: { valid: false, pc: 0, asm: "NOP" },
      EX: { valid: false, pc: 0, asm: "NOP" },
      MEM: { valid: false, pc: 0, asm: "NOP" },
      WB: { valid: false, pc: 0, asm: "NOP" },
    };
    const events = frame?.events || [];
    const hasEvent = (prefix) => events.some((e) => e.startsWith(prefix));

    const fwdEx = frame?.fwd_a === "EX_MEM" || frame?.fwd_b === "EX_MEM";
    const fwdWb = frame?.fwd_a === "MEM_WB" || frame?.fwd_b === "MEM_WB";
    const isLoadUse = hasEvent("LOAD_USE_STALL") || hasEvent("RAW_STALL");
    const isFlush = hasEvent("BRANCH_MISPREDICT_FLUSH") || hasEvent("JALR_FLUSH");
    const isIdRedir = hasEvent("PRED_TAKEN_ID_REDIRECT") || hasEvent("J_REDIRECT") || hasEvent("JAL_REDIRECT");
    const isMulBusy = hasEvent("MUL_BUSY");
    const isMemBusy = hasEvent("MEM_BUSY");
    const isCacheHit = hasEvent("CACHE_HIT");
    const isCacheMiss = hasEvent("CACHE_MISS");

    const stageTheme = (slot, accent, tint, extraStall = false) => {
      if (extraStall || (slot.valid && slot.asm.startsWith("STALL"))) {
        return { fill: "#fffbeb", stroke: "#d97706", sw: 1.8, ink: "#78350f", sub: "#b45309" };
      }
      if (!slot.valid || slot.asm === "NOP") {
        return { fill: "#ffffff", stroke: "#cbd5e1", sw: 1.2, ink: "#94a3b8", sub: "#94a3b8" };
      }
      return { fill: tint, stroke: accent, sw: 1.8, ink: "#142d46", sub: "#475569" };
    };

    const sIF = stageTheme(stages.IF, "#245bc5", "#eef4ff");
    const sID = stageTheme(stages.ID, "#6947b5", "#f4efff", isLoadUse);
    const sEX = stageTheme(stages.EX, isMulBusy ? "#7e22ce" : "#007669", isMulBusy ? "#faf5ff" : "#e6f7f2");
    const sMEM = stageTheme(stages.MEM, isMemBusy ? "#1d4ed8" : "#a74c06", isMemBusy ? "#eff6ff" : "#fff3e6");
    const sWB = stageTheme(stages.WB, "#ae386c", "#fff0f6");

    const bpText =
      cfg.branch_mode === "static_nt"
        ? "Static NT"
        : cfg.branch_mode === "one_bit"
        ? "1-Bit BP"
        : "2-Bit BP" + (cfg.use_btb ? "+BTB" : "");

    return `
      <svg viewBox="0 0 880 264" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <pattern id="gridPipe" width="16" height="16" patternUnits="userSpaceOnUse">
            <circle cx="1.5" cy="1.5" r="0.8" fill="#e2e8f0"/>
          </pattern>
          <marker id="arrG" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#007669"/>
          </marker>
          <marker id="arrR" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#be123c"/>
          </marker>
          <marker id="arrA" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
            <path d="M0,0 L6,3 L0,6 Z" fill="#b45309"/>
          </marker>
        </defs>
        <rect width="880" height="264" fill="url(#gridPipe)" rx="6"/>

        <!-- Control Units Row -->
        <rect x="18" y="10" width="218" height="36" rx="5" fill="${isIdRedir || hasEvent("BTB_0CYC") ? "#eef4ff" : "#ffffff"}" stroke="${isIdRedir || hasEvent("BTB_0CYC") ? "#245bc5" : "#cbd5e1"}" stroke-width="1.3"/>
        <text x="127" y="25" text-anchor="middle" fill="#142d46" font-size="10" font-weight="700">Predictor (${esc(bpText)})</text>
        <text x="127" y="38" text-anchor="middle" fill="#64748b" font-size="9">8 entries indexed by PC[2:0]</text>

        <rect x="260" y="10" width="224" height="36" rx="5" fill="${isLoadUse ? "#fffbeb" : "#ffffff"}" stroke="${isLoadUse ? "#d97706" : "#cbd5e1"}" stroke-width="1.3"/>
        <text x="372" y="25" text-anchor="middle" fill="${isLoadUse ? "#92400e" : "#142d46"}" font-size="10" font-weight="700">Hazard &amp; Stall Unit</text>
        <text x="372" y="38" text-anchor="middle" fill="#64748b" font-size="9">${isLoadUse ? "STALL PC & IF/ID → Bubble" : cfg.forwarding ? "Load-Use + LW→SW Check" : "No-Fwd RAW Stall Mode"}</text>

        <rect x="508" y="10" width="224" height="36" rx="5" fill="${fwdEx || fwdWb ? "#e6f7f2" : "#ffffff"}" stroke="${fwdEx || fwdWb ? "#007669" : "#cbd5e1"}" stroke-width="1.3"/>
        <text x="620" y="25" text-anchor="middle" fill="${fwdEx || fwdWb ? "#065f46" : "#142d46"}" font-size="10" font-weight="700">Forwarding Unit (${cfg.forwarding ? "ON" : "OFF"})</text>
        <text x="620" y="38" text-anchor="middle" fill="#475569" font-size="9" font-family="monospace">FwdA: ${esc(frame?.fwd_a || "REG")} · FwdB: ${esc(frame?.fwd_b || "REG")}</text>

        <!-- Stage 1: IF -->
        <rect x="16" y="84" width="136" height="98" rx="7" fill="${sIF.fill}" stroke="${sIF.stroke}" stroke-width="${sIF.sw}"/>
        <text x="84" y="103" text-anchor="middle" fill="#245bc5" font-size="11" font-weight="700">IF · Fetch</text>
        <text x="84" y="125" text-anchor="middle" fill="${sIF.ink}" font-size="11" font-family="monospace" font-weight="600">${esc(shortAsm(stages.IF.asm, 15))}</text>
        <text x="84" y="144" text-anchor="middle" fill="${sIF.sub}" font-size="9.5" font-family="monospace">PC: ${hex3(stages.IF.pc)}</text>
        <text x="84" y="166" text-anchor="middle" fill="#64748b" font-size="9">IMEM 4K×16</text>

        <!-- IF/ID Pipe Reg -->
        <rect x="160" y="76" width="16" height="114" rx="3" fill="#f1f5f9" stroke="${isFlush || isIdRedir ? "#be123c" : isLoadUse ? "#d97706" : "#94a3b8"}" stroke-width="1.3"/>
        <text x="168" y="135" text-anchor="middle" fill="#334155" font-size="8.5" font-weight="700" transform="rotate(-90 168 135)">IF/ID</text>

        <!-- Stage 2: ID -->
        <rect x="184" y="84" width="136" height="98" rx="7" fill="${sID.fill}" stroke="${sID.stroke}" stroke-width="${sID.sw}"/>
        <text x="252" y="103" text-anchor="middle" fill="#6947b5" font-size="11" font-weight="700">ID · Decode</text>
        <text x="252" y="125" text-anchor="middle" fill="${sID.ink}" font-size="11" font-family="monospace" font-weight="600">${esc(shortAsm(stages.ID.asm, 15))}</text>
        <text x="252" y="144" text-anchor="middle" fill="${sID.sub}" font-size="9.5">8×16 RegFile</text>
        <text x="252" y="166" text-anchor="middle" fill="#64748b" font-size="9">Imm6 / Target</text>

        <!-- ID/EX Pipe Reg -->
        <rect x="328" y="76" width="16" height="114" rx="3" fill="#f1f5f9" stroke="${isFlush ? "#be123c" : "#94a3b8"}" stroke-width="1.3"/>
        <text x="336" y="135" text-anchor="middle" fill="#334155" font-size="8.5" font-weight="700" transform="rotate(-90 336 135)">ID/EX</text>

        <!-- Stage 3: EX -->
        <rect x="352" y="84" width="144" height="98" rx="7" fill="${sEX.fill}" stroke="${sEX.stroke}" stroke-width="${sEX.sw}"/>
        <text x="424" y="103" text-anchor="middle" fill="${isMulBusy ? "#7e22ce" : "#007669"}" font-size="11" font-weight="700">EX · ${isMulBusy ? "MUL Unit" : "Execute"}</text>
        <text x="424" y="125" text-anchor="middle" fill="${sEX.ink}" font-size="11" font-family="monospace" font-weight="600">${esc(shortAsm(stages.EX.asm, 16))}</text>
        <text x="424" y="144" text-anchor="middle" fill="${isMulBusy ? "#7e22ce" : sEX.sub}" font-size="9.5" font-weight="${isMulBusy ? "700" : "400"}">
          ${frame?.mul_state?.active ? `MUL step ${frame.mul_state.step}/${frame.mul_state.total}` : "ALU + Branch"}
        </text>
        <text x="424" y="166" text-anchor="middle" fill="#64748b" font-size="9">${cfg.hw_mul ? "16-cyc Shift-Add" : "1-cyc Comb"}</text>

        <!-- EX/MEM Pipe Reg -->
        <rect x="504" y="76" width="16" height="114" rx="3" fill="#f1f5f9" stroke="#94a3b8" stroke-width="1.3"/>
        <text x="512" y="135" text-anchor="middle" fill="#334155" font-size="8.5" font-weight="700" transform="rotate(-90 512 135)">EX/MEM</text>

        <!-- Stage 4: MEM -->
        <rect x="528" y="84" width="144" height="98" rx="7" fill="${sMEM.fill}" stroke="${sMEM.stroke}" stroke-width="${sMEM.sw}"/>
        <text x="600" y="103" text-anchor="middle" fill="${isMemBusy ? "#1d4ed8" : "#a74c06"}" font-size="11" font-weight="700">MEM · ${cfg.use_cache ? "L1 Cache" : "RAM"}</text>
        <text x="600" y="125" text-anchor="middle" fill="${sMEM.ink}" font-size="11" font-family="monospace" font-weight="600">${esc(shortAsm(stages.MEM.asm, 16))}</text>
        <text x="600" y="144" text-anchor="middle" fill="${isCacheMiss || isMemBusy ? "#1d4ed8" : isCacheHit ? "#007669" : sMEM.sub}" font-size="9.5" font-weight="${isCacheHit || isMemBusy ? "700" : "400"}">
          ${isMemBusy ? "MISS STALL (4-cyc)" : isCacheHit ? "L1 CACHE HIT" : "DMEM + 0xFFF"}
        </text>
        <text x="600" y="166" text-anchor="middle" fill="#64748b" font-size="9">${cfg.use_cache ? "16-line Write-Thru" : "1-cycle Access"}</text>

        <!-- MEM/WB Pipe Reg -->
        <rect x="680" y="76" width="16" height="114" rx="3" fill="#f1f5f9" stroke="#94a3b8" stroke-width="1.3"/>
        <text x="688" y="135" text-anchor="middle" fill="#334155" font-size="8.5" font-weight="700" transform="rotate(-90 688 135)">MEM/WB</text>

        <!-- Stage 5: WB -->
        <rect x="704" y="84" width="160" height="98" rx="7" fill="${sWB.fill}" stroke="${sWB.stroke}" stroke-width="${sWB.sw}"/>
        <text x="784" y="103" text-anchor="middle" fill="#ae386c" font-size="11" font-weight="700">WB · Writeback</text>
        <text x="784" y="125" text-anchor="middle" fill="${sWB.ink}" font-size="11" font-family="monospace" font-weight="600">${esc(shortAsm(stages.WB.asm, 16))}</text>
        <text x="784" y="144" text-anchor="middle" fill="${sWB.sub}" font-size="9.5">Half-Cycle RF Write</text>
        <text x="784" y="166" text-anchor="middle" fill="#64748b" font-size="9">${stages.WB.valid && stages.WB.asm !== "NOP" ? "Retired" : "Bubble"}</text>

        <!-- Forwarding Paths (Bottom Green Buses) -->
        <path d="M512,190 L512,216 L434,216 L434,185" fill="none" stroke="${fwdEx ? "#007669" : "#cbd5e1"}" stroke-width="${fwdEx ? 2.4 : 1.3}" marker-end="${fwdEx ? "url(#arrG)" : ""}"/>
        <text x="473" y="228" text-anchor="middle" fill="${fwdEx ? "#007669" : "#94a3b8"}" font-size="9" font-weight="700">EX/MEM → EX Fwd</text>

        <path d="M688,190 L688,242 L406,242 L406,185" fill="none" stroke="${fwdWb ? "#007669" : "#cbd5e1"}" stroke-width="${fwdWb ? 2.4 : 1.3}" marker-end="${fwdWb ? "url(#arrG)" : ""}"/>
        <text x="550" y="255" text-anchor="middle" fill="${fwdWb ? "#007669" : "#94a3b8"}" font-size="9" font-weight="700">MEM/WB → EX Fwd</text>

        <!-- Misprediction Flush Arc -->
        <path d="M424,84 L424,60 L168,60 L168,73" fill="none" stroke="${isFlush ? "#be123c" : "#cbd5e1"}" stroke-width="${isFlush ? 2.2 : 1.1}" stroke-dasharray="4 3" marker-end="${isFlush ? "url(#arrR)" : ""}"/>
        <text x="296" y="56" text-anchor="middle" fill="${isFlush ? "#be123c" : "#94a3b8"}" font-size="9" font-weight="700">${isFlush ? "MISPREDICT / JALR FLUSH" : "Flush Path"}</text>

        <!-- Load-Use Stall Line -->
        <path d="M270,46 L270,69 L84,69 L84,81" fill="none" stroke="${isLoadUse ? "#b45309" : "#cbd5e1"}" stroke-width="${isLoadUse ? 2.0 : 1.0}" marker-end="${isLoadUse ? "url(#arrA)" : ""}"/>
      </svg>
    `;
  }

  return { renderBaselineSvg, renderPipelineSvg };
})();
