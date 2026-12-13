"""Cycle-accurate RV16 simulators: Single-Cycle, Multi-Cycle (CPU Sim), and 5-Stage Pipelined."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .isa import MEM_SIZE, OUT_PORT_ADDR, InstructionInfo, decode_instruction, disassemble, s16, sext


@dataclass
class PipelineConfig:
    forwarding: bool = True
    branch_mode: str = "two_bit"  # "static_nt", "one_bit", "two_bit"
    use_btb: bool = False
    hw_mul: bool = True
    mul_cycles: int = 16
    use_cache: bool = False
    cache_lines: int = 16
    ram_latency: int = 4
    max_cycles: int = 100_000


@dataclass
class SimResult:
    mode: str
    cycles: int
    instructions: int
    cpi: float
    regs: List[int]
    dmem: List[int]
    out_log: List[int]
    halted: bool
    raw_stalls: int = 0
    load_use_stalls: int = 0
    mul_stalls: int = 0
    cache_stalls: int = 0
    branch_count: int = 0
    branch_mispredicts: int = 0
    branch_taken_redirects: int = 0
    jump_flushes: int = 0
    cache_reads: int = 0
    cache_read_hits: int = 0
    cache_writes: int = 0
    trace: List[Dict[str, Any]] = field(default_factory=list)


def _exec_alu(info: InstructionInfo, val_a: int, val_b: int, pc: int) -> int:
    val_a &= 0xFFFF
    val_b &= 0xFFFF
    if info.op == 0x0:  # R-type
        f = info.func
        if f == 0:
            return (val_a + val_b) & 0xFFFF
        if f == 1:
            return (val_a - val_b) & 0xFFFF
        if f == 2:
            return val_a & val_b
        if f == 3:
            return val_a | val_b
        if f == 4:
            return val_a ^ val_b
        if f == 5:
            return 1 if s16(val_a) < s16(val_b) else 0
        if f == 6:
            return (val_a << (val_b & 0xF)) & 0xFFFF
        if f == 7:
            return (val_a & 0xFFFF) >> (val_b & 0xF)
    if info.mnemonic == "MUL":
        return (val_a * val_b) & 0xFFFF
    if info.mnemonic == "ADDI":
        return (val_a + info.imm) & 0xFFFF
    if info.mnemonic == "ANDI":
        return val_a & (info.imm & 0xFFFF)
    if info.mnemonic == "ORI":
        return val_a | (info.imm & 0xFFFF)
    if info.mnemonic == "SLTI":
        return 1 if s16(val_a) < info.imm else 0
    if info.mnemonic in ("LW", "SW"):
        return (val_a + info.imm) & 0xFFF
    if info.mnemonic == "LUI":
        return (info.imm << 7) & 0xFFFF
    if info.mnemonic in ("JAL", "JALR"):
        return (pc + 1) & 0xFFF
    return 0


def _eval_branch(info: InstructionInfo, val_a: int, val_b: int) -> bool:
    val_a &= 0xFFFF
    val_b &= 0xFFFF
    if info.mnemonic == "BEQ":
        return val_a == val_b
    if info.mnemonic == "BNE":
        return val_a != val_b
    if info.mnemonic == "BLT":
        return s16(val_a) < s16(val_b)
    return False


class SingleCycleSim:
    """Single-cycle reference core (1 instruction per cycle, CPI = 1.0)."""

    def __init__(self, imem: List[int], dmem: Optional[List[int]] = None, max_cycles: int = 100_000, keep_trace: bool = False):
        self.imem = (list(imem) + [0] * MEM_SIZE)[:MEM_SIZE]
        self.dmem = (list(dmem) + [0] * MEM_SIZE)[:MEM_SIZE] if dmem else [0] * MEM_SIZE
        self.regs = [0] * 8
        self.pc = 0
        self.cycles = 0
        self.instructions = 0
        self.halted = False
        self.out_log: List[int] = []
        self.max_cycles = max_cycles
        self.keep_trace = keep_trace
        self.trace: List[Dict[str, Any]] = []

    def step(self) -> Optional[Dict[str, Any]]:
        if self.halted or self.cycles >= self.max_cycles:
            return None

        cur_pc = self.pc & 0xFFF
        word = self.imem[cur_pc]
        info = decode_instruction(word)
        self.cycles += 1
        self.instructions += 1

        val_a = self.regs[info.rs1]
        val_b = self.regs[info.rs2]
        next_pc = (cur_pc + 1) & 0xFFF

        if info.is_halt:
            self.halted = True
        elif info.is_jump:
            if info.reg_write and info.rd != 0:
                self.regs[info.rd] = next_pc
            next_pc = info.addr & 0xFFF
        elif info.is_jalr:
            target = (val_a + info.imm) & 0xFFF
            if info.rd != 0:
                self.regs[info.rd] = next_pc
            next_pc = target
        elif info.is_branch:
            if _eval_branch(info, val_a, val_b):
                next_pc = (cur_pc + 1 + info.imm) & 0xFFF
        elif info.mem_read:
            addr = (val_a + info.imm) & 0xFFF
            if info.rd != 0:
                self.regs[info.rd] = self.dmem[addr]
        elif info.mem_write:
            addr = (val_a + info.imm) & 0xFFF
            self.dmem[addr] = val_b & 0xFFFF
            if addr == OUT_PORT_ADDR:
                self.out_log.append(val_b & 0xFFFF)
        elif info.reg_write and info.rd != 0:
            self.regs[info.rd] = _exec_alu(info, val_a, val_b, cur_pc)

        self.regs[0] = 0
        self.pc = next_pc

        snap = {
            "cycle": self.cycles,
            "pc": cur_pc,
            "ir": word,
            "asm": disassemble(word),
            "state": "HALTED" if self.halted else "ALL_IN_1_CYCLE",
            "regs": list(self.regs),
            "instructions": self.instructions,
            "out_log": list(self.out_log),
            "halted": self.halted,
        }
        if self.keep_trace:
            self.trace.append(snap)
        return snap

    def run(self) -> SimResult:
        while not self.halted and self.cycles < self.max_cycles:
            self.step()
        cpi = self.cycles / self.instructions if self.instructions else 0.0
        return SimResult(
            mode="Single-Cycle",
            cycles=self.cycles,
            instructions=self.instructions,
            cpi=cpi,
            regs=list(self.regs),
            dmem=list(self.dmem),
            out_log=list(self.out_log),
            halted=self.halted,
            trace=self.trace,
        )


class MultiCycleSim:
    """Multi-cycle microprogrammed reference core (mirrors CPU Sim microinstruction sequences)."""

    def __init__(
        self,
        imem: List[int],
        dmem: Optional[List[int]] = None,
        mul_cycles: int = 16,
        max_cycles: int = 200_000,
        keep_trace: bool = False,
    ):
        self.imem = (list(imem) + [0] * MEM_SIZE)[:MEM_SIZE]
        self.dmem = (list(dmem) + [0] * MEM_SIZE)[:MEM_SIZE] if dmem else [0] * MEM_SIZE
        self.regs = [0] * 8
        self.pc = 0
        self.mul_cycles = mul_cycles
        self.max_cycles = max_cycles
        self.keep_trace = keep_trace
        self.cycles = 0
        self.instructions = 0
        self.halted = False
        self.out_log: List[int] = []
        self.trace: List[Dict[str, Any]] = []

        # Microarchitectural state
        self.state = "FETCH_1"
        self.ir = 0
        self.info: Optional[InstructionInfo] = None
        self.cur_pc = 0
        self.a = 0
        self.b = 0
        self.alu_out = 0
        self.mdr = 0
        self.mul_rem = 0

    def step(self) -> Optional[Dict[str, Any]]:
        if self.halted or self.cycles >= self.max_cycles:
            return None

        self.cycles += 1
        step_label = self.state

        if self.state == "FETCH_1":
            self.cur_pc = self.pc & 0xFFF
            self.state = "FETCH_2"
        elif self.state == "FETCH_2":
            self.ir = self.imem[self.cur_pc]
            self.state = "FETCH_3"
        elif self.state == "FETCH_3":
            self.pc = (self.cur_pc + 1) & 0xFFF
            self.info = decode_instruction(self.ir)
            self.state = "DECODE"
        elif self.state == "DECODE":
            assert self.info is not None
            self.a = self.regs[self.info.rs1]
            self.b = self.regs[self.info.rs2]
            if self.info.is_halt:
                self.instructions += 1
                self.halted = True
                self.state = "HALTED"
            elif self.info.is_mul:
                self.mul_rem = self.mul_cycles
                self.state = "EXEC_MUL"
            else:
                self.state = "EXEC"
        elif self.state == "EXEC_MUL":
            assert self.info is not None
            self.mul_rem -= 1
            if self.mul_rem <= 0:
                self.alu_out = _exec_alu(self.info, self.a, self.b, self.cur_pc)
                self.state = "WB"
        elif self.state == "EXEC":
            assert self.info is not None
            info = self.info
            if info.is_jump:
                if info.reg_write and info.rd != 0:
                    self.regs[info.rd] = self.pc
                self.pc = info.addr & 0xFFF
                self.instructions += 1
                self.state = "FETCH_1"
            elif info.is_jalr:
                target = (self.a + info.imm) & 0xFFF
                if info.rd != 0:
                    self.regs[info.rd] = self.pc
                self.pc = target
                self.instructions += 1
                self.state = "FETCH_1"
            elif info.is_branch:
                if _eval_branch(info, self.a, self.b):
                    self.pc = (self.cur_pc + 1 + info.imm) & 0xFFF
                self.instructions += 1
                self.state = "FETCH_1"
            elif info.mem_read or info.mem_write:
                self.alu_out = (self.a + info.imm) & 0xFFF
                self.state = "MEM"
            else:
                self.alu_out = _exec_alu(info, self.a, self.b, self.cur_pc)
                self.state = "WB"
        elif self.state == "MEM":
            assert self.info is not None
            info = self.info
            if info.mem_read:
                self.mdr = self.dmem[self.alu_out]
                self.state = "WB"
            else:
                self.dmem[self.alu_out] = self.b & 0xFFFF
                if self.alu_out == OUT_PORT_ADDR:
                    self.out_log.append(self.b & 0xFFFF)
                self.instructions += 1
                self.state = "FETCH_1"
        elif self.state == "WB":
            assert self.info is not None
            info = self.info
            val = self.mdr if info.mem_read else self.alu_out
            if info.reg_write and info.rd != 0:
                self.regs[info.rd] = val & 0xFFFF
            self.regs[0] = 0
            self.instructions += 1
            self.state = "FETCH_1"

        snap = {
            "cycle": self.cycles,
            "state": step_label,
            "pc": self.cur_pc,
            "ir": self.ir,
            "asm": disassemble(self.ir),
            "regs": list(self.regs),
            "instructions": self.instructions,
            "out_log": list(self.out_log),
            "halted": self.halted,
        }
        if self.keep_trace:
            self.trace.append(snap)
        return snap

    def run(self) -> SimResult:
        while not self.halted and self.cycles < self.max_cycles:
            self.step()
        cpi = self.cycles / self.instructions if self.instructions else 0.0
        return SimResult(
            mode="Multi-Cycle (CPU Sim)",
            cycles=self.cycles,
            instructions=self.instructions,
            cpi=cpi,
            regs=list(self.regs),
            dmem=list(self.dmem),
            out_log=list(self.out_log),
            halted=self.halted,
            trace=self.trace,
        )


@dataclass
class _PipeSlot:
    valid: bool = False
    is_bubble: bool = True
    pc: int = 0
    ir: int = 0
    asm: str = "NOP"
    info: Optional[InstructionInfo] = None
    val_a: int = 0
    val_b: int = 0
    imm: int = 0
    alu_out: int = 0
    store_data: int = 0
    mem_data: int = 0
    pred_taken: bool = False
    pred_target: int = 0
    btb_hit: bool = False


class PipelinedSim:
    """Cycle-accurate 5-stage RV16 pipeline (IF, ID, EX, MEM, WB) with hazards, predictor, MUL, and L1 Cache."""

    def __init__(
        self,
        imem: List[int],
        dmem: Optional[List[int]] = None,
        config: Optional[PipelineConfig] = None,
        keep_trace: bool = False,
    ):
        self.cfg = config or PipelineConfig()
        self.imem = (list(imem) + [0] * MEM_SIZE)[:MEM_SIZE]
        self.dmem = (list(dmem) + [0] * MEM_SIZE)[:MEM_SIZE] if dmem else [0] * MEM_SIZE
        self.regs = [0] * 8
        self.pc = 0
        self.cycles = 0
        self.instructions = 0
        self.halted = False
        self.halt_fetched = False
        self.out_log: List[int] = []
        self.keep_trace = keep_trace
        self.trace: List[Dict[str, Any]] = []

        # Pipeline registers (output of IF->IF/ID, ID->ID/EX, EX->EX/MEM, MEM->MEM/WB)
        self.if_id = _PipeSlot()
        self.id_ex = _PipeSlot()
        self.ex_mem = _PipeSlot()
        self.mem_wb = _PipeSlot()

        # Predictor: 8 x 2-bit counters (init 1 = Weakly Not Taken) or 1-bit (init 0)
        if self.cfg.branch_mode == "one_bit":
            self.bp_table = [0] * 8
        else:
            self.bp_table = [1] * 8  # 0:SN, 1:WN, 2:WT, 3:ST
        self.btb: List[Dict[str, Any]] = [{"valid": False, "tag": 0, "target": 0} for _ in range(8)]

        # Multi-cycle MUL & L1 Direct-Mapped Data Cache state
        self.mul_rem = 0
        self.mul_active_pc = -1
        self.mul_a = 0
        self.mul_b = 0
        self.cache = [{"valid": False, "tag": 0, "data": 0} for _ in range(self.cfg.cache_lines)]
        self.mem_rem = 0
        self.mem_pending_key: Optional[int] = None  # cycle/instruction token for current MEM op

        # Counters
        self.raw_stalls = 0
        self.load_use_stalls = 0
        self.mul_stalls = 0
        self.cache_stalls = 0
        self.branch_count = 0
        self.branch_mispredicts = 0
        self.branch_taken_redirects = 0
        self.jump_flushes = 0
        self.cache_reads = 0
        self.cache_read_hits = 0
        self.cache_writes = 0

    def _predict_taken(self, pc: int) -> bool:
        idx = pc & 0x7
        if self.cfg.branch_mode == "static_nt":
            return False
        if self.cfg.branch_mode == "one_bit":
            return self.bp_table[idx] == 1
        return self.bp_table[idx] >= 2

    def _update_predictor(self, pc: int, taken: bool, target: int) -> None:
        idx = pc & 0x7
        if self.cfg.branch_mode == "one_bit":
            self.bp_table[idx] = 1 if taken else 0
        elif self.cfg.branch_mode == "two_bit":
            cur = self.bp_table[idx]
            self.bp_table[idx] = min(3, cur + 1) if taken else max(0, cur - 1)
        if self.cfg.use_btb and taken:
            self.btb[idx] = {"valid": True, "tag": (pc >> 3) & 0x1FF, "target": target & 0xFFF}

    def _wb_value(self, slot: _PipeSlot) -> int:
        if not slot.valid or slot.info is None:
            return 0
        return slot.mem_data if slot.info.mem_read else slot.alu_out

    def step(self) -> Optional[Dict[str, Any]]:
        if self.halted or self.cycles >= self.cfg.max_cycles:
            return None

        self.cycles += 1
        events: List[str] = []

        # ------------------------------------------------------------------
        # 1. WB stage (first half-cycle write to register file)
        # ------------------------------------------------------------------
        wb_slot = self.mem_wb
        wb_retired_info: Optional[InstructionInfo] = None
        if wb_slot.valid and wb_slot.info is not None:
            wb_info = wb_slot.info
            if wb_info.is_halt:
                self.instructions += 1
                self.halted = True
                events.append("HALT")
            else:
                if not wb_slot.is_bubble:
                    self.instructions += 1
                if wb_info.reg_write and wb_info.rd != 0:
                    self.regs[wb_info.rd] = self._wb_value(wb_slot) & 0xFFFF
            self.regs[0] = 0
            wb_retired_info = wb_info

        if self.halted:
            snap = self._snapshot(
                if_slot=self.if_id,
                id_slot=self.id_ex,
                ex_slot=self.ex_mem,
                mem_slot=self.mem_wb,
                wb_slot=wb_slot,
                events=events,
            )
            if self.keep_trace:
                self.trace.append(snap)
            return snap

        # ------------------------------------------------------------------
        # 2. MEM stage (Data RAM / L1 Direct-Mapped Data Cache + MMIO 0xFFF)
        # ------------------------------------------------------------------
        mem_slot = self.ex_mem
        mem_busy = False
        mem_out_slot = _PipeSlot()

        if mem_slot.valid and mem_slot.info is not None:
            minfo = mem_slot.info
            if minfo.mem_read or minfo.mem_write:
                addr = mem_slot.alu_out & 0xFFF
                is_mmio = addr == OUT_PORT_ADDR

                if self.cfg.use_cache and not is_mmio:
                    idx = addr % self.cfg.cache_lines
                    tag = addr // self.cfg.cache_lines
                    line = self.cache[idx]

                    if self.mem_pending_key is None:
                        # First cycle this memory op reaches MEM
                        if minfo.mem_read:
                            self.cache_reads += 1
                            if line["valid"] and line["tag"] == tag:
                                self.cache_read_hits += 1
                                self.mem_rem = 0
                                events.append("CACHE_HIT")
                            else:
                                self.mem_rem = max(0, self.cfg.ram_latency - 1)
                                self.mem_pending_key = id(mem_slot)
                                events.append("CACHE_MISS")
                        else:
                            # Write-through to slow RAM; updates cache line on tag hit (no-write-allocate)
                            self.cache_writes += 1
                            if line["valid"] and line["tag"] == tag:
                                line["data"] = mem_slot.store_data & 0xFFFF
                            self.mem_rem = max(0, self.cfg.ram_latency - 1)
                            self.mem_pending_key = id(mem_slot)
                            events.append("CACHE_WT")
                    else:
                        if self.mem_rem > 0:
                            self.mem_rem -= 1

                    if self.mem_rem > 0:
                        mem_busy = True
                        self.cache_stalls += 1
                        events.append("MEM_BUSY")
                    else:
                        self.mem_pending_key = None
                        if minfo.mem_read:
                            if not (line["valid"] and line["tag"] == tag):
                                line["valid"] = True
                                line["tag"] = tag
                                line["data"] = self.dmem[addr]
                            mem_data = line["data"]
                        else:
                            self.dmem[addr] = mem_slot.store_data & 0xFFFF
                            mem_data = 0
                        mem_out_slot = _PipeSlot(
                            valid=True,
                            is_bubble=mem_slot.is_bubble,
                            pc=mem_slot.pc,
                            ir=mem_slot.ir,
                            asm=mem_slot.asm,
                            info=minfo,
                            alu_out=mem_slot.alu_out,
                            mem_data=mem_data,
                        )
                else:
                    # 1-cycle RAM or uncached MMIO
                    if minfo.mem_read:
                        mem_data = self.dmem[addr]
                    else:
                        self.dmem[addr] = mem_slot.store_data & 0xFFFF
                        if is_mmio:
                            self.out_log.append(mem_slot.store_data & 0xFFFF)
                            events.append(f"OUT=0x{mem_slot.store_data & 0xFFFF:04X}")
                        mem_data = 0
                    mem_out_slot = _PipeSlot(
                        valid=True,
                        is_bubble=mem_slot.is_bubble,
                        pc=mem_slot.pc,
                        ir=mem_slot.ir,
                        asm=mem_slot.asm,
                        info=minfo,
                        alu_out=mem_slot.alu_out,
                        mem_data=mem_data,
                    )
            else:
                mem_out_slot = _PipeSlot(
                    valid=True,
                    is_bubble=mem_slot.is_bubble,
                    pc=mem_slot.pc,
                    ir=mem_slot.ir,
                    asm=mem_slot.asm,
                    info=minfo,
                    alu_out=mem_slot.alu_out,
                )

        if mem_busy:
            # Global freeze: MEM_WB receives a bubble; PC, IF/ID, ID/EX, EX/MEM all hold.
            # If WB retired a value needed by the frozen ID/EX slot, capture it into ID/EX operands.
            if (
                self.id_ex.valid
                and self.id_ex.info is not None
                and wb_retired_info is not None
                and wb_retired_info.reg_write
                and wb_retired_info.rd != 0
            ):
                wb_val = self._wb_value(wb_slot)
                if self.id_ex.info.reads_rs1 and self.id_ex.info.rs1 == wb_retired_info.rd:
                    self.id_ex.val_a = wb_val
                if self.id_ex.info.reads_rs2 and self.id_ex.info.rs2 == wb_retired_info.rd:
                    self.id_ex.val_b = wb_val
            self.mem_wb = _PipeSlot()
            snap = self._snapshot(
                if_slot=_PipeSlot(valid=self.if_id.valid, is_bubble=True, pc=self.if_id.pc, asm=f"STALL ({self.if_id.asm})" if self.if_id.valid else "STALL"),
                id_slot=_PipeSlot(valid=self.id_ex.valid, is_bubble=True, pc=self.id_ex.pc, asm=f"STALL ({self.id_ex.asm})" if self.id_ex.valid else "STALL"),
                ex_slot=_PipeSlot(valid=self.ex_mem.valid, is_bubble=True, pc=self.ex_mem.pc, asm=f"STALL ({self.ex_mem.asm})" if self.ex_mem.valid else "STALL"),
                mem_slot=mem_slot,
                wb_slot=wb_slot,
                events=events,
            )
            if self.keep_trace:
                self.trace.append(snap)
            return snap

        # ------------------------------------------------------------------
        # 3. EX stage (Forwarding, ALU, Multi-Cycle MUL, Branch Resolution)
        # ------------------------------------------------------------------
        ex_slot = self.id_ex
        ex_busy = False
        ex_redirect = False
        ex_redirect_pc = 0
        ex_out_slot = _PipeSlot()
        fwd_a_src = "REG"
        fwd_b_src = "REG"

        if ex_slot.valid and ex_slot.info is not None:
            einfo = ex_slot.info

            # Operand A + Forwarding
            val_a = ex_slot.val_a
            if self.cfg.forwarding and einfo.reads_rs1 and einfo.rs1 != 0:
                if (
                    mem_slot.valid
                    and mem_slot.info is not None
                    and mem_slot.info.reg_write
                    and not mem_slot.info.mem_read
                    and mem_slot.info.rd == einfo.rs1
                ):
                    val_a = mem_slot.alu_out
                    fwd_a_src = "EX_MEM"
                    events.append(f"FWD_A:EX->EX(x{einfo.rs1})")
                elif (
                    wb_slot.valid
                    and wb_slot.info is not None
                    and wb_slot.info.reg_write
                    and wb_slot.info.rd == einfo.rs1
                ):
                    val_a = self._wb_value(wb_slot)
                    fwd_a_src = "MEM_WB"
                    events.append(f"FWD_A:MEM->EX(x{einfo.rs1})")

            # Operand B + Forwarding (for R-ALU, MUL, SW store_data, Branches)
            val_b = ex_slot.val_b
            if self.cfg.forwarding and einfo.reads_rs2 and einfo.rs2 != 0:
                if (
                    mem_slot.valid
                    and mem_slot.info is not None
                    and mem_slot.info.reg_write
                    and not mem_slot.info.mem_read
                    and mem_slot.info.rd == einfo.rs2
                ):
                    val_b = mem_slot.alu_out
                    fwd_b_src = "EX_MEM"
                    events.append(f"FWD_B:EX->EX(x{einfo.rs2})")
                elif (
                    wb_slot.valid
                    and wb_slot.info is not None
                    and wb_slot.info.reg_write
                    and wb_slot.info.rd == einfo.rs2
                ):
                    val_b = self._wb_value(wb_slot)
                    fwd_b_src = "MEM_WB"
                    events.append(f"FWD_B:MEM->EX(x{einfo.rs2})")

            # Multi-cycle MUL structural stall (latch forwarded operands on cycle 1)
            if einfo.is_mul and self.cfg.hw_mul and self.cfg.mul_cycles > 1:
                slot_key = id(ex_slot)
                if self.mul_active_pc != slot_key:
                    self.mul_active_pc = slot_key
                    self.mul_a = val_a
                    self.mul_b = val_b
                    self.mul_rem = self.cfg.mul_cycles - 1
                else:
                    val_a = self.mul_a
                    val_b = self.mul_b
                    self.mul_rem -= 1
                if self.mul_rem > 0:
                    ex_busy = True
                    self.mul_stalls += 1
                    events.append(f"MUL_BUSY({self.cfg.mul_cycles - self.mul_rem}/{self.cfg.mul_cycles})")
                else:
                    val_a = self.mul_a
                    val_b = self.mul_b
                    self.mul_active_pc = -1

            if not ex_busy:
                alu_in_b = ex_slot.imm if einfo.fmt in ("I", "S") and not einfo.is_jalr else val_b
                alu_out = _exec_alu(einfo, val_a, alu_in_b, ex_slot.pc)

                if einfo.is_branch:
                    self.branch_count += 1
                    actual_taken = _eval_branch(einfo, val_a, val_b)
                    actual_target = (ex_slot.pc + 1 + einfo.imm) & 0xFFF
                    self._update_predictor(ex_slot.pc, actual_taken, actual_target)
                    mispred = (actual_taken != ex_slot.pred_taken) or (
                        actual_taken and ex_slot.pred_taken and ex_slot.pred_target != actual_target
                    )
                    if mispred:
                        self.branch_mispredicts += 1
                        ex_redirect = True
                        ex_redirect_pc = actual_target if actual_taken else ((ex_slot.pc + 1) & 0xFFF)
                        events.append("BRANCH_MISPREDICT_FLUSH")
                elif einfo.is_jalr:
                    ex_redirect = True
                    ex_redirect_pc = (val_a + einfo.imm) & 0xFFF
                    self.jump_flushes += 1
                    events.append("JALR_FLUSH")

                ex_out_slot = _PipeSlot(
                    valid=True,
                    is_bubble=ex_slot.is_bubble,
                    pc=ex_slot.pc,
                    ir=ex_slot.ir,
                    asm=ex_slot.asm,
                    info=einfo,
                    alu_out=alu_out,
                    store_data=val_b,
                )

        if ex_busy:
            # MEM and WB advance; EX/MEM gets bubble; PC, IF/ID, ID/EX freeze
            self.mem_wb = mem_out_slot
            self.ex_mem = _PipeSlot()
            snap = self._snapshot(
                if_slot=_PipeSlot(valid=self.if_id.valid, is_bubble=True, pc=self.if_id.pc, asm=f"STALL ({self.if_id.asm})" if self.if_id.valid else "STALL"),
                id_slot=_PipeSlot(valid=self.id_ex.valid, is_bubble=True, pc=self.id_ex.pc, asm=f"STALL ({self.id_ex.asm})" if self.id_ex.valid else "STALL"),
                ex_slot=ex_slot,
                mem_slot=mem_slot,
                wb_slot=wb_slot,
                events=events,
                fwd_a=fwd_a_src,
                fwd_b=fwd_b_src,
            )
            if self.keep_trace:
                self.trace.append(snap)
            return snap

        # ------------------------------------------------------------------
        # 4. ID stage (Decode, Register Read, Hazard Detection, ID Redirects)
        # ------------------------------------------------------------------
        id_slot = self.if_id
        stall_id = False
        id_redirect = False
        id_redirect_pc = 0
        id_out_slot = _PipeSlot()

        if not ex_redirect and id_slot.valid and id_slot.info is not None:
            dinfo = id_slot.info

            # Hazard checks
            if self.cfg.forwarding:
                # Load-use stall: LW in EX (ID_EX) matching rs1 or rs2 (including SW store data) in ID
                if ex_slot.valid and ex_slot.info is not None and ex_slot.info.mem_read and ex_slot.info.rd != 0:
                    if (dinfo.reads_rs1 and dinfo.rs1 == ex_slot.info.rd) or (
                        dinfo.reads_rs2 and dinfo.rs2 == ex_slot.info.rd
                    ):
                        stall_id = True
                        self.load_use_stalls += 1
                        events.append(f"LOAD_USE_STALL(x{ex_slot.info.rd})")
            else:
                # No-forwarding mode: stall on any RAW dependency with ID/EX or EX/MEM
                for prod in (ex_slot, mem_slot):
                    if prod.valid and prod.info is not None and prod.info.reg_write and prod.info.rd != 0:
                        if (dinfo.reads_rs1 and dinfo.rs1 == prod.info.rd) or (
                            dinfo.reads_rs2 and dinfo.rs2 == prod.info.rd
                        ):
                            stall_id = True
                            self.raw_stalls += 1
                            events.append(f"RAW_STALL(x{prod.info.rd})")
                            break

            if not stall_id:
                val_a = self.regs[dinfo.rs1]
                val_b = self.regs[dinfo.rs2]
                calc_target = (id_slot.pc + 1 + dinfo.imm) & 0xFFF

                if dinfo.is_jump:
                    id_redirect = True
                    id_redirect_pc = dinfo.addr & 0xFFF
                    self.jump_flushes += 1
                    events.append(f"{dinfo.mnemonic}_REDIRECT")
                elif dinfo.is_branch and id_slot.pred_taken:
                    if not (id_slot.btb_hit and id_slot.pred_target == calc_target):
                        id_redirect = True
                        id_redirect_pc = calc_target
                        self.branch_taken_redirects += 1
                        events.append("PRED_TAKEN_ID_REDIRECT")

                if dinfo.is_halt:
                    self.halt_fetched = True

                id_out_slot = _PipeSlot(
                    valid=True,
                    is_bubble=id_slot.is_bubble,
                    pc=id_slot.pc,
                    ir=id_slot.ir,
                    asm=id_slot.asm,
                    info=dinfo,
                    val_a=val_a,
                    val_b=val_b,
                    imm=dinfo.imm,
                    pred_taken=id_slot.pred_taken,
                    pred_target=calc_target if dinfo.is_branch else 0,
                )

        # ------------------------------------------------------------------
        # 5. IF stage (Fetch next instruction unless stalled/flushed/halted)
        # ------------------------------------------------------------------
        if ex_redirect:
            self.pc = ex_redirect_pc
            self.halt_fetched = False
            next_if_id = _PipeSlot()
            self.id_ex = _PipeSlot()
        elif stall_id:
            next_if_id = self.if_id  # freeze IF/ID & PC
            self.id_ex = _PipeSlot()  # insert NOP bubble
        elif id_redirect:
            self.pc = id_redirect_pc
            next_if_id = _PipeSlot()  # 1-cycle flush of IF/ID
            self.id_ex = id_out_slot
        else:
            if self.halt_fetched:
                next_if_id = _PipeSlot()
            else:
                fetch_pc = self.pc & 0xFFF
                word = self.imem[fetch_pc]
                finfo = decode_instruction(word)
                pred_taken = self._predict_taken(fetch_pc)
                btb_entry = self.btb[fetch_pc & 0x7]
                btb_hit = bool(
                    self.cfg.use_btb
                    and btb_entry["valid"]
                    and btb_entry["tag"] == ((fetch_pc >> 3) & 0x1FF)
                )
                pred_target = btb_entry["target"] if btb_hit else 0
                if finfo.is_branch and pred_taken and btb_hit:
                    self.pc = pred_target
                    events.append("BTB_0CYC_PRED")
                else:
                    self.pc = (fetch_pc + 1) & 0xFFF
                next_if_id = _PipeSlot(
                    valid=True,
                    is_bubble=False,
                    pc=fetch_pc,
                    ir=word,
                    asm=disassemble(word),
                    info=finfo,
                    pred_taken=pred_taken,
                    pred_target=pred_target,
                    btb_hit=btb_hit,
                )
                if finfo.is_halt:
                    self.halt_fetched = True
            self.id_ex = id_out_slot

        self.if_id = next_if_id
        self.ex_mem = ex_out_slot
        self.mem_wb = mem_out_slot

        snap = self._snapshot(
            if_slot=next_if_id,
            id_slot=id_slot,
            ex_slot=ex_slot,
            mem_slot=mem_slot,
            wb_slot=wb_slot,
            events=events,
            fwd_a=fwd_a_src,
            fwd_b=fwd_b_src,
        )
        if self.keep_trace:
            self.trace.append(snap)
        return snap

    def _snapshot(
        self,
        if_slot: _PipeSlot,
        id_slot: _PipeSlot,
        ex_slot: _PipeSlot,
        mem_slot: _PipeSlot,
        wb_slot: _PipeSlot,
        events: List[str],
        fwd_a: str = "REG",
        fwd_b: str = "REG",
    ) -> Dict[str, Any]:
        # Summarize non-zero DMEM entries (up to 64 words) for lightweight inspector
        mem_slice = {f"0x{i:03X}": self.dmem[i] for i in range(MEM_SIZE) if self.dmem[i] != 0 or (0x010 <= i <= 0x02F)}
        return {
            "cycle": self.cycles,
            "pc": self.pc,
            "regs": list(self.regs),
            "instructions": self.instructions,
            "events": list(events),
            "fwd_a": fwd_a,
            "fwd_b": fwd_b,
            "stages": {
                "IF": {"valid": if_slot.valid, "pc": if_slot.pc, "asm": if_slot.asm if if_slot.valid else "NOP"},
                "ID": {"valid": id_slot.valid, "pc": id_slot.pc, "asm": id_slot.asm if id_slot.valid else "NOP"},
                "EX": {"valid": ex_slot.valid, "pc": ex_slot.pc, "asm": ex_slot.asm if ex_slot.valid else "NOP"},
                "MEM": {"valid": mem_slot.valid, "pc": mem_slot.pc, "asm": mem_slot.asm if mem_slot.valid else "NOP"},
                "WB": {"valid": wb_slot.valid, "pc": wb_slot.pc, "asm": wb_slot.asm if wb_slot.valid else "NOP"},
            },
            "bp_table": list(self.bp_table),
            "btb": [dict(e) for e in self.btb],
            "cache": [dict(line) for line in self.cache],
            "mul_state": {
                "active": self.mul_active_pc != -1,
                "step": (self.cfg.mul_cycles - self.mul_rem) if self.mul_active_pc != -1 else 0,
                "total": self.cfg.mul_cycles if self.cfg.hw_mul else 1,
                "a": self.mul_a,
                "b": self.mul_b,
            },
            "counters": {
                "raw_stalls": self.raw_stalls,
                "load_use_stalls": self.load_use_stalls,
                "mul_stalls": self.mul_stalls,
                "cache_stalls": self.cache_stalls,
                "branch_count": self.branch_count,
                "branch_mispredicts": self.branch_mispredicts,
                "cache_reads": self.cache_reads,
                "cache_read_hits": self.cache_read_hits,
                "cache_writes": self.cache_writes,
            },
            "dmem": mem_slice,
            "out_log": list(self.out_log),
            "halted": self.halted,
        }

    def run(self) -> SimResult:
        while not self.halted and self.cycles < self.cfg.max_cycles:
            self.step()
        cpi = self.cycles / self.instructions if self.instructions else 0.0
        mode_tag = (
            f"Pipe(fwd={int(self.cfg.forwarding)},bp={self.cfg.branch_mode},"
            f"btb={int(self.cfg.use_btb)},cache={int(self.cfg.use_cache)})"
        )
        return SimResult(
            mode=mode_tag,
            cycles=self.cycles,
            instructions=self.instructions,
            cpi=cpi,
            regs=list(self.regs),
            dmem=list(self.dmem),
            out_log=list(self.out_log),
            halted=self.halted,
            raw_stalls=self.raw_stalls,
            load_use_stalls=self.load_use_stalls,
            mul_stalls=self.mul_stalls,
            cache_stalls=self.cache_stalls,
            branch_count=self.branch_count,
            branch_mispredicts=self.branch_mispredicts,
            branch_taken_redirects=self.branch_taken_redirects,
            jump_flushes=self.jump_flushes,
            cache_reads=self.cache_reads,
            cache_read_hits=self.cache_read_hits,
            cache_writes=self.cache_writes,
            trace=self.trace,
        )


def run_all_configs(imem: List[int], dmem: Optional[List[int]] = None) -> Dict[str, SimResult]:
    """Run all benchmark configurations matching and extending the project proposal."""
    configs = {
        "Single-Cycle": lambda: SingleCycleSim(imem, dmem).run(),
        "Multi-Cycle (CPU Sim)": lambda: MultiCycleSim(imem, dmem).run(),
        "A: No-Fwd + Static-NT": lambda: PipelinedSim(
            imem, dmem, PipelineConfig(forwarding=False, branch_mode="static_nt")
        ).run(),
        "B: +Fwd + Load-Use + Static-NT": lambda: PipelinedSim(
            imem, dmem, PipelineConfig(forwarding=True, branch_mode="static_nt")
        ).run(),
        "C1: +Fwd + 1-Bit Predictor": lambda: PipelinedSim(
            imem, dmem, PipelineConfig(forwarding=True, branch_mode="one_bit")
        ).run(),
        "C2: +Fwd + 2-Bit Predictor": lambda: PipelinedSim(
            imem, dmem, PipelineConfig(forwarding=True, branch_mode="two_bit")
        ).run(),
        "D: +2-Bit + BTB (0-cyc taken)": lambda: PipelinedSim(
            imem, dmem, PipelineConfig(forwarding=True, branch_mode="two_bit", use_btb=True)
        ).run(),
        "E: +2-Bit + L1 Cache (4-cyc RAM)": lambda: PipelinedSim(
            imem, dmem, PipelineConfig(forwarding=True, branch_mode="two_bit", use_cache=True)
        ).run(),
    }
    return {name: fn() for name, fn in configs.items()}
