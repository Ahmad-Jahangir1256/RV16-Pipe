# RV16-Pipe Measured Benchmark & Hardware Verification Report

All numbers in this report are measured outputs recorded in [benchmark_results.json](benchmark_results.json) from running all 9 RV16 benchmark programs (`T1`–`T8b`) across the Python simulators and real `logisim-evolution.exe v5.0.0 --tty` hardware circuits.

---

## 1. Full Suite Summary (`Cycles` and `CPI` Across All 8 Configurations)

| Benchmark | Static Words | Dyn. Inst | OutPort Expected | Single-Cycle (`1.00`) | Multi-Cycle (`CPU Sim`) | `A`: No-Fwd (`Static-NT`) | `B`: +Fwd (`Static-NT`) | `C1`: +Fwd (`1-Bit`) | `C2`: +Fwd (`2-Bit`) | `D`: +2-Bit (`+BTB`) | `E`: +2-Bit (`+L1 Cache`) |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **T1: RAW Forwarding** | 13 | 13 | `[33]` | 13 (`1.000`) | 76 (`5.846`) | 35 (`2.692`) | 17 (`1.308`) | 17 (`1.308`) | 17 (`1.308`) | 17 (`1.308`) | 17 (`1.308`) |
| **T2: Load-Use (`LW→ADD`/`SW`)** | 12 | 12 | `[59]` | 12 (`1.000`) | 73 (`6.083`) | 27 (`2.250`) | 18 (`1.500`) | 18 (`1.500`) | 18 (`1.500`) | 18 (`1.500`) | 30 (`2.500`) |
| **T3: 8-Element Array Sum** | 12 | 47 | `[138]` | 47 (`1.000`) | 280 (`5.957`) | 93 (`1.979`) | 65 (`1.383`) | 61 (`1.298`) | 61 (`1.298`) | 55 (`1.170`) | 85 (`1.808`) |
| **T4: Fibonacci 10 (`JAL`/Stack)** | 27 | 180 | `[1..55]` | 180 (`1.000`) | 1059 (`5.883`) | 328 (`1.822`) | 232 (`1.289`) | 226 (`1.256`) | 226 (`1.256`) | 218 (`1.211`) | 292 (`1.622`) |
| **T5: Bubble Sort (8 Words)** | 25 | 294 | `[3..89]` | 294 (`1.000`) | 1735 (`5.901`) | 554 (`1.884`) | 435 (`1.480`) | 439 (`1.493`) | 428 (`1.456`) | 391 (`1.330`) | 548 (`1.864`) |
| **T6: Branch Stress (Alternating)** | 15 | 88 | `[24]` | 88 (`1.000`) | 498 (`5.659`) | 198 (`2.250`) | 134 (`1.523`) | 132 (`1.500`) | 127 (`1.443`) | 110 (`1.250`) | 127 (`1.443`) |
| **T7: Corner Cases (`x0/JALR/BLT`)** | 26 | 23 | `[1]` | 23 (`1.000`) | 130 (`5.652`) | 42 (`1.826`) | 32 (`1.391`) | 32 (`1.391`) | 32 (`1.391`) | 32 (`1.391`) | 32 (`1.391`) |
| **T8a: Dot Product (HW `MUL`)** | 16 | 40 | `[476]` | 40 (`1.000`) | 302 (`7.550`) | 138 (`3.450`) | 114 (`2.850`) | 114 (`2.850`) | 114 (`2.850`) | 112 (`2.800`) | 138 (`3.450`) |
| **T8b: Dot Product (SW Loop)** | 38 | 203 | `[476]` | 203 (`1.000`) | 1176 (`5.793`) | 321 (`1.581`) | 263 (`1.296`) | 274 (`1.350`) | 266 (`1.310`) | 263 (`1.296`) | 350 (`1.724`) |

> **Logisim Hardware Parity:** **`63 / 63` checks passed (`0` failures)** across all `9` programs × `7` Logisim circuits (`rv16_single_cycle.circ:main`, `Config_A_NoFwd`, `Config_B_Fwd_StaticNT`, `Config_C1_1Bit`, `main` C2, `Config_D_BTB`, `Config_E_Cache`) with identical cycle counts, registers, `OutPort`, branch mispredicts, and cache hits.

---

## 2. Proposal Projections vs. Measured Results

The proposal predicted an average CPI progression across forwarding and branch prediction configurations. Below is how the implemented unified RV16 ISA + `PipelinedSim` + Logisim circuits perform across non-MUL benchmarks (`T1`–`T7`, excluding `T8a` 16-cycle iterative multiply):

- **Multi-Cycle Baseline (`CPU Sim` reference):** Proposal projected `CPI ≈ 4–5` (using shared memory). With explicit `4`-step Fetch+Decode + `EXEC/MEM/WB` microprogram, measured Multi-Cycle CPI ranges from **`5.652`** (`T7`) to **`6.083`** (`T2`), giving pipelined `Config D` up to **`4.53×`** (`T6`), **`4.86×`** (`T4`), and **`5.09×`** (`T3`) fewer execution cycles!
- **`Config A` (No Forwarding + Static-NT):** Measured CPI ranges from **`1.822`** (`T4`) to **`2.692`** (`T1`, which deliberately triggers 18 RAW stall cycles). Adding `EX/MEM` + `MEM/WB` forwarding (`Config B`) eliminates **`100%`** of RAW ALU stalls across every benchmark (`0` `raw_stalls` across `T1`–`T8b`).
- **`Config B` vs `C2` (`2-Bit` Predictor) vs `D` (`2-Bit + BTB`):**
  - On `T1`–`T7`, forwarding + 2-bit prediction + BTB lowers Bubble Sort (`T5`) from `554` cycles (`1.884` CPI in `Config A`) → `428` cycles (`1.456` CPI in `C2`) → **`391` cycles (`1.330` CPI in `D`)**, and Branch Stress (`T6`) from `198` (`2.250`) → `127` (`1.443`) → **`110` (`1.250`)**.
  - On tight array summation (`T3`), `Config D` achieves **`1.170` CPI** (**`5.09×` faster in cycle count than Multi-Cycle `280` cycles**).

---

## 3. Focused Architectural Comparisons

### 3.1 Hazard Elimination (`T1` & `T2`)
- **`T1_raw_forwarding`:** Back-to-back ALU chain stalls **`18` cycles** in `Config A` (`35` cycles total, `2.692` CPI). Enabling forwarding (`Config B+`) reduces stalls to **`0`** (`17` cycles total, `1.308` CPI, **`2.06×`** faster than `A`).
- **`T2_load_use_stall`:** Exercises both `LW x2, 0(x1) → ADD x3, x2, x2` and `LW x4, 1(x1) → SW x4, 2(x1)`. `Config B` triggers **`2` exact 1-cycle load-use stalls** (`18` cycles total, `1.500` CPI) instead of stalling `11` cycles without forwarding (`Config A`). Wait-by-1 `NOP` followed by `MEM/WB → EX` forward incurs **`0`** stalls.

### 3.2 1-Bit vs. 2-Bit Predictor vs. BTB (`T3`, `T4`, `T5`, `T6`)

| Program | Total Branches | `B` (Static-NT) Misp | `C1` (1-Bit) Misp | `C2` (2-Bit) Misp | `C2` Cycle Saving vs `C1` | `D` (+BTB) Cycle Saving vs `C2` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`T3_array_sum`** | 8 | 7 (`87.5%`) | 2 (`25.0%`) | 2 (`25.0%`) | 0 (`61` vs `61`) | **6 cycles** (`61` → `55`) |
| **`T4_fibonacci`** | 10 | 9 (`90.0%`) | 2 (`20.0%`) | 2 (`20.0%`) | 0 (`226` vs `226`) | **8 cycles** (`226` → `218`) |
| **`T5_bubble_sort`** | 72 | 45 (`62.5%`) | 33 (`45.8%`) | **23 (`31.9%`)** | **11 cycles** (`439` → `428`) | **37 cycles** (`428` → `391`) |
| **`T6_branch_stress`** | 28 | 21 (`75.0%`) | 13 (`46.4%`) | **9 (`32.1%`)** | **5 cycles** (`132` → `127`) | **17 cycles** (`127` → `110`) |

Notice why `T5` actually ran slower on `C1` (`439` cycles) than `Config B` (`435` cycles): in inner-loop reset paths, a 1-bit counter suffers two mispredictions per outer loop boundary *plus* 1-cycle `ID` redirect penalties on taken branches, whereas **2-bit hysteresis (`C2`, `428`)** absorbs loop exits cleanly, and **BTB (`D`, `391`)** removes the `ID` redirect bubble completely on BTB hits!

### 3.3 Hardware `MUL` vs. Software Shift-Add Loop (`T8a` vs `T8b`)
Both programs compute the 4-element dot product `[3, 7, 12, 25] · [4, 5, 8, 13] = 476`:

| Metric | `T8a` (16-cyc HW `MUL`) | `T8b` (SW Loop `MUL`) | `T8a` Advantage |
| :--- | :---: | :---: | :---: |
| **Static Binary Size** | `16` words | `38` words | **`2.38×` smaller code** |
| **Dynamic Instructions** | `40` | `203` | **`5.08×` fewer instructions** |
| **Multi-Cycle (`CPU Sim`) Cycles** | `302` | `1,176` | **`3.89×` faster** |
| **Pipeline `C2` (`2-Bit`) Cycles** | `114` (`60` MUL stalls) | `266` (`14/40` branch misp) | **`2.33×` faster** |
| **Pipeline `D` (`+BTB`) Cycles** | `112` | `263` | **`2.35×` faster** |
| **Pipeline `E` (`+L1 Cache`) Cycles** | `138` (`24` cache stalls) | `350` (`84` cache stalls) | **`2.54×` faster** |

### 3.4 L1 Direct-Mapped Data Cache (`Config E`, `4`-Cycle Slow RAM)
When `Config E` simulates a realistic `4`-cycle main `DMEM` latency (`3` extra stall cycles per cache miss or write-through store):

| Program | Cache Reads | Read Hits | Hit Rate | Write-Throughs | Cache Stalls | Total Cycles (`E`) | Cycles Without Cache (`4`-cyc/acc uncached) vs `E` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`T2_load_use_stall`** | 3 | 0 | `0.00%` | 1 | 12 | 30 | Cold reads + WT (`4 × 3 = 12` stall cycles) |
| **`T3_array_sum`** | 8 | 0 | `0.00%` | 0 | 24 | 85 | Compulsory cold array stream (`8 × 3 = 24`) |
| **`T4_fibonacci`** | 11 | **9** | **`81.82%`** | 20 | 66 | 292 | Stack frame pops reuse hot lines (`9/11` hits) |
| **`T5_bubble_sort`** | 64 | **56** | **`87.50%`** | 32 | 120 | 548 | **Saved `56 × 3 = 168` RAM stall cycles** via L1 hits! |
| **`T8b_sw_mul`** | 24 | **12** | **`50.00%`** | 16 | 84 | 350 | Saved `12 × 3 = 36` stall cycles on stack reloads |

In `T5_bubble_sort`, the 16-line direct-mapped cache holds the entire 8-word array in SRAM (`87.5%` read hit rate across adjacent pair comparisons), saving `168` stall cycles vs. uncached slow RAM!
