"""Two-pass RV16 Assembler supporting labels, pseudo-ops, data init, and Logisim/CPUSim export."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .isa import (
    MEM_SIZE,
    R_FUNCS,
    disassemble,
    encode_instruction,
    parse_register,
)


@dataclass
class SourceEntry:
    addr: int
    word: int
    asm: str
    line_no: int
    source_line: str


@dataclass
class AssemblyResult:
    imem: List[int]
    dmem: List[int]
    labels: Dict[str, int]
    entries: List[SourceEntry] = field(default_factory=list)
    program_size: int = 0

    def to_logisim_v2_raw(self, memory: str = "imem") -> str:
        """Export ROM/RAM image in Logisim v2.0 raw hex format."""
        words = self.imem if memory == "imem" else self.dmem
        last_nz = max((i for i, w in enumerate(words) if w != 0), default=-1)
        lines = ["v2.0 raw"]
        slice_words = words[: max(last_nz + 1, 1)]
        for i in range(0, len(slice_words), 8):
            chunk = " ".join(f"{w:04x}" for w in slice_words[i : i + 8])
            lines.append(chunk)
        return "\n".join(lines) + "\n"

    def to_logisim_v3_words(self, memory: str = "imem") -> str:
        """Export ROM/RAM image in Logisim-evolution v3.0 hex words plain format."""
        words = self.imem if memory == "imem" else self.dmem
        last_nz = max((i for i, w in enumerate(words) if w != 0), default=-1)
        lines = ["v3.0 hex words plain"]
        slice_words = words[: max(last_nz + 1, 1)]
        for i in range(0, len(slice_words), 8):
            chunk = " ".join(f"{w:04x}" for w in slice_words[i : i + 8])
            lines.append(chunk)
        return "\n".join(lines) + "\n"


def _strip_comment(line: str) -> str:
    for marker in ("#", "//", ";"):
        idx = line.find(marker)
        if idx != -1:
            line = line[:idx]
    return line.strip()


def _parse_int(token: str, labels: Optional[Dict[str, int]] = None) -> int:
    t = token.strip()
    if labels is not None and t in labels:
        return labels[t]
    return int(t, 0)


def _split_operands(rest: str) -> List[str]:
    if not rest.strip():
        return []
    return [part.strip() for part in rest.split(",") if part.strip()]


def _parse_mem_operand(op_str: str, labels: Optional[Dict[str, int]] = None) -> Tuple[int, int]:
    """Parse `imm(rs1)` or `(rs1)` into `(imm, rs1)`."""
    m = re.fullmatch(r"(.+?)\(\s*([^)]+)\s*\)", op_str.strip())
    if m:
        imm_tok = m.group(1).strip()
        imm = 0 if not imm_tok else _parse_int(imm_tok, labels)
        return imm, parse_register(m.group(2))
    m2 = re.fullmatch(r"\(\s*([^)]+)\s*\)", op_str.strip())
    if m2:
        return 0, parse_register(m2.group(1))
    raise ValueError(f"Invalid memory operand '{op_str}', expected imm(rs)")


def _li_expansion(rd: int, val: int) -> List[Tuple[str, Tuple]]:
    """Expand `LI rd, imm16` into 1..3 native RV16 instructions."""
    val16 = val & 0xFFFF
    sval = val16 - 0x10000 if (val16 & 0x8000) else val16
    if -32 <= sval <= 31:
        return [("ADDI", (rd, 0, sval))]

    # Split into (upper9 << 7) + low7 (where low7 in 0..127)
    low = val16 & 0x7F
    if low <= 31:
        upper = (val16 >> 7) & 0x1FF
        return [("LUI", (rd, upper)), ("ADDI", (rd, rd, low))]
    if low >= 96:  # low - 128 in [-32, -1]
        upper = ((val16 + 128) >> 7) & 0x1FF
        return [("LUI", (rd, upper)), ("ADDI", (rd, rd, low - 128))]
    # low in 32..95: emit LUI + ADDI(31) + ADDI(rem) or LUI(next) + ADDI(-32) + ADDI
    upper = (val16 >> 7) & 0x1FF
    if low <= 62:
        return [("LUI", (rd, upper)), ("ADDI", (rd, rd, 31)), ("ADDI", (rd, rd, low - 31))]
    # 63..95 -> (low - 128) is -65..-33 -> +128 upper and -32 - rem
    upper2 = ((val16 + 128) >> 7) & 0x1FF
    rem = (low - 128) + 32  # in [-33, -1], wait for 63: -65 + 32 = -33!
    if rem >= -32:
        return [("LUI", (rd, upper2)), ("ADDI", (rd, rd, -32)), ("ADDI", (rd, rd, rem))]
    # low == 63: 31 + 31 + 1? Use LUI + ADDI 31 + ADDI 31 + ADDI 1? Wait: -32 + (-32) + (-1)?
    # Even simpler: (31 + 32) -> if low==63: upper + 31 + 31 + 1 -> wait max 3?
    # Check: (upper << 7) + 32? LUI(upper) + ADDI 31 + ADDI 31 + ADDI 1, OR use -32:
    # Actually 63 = (1 << 6) - 1 -> 128 - 65 -> no, 63 = 31 + 31 + 1!
    return [
        ("LUI", (rd, upper)),
        ("ADDI", (rd, rd, 31)),
        ("ADDI", (rd, rd, 31)),
        ("ADDI", (rd, rd, 1)),
    ]


@dataclass
class _ParsedItem:
    kind: str  # "inst", "data", "li"
    section: str
    addr: int
    line_no: int
    source_line: str
    mnem: str = ""
    ops: List[str] = field(default_factory=list)
    data_words: List[int] = field(default_factory=list)


def assemble(source: str) -> AssemblyResult:
    """Assemble RV16 assembly source into IMEM (4K) and initial DMEM (4K)."""
    imem = [0] * MEM_SIZE
    dmem = [0] * MEM_SIZE
    labels: Dict[str, int] = {}

    section = "text"
    pc = 0
    d_ptr = 0
    items: List[_ParsedItem] = []

    lines = source.splitlines()
    for line_no, raw_line in enumerate(lines, start=1):
        clean = _strip_comment(raw_line)
        if not clean:
            continue

        # Handle one or more `label:` prefixes
        while ":" in clean:
            label_part, rest = clean.split(":", 1)
            label_name = label_part.strip()
            if not re.fullmatch(r"[A-Za-z_.$][A-Za-z0-9_.$]*", label_name):
                raise ValueError(f"Line {line_no}: invalid label '{label_name}'")
            if label_name in labels:
                raise ValueError(f"Line {line_no}: duplicate label '{label_name}'")
            labels[label_name] = pc if section == "text" else d_ptr
            clean = rest.strip()
        if not clean:
            continue

        parts = clean.split(None, 1)
        head = parts[0]
        rest = parts[1] if len(parts) > 1 else ""
        head_lower = head.lower()

        if head_lower == ".text":
            section = "text"
            continue
        if head_lower == ".data":
            section = "data"
            continue
        if head_lower == ".org":
            target_addr = _parse_int(rest)
            if not (0 <= target_addr < MEM_SIZE):
                raise ValueError(f"Line {line_no}: .org address 0x{target_addr:x} out of range")
            if section == "text":
                pc = target_addr
            else:
                d_ptr = target_addr
            continue
        if head_lower == ".word":
            tokens = _split_operands(rest)
            items.append(
                _ParsedItem(
                    kind="data",
                    section=section,
                    addr=d_ptr if section == "data" else pc,
                    line_no=line_no,
                    source_line=raw_line.strip(),
                    ops=tokens,
                )
            )
            if section == "data":
                d_ptr += len(tokens)
            else:
                pc += len(tokens)
            continue

        if section != "text":
            raise ValueError(f"Line {line_no}: instruction '{head}' inside .data section")

        mnem = head.upper()
        ops = _split_operands(rest)

        if mnem == "LI":
            if len(ops) != 2:
                raise ValueError(f"Line {line_no}: LI expects 2 operands")
            rd = parse_register(ops[0])
            # Try resolving immediate now if numeric; if label, reserve 2 slots (LUI+ADDI for 12-bit addr)
            try:
                val = _parse_int(ops[1])
                count = len(_li_expansion(rd, val))
            except ValueError:
                # Label is resolved in pass 2; 4 slots covers any 16-bit value including edge cases.
                count = 4
            items.append(
                _ParsedItem(
                    kind="li",
                    section="text",
                    addr=pc,
                    line_no=line_no,
                    source_line=raw_line.strip(),
                    mnem="LI",
                    ops=ops,
                    data_words=[count],
                )
            )
            pc += count
            continue

        items.append(
            _ParsedItem(
                kind="inst",
                section="text",
                addr=pc,
                line_no=line_no,
                source_line=raw_line.strip(),
                mnem=mnem,
                ops=ops,
            )
        )
        pc += 1

    # Pass 2: encode all items
    entries: List[SourceEntry] = []
    max_pc = 0

    for item in items:
        if item.kind == "data":
            for offset, tok in enumerate(item.ops):
                val = _parse_int(tok, labels) & 0xFFFF
                target = item.addr + offset
                if item.section == "data":
                    dmem[target] = val
                else:
                    imem[target] = val
                    max_pc = max(max_pc, target + 1)
            continue

        if item.kind == "li":
            rd = parse_register(item.ops[0])
            val = _parse_int(item.ops[1], labels)
            slot_count = item.data_words[0]
            expanded = _li_expansion(rd, val)
            if len(expanded) > slot_count:
                raise ValueError(f"Line {item.line_no}: LI label expansion exceeded reserved slots")
            while len(expanded) < slot_count:
                expanded.append(("ADD", (0, 0, 0)))
            for idx, (em, eops) in enumerate(expanded):
                if em == "LUI":
                    word = encode_instruction("LUI", rd=eops[0], imm=eops[1])
                elif em == "ADDI":
                    word = encode_instruction("ADDI", rd=eops[0], rs1=eops[1], imm=eops[2])
                else:
                    word = encode_instruction("ADD", rd=eops[0], rs1=eops[1], rs2=eops[2])
                addr = item.addr + idx
                imem[addr] = word
                max_pc = max(max_pc, addr + 1)
                entries.append(
                    SourceEntry(
                        addr=addr,
                        word=word,
                        asm=disassemble(word),
                        line_no=item.line_no,
                        source_line=item.source_line,
                    )
                )
            continue

        mnem = item.mnem
        ops = item.ops
        word: int

        try:
            if mnem == "NOP":
                if ops:
                    raise ValueError("NOP takes no operands")
                word = encode_instruction("ADD", 0, 0, 0)
            elif mnem == "HALT":
                if ops:
                    raise ValueError("HALT takes no operands")
                word = encode_instruction("HALT")
            elif mnem == "RET":
                if ops:
                    raise ValueError("RET takes no operands")
                word = encode_instruction("JALR", rd=0, rs1=7, imm=0)
            elif mnem == "MV":
                if len(ops) != 2:
                    raise ValueError("MV expects rd, rs")
                word = encode_instruction("ADD", rd=parse_register(ops[0]), rs1=parse_register(ops[1]), rs2=0)
            elif mnem == "CALL":
                if len(ops) != 1:
                    raise ValueError("CALL expects label/addr")
                word = encode_instruction("JAL", addr=_parse_int(ops[0], labels))
            elif mnem in R_FUNCS or mnem == "MUL":
                if len(ops) != 3:
                    raise ValueError(f"{mnem} expects rd, rs1, rs2")
                word = encode_instruction(
                    mnem,
                    rd=parse_register(ops[0]),
                    rs1=parse_register(ops[1]),
                    rs2=parse_register(ops[2]),
                )
            elif mnem in ("ADDI", "ANDI", "ORI", "SLTI"):
                if len(ops) != 3:
                    raise ValueError(f"{mnem} expects rd, rs1, imm")
                word = encode_instruction(
                    mnem,
                    rd=parse_register(ops[0]),
                    rs1=parse_register(ops[1]),
                    imm=_parse_int(ops[2], labels),
                )
            elif mnem in ("LW", "JALR"):
                if len(ops) == 2:
                    rd = parse_register(ops[0])
                    imm, rs1 = _parse_mem_operand(ops[1], labels)
                    word = encode_instruction(mnem, rd=rd, rs1=rs1, imm=imm)
                elif len(ops) == 3:
                    word = encode_instruction(
                        mnem,
                        rd=parse_register(ops[0]),
                        rs1=parse_register(ops[1]),
                        imm=_parse_int(ops[2], labels),
                    )
                else:
                    raise ValueError(f"{mnem} expects rd, imm(rs1) or rd, rs1, imm")
            elif mnem == "SW":
                if len(ops) == 2:
                    rs2 = parse_register(ops[0])
                    imm, rs1 = _parse_mem_operand(ops[1], labels)
                    word = encode_instruction("SW", rs2=rs2, rs1=rs1, imm=imm)
                elif len(ops) == 3:
                    word = encode_instruction(
                        "SW",
                        rs2=parse_register(ops[0]),
                        rs1=parse_register(ops[1]),
                        imm=_parse_int(ops[2], labels),
                    )
                else:
                    raise ValueError("SW expects rs2, imm(rs1)")
            elif mnem in ("BEQ", "BNE", "BLT", "BGT"):
                if len(ops) != 3:
                    raise ValueError(f"{mnem} expects rs1, rs2, label/offset")
                rs1 = parse_register(ops[0])
                rs2 = parse_register(ops[1])
                target_tok = ops[2]
                if target_tok in labels:
                    offset = labels[target_tok] - (item.addr + 1)
                else:
                    offset = _parse_int(target_tok)
                if mnem == "BGT":
                    word = encode_instruction("BLT", rs1=rs2, rs2=rs1, imm=offset)
                else:
                    word = encode_instruction(mnem, rs1=rs1, rs2=rs2, imm=offset)
            elif mnem == "LUI":
                if len(ops) != 2:
                    raise ValueError("LUI expects rd, imm9")
                word = encode_instruction("LUI", rd=parse_register(ops[0]), imm=_parse_int(ops[1], labels))
            elif mnem in ("J", "JAL"):
                if len(ops) != 1:
                    raise ValueError(f"{mnem} expects target label/addr")
                word = encode_instruction(mnem, addr=_parse_int(ops[0], labels))
            else:
                raise ValueError(f"Unknown instruction '{mnem}'")
        except ValueError as exc:
            raise ValueError(f"Line {item.line_no} ({item.source_line}): {exc}") from exc

        imem[item.addr] = word
        max_pc = max(max_pc, item.addr + 1)
        entries.append(
            SourceEntry(
                addr=item.addr,
                word=word,
                asm=disassemble(word),
                line_no=item.line_no,
                source_line=item.source_line,
            )
        )

    return AssemblyResult(imem=imem, dmem=dmem, labels=labels, entries=entries, program_size=max_pc)
