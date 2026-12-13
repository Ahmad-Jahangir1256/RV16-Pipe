"""Benchmark and hardware telemetry collector writing docs/benchmark_results.json."""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path
from typing import Any, Dict

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rv16 import PipelineConfig, PipelinedSim, SingleCycleSim, assemble, run_all_configs  # noqa: E402
from rv16.logisim_runner import find_logisim_exe, run_logisim_circuit  # noqa: E402


def parse_stats_summary(stats_text: str | None) -> Dict[str, Any]:
    if not stats_text:
        return {}
    components = []
    total_without = None
    total_with = None
    for line in stats_text.splitlines():
        parts = [p.strip() for p in line.split("\t")]
        if len(parts) < 3:
            continue
        try:
            u = int(parts[0])
            rec = int(parts[1])
        except ValueError:
            continue
        comp = parts[2]
        lib = parts[3] if len(parts) > 3 else ""
        if comp.startswith("TOTAL (without"):
            total_without = {"unique": u, "recursive": rec}
        elif comp.startswith("TOTAL (with"):
            total_with = {"unique": u, "recursive": rec}
        else:
            components.append({"component": comp, "library": lib, "unique": u, "recursive": rec})
    return {
        "component_types": len(components),
        "total_without_subcircuits": total_without,
        "total_with_subcircuits": total_with,
        "breakdown": components,
    }


def main() -> None:
    programs_dir = ROOT_DIR / "programs"
    sc_circ = str(ROOT_DIR / "circuits" / "rv16_single_cycle.circ")
    pipe_circ = str(ROOT_DIR / "circuits" / "rv16_pipelined.circ")
    exe_present = bool(find_logisim_exe())

    results: Dict[str, Any] = {
        "logisim_available": exe_present,
        "programs": {},
        "hardware_stats": {},
        "hardware_parity": {"total_checks": 0, "passed": 0, "failures": []},
    }

    hw_configs = [
        ("Single-Cycle", sc_circ, "main", False, None),
        ("C2: +Fwd + 2-Bit Predictor", pipe_circ, "main", True, PipelineConfig(forwarding=True, branch_mode="two_bit")),
        ("A: No-Fwd + Static-NT", pipe_circ, "Config_A_NoFwd", True, PipelineConfig(forwarding=False, branch_mode="static_nt")),
        ("B: +Fwd + Load-Use + Static-NT", pipe_circ, "Config_B_Fwd_StaticNT", True, PipelineConfig(forwarding=True, branch_mode="static_nt")),
        ("C1: +Fwd + 1-Bit Predictor", pipe_circ, "Config_C1_1Bit", True, PipelineConfig(forwarding=True, branch_mode="one_bit")),
        ("D: +2-Bit + BTB (0-cyc taken)", pipe_circ, "Config_D_BTB", True, PipelineConfig(forwarding=True, branch_mode="two_bit", use_btb=True)),
        ("E: +2-Bit + L1 Cache (4-cyc RAM)", pipe_circ, "Config_E_Cache", True, PipelineConfig(forwarding=True, branch_mode="two_bit", use_cache=True)),
    ]

    first_asm = None
    for path in sorted(glob.glob(str(programs_dir / "*.asm"))):
        name = Path(path).stem
        with open(path, encoding="utf-8") as f:
            asm_res = assemble(f.read())
        if first_asm is None:
            first_asm = asm_res

        sim_runs = run_all_configs(asm_res.imem, asm_res.dmem)
        prog_entry: Dict[str, Any] = {
            "static_words": asm_res.program_size,
            "out_log": sim_runs["Single-Cycle"].out_log,
            "configs": {},
        }
        for cfg_name, r in sim_runs.items():
            hit_rate = round((r.cache_read_hits / r.cache_reads) * 100.0, 2) if r.cache_reads else None
            prog_entry["configs"][cfg_name] = {
                "cycles": r.cycles,
                "instructions": r.instructions,
                "cpi": round(r.cpi, 4),
                "ipc": round(1.0 / r.cpi, 4) if r.cpi else 0.0,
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
                "cache_writes": r.cache_writes,
                "cache_hit_rate_pct": hit_rate,
            }
        results["programs"][name] = prog_entry

        if exe_present:
            for label, circ_path, toplevel, is_pipe, cfg in hw_configs:
                sim = SingleCycleSim(asm_res.imem, asm_res.dmem).run() if not is_pipe else PipelinedSim(asm_res.imem, asm_res.dmem, cfg).run()
                hw = run_logisim_circuit(
                    circ_path,
                    asm_res,
                    toplevel=toplevel,
                    is_pipelined=is_pipe,
                    timeout=30,
                    include_stats=(name == "T1_raw_forwarding"),
                )
                if name == "T1_raw_forwarding":
                    results["hardware_stats"][label] = {
                        "toplevel": toplevel,
                        "parsed": parse_stats_summary(hw.stats),
                        "raw_stats": hw.stats,
                    }
                results["hardware_parity"]["total_checks"] += 1
                ok = hw.halted and hw.cycles == sim.cycles and hw.regs == sim.regs
                if is_pipe:
                    ok = ok and hw.mispredicts == sim.branch_mispredicts
                    if cfg and cfg.use_cache:
                        ok = ok and hw.cache_hits == sim.cache_read_hits
                if ok:
                    results["hardware_parity"]["passed"] += 1
                else:
                    results["hardware_parity"]["failures"].append(f"{name} :: {label}")

    out_file = ROOT_DIR / "docs" / "benchmark_results.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Wrote {out_file} | Hardware parity: {results['hardware_parity']['passed']}/{results['hardware_parity']['total_checks']}")


if __name__ == "__main__":
    main()
