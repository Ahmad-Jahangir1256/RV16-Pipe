# RV16 Unified ISA & Pipeline Specification

**RV16-Pipe** is a custom 16-bit word, 12-bit word-addressed, Harvard-architecture RISC-V-inspired Instruction Set Architecture (`RV16`) designed for comparative study across Single-Cycle, Multi-Cycle (CPU Sim), and 5-Stage Pipelined processors.

---

## 1. Architectural State & Memory Map

- **Word Width:** 16 bits (`0x0000` – `0xFFFF`, two's complement for signed operations)
- **Address Width:** 12 bits (`0x000` – `0xFFF`, `4,096` words per memory space)
- **Register File:** `8 × 16-bit` general-purpose registers:
  - `x0` (`zero`): Hardwired to `0` (all writes ignored)
  - `x1` (`a0`), `x2` (`a1`): Argument / general-purpose registers
  - `x3` (`t0`), `x4` (`t1`): Temporary registers
  - `x5` (`s0`): Saved / general-purpose register
  - `x6` (`sp`): Stack pointer (conventionally initialized to `0xFFE`)
  - `x7` (`ra`): Return address / link register (implicit target of `JAL`)
- **Memory Map (Harvard Space):**
  - **Instruction Memory (`IMEM` ROM):** `0x000` – `0xFFF` (`4K × 16`)
  - **Data Memory (`DMEM` RAM):**
    - `0x000` – `0x7FF`: Static data & arrays (cached when L1 D-Cache enabled)
    - `0x800` – `0xFFE`: Stack & scratch memory (cached when L1 D-Cache enabled)
    - `0xFFF`: **Uncached Memory-Mapped Output Port (`OutPort`)** — stores capture output values for live display & testbench verification.

---

## 2. Instruction Formats (16-bit Word)

| Format | Bit Layout `[15..0]` | Instructions |
| :--- | :--- | :--- |
| **R-Type** | `op[15:12]` \| `rd[11:9]` \| `rs1[8:6]` \| `rs2[5:3]` \| `func[2:0]` | `ADD`, `SUB`, `AND`, `OR`, `XOR`, `SLT`, `SLL`, `SRL`, `MUL` |
| **I-Type** | `op[15:12]` \| `rd[11:9]` \| `rs1[8:6]` \| `imm6[5:0]` | `ADDI`, `ANDI`, `ORI`, `SLTI`, `LW`, `JALR` |
| **S/B-Type** | `op[15:12]` \| `rs2[11:9]` \| `rs1[8:6]` \| `imm6[5:0]` | `SW`, `BEQ`, `BNE`, `BLT` |
| **U-Type** | `op[15:12]` \| `rd[11:9]` \| `imm9[8:0]` | `LUI` |
| **J-Type** | `op[15:12]` \| `addr[11:0]` | `JAL`, `J`, `HALT` |

> **Architectural Improvement (Uniform S/B Encoding):** Unlike the initial draft where `SW` and `BEQ`/`BNE` swapped `rs1` and `rs2` bit positions, **all** R, I, S, and B instructions place `rs1` consistently in `[8:6]`, and all S/B instructions (`SW`, `BEQ`, `BNE`, `BLT`) place `rs2` consistently in `[11:9]`. This removes extra read-port muxing and simplifies forwarding comparisons.

---

## 3. Complete Opcode Table (`op[15:12]`)

| `op` | Hex | Mnemonic | Type | Semantics |
| :--- | :--- | :--- | :--- | :--- |
| `0000` | `0x0` | `ADD`..`SRL` | R | R-ALU determined by `func[2:0]` (see below); `0x0000` = `NOP` (`ADD x0, x0, x0`) |
| `0001` | `0x1` | `MUL` | R | `R[rd] = (R[rs1] * R[rs2]) & 0xFFFF` (`func=000`, multi-cycle EX unit) |
| `0010` | `0x2` | `ADDI` | I | `R[rd] = (R[rs1] + sext(imm6)) & 0xFFFF` |
| `0011` | `0x3` | `ANDI` | I | `R[rd] = R[rs1] & sext(imm6)` |
| `0100` | `0x4` | `ORI` | I | `R[rd] = R[rs1] \| sext(imm6)` |
| `0101` | `0x5` | `SLTI` | I | `R[rd] = (s16(R[rs1]) < sext(imm6)) ? 1 : 0` |
| `0110` | `0x6` | `LW` | I | `R[rd] = DMEM[(R[rs1] + sext(imm6)) & 0xFFF]` |
| `0111` | `0x7` | `SW` | S/B | `DMEM[(R[rs1] + sext(imm6)) & 0xFFF] = R[rs2]` |
| `1000` | `0x8` | `BEQ` | S/B | `if R[rs1] == R[rs2]: PC = (PC + 1 + sext(imm6)) & 0xFFF` |
| `1001` | `0x9` | `BNE` | S/B | `if R[rs1] != R[rs2]: PC = (PC + 1 + sext(imm6)) & 0xFFF` |
| `1010` | `0xA` | `JALR` | I | `t = PC + 1; PC = (R[rs1] + sext(imm6)) & 0xFFF; R[rd] = t` |
| `1011` | `0xB` | `LUI` | U | `R[rd] = (imm9 << 7) & 0xFFFF` |
| `1100` | `0xC` | `BLT` | S/B | `if s16(R[rs1]) < s16(R[rs2]): PC = (PC + 1 + sext(imm6)) & 0xFFF` |
| `1101` | `0xD` | `JAL` | J | `R[x7] = (PC + 1) & 0xFFF; PC = addr[11:0]` |
| `1110` | `0xE` | `J` | J | `PC = addr[11:0]` |
| `1111` | `0xF` | `HALT` | J | Stops execution cleanly once all prior instructions complete `WB` |

### R-Type `func[2:0]` (`op = 0x0`)

| `func` | Mnemonic | Operation |
| :--- | :--- | :--- |
| `000` | `ADD` | `(R[rs1] + R[rs2]) & 0xFFFF` |
| `001` | `SUB` | `(R[rs1] - R[rs2]) & 0xFFFF` |
| `010` | `AND` | `R[rs1] & R[rs2]` |
| `011` | `OR` | `R[rs1] \| R[rs2]` |
| `100` | `XOR` | `R[rs1] ^ R[rs2]` |
| `101` | `SLT` | `1 if s16(R[rs1]) < s16(R[rs2]) else 0` |
| `110` | `SLL` | `(R[rs1] << (R[rs2] & 0xF)) & 0xFFFF` |
| `111` | `SRL` | `(R[rs1] & 0xFFFF) >> (R[rs2] & 0xF)` |

---

## 4. Assembler Pseudo-Instructions

- `NOP` → `ADD x0, x0, x0` (`0x0000`)
- `MV rd, rs` → `ADD rd, rs, x0`
- `LI rd, imm16` → expands into 1–3 native instructions (`ADDI` for `[-32, 31]`, or `LUI` + `ADDI`/`ADDI` sequence for arbitrary 16-bit values/labels)
- `RET` → `JALR x0, x7, 0`
- `CALL label` → `JAL label`
- `BGT rs1, rs2, label` → `BLT rs2, rs1, label`

---

## 5. Pipeline & Stall Priority Hierarchy

To guarantee deterministic hazard resolution when forwarding, load-use detection, branch prediction, multi-cycle `MUL`, and L1 Data Cache misses coexist:

1. **`MemBusy` (L1 Cache Miss in `MEM`):** Global freeze (`PC`, `IF/ID`, `ID/EX`, `EX/MEM`, `MEM/WB` hold).
2. **`ExBusy` (Multi-cycle `MUL` active in `EX`):** Frontend + `EX` freeze (`PC`, `IF/ID`, `ID/EX` hold; `EX/MEM` receives `NOP` bubble while `MEM` and `WB` drain).
3. **`BranchMispredict` / `JALR` (`EX`):** Flushes `IF/ID` and `ID/EX` and redirects `PC`.
4. **`IDRedirect` (`J`, `JAL`, or `Predicted-Taken` conditional branch in `ID`):** Flushes `IF/ID` and redirects `PC` (1-cycle penalty; 0-cycle if BTB hits in `IF`).
5. **`LoadUseStall` (`ID`):** Checks `LW` in `EX` (`rd != 0`) against `rs1`/`rs2` read in `ID` (including `SW` store-data `rs2`!). Freezes `PC` and `IF/ID`, inserts `NOP` bubble in `ID/EX`.
