"""FastAPI backend for RV16-Pipe Side-by-Side Visual Studio & Logisim Hardware Bridge."""

from __future__ import annotations

import glob
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rv16 import (  # noqa: E402
    MultiCycleSim,
    PipelineConfig,
    PipelinedSim,
    SingleCycleSim,
    assemble,
    decode_instruction,
    run_all_configs,
)
from rv16.logisim_runner import find_logisim_exe, run_logisim_circuit  # noqa: E402

app = FastAPI(title="RV16-Pipe Visual Studio")
STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


PRESET_META: Dict[str, Dict[str, str]] = {
    "T1_raw_forwarding": {"title": "T1 · RAW Forwarding Chain", "badge": "RAW Forwarding"},
    "T2_load_use_stall": {"title": "T2 · Load-Use Stall (LW→ADD & LW→SW)", "badge": "Load-Use"},
    "T3_array_sum": {"title": "T3 · 8-Element Array Sum", "badge": "Loop & Memory"},
    "T4_fibonacci": {"title": "T4 · Fibonacci 10 Terms (JAL/Stack)", "badge": "Subroutines"},
    "T5_bubble_sort": {"title": "T5 · Bubble Sort (8 Words)", "badge": "Sort & Cache"},
    "T6_branch_stress": {"title": "T6 · Branch Predictor Stress", "badge": "1-Bit vs 2-Bit"},
    "T7_corner_cases": {"title": "T7 · Corner Cases (x0 / JALR / BLT)", "badge": "Edge Cases"},
    "T8a_hw_mul": {"title": "T8a · Dot Product (Hardware MUL)", "badge": "Multi-Cycle MUL"},
    "T8b_sw_mul": {"title": "T8b · Dot Product (Software Loop)", "badge": "SW Baseline"},
}


class SimRequest(BaseModel):
    source: str
    baseline_mode: str = "multicycle"  # "multicycle" or "singlecycle"
    forwarding: bool = True
    branch_mode: str = "two_bit"       # "static_nt" | "one_bit" | "two_bit"
    use_btb: bool = False
    hw_mul: bool = True
    mul_cycles: int = 16
    use_cache: bool = False
    ram_latency: int = 4


class LogisimVerifyRequest(BaseModel):
    source: str
    forwarding: bool = True
    branch_mode: str = "two_bit"
    use_btb: bool = False
    use_cache: bool = False


@app.get("/")
def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/presets")
def get_presets() -> Dict[str, Any]:
    items: List[Dict[str, str]] = []
    for path in sorted(glob.glob(str(ROOT_DIR / "programs" / "*.asm"))):
        key = Path(path).stem
        meta = PRESET_META.get(key, {"title": key, "badge": "Program"})
        with open(path, encoding="utf-8") as f:
            items.append({
                "id": key,
                "title": meta["title"],
                "badge": meta["badge"],
                "source": f.read(),
            })
    return {"presets": items, "logisim_available": bool(find_logisim_exe())}


def _pipeline_config(req: SimRequest) -> PipelineConfig:
    return PipelineConfig(
        forwarding=req.forwarding,
        branch_mode=req.branch_mode,
        use_btb=req.use_btb,
        hw_mul=req.hw_mul,
        mul_cycles=req.mul_cycles if req.hw_mul else 1,
        use_cache=req.use_cache,
        ram_latency=req.ram_latency,
        max_cycles=5000,
    )


@app.post("/api/optimize")
def optimize_program(req: SimRequest) -> Dict[str, Any]:
    from rv16.optimizer import optimize
    if len(req.source) > 128000:
        raise HTTPException(status_code=413, detail="Source exceeds 128,000 characters.")
    try:
        return optimize(req.source, _pipeline_config(req))
    except (ValueError, IndexError, KeyError, OverflowError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/simulate")
def simulate(req: SimRequest) -> Dict[str, Any]:
    try:
        asm_res = assemble(req.source)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    listing = []
    for entry in asm_res.entries:
        info = decode_instruction(entry.word)
        listing.append({
            "addr": entry.addr,
            "addr_hex": f"0x{entry.addr:03X}",
            "word": entry.word,
            "hex": f"0x{entry.word:04X}",
            "bin": f"{entry.word:016b}",
            "fmt": info.fmt,
            "asm": entry.asm,
            "line_no": entry.line_no,
            "source": entry.source_line,
        })

    if req.baseline_mode == "singlecycle":
        base_sim = SingleCycleSim(asm_res.imem, asm_res.dmem, max_cycles=5000, keep_trace=True).run()
    else:
        base_sim = MultiCycleSim(
            asm_res.imem,
            asm_res.dmem,
            mul_cycles=req.mul_cycles if req.hw_mul else 1,
            max_cycles=10000,
            keep_trace=True,
        ).run()

    cfg = _pipeline_config(req)
    pipe_sim = PipelinedSim(asm_res.imem, asm_res.dmem, cfg, keep_trace=True).run()

    # Benchmarks summary across all configurations
    all_runs = run_all_configs(asm_res.imem, asm_res.dmem)
    benchmarks = []
    for name, r in all_runs.items():
        benchmarks.append({
            "name": name,
            "cycles": r.cycles,
            "instructions": r.instructions,
            "cpi": round(r.cpi, 3),
            "raw_stalls": r.raw_stalls,
            "load_use_stalls": r.load_use_stalls,
            "mul_stalls": r.mul_stalls,
            "cache_stalls": r.cache_stalls,
            "branch_count": r.branch_count,
            "branch_mispredicts": r.branch_mispredicts,
            "branch_taken_redirects": r.branch_taken_redirects,
            "jump_flushes": r.jump_flushes,
            "cache_reads": r.cache_reads,
            "cache_read_hits": r.cache_read_hits,
        })

    # Also build baseline-to-pipeline trace cap (2500 frames max for responsive browser JSON)
    return {
        "listing": listing,
        "labels": asm_res.labels,
        "baseline": {
            "mode": base_sim.mode,
            "cycles": base_sim.cycles,
            "instructions": base_sim.instructions,
            "cpi": round(base_sim.cpi, 3),
            "regs": base_sim.regs,
            "out_log": base_sim.out_log,
            "halted": base_sim.halted,
            "trace": base_sim.trace[:2500],
        },
        "pipeline": {
            "mode": pipe_sim.mode,
            "cycles": pipe_sim.cycles,
            "instructions": pipe_sim.instructions,
            "cpi": round(pipe_sim.cpi, 3),
            "regs": pipe_sim.regs,
            "out_log": pipe_sim.out_log,
            "halted": pipe_sim.halted,
            "raw_stalls": pipe_sim.raw_stalls,
            "load_use_stalls": pipe_sim.load_use_stalls,
            "mul_stalls": pipe_sim.mul_stalls,
            "cache_stalls": pipe_sim.cache_stalls,
            "branch_count": pipe_sim.branch_count,
            "branch_mispredicts": pipe_sim.branch_mispredicts,
            "cache_reads": pipe_sim.cache_reads,
            "cache_read_hits": pipe_sim.cache_read_hits,
            "trace": pipe_sim.trace[:2500],
        },
        "benchmarks": benchmarks,
        "hex_v2_imem": asm_res.to_logisim_v2_raw("imem"),
        "hex_v3_imem": asm_res.to_logisim_v3_words("imem"),
        "hex_v2_dmem": asm_res.to_logisim_v2_raw("dmem"),
    }


def _select_logisim_toplevel(req: LogisimVerifyRequest) -> str:
    if not req.forwarding:
        return "Config_A_NoFwd"
    if req.use_cache:
        return "Config_E_Cache"
    if req.use_btb:
        return "Config_D_BTB"
    if req.branch_mode == "static_nt":
        return "Config_B_Fwd_StaticNT"
    if req.branch_mode == "one_bit":
        return "Config_C1_1Bit"
    return "main"


@app.post("/api/verify-logisim")
def verify_logisim(req: LogisimVerifyRequest) -> Dict[str, Any]:
    if not find_logisim_exe():
        raise HTTPException(status_code=503, detail="Logisim-evolution executable not found on this machine.")
    try:
        asm_res = assemble(req.source)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    sc_circ = str(ROOT_DIR / "circuits" / "rv16_single_cycle.circ")
    pipe_circ = str(ROOT_DIR / "circuits" / "rv16_pipelined.circ")
    toplevel = _select_logisim_toplevel(req)

    # Matching config in Python
    if toplevel == "Config_A_NoFwd":
        cfg = PipelineConfig(forwarding=False, branch_mode="static_nt")
    elif toplevel == "Config_B_Fwd_StaticNT":
        cfg = PipelineConfig(forwarding=True, branch_mode="static_nt")
    elif toplevel == "Config_C1_1Bit":
        cfg = PipelineConfig(forwarding=True, branch_mode="one_bit")
    elif toplevel == "Config_D_BTB":
        cfg = PipelineConfig(forwarding=True, branch_mode="two_bit", use_btb=True)
    elif toplevel == "Config_E_Cache":
        cfg = PipelineConfig(forwarding=True, branch_mode="two_bit", use_cache=True)
    else:
        cfg = PipelineConfig(forwarding=True, branch_mode="two_bit")

    sc_sim = SingleCycleSim(asm_res.imem, asm_res.dmem).run()
    pipe_sim = PipelinedSim(asm_res.imem, asm_res.dmem, cfg).run()

    sc_hw = run_logisim_circuit(sc_circ, asm_res, toplevel="main", is_pipelined=False, timeout=25)
    pipe_hw = run_logisim_circuit(pipe_circ, asm_res, toplevel=toplevel, is_pipelined=True, timeout=30, include_stats=True)

    sc_match = (sc_hw.halted and sc_hw.cycles == sc_sim.cycles and sc_hw.regs == sc_sim.regs)
    pipe_match = (
        pipe_hw.halted
        and pipe_hw.cycles == pipe_sim.cycles
        and pipe_hw.regs == pipe_sim.regs
        and pipe_hw.mispredicts == pipe_sim.branch_mispredicts
    )

    return {
        "toplevel": toplevel,
        "all_matched": bool(sc_match and pipe_match),
        "single_cycle": {
            "matched": sc_match,
            "hw_cycles": sc_hw.cycles,
            "sim_cycles": sc_sim.cycles,
            "hw_regs": sc_hw.regs,
            "sim_regs": sc_sim.regs,
            "hw_out_port": sc_hw.out_port,
        },
        "pipelined": {
            "matched": pipe_match,
            "hw_cycles": pipe_hw.cycles,
            "sim_cycles": pipe_sim.cycles,
            "hw_stalls": pipe_hw.stalls,
            "hw_mispredicts": pipe_hw.mispredicts,
            "sim_mispredicts": pipe_sim.branch_mispredicts,
            "hw_cache_hits": pipe_hw.cache_hits,
            "hw_cache_misses": pipe_hw.cache_misses,
            "hw_out_port": pipe_hw.out_port,
            "hw_regs": pipe_hw.regs,
            "sim_regs": pipe_sim.regs,
            "stats": pipe_hw.stats,
        },
    }
