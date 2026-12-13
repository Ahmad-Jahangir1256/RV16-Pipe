"""Automated runner for Logisim-evolution v5.0.0 CLI hardware verification."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Dict, List, Optional

from .assembler import AssemblyResult

DEFAULT_LOGISIM_EXE = r"C:\Program Files\logisim-evolution\logisim-evolution.exe"


def find_logisim_exe() -> Optional[str]:
    if os.path.isfile(DEFAULT_LOGISIM_EXE):
        return DEFAULT_LOGISIM_EXE
    return shutil.which("logisim-evolution")


@dataclass
class LogisimRunResult:
    circuit_path: str
    toplevel: str
    halted: bool
    pc: int
    cycles: int
    stalls: int
    mispredicts: int
    cache_hits: int
    cache_misses: int
    out_port: int
    regs: List[int]
    raw_stdout: str
    raw_stderr: str
    stats: Optional[str] = None


def _parse_bin_col(col: str) -> int:
    return int(col.replace(" ", ""), 2)


def run_logisim_circuit(
    circ_path: str,
    asm_res: AssemblyResult,
    toplevel: str = "main",
    is_pipelined: bool = True,
    timeout: int = 30,
    include_stats: bool = False,
) -> LogisimRunResult:
    """Assemble and run a program in real Logisim-evolution CLI `--tty` mode."""
    exe = find_logisim_exe()
    if not exe:
        raise FileNotFoundError("logisim-evolution.exe not found")

    with tempfile.TemporaryDirectory() as tmpdir:
        imem_path = os.path.join(tmpdir, "imem.hex")
        dmem_path = os.path.join(tmpdir, "dmem.hex")
        with open(imem_path, "w", encoding="utf-8") as f:
            f.write(asm_res.to_logisim_v2_raw("imem"))
        with open(dmem_path, "w", encoding="utf-8") as f:
            f.write(asm_res.to_logisim_v2_raw("dmem"))

        tty_fmt = "table,halt,stats" if include_stats else "table,halt"
        cmd = [
            exe,
            circ_path,
            "--toplevel-circuit",
            toplevel,
            "--tty",
            tty_fmt,
            "--load",
            imem_path,
            "IMEM",
            "--load",
            dmem_path,
            "DMEM",
        ]
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )

    # Separate binary signal table rows from optional --tty stats lines
    data_lines = []
    stats_lines = []
    for line in proc.stdout.splitlines():
        s = line.strip()
        if not s:
            continue
        if all(ch in "01 \tUXE" for ch in s):
            data_lines.append(s)
        elif include_stats:
            stats_lines.append(s)

    if not data_lines:
        raise RuntimeError(f"Logisim produced no output table.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")

    last_cols = data_lines[-1].split("\t")
    halted = "halted due to halt pin" in proc.stderr.lower()

    if is_pipelined:
        # PC, Cycles, Stalls, Mispredicts, CacheHits, CacheMisses, OutPort, x1..x7
        vals = [_parse_bin_col(c) for c in last_cols]
        return LogisimRunResult(
            circuit_path=circ_path,
            toplevel=toplevel,
            halted=halted,
            pc=vals[0],
            cycles=vals[1],
            stalls=vals[2],
            mispredicts=vals[3],
            cache_hits=vals[4],
            cache_misses=vals[5],
            out_port=vals[6],
            regs=[0] + vals[7:14],
            raw_stdout=proc.stdout,
            raw_stderr=proc.stderr,
            stats="\n".join(stats_lines) if stats_lines else None,
        )
    else:
        # Single-Cycle: PC, Cycles, OutPort, x1..x7
        vals = [_parse_bin_col(c) for c in last_cols]
        return LogisimRunResult(
            circuit_path=circ_path,
            toplevel=toplevel,
            halted=halted,
            pc=vals[0],
            cycles=vals[1],
            stalls=0,
            mispredicts=0,
            cache_hits=0,
            cache_misses=0,
            out_port=vals[2],
            regs=[0] + vals[3:10],
            raw_stdout=proc.stdout,
            raw_stderr=proc.stderr,
            stats="\n".join(stats_lines) if stats_lines else None,
        )
