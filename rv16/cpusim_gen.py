"""Generator for the RV16 CPU Sim multi-cycle microprogrammed reference machine (.cpu XML)."""

from __future__ import annotations

import os
from xml.sax.saxutils import escape


def build_cpusim_xml(out_path: str) -> None:
    """Generate a CPU Sim 4.x XML machine specification mirroring the RV16 ISA."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<Machine name="RV16-MultiCycle">',
        "  <!-- 1. Architectural & Microarchitectural Registers -->",
        '  <Register name="PC" width="12" initialValue="0" readOnly="false" id="reg.PC"/>',
        '  <Register name="IR" width="16" initialValue="0" readOnly="false" id="reg.IR"/>',
        '  <Register name="MAR" width="12" initialValue="0" readOnly="false" id="reg.MAR"/>',
        '  <Register name="MDR" width="16" initialValue="0" readOnly="false" id="reg.MDR"/>',
        '  <Register name="A" width="16" initialValue="0" readOnly="false" id="reg.A"/>',
        '  <Register name="B" width="16" initialValue="0" readOnly="false" id="reg.B"/>',
        '  <Register name="ALUOut" width="16" initialValue="0" readOnly="false" id="reg.ALUOut"/>',
        '  <Register name="OutPort" width="16" initialValue="0" readOnly="false" id="reg.OutPort"/>',
        '  <Register name="Halt" width="1" initialValue="0" readOnly="false" id="reg.Halt"/>',
        '  <Register name="R0" width="16" initialValue="0" readOnly="true" id="reg.R0"/>',
    ]
    for i in range(1, 8):
        lines.append(
            f'  <Register name="R{i}" width="16" initialValue="0" readOnly="false" id="reg.R{i}"/>'
        )
    lines.extend([
        '  <RegisterArray name="GPR" length="8" width="16" id="arr.GPR">',
        *[f'    <Register name="GPR[{i}]" width="16" initialValue="0" readOnly="{"true" if i == 0 else "false"}" id="arr.GPR.{i}"/>' for i in range(8)],
        "  </RegisterArray>",
        "",
        "  <!-- 2. Harvard Memories (4K x 16 Instruction ROM & Data RAM) -->",
        '  <RAM name="IMEM" length="4096" cellSize="16" id="ram.IMEM"/>',
        '  <RAM name="DMEM" length="4096" cellSize="16" id="ram.DMEM"/>',
        "",
        "  <!-- 3. Condition Bits -->",
        '  <ConditionBit name="halt-bit" bit="0" register="reg.Halt" halt="true" id="cond.Halt"/>',
        "",
        "  <!-- 4. Microinstructions (Fetch -> Decode -> Execute / Memory / Writeback) -->",
        f'  <TransferRtoR name="{escape("MAR<-PC")}" source="reg.PC" srcStartBit="0" dest="reg.MAR" destStartBit="0" numBits="12" id="mi.MAR_PC"/>',
        f'  <MemoryAccess name="{escape("MDR<-IMEM[MAR]")}" direction="read" memory="ram.IMEM" data="reg.MDR" address="reg.MAR" id="mi.READ_IMEM"/>',
        f'  <TransferRtoR name="{escape("IR<-MDR")}" source="reg.MDR" srcStartBit="0" dest="reg.IR" destStartBit="0" numBits="16" id="mi.IR_MDR"/>',
        f'  <Increment name="{escape("PC<-PC+1")}" register="reg.PC" delta="1" id="mi.INC_PC"/>',
        '  <Decode name="Decode-IR" ir="reg.IR" id="mi.DECODE"/>',
        f'  <TransferRtoR name="{escape("MAR<-ALUOut")}" source="reg.ALUOut" srcStartBit="0" dest="reg.MAR" destStartBit="0" numBits="12" id="mi.MAR_ALU"/>',
        f'  <MemoryAccess name="{escape("MDR<-DMEM[MAR]")}" direction="read" memory="ram.DMEM" data="reg.MDR" address="reg.MAR" id="mi.READ_DMEM"/>',
        f'  <MemoryAccess name="{escape("DMEM[MAR]<-B")}" direction="write" memory="ram.DMEM" data="reg.B" address="reg.MAR" id="mi.WRITE_DMEM"/>',
        f'  <Arithmetic name="{escape("ALUOut<-A+B")}" type="ADD" source1="reg.A" source2="reg.B" dest="reg.ALUOut" id="mi.ADD"/>',
        f'  <Arithmetic name="{escape("ALUOut<-A-B")}" type="SUBTRACT" source1="reg.A" source2="reg.B" dest="reg.ALUOut" id="mi.SUB"/>',
        f'  <Arithmetic name="{escape("ALUOut<-A*B")}" type="MULTIPLY" source1="reg.A" source2="reg.B" dest="reg.ALUOut" id="mi.MUL"/>',
        f'  <Logical name="{escape("ALUOut<-A&B")}" type="AND" source1="reg.A" source2="reg.B" dest="reg.ALUOut" id="mi.AND"/>',
        f'  <Logical name="{escape("ALUOut<-A|B")}" type="OR" source1="reg.A" source2="reg.B" dest="reg.ALUOut" id="mi.OR"/>',
        f'  <Logical name="{escape("ALUOut<-A^B")}" type="XOR" source1="reg.A" source2="reg.B" dest="reg.ALUOut" id="mi.XOR"/>',
        f'  <Shift name="{escape("ALUOut<-A<<B")}" type="logical" direction="left" source="reg.A" distance="reg.B" dest="reg.ALUOut" id="mi.SLL"/>',
        f'  <Shift name="{escape("ALUOut<-A>>B")}" type="logical" direction="right" source="reg.A" distance="reg.B" dest="reg.ALUOut" id="mi.SRL"/>',
        '  <SetCondBit name="Set-Halt" bit="cond.Halt" value="1" id="mi.SET_HALT"/>',
        '  <End name="End" id="mi.END"/>',
        "",
        "  <!-- 5. Instruction Fields -->",
        '  <Field name="op" type="required" numBits="4" relativity="absolute" signed="false" defaultValue="0" id="fld.op"/>',
        '  <Field name="rd" type="required" numBits="3" relativity="absolute" signed="false" defaultValue="0" id="fld.rd"/>',
        '  <Field name="rs1" type="required" numBits="3" relativity="absolute" signed="false" defaultValue="0" id="fld.rs1"/>',
        '  <Field name="rs2" type="required" numBits="3" relativity="absolute" signed="false" defaultValue="0" id="fld.rs2"/>',
        '  <Field name="func" type="required" numBits="3" relativity="absolute" signed="false" defaultValue="0" id="fld.func"/>',
        '  <Field name="imm6" type="required" numBits="6" relativity="absolute" signed="true" defaultValue="0" id="fld.imm6"/>',
        '  <Field name="imm9" type="required" numBits="9" relativity="absolute" signed="false" defaultValue="0" id="fld.imm9"/>',
        '  <Field name="addr12" type="required" numBits="12" relativity="absolute" signed="false" defaultValue="0" id="fld.addr12"/>',
        "",
        "  <!-- 6. Fetch Sequence (4 micro-cycles + Decode -> ~4.7 to 6.0 CPI baseline) -->",
        '  <FetchSequence>',
        '    <Microinstruction microRef="mi.MAR_PC"/>',
        '    <Microinstruction microRef="mi.READ_IMEM"/>',
        '    <Microinstruction microRef="mi.IR_MDR"/>',
        '    <Microinstruction microRef="mi.INC_PC"/>',
        '    <Microinstruction microRef="mi.DECODE"/>',
        '  </FetchSequence>',
        "",
        "  <!-- 7. Machine Instructions (All 16 RV16 Opcodes) -->",
    ])

    inst_specs = [
        ("ADD", 0x0, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.ADD", "mi.END"]),
        ("SUB", 0x0, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.SUB", "mi.END"]),
        ("AND", 0x0, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.AND", "mi.END"]),
        ("OR", 0x0, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.OR", "mi.END"]),
        ("XOR", 0x0, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.XOR", "mi.END"]),
        ("SLT", 0x0, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.SUB", "mi.END"]),
        ("SLL", 0x0, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.SLL", "mi.END"]),
        ("SRL", 0x0, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.SRL", "mi.END"]),
        ("MUL", 0x1, ["fld.op", "fld.rd", "fld.rs1", "fld.rs2", "fld.func"], ["mi.MUL", "mi.END"]),
        ("ADDI", 0x2, ["fld.op", "fld.rd", "fld.rs1", "fld.imm6"], ["mi.ADD", "mi.END"]),
        ("ANDI", 0x3, ["fld.op", "fld.rd", "fld.rs1", "fld.imm6"], ["mi.AND", "mi.END"]),
        ("ORI", 0x4, ["fld.op", "fld.rd", "fld.rs1", "fld.imm6"], ["mi.OR", "mi.END"]),
        ("SLTI", 0x5, ["fld.op", "fld.rd", "fld.rs1", "fld.imm6"], ["mi.SUB", "mi.END"]),
        ("LW", 0x6, ["fld.op", "fld.rd", "fld.rs1", "fld.imm6"], ["mi.ADD", "mi.MAR_ALU", "mi.READ_DMEM", "mi.END"]),
        ("SW", 0x7, ["fld.op", "fld.rs2", "fld.rs1", "fld.imm6"], ["mi.ADD", "mi.MAR_ALU", "mi.WRITE_DMEM", "mi.END"]),
        ("BEQ", 0x8, ["fld.op", "fld.rs2", "fld.rs1", "fld.imm6"], ["mi.SUB", "mi.END"]),
        ("BNE", 0x9, ["fld.op", "fld.rs2", "fld.rs1", "fld.imm6"], ["mi.SUB", "mi.END"]),
        ("JALR", 0xA, ["fld.op", "fld.rd", "fld.rs1", "fld.imm6"], ["mi.ADD", "mi.END"]),
        ("LUI", 0xB, ["fld.op", "fld.rd", "fld.imm9"], ["mi.END"]),
        ("BLT", 0xC, ["fld.op", "fld.rs2", "fld.rs1", "fld.imm6"], ["mi.SUB", "mi.END"]),
        ("JAL", 0xD, ["fld.op", "fld.addr12"], ["mi.END"]),
        ("J", 0xE, ["fld.op", "fld.addr12"], ["mi.END"]),
        ("HALT", 0xF, ["fld.op", "fld.addr12"], ["mi.SET_HALT", "mi.END"]),
    ]
    for name, opcode, flds, mis in inst_specs:
        lines.append(f'  <MachineInstruction name="{escape(name)}" opcode="{opcode}" instructionFormat="{" ".join(flds)}">')
        for m in mis:
            lines.append(f'    <Microinstruction microRef="{m}"/>')
        lines.append("  </MachineInstruction>")
    lines.append("</Machine>")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
