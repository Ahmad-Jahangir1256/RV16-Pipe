![RV16-Pipe — Assembly optimizer](docs/media/rv16-pipe.png)

## Write assembly. See where the cycles go. Test a faster version.

RV16-Pipe is a browser workbench for a custom 16-bit, RISC-V-inspired processor. Step through a five-stage pipeline, inspect stalls and forwarding, then compare an optimized program with your original on the same processor.

[Try the demo](#start-the-workbench) · [How optimization works](#rv16-assembly-optimizer) · [Processor source](rv16/) · [Logisim circuit](demo/Live.circ) · [Project report](submission/RV16-Report.pdf)

![Animated product demo showing the four-pass loop, Optimize button and side-by-side assembly rewrite](docs/media/optimize.gif)

*Product animation · Select **Optimize** to review the proposed changes. Choose **Apply and run** to execute them.*

## Four passes, one result

The [demo loop](demo/common.asm) adds six four times, stores the sum in memory and reads it back. The optimizer combines the repeated work. Both versions finish with **24** in x2, x5 and memory word 20.

<p align="center">
  <img width="49%" src="docs/media/results.jpg" alt="Both runs produce 24 in x5, RAM word 20 and x2 in Logisim">
  <img width="49%" src="docs/media/cycles.jpg" alt="Four-pass loop drops from 26 to 11 simulated cycles, a 2.36× speedup">
</p>

| Default pipeline | Original cycles | Optimized cycles | Speedup |
|:--|--:|--:|--:|
| **Four-pass loop** | **26** | **11** | **2.36×** |
| T1 | 17 | 14 | 1.21× |
| T3 | 61 | 36 | 1.69× |
| T8a | 114 | 101 | 1.13× |

Six other benchmarks stayed unchanged. These ratios measure simulated cycles for specific inputs. Actual gains depend on the program and processor settings.

## Start the workbench

Use Python 3.10 or later. From the repository root, run

```sh
python -m pip install fastapi uvicorn
python ui/launch_ui.py
```

On Windows, double-click [Start-Workbench.cmd](Start-Workbench.cmd) after installing the dependencies. The editor opens at [localhost](http://127.0.0.1:8765/). Keep the server running while you work.

1. **Write** directly in the editor, open an RV16 `.asm` file or select the four-pass demo. The browser keeps one local draft. Use **Save .asm** to download a permanent copy before editing another program.
2. **Optimize** to review the highlighted changes and cycle counts side by side. The workbench checks final registers, memory and output events for this input before offering a rewrite.
3. **Apply and run** to inspect the new execution trace. **Undo** restores the previous source until you edit or switch programs.

The **Run comparison** measures code changes on one pipeline. **Processor models** compares the same source across different processors.

## Inside the pipeline

Follow an instruction across the five stages in the waterfall. Select a cycle to see which instructions are active and where forwarding lets a dependent instruction use a result early.

![Earlier workbench showing the multi-cycle reference, five-stage pipeline and instruction waterfall for T1](docs/media/shot_02_t1_waterfall.png)

*T1 forwarding example in the earlier workbench layout.* [Inspect the cache](docs/media/shot_04_t5_l1_cache_decoder.png) · [View Logisim verification](docs/media/shot_06_logisim_hw_verified.png)

## Hardware and presentation resources

[Report PDF](submission/RV16-Report.pdf)  /  [PowerPoint](submission/RV16-Pipe.pptx)  /  [Shared assembly](demo/common.asm)

[Printable rehearsal guide](submission/Rehearsal-Guide.pdf) / [Script and viva answers](submission/Viva.md) / [Slide PDF](submission/Slides.pdf)

### Full demonstration launcher

On the prepared Windows laptop, run [Start-RV16.exe](Start-RV16.exe) from the project root. It opens CPU Sim, Logisim, the browser workbench and the PowerPoint deck. Press F5 in PowerPoint. Switch to CPU Sim on slide 8. Pages 5 and 6 of the rehearsal guide cover the live demonstration.

The [Windows launcher source](demo/Launcher.cs) uses the installed Logisim-evolution under Program Files, a PowerPoint file association, a default browser and Python with FastAPI and Uvicorn. It expects Java 8 with JavaFX at `.demo-runtime/java/bin/javaw.exe` and CPU Sim at `.demo-runtime/cpu/CPUSim-4.0.11.jar`. These runtimes are private to the laptop. For another computer, install the dependencies first or use the manual steps below.

To rebuild from the repository root in a Visual Studio Developer Command Prompt, run `csc /target:winexe /optimize+ /out:Start-RV16.exe demo\Launcher.cs`.

## Live demonstration

1. **Open the live circuit** in Logisim-evolution 5.0.0 using [demo/Live.circ](demo/Live.circ). The ROM already contains the shared loop. Start ticks with Ctrl+K. At halt, check x1 = 0, x2 = x5 = 0x0018, DMEM word 20 = 24 and Cycles = 26. OutPort stays at zero because this store targets RAM. Reset before replay.
2. **Run CPU Sim 4.0.11** with [RV16.cpu](demo/RV16.cpu) and [common.a](demo/common.a). Reset, assemble, load and run. A load into x2 prints the value from word 20. The expected result is 24. On Windows use demo/Open-CPU-Sim.cmd for the editor or demo/CPU-Sim.cmd for the console. On another PC set JAVA8_EXE to Java 8 with JavaFX and CPUSIM_JAR to the extracted CPU Sim jar. The local runtime stays off GitHub.
3. **Run the nine benchmarks** using the .a files in [demo/cpusim](demo/cpusim). If a matching .cpu exists, open it for the correct initial RAM data. Otherwise open circuits/rv16_cpusim.cpu. CPU Sim implements all 16 primary opcodes. Use python -m rv16.cpusim_gen to regenerate the files. With the two environment variables set, python tests/check_cpusim.py checks output events and all registers against the single-cycle model. See [results](demo/cpu-results.txt). The Python multi-cycle model is independent.
4. **Change the loop**. From reset, change the first CPU Sim operand from 516 to 517 and the first ROM word from 2204 to 2205. The extra pass raises the result to 30. Restore the original images afterwards.
5. **Full RV16 tests in Logisim**. Reset and load each matching pair from circuits/build. T1 produces 33 in 17 cycles, T3 produces 138 in 61 cycles and T6 produces 24 in 127 cycles on main. Raw demo/*.txt traces list PC, cycles, stalls, mispredictions, hits, misses, port and x1 through x7 in binary.

For software-only testing set RV16_SKIP_LOGISIM=1 before starting the tests. If the JVM launcher fails, stop the run and check the desktop installation before retrying. The hardware matrix stops on the first launcher exception.


**RV16-Pipe** is a complete educational and hardware-verified processor engineering suite built around a custom **16-bit RISC-V-inspired Harvard ISA (`RV16`)**. It combines:

- **2-Pass RV16 Assembler & Python Toolchain** (`rv16/`) with Single-Cycle, Multi-Cycle (Python baseline), and 5-Stage Pipelined cycle-accurate simulators.
- **Logisim-evolution v5.0.0 circuits** (`circuits/`), with **63/63 exact cycle/register hardware parity** verified via `--tty` CLI execution.
- **9 End-to-End Assembly Benchmarks (`T1`–`T8b`)** covering RAW forwarding, `LW→ADD` / `LW→SW` load-use hazards, loops, `JAL`/stack subroutines, Bubble Sort, 1-bit vs. 2-bit vs. BTB branch prediction, 16-cycle hardware `MUL` vs. software multiply, and L1 data caching.
- **Side-by-Side Visual Studio (`ui/`)** built with FastAPI + SVG datapaths comparing a Baseline core (Multi-Cycle or Single-Cycle) against the 5-Stage Pipelined core cycle-by-cycle, with time-travel playback, live Waterfall Gantt timeline, hazard/BP/cache inspectors, `.hex` export, and one-click real **Logisim CLI hardware verification**.

---

## Project Structure

```text
RV16-Pipe/
├── rv16/
│   ├── isa.py              # Unified RV16 16-bit ISA (all 16 opcodes, uniform S/B encoding)
│   ├── assembler.py        # 2-pass assembler (labels, .data/.text/.org/.word, LI, .hex export)
│   ├── simulator.py        # SingleCycleSim, MultiCycleSim, PipelinedSim (A/B/C1/C2/D/E)
│   ├── logisim_gen.py      # Programmatic generator for Logisim-evolution v5.0.0 .circ files
│   ├── logisim_runner.py   # Subprocess CLI runner & parser for logisim-evolution --tty
│   └── cpusim_gen.py       # Generator for CPU Sim 4.x XML machine specification
├── programs/
│   ├── T1_raw_forwarding.asm
│   ├── T2_load_use_stall.asm
│   ├── T3_array_sum.asm
│   ├── T4_fibonacci.asm
│   ├── T5_bubble_sort.asm
│   ├── T6_branch_stress.asm
│   ├── T7_corner_cases.asm
│   ├── T8a_hw_mul.asm
│   └── T8b_sw_mul.asm
├── circuits/
│   ├── rv16_single_cycle.circ   # Single-Cycle Logisim v5.0.0 hardware (814 primitives)
│   ├── rv16_pipelined.circ      # 5-Stage Pipelined Logisim v5.0.0 hardware (Config A–E, 3,812 primitives)
│   ├── rv16_cpusim.cpu          # CPU Sim 4 machine for the full instruction set
│   └── build/*.hex              # Pre-assembled IMEM/DMEM Logisim v2.0 raw hex images
├── ui/
│   ├── launch_ui.py        # Uvicorn launcher (http://127.0.0.1:8765)
│   ├── server.py           # FastAPI backend (/api/presets, /api/simulate, /api/verify-logisim)
│   └── static/             # Pure ES6 + SVG interactive side-by-side studio
├── tests/
│   ├── test_suite.py       # Unit tests, API ASGI tests, XML checks & 63/63 Logisim HW parity
│   └── run_benchmarks.py   # Full benchmark + Logisim --tty stats collector
└── docs/
    ├── ISA_SPEC.md         # Complete ISA encoding, pseudo-ops & 5-level stall priority
    ├── ARCHITECTURE.md     # Hardware architecture, BTB/L1 Cache/MUL & Logisim component stats
    ├── BENCHMARK_REPORT.md # Measured CPI, branch mispredict, MUL speedup & cache hit tables
    └── benchmark_results.json
```

---

## Development and verification

### 1. Launch the Side-by-Side Visual Studio
Requires Python `3.10+` (`fastapi`, `uvicorn`).

```powershell
python ui/launch_ui.py
```
This starts the local studio at **`http://127.0.0.1:8765`** and opens it in your browser. Inside the UI you can:
- Pick any preset benchmark (`T1`–`T8b`) or edit custom RV16 assembly live.
- Toggle **Baseline Mode** (Multi-Cycle vs. Single-Cycle), **Data Forwarding**, **Branch Predictor (`Static-NT`, `1-Bit`, `2-Bit`)**, **8-Entry BTB**, **16-Cycle HW MUL**, and **L1 D-Cache**.
- Scrub or click any column in the **Pipeline Waterfall** to time-travel both cores together and watch `EX/MEM` & `MEM/WB` forwarding arcs, load-use stalls, flushes, `MUL` steps, and L1 cache hits/misses animate live.
- Click **Verify in Logisim** (when `logisim-evolution.exe` is installed) to assemble and run the real hardware `.circ` schematics and verify exact cycle/register parity right in the UI.

### 2. Run the Automated Test Suite
Runs ISA/assembler tests, simulator parity across all 8 configs, FastAPI endpoint checks, XML circuit validation, and all **63 real `logisim-evolution.exe --tty` hardware simulations**:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

To run Python/API/XML tests without invoking Logisim CLI (~2.5s):
```powershell
$env:RV16_SKIP_LOGISIM = "1"
python -m unittest discover -s tests -p "test_*.py" -v
```

### 3. Regenerate Benchmarks & Hardware Telemetry
```powershell
python tests/run_benchmarks.py
```

### 4. Open Directly in Logisim-evolution (`v5.0.0+`)
1. Open [circuits/rv16_single_cycle.circ](circuits/rv16_single_cycle.circ) or [circuits/rv16_pipelined.circ](circuits/rv16_pipelined.circ) in Logisim-evolution.
2. In `rv16_pipelined.circ`, choose any configuration circuit (`main` for C2 `2-Bit + Fwd`, `Config_A_NoFwd`, `Config_B_Fwd_StaticNT`, `Config_C1_1Bit`, `Config_D_BTB`, or `Config_E_Cache`).
3. Right-click `IMEM` ROM and `DMEM` RAM → **Load Image...** → select matching `*_imem.hex` / `*_dmem.hex` files from [circuits/build/](circuits/build/).
4. Enable ticks (`Ctrl+K`) and observe `OutPort`, `x1..x7`, `Cycles`, `Stalls`, `Mispredicts`, and `CacheHits/Misses`.

---

## Documentation

- [docs/ISA_SPEC.md](docs/ISA_SPEC.md) — Instruction encodings, register ABI, memory map (`0xFFF` `OutPort`), and 5-level stall priority rules.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Datapaths, forwarding/stall logic, `8×2`-bit BP + `BTB`, iterative 16-cycle `MUL`, write-through `L1` cache, and Logisim `--tty stats` hardware resource counts.
- [docs/BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md) — Full measured CPI, speedup, branch prediction, hardware `MUL` vs. software loop (`5.08×` instruction / `2.33×` cycle reduction), and L1 cache hit rate (`87.5%` on Bubble Sort) analysis.

## RV16 assembly optimizer

Open the workbench with `python ui/launch_ui.py`. Under **Run comparison**, choose **Optimize** to preview a rewrite of the current RV16 assembly. **Apply and run** loads it into the editor. **Undo** restores the original until the next edit or preset change. Export the assembled ROM with **Export .hex**. Keep the same initial data memory.

The optimizer compares the original and candidate on the same pipeline configuration. It batches counted additions, unrolls small fixed-trip loops, folds constant operations, combines immediate additions and removes redundant register writes. Unrolling can increase code size. Unsupported patterns, including indirect jumps, keep the original source.

The speedup is original cycles divided by optimized cycles. On the default pipeline, the demo takes 26 to 11 cycles, T1 takes 17 to 14, T3 takes 61 to 36 and T8a takes 114 to 101. The six other benchmarks stay unchanged. These measurements cover simulated cycles only.

The acceptance check compares halt, eight registers, data memory and ordered output events in the single-cycle and pipeline simulators from reset with the supplied data. Different inputs require a new check. Instruction traces, timing and intermediate states can change. Runs must halt within 5,000 cycles. Programs in other assembly languages require translation to RV16.

Run `python -m unittest discover -s tests -p test_optimizer.py` for regression tests. The API accepts the same JSON as simulation at `POST /api/optimize`.
