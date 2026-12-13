# RV16-Pipe Microarchitecture & Hardware Design

This document details the architecture, hazard control, branch prediction, multi-cycle execution, L1 data cache, and Logisim/CPU Sim hardware implementations built for **RV16-Pipe**.

---

## 1. Architectural Evolution & Proposal Fixes

The project starts from the CSL 327 `RV16-Pipe` proposal (Single-Cycle, Multi-Cycle CPU Sim baseline, and 5-Stage Pipeline) and resolves every architectural inconsistency before hardware generation:

1. **Uniform `S/B` Register Bit Positions (`rs1[8:6]`, `rs2[11:9]`):**
   In all R-type, I-type, S-type (`SW`), and B-type (`BEQ`, `BNE`, `BLT`) instructions, `rs1` consistently occupies bits `[8:6]`, and all S/B instructions place `rs2` in `[11:9]`. This keeps forwarding comparators uniform across `EX` and `SW` store-data without field-swapping muxes.
2. **Extended Control Flow & Hardware Multiply (`MUL`, `BLT`, `J`):**
   Uses all 16 4-bit primary opcodes (`0x0`–`0xF`), adding signed comparison branch `BLT` (`0xC`), unconditional tail jump `J` (`0xE`), and multi-cycle `MUL` (`0x1`) alongside `ADD..SRL`, `ADDI/ANDI/ORI/SLTI`, `LW/SW`, `BEQ/BNE`, `JALR`, `LUI`, `JAL`, and `HALT`.
3. **Full Store Load-Use Interlock (`LW → SW`):**
   Detects not only ALU-operand load-use (`LW` followed immediately by ALU/Branch reading `rd`), but also `LW → SW` store-data hazards where `SW`'s `rs2` in `ID` matches `LW`'s `rd` in `EX` (verified by `T2_load_use_stall`).
4. **Halt Drain Integrity:**
   Upon decoding `HALT` (`0xF000`) in `ID`, frontend fetch stops advancing while older in-flight instructions continue draining cleanly through `EX`, `MEM`, and `WB`. `halted` asserts only after `HALT` reaches `WB`.

---

## 2. Three Processor Execution Models

### A. Single-Cycle Core (`rv16_single_cycle.circ` / `SingleCycleSim`)
- Executes Fetch, Decode, Execute, Memory, and Writeback within **one clock period** (`CPI = 1.000` on every program).
- Lowest register count (**11 Registers**, **814 primitive parts** / **817 total components** in Logisim `--tty stats`), but clock frequency is limited by the longest combinational path (`IMEM + RegFile + ALU/Multiplier + DMEM + WB Mux`).

### B. Multi-Cycle Reference Core (`rv16_cpusim.cpu` / `MultiCycleSim`)
- Microprogrammed von Neumann-style FSM modeled after the CPU Sim reference (`PC`, `MAR`, `MDR`, `IR`, `A`, `B`, `ALUOut`, `OutPort`):
  - **Fetch (`3` micro-steps):** `FETCH_1` (`MAR <- PC`), `FETCH_2` (`MDR <- IMEM[MAR]; IR`), `FETCH_3` (`PC <- PC + 1; Decode`).
  - **Decode (`1` step):** Reads `A <- R[rs1]`, `B <- R[rs2]` (halts immediately if `HALT`).
  - **Execute (`1` or `16` steps):** `EXEC` (`1` cycle for branches, jumps, effective address, or ALU) or `EXEC_MUL` (`16` iterative steps).
  - **Memory (`1` step if `LW`/`SW`):** Reads `DMEM[MAR]` into `MDR` or writes `B` into `DMEM[MAR]` (recording `OutPort` on `0xFFF`).
  - **Writeback (`1` step if register-writing non-jump):** Commits `R[rd] <- MDR` or `ALUOut`.
- Measured CPI ranges from **`5.652`** (`T7`) to **`6.083`** (`T2`) without `MUL`, and **`7.550`** (`T8a`) with 16-cycle `MUL`.

### C. 5-Stage Pipelined Core (`rv16_pipelined.circ` / `PipelinedSim`)
Divides execution across five overlapped pipeline stages separated by **4 pipeline register banks (`IF/ID`, `ID/EX`, `EX/MEM`, `MEM/WB`)**:

| Stage | Primary Units | Latency |
| :--- | :--- | :--- |
| **IF** | `PC`, `IMEM (4K×16)`, `BTB8` lookup, `PC[2:0]` BP index | 1 cycle (0-cyc taken on BTB hit + PredTaken) |
| **ID** | `Decoder16`, `RegFile8x16` (half-cycle RF write), Hazard Unit, `J`/`JAL` & Pred-Taken redirect | 1 cycle (1-cyc redirect flush without BTB) |
| **EX** | `ALU16`, `MultiCycleMul16` (16-cyc shift-add), Forwarding Muxes `A/B`, Branch/JALR resolution | 1 cycle (`16` cycles for `MUL`) |
| **MEM** | `L1DataCache16` (16-line direct-mapped write-through) or 1-cycle `DMEM`, `0xFFF` Uncached `OutPort` | 1 cycle (hit/bypass) or `4` cycles (RAM latency) |
| **WB** | Result Mux (`ALUOut` / `MemData`), first-half-cycle write to `R[rd]` (`x0` hardwired 0) | 1 cycle |

---

## 3. Hazard Resolution, Prediction, MUL & L1 Cache Details

### 3.1 Data Hazards & Forwarding (`Config A` vs `Config B`)
- **Config A (`No-Fwd`):** Stalls in `ID` whenever `ID.rs1` or `ID.rs2` (`!= x0`) matches any active destination in `EX` (`EX/MEM` writeback) or `MEM` (`MEM/WB` writeback), relying only on half-cycle RF write for `WB`-to-`ID` resolution.
- **Config B (`+Fwd + Load-Use`):**
  - **Half-Cycle RF Write:** `WB` writes `R[rd]` before `ID` reads `rs1/rs2` in the same cycle.
  - **`EX/MEM → EX` & `MEM/WB → EX` Forwarding:** Supplies ALU inputs (`FwdA`, `FwdB`) and `SW` store-data directly to `EX` with **0 stalls** (`EX/MEM` takes priority over `MEM/WB` on double hazards).
  - **Load-Use Stall:** When `EX` holds `LW (rd != 0)` and `ID` reads `rd` via `rs1` or `rs2` (including `SW` store-data), `PC` and `IF/ID` freeze for 1 cycle and a `NOP` bubble enters `ID/EX`. Next cycle, `MEM/WB → EX` forwarding completes the bypass cleanly.

### 3.2 Control Hazards & Branch Prediction (`Config B`, `C1`, `C2`, `D`)
- **Static Not-Taken (`Config B`):** Assumes not-taken; every taken branch flushes `IF/ID` and `ID/EX` (**2-cycle penalty**).
- **1-Bit Dynamic (`Config C1`):** `8 × 1-bit` table indexed by `PC[2:0]`, initialized `0` (NT). Eliminates most loop-back penalties, though single not-taken exits flip the bit immediately (**2 mispredictions per nested loop iteration boundary**).
- **2-Bit Saturating (`Config C2`, default `main`):** `8 × 2-bit` saturating counters (`00 SN`, `01 WN`, `10 WT`, `11 ST`), initialized `01` (`WN`). Remains `WT` across single loop exits, reducing mispredictions on nested loops (`T5`: `33` → `23`; `T6`: `13` → `9`).
- **8-Entry Branch Target Buffer (`Config D`):** Direct-mapped `BTB` (`valid`, `tag = PC[11:3]`, `target = 12-bit`), indexed by `PC[2:0]`. When `BTB` hits **and** the 2-bit counter predicts Taken in `IF`, the next `PC` switches to `target` in **0 cycles** (eliminating the `ID` 1-cycle taken-branch bubble).

### 3.3 Iterative 16-Cycle `MultiCycleMul16` & `L1DataCache16` (`Config E`)
- **`MultiCycleMul16`:** Executes iterative shift-and-add (`mul_cycles = 16`, stalling `PC`, `IF/ID`, and `ID/EX` while injecting `NOP` bubbles into `EX/MEM` so older `MEM`/`WB` instructions drain cleanly). Forwarded operands (`val_a`, `val_b`) are latched on cycle 1 before `EX/MEM` advances.
- **`L1DataCache16`:** 16-line direct-mapped (`idx = addr[3:0]`, `tag = addr[11:4]`), write-through with no-write-allocate against a `4`-cycle main `DMEM` (`3` extra stall cycles on `LW` miss or `SW` write-through). Stores to hit lines update cached data simultaneously; address `0xFFF` (`OutPort`) always bypasses cache.

### 3.4 Deterministic 5-Level Stall Priority Hierarchy
When multiple events occur in the same clock cycle:
1. **`MemBusy` (Highest):** L1 Cache miss/write-through in `MEM` freezes `PC`, `IF/ID`, `ID/EX`, `EX/MEM`, and `MEM/WB` (while `ID/EX` still captures any `WB` bypass needed for `EX`).
2. **`ExBusy`:** Multi-cycle `MUL` freezes `PC`, `IF/ID`, `ID/EX` and feeds `NOP` into `EX/MEM` while `MEM` and `WB` drain.
3. **`BranchMispredict` / `JALR` (`EX`):** Flushes `IF/ID` and `ID/EX` and redirects `PC` (`2`-cycle penalty if mispredicted; `1`-cycle if BTB mispredicted a taken branch).
4. **`IDRedirect` (`ID`):** Unconditional `J`/`JAL` or predicted-taken branch without BTB hit flushes `IF/ID` (`1`-cycle penalty).
5. **`LoadUseStall` / `NoFwdStall` (`ID`, Lowest):** Freezes `PC` and `IF/ID`, injects `NOP` into `ID/EX`.

---

## 4. Hardware Resource Footprint (Logisim-evolution v5.0.0 `--tty stats`)

Exact hardware component counts reported by real `logisim-evolution.exe --tty stats` runs on the generated `.circ` schematics:

| Resource Category | Single-Cycle (`rv16_single_cycle.circ`) | 5-Stage Pipelined (`rv16_pipelined.circ`) | Ratio (`Pipe / SC`) |
| :--- | :---: | :---: | :---: |
| **Primitive Components (`without subcircuits`)** | `814` | `3,812` | `4.68×` |
| **Total Including Subcircuits** | `817` | `3,819` | `4.67×` |
| **Memory: `Register` Elements** | `11` | `164` | `14.91×` |
| **Plexers: `Multiplexer`** | `19` | `98` | `5.16×` |
| **Arithmetic: `Comparator`** | `25` | `76` | `3.04×` |
| **Arithmetic: `Adder`** | `5` | `14` | `2.80×` |
| **Arithmetic: `Shifter`** | `2` | `4` | `2.00×` |
| **Logic Gates (`NOT` + `AND` + `OR` + `XOR`)** | `57` (`3+15+38+1`) | `307` (`23+208+74+2`) | `5.39×` |
| **Memories (`ROM` + `RAM`)** | `1 + 1` | `1 + 1` | `1.00×` |

- `rv16_single_cycle.circ` instantiates `3` project subcircuits: `ALU16`, `Decoder16`, `RegFile8x16`.
- `rv16_pipelined.circ` instantiates `7` project subcircuits across top-level wrappers (`main`, `Config_A_NoFwd`, `Config_B_Fwd_StaticNT`, `Config_C1_1Bit`, `Config_D_BTB`, `Config_E_Cache`): `ALU16`, `Decoder16`, `RegFile8x16`, `MultiCycleMul16`, `BranchPred8x2`, `L1DataCache16`, `RV16_Pipe_Core`.
