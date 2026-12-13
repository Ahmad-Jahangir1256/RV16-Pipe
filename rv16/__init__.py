"""RV16-Pipe core toolchain package."""

from .isa import (
    OPCODES,
    R_FUNCS,
    REG_ALIASES,
    InstructionInfo,
    decode_instruction,
    disassemble,
    encode_instruction,
    parse_register,
    s16,
    sext,
)
from .assembler import AssemblyResult, assemble
from .simulator import (
    PipelineConfig,
    SimResult,
    MultiCycleSim,
    PipelinedSim,
    SingleCycleSim,
    run_all_configs,
)

__all__ = [
    "OPCODES",
    "R_FUNCS",
    "REG_ALIASES",
    "InstructionInfo",
    "decode_instruction",
    "disassemble",
    "encode_instruction",
    "parse_register",
    "s16",
    "sext",
    "AssemblyResult",
    "assemble",
    "PipelineConfig",
    "SimResult",
    "SingleCycleSim",
    "MultiCycleSim",
    "PipelinedSim",
    "run_all_configs",
]
