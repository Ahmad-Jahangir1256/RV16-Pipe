"""RV16 Instruction Set Architecture definitions, encoding, and decoding."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

OUT_PORT_ADDR = 0xFFF
STACK_TOP_ADDR = 0xFFE
MEM_SIZE = 4096

OPCODES: Dict[str, int] = {
    "RTYPE": 0x0,
    "MUL": 0x1,
    "ADDI": 0x2,
    "ANDI": 0x3,
    "ORI": 0x4,
    "SLTI": 0x5,
    "LW": 0x6,
    "SW": 0x7,
    "BEQ": 0x8,
    "BNE": 0x9,
    "JALR": 0xA,
    "LUI": 0xB,
    "BLT": 0xC,
    "JAL": 0xD,
    "J": 0xE,
    "HALT": 0xF,
}

OPCODE_NAMES: Dict[int, str] = {v: k for k, v in OPCODES.items()}

R_FUNCS: Dict[str, int] = {
    "ADD": 0,
    "SUB": 1,
    "AND": 2,
    "OR": 3,
    "XOR": 4,
    "SLT": 5,
    "SLL": 6,
    "SRL": 7,
}

R_FUNC_NAMES: Dict[int, str] = {v: k for k, v in R_FUNCS.items()}

REG_ALIASES: Dict[str, int] = {
    "x0": 0,
    "zero": 0,
    "x1": 1,
    "a0": 1,
    "x2": 2,
    "a1": 2,
    "x3": 3,
    "t0": 3,
    "x4": 4,
    "t1": 4,
    "x5": 5,
    "s0": 5,
    "x6": 6,
    "sp": 6,
    "x7": 7,
    "ra": 7,
}

REG_NAMES = ["x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"]


def s16(val: int) -> int:
    """Interpret low 16 bits as signed Python integer."""
    val &= 0xFFFF
    return val - 0x10000 if (val & 0x8000) else val


def sext(val: int, bits: int) -> int:
    """Sign-extend an integer of `bits` width to Python signed int."""
    mask = (1 << bits) - 1
    val &= mask
    sign_bit = 1 << (bits - 1)
    return val - (1 << bits) if (val & sign_bit) else val


def parse_register(token: str) -> int:
    """Parse a register name (x0..x7 or ABI alias) into index 0..7."""
    key = token.strip().lower()
    if key not in REG_ALIASES:
        raise ValueError(f"Unknown register '{token}'")
    return REG_ALIASES[key]


@dataclass(frozen=True)
class InstructionInfo:
    """Decoded fields and control metadata of a 16-bit RV16 instruction."""

    raw: int
    op: int
    mnemonic: str
    fmt: str  # R, I, S, B, U, J
    rd: int
    rs1: int
    rs2: int
    func: int
    imm: int
    addr: int
    reads_rs1: bool
    reads_rs2: bool
    reg_write: bool
    mem_read: bool
    mem_write: bool
    is_branch: bool
    is_jump: bool
    is_jalr: bool
    is_mul: bool
    is_lui: bool
    is_halt: bool


def encode_instruction(
    mnemonic: str,
    rd: int = 0,
    rs1: int = 0,
    rs2: int = 0,
    imm: int = 0,
    addr: int = 0,
) -> int:
    """Encode an RV16 instruction into a 16-bit integer."""
    mnem = mnemonic.upper()

    for name, idx in (("rd", rd), ("rs1", rs1), ("rs2", rs2)):
        if not (0 <= idx <= 7):
            raise ValueError(f"{name}={idx} out of 3-bit range 0..7")

    if mnem in R_FUNCS:
        return (
            (OPCODES["RTYPE"] << 12)
            | (rd << 9)
            | (rs1 << 6)
            | (rs2 << 3)
            | R_FUNCS[mnem]
        )

    if mnem == "MUL":
        return (OPCODES["MUL"] << 12) | (rd << 9) | (rs1 << 6) | (rs2 << 3) | 0

    if mnem in ("ADDI", "ANDI", "ORI", "SLTI", "LW", "JALR"):
        if not (-32 <= imm <= 31):
            raise ValueError(f"{mnem} immediate {imm} out of signed 6-bit range [-32, 31]")
        return (OPCODES[mnem] << 12) | (rd << 9) | (rs1 << 6) | (imm & 0x3F)

    if mnem in ("SW", "BEQ", "BNE", "BLT"):
        if not (-32 <= imm <= 31):
            raise ValueError(f"{mnem} offset {imm} out of signed 6-bit range [-32, 31]")
        return (OPCODES[mnem] << 12) | (rs2 << 9) | (rs1 << 6) | (imm & 0x3F)

    if mnem == "LUI":
        if not (0 <= imm <= 511):
            raise ValueError(f"LUI immediate {imm} out of 9-bit range [0, 511]")
        return (OPCODES["LUI"] << 12) | (rd << 9) | (imm & 0x1FF)

    if mnem in ("JAL", "J"):
        if not (0 <= addr <= 0xFFF):
            raise ValueError(f"{mnem} target 0x{addr:x} out of 12-bit range [0, 0xFFF]")
        return (OPCODES[mnem] << 12) | (addr & 0xFFF)

    if mnem == "HALT":
        return OPCODES["HALT"] << 12

    raise ValueError(f"Unknown instruction mnemonic '{mnemonic}'")


def decode_instruction(word: int) -> InstructionInfo:
    """Decode a 16-bit instruction word into fields and control flags."""
    word &= 0xFFFF
    op = (word >> 12) & 0xF
    f11_9 = (word >> 9) & 0x7
    f8_6 = (word >> 6) & 0x7
    f5_3 = (word >> 3) & 0x7
    func = word & 0x7
    imm6 = sext(word & 0x3F, 6)
    imm9 = word & 0x1FF
    addr12 = word & 0xFFF

    if op == OPCODES["RTYPE"]:
        mnem = R_FUNC_NAMES[func]
        return InstructionInfo(
            raw=word, op=op, mnemonic=mnem, fmt="R",
            rd=f11_9, rs1=f8_6, rs2=f5_3, func=func, imm=0, addr=0,
            reads_rs1=True, reads_rs2=True, reg_write=True,
            mem_read=False, mem_write=False,
            is_branch=False, is_jump=False, is_jalr=False,
            is_mul=False, is_lui=False, is_halt=False,
        )

    if op == OPCODES["MUL"]:
        return InstructionInfo(
            raw=word, op=op, mnemonic="MUL", fmt="R",
            rd=f11_9, rs1=f8_6, rs2=f5_3, func=func, imm=0, addr=0,
            reads_rs1=True, reads_rs2=True, reg_write=True,
            mem_read=False, mem_write=False,
            is_branch=False, is_jump=False, is_jalr=False,
            is_mul=True, is_lui=False, is_halt=False,
        )

    if op in (OPCODES["ADDI"], OPCODES["ANDI"], OPCODES["ORI"], OPCODES["SLTI"], OPCODES["LW"], OPCODES["JALR"]):
        mnem = OPCODE_NAMES[op]
        return InstructionInfo(
            raw=word, op=op, mnemonic=mnem, fmt="I",
            rd=f11_9, rs1=f8_6, rs2=0, func=0, imm=imm6, addr=0,
            reads_rs1=True, reads_rs2=False, reg_write=True,
            mem_read=(op == OPCODES["LW"]), mem_write=False,
            is_branch=False, is_jump=False, is_jalr=(op == OPCODES["JALR"]),
            is_mul=False, is_lui=False, is_halt=False,
        )

    if op == OPCODES["SW"]:
        return InstructionInfo(
            raw=word, op=op, mnemonic="SW", fmt="S",
            rd=0, rs1=f8_6, rs2=f11_9, func=0, imm=imm6, addr=0,
            reads_rs1=True, reads_rs2=True, reg_write=False,
            mem_read=False, mem_write=True,
            is_branch=False, is_jump=False, is_jalr=False,
            is_mul=False, is_lui=False, is_halt=False,
        )

    if op in (OPCODES["BEQ"], OPCODES["BNE"], OPCODES["BLT"]):
        mnem = OPCODE_NAMES[op]
        return InstructionInfo(
            raw=word, op=op, mnemonic=mnem, fmt="B",
            rd=0, rs1=f8_6, rs2=f11_9, func=0, imm=imm6, addr=0,
            reads_rs1=True, reads_rs2=True, reg_write=False,
            mem_read=False, mem_write=False,
            is_branch=True, is_jump=False, is_jalr=False,
            is_mul=False, is_lui=False, is_halt=False,
        )

    if op == OPCODES["LUI"]:
        return InstructionInfo(
            raw=word, op=op, mnemonic="LUI", fmt="U",
            rd=f11_9, rs1=0, rs2=0, func=0, imm=imm9, addr=0,
            reads_rs1=False, reads_rs2=False, reg_write=True,
            mem_read=False, mem_write=False,
            is_branch=False, is_jump=False, is_jalr=False,
            is_mul=False, is_lui=True, is_halt=False,
        )

    if op == OPCODES["JAL"]:
        return InstructionInfo(
            raw=word, op=op, mnemonic="JAL", fmt="J",
            rd=7, rs1=0, rs2=0, func=0, imm=0, addr=addr12,
            reads_rs1=False, reads_rs2=False, reg_write=True,
            mem_read=False, mem_write=False,
            is_branch=False, is_jump=True, is_jalr=False,
            is_mul=False, is_lui=False, is_halt=False,
        )

    if op == OPCODES["J"]:
        return InstructionInfo(
            raw=word, op=op, mnemonic="J", fmt="J",
            rd=0, rs1=0, rs2=0, func=0, imm=0, addr=addr12,
            reads_rs1=False, reads_rs2=False, reg_write=False,
            mem_read=False, mem_write=False,
            is_branch=False, is_jump=True, is_jalr=False,
            is_mul=False, is_lui=False, is_halt=False,
        )

    # HALT (0xF)
    return InstructionInfo(
        raw=word, op=op, mnemonic="HALT", fmt="J",
        rd=0, rs1=0, rs2=0, func=0, imm=0, addr=addr12,
        reads_rs1=False, reads_rs2=False, reg_write=False,
        mem_read=False, mem_write=False,
        is_branch=False, is_jump=False, is_jalr=False,
        is_mul=False, is_lui=False, is_halt=True,
    )


def disassemble(word: int) -> str:
    """Return a human-readable RV16 assembly string for a 16-bit word."""
    word &= 0xFFFF
    if word == 0:
        return "NOP"
    info = decode_instruction(word)
    if info.fmt == "R":
        return f"{info.mnemonic} x{info.rd}, x{info.rs1}, x{info.rs2}"
    if info.mnemonic in ("LW", "JALR"):
        return f"{info.mnemonic} x{info.rd}, {info.imm}(x{info.rs1})"
    if info.mnemonic == "SW":
        return f"SW x{info.rs2}, {info.imm}(x{info.rs1})"
    if info.fmt == "I":
        return f"{info.mnemonic} x{info.rd}, x{info.rs1}, {info.imm}"
    if info.fmt == "B":
        return f"{info.mnemonic} x{info.rs1}, x{info.rs2}, {info.imm}"
    if info.mnemonic == "LUI":
        return f"LUI x{info.rd}, 0x{info.imm:03X}"
    if info.mnemonic in ("JAL", "J"):
        return f"{info.mnemonic} 0x{info.addr:03X}"
    return "HALT"
