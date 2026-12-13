"""Programmatic Logisim-evolution v5.0.0 (.circ) generator for RV16 Single-Cycle and 5-Stage Pipelined CPUs."""

from __future__ import annotations

import os
from typing import Dict, List, Optional, Tuple


class CircuitDoc:
    """Helper to build clean, collision-free Logisim-evolution v5.0.0 XML schematics."""

    def __init__(self, name: str, custom_appear: Optional[Tuple[int, int, List[Tuple[str, str, str, int, int, int, int]]]] = None):
        self.name = name
        self.comps: List[str] = []
        self.wires: List[str] = []
        self._comp_locs: Dict[Tuple[int, int], str] = {}
        self.appear_xml: str = ""
        if custom_appear is not None:
            w, h, ports = custom_appear
            lines = [
                "    <appear>",
                f'      <rect fill="#f1f5f9" height="{h}" stroke="#1e293b" stroke-width="2" width="{w}" x="50" y="50"/>',
                f'      <text font-family="SansSerif" font-size="11" font-weight="bold" text-anchor="middle" x="{50 + w // 2}" y="{50 + h // 2 + 4}">{name}</text>',
            ]
            anchor_x, anchor_y = 50 + w, 50 + (h // 2 // 10) * 10
            for direction, label, pin_loc, px, py, lx, ly in ports:
                lines.append(f'      <circ-port dir="{direction}" pin="{pin_loc}" x="{px}" y="{py}"/>')
                lines.append(f'      <text font-family="SansSerif" font-size="8" text-anchor="{"start" if direction == "in" else "end"}" x="{lx}" y="{ly}">{label}</text>')
            lines.append(f'      <circ-anchor facing="east" x="{anchor_x}" y="{anchor_y}"/>')
            lines.append("    </appear>")
            self.appear_xml = "\n".join(lines)

    def wire(self, x1: int, y1: int, x2: int, y2: int) -> None:
        if (x1, y1) != (x2, y2):
            if x1 == x2 or y1 == y2:
                self.wires.append(f'    <wire from="({x1},{y1})" to="({x2},{y2})"/>')
            else:
                self.wires.append(f'    <wire from="({x1},{y1})" to="({x2},{y1})"/>')
                self.wires.append(f'    <wire from="({x2},{y1})" to="({x2},{y2})"/>')

    def comp(self, lib: str, loc: Tuple[int, int], name: str, attrs: Optional[List[Tuple[str, str]]] = None, body_attrs: Optional[Dict[str, str]] = None) -> None:
        if loc in self._comp_locs:
            raise ValueError(f"[{self.name}] Component overlap at {loc}: {self._comp_locs[loc]} vs {name}")
        self._comp_locs[loc] = name
        lines = [f'    <comp lib="{lib}" loc="({loc[0]},{loc[1]})" name="{name}">']
        for k, v in (attrs or []):
            lines.append(f'      <a name="{k}" val="{v}"/>')
        for k, v in (body_attrs or {}).items():
            lines.append(f'      <a name="{k}">{v}</a>')
        lines.append("    </comp>")
        self.comps.append("\n".join(lines))

    def const_tunnel(self, x: int, y: int, val: int, width: int, label: str) -> None:
        self.const(x, y, val, width=width, facing="east")
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, label, width=width, facing="west")

    def tunnel(self, x: int, y: int, label: str, width: int = 1, facing: str = "west") -> None:
        attrs = [("facing", facing), ("label", label)]
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("0", (x, y), "Tunnel", attrs)

    def const(self, x: int, y: int, val: int, width: int = 1, facing: str = "east") -> None:
        attrs = [("facing", facing), ("value", f"0x{val:x}")]
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("0", (x, y), "Constant", attrs)

    def pin_in(self, x: int, y: int, label: str, width: int = 1, tunnel_name: Optional[str] = None) -> None:
        attrs = [("appearance", "NewPins"), ("label", label)]
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("0", (x, y), "Pin", attrs)
        if tunnel_name:
            self.wire(x, y, x + 20, y)
            self.tunnel(x + 20, y, tunnel_name, width=width, facing="west")

    def pin_out(self, x: int, y: int, label: str, width: int = 1, tunnel_name: Optional[str] = None) -> None:
        attrs = [("appearance", "NewPins"), ("facing", "west"), ("label", label), ("type", "output")]
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("0", (x, y), "Pin", attrs)
        if tunnel_name:
            self.tunnel(x - 20, y, tunnel_name, width=width, facing="east")
            self.wire(x - 20, y, x, y)

    def reg(
        self,
        x: int,
        y: int,
        width: int,
        d_tun: str,
        q_tun: str,
        clk_tun: str = "CLK",
        en_tun: Optional[str] = None,
        clr_tun: Optional[str] = None,
        trigger: str = "rising",
        label: Optional[str] = None,
    ) -> None:
        attrs = []
        if label:
            attrs.append(("label", label))
        if trigger != "rising":
            attrs.append(("trigger", trigger))
        attrs.append(("width", str(width)))
        self.comp("4", (x, y), "Register", attrs)
        # D=(x, y+30), en=(x, y+50), clk=(x, y+70), clr=(x+30, y+90), Q=(x+60, y+30)
        self.tunnel(x - 20, y + 30, d_tun, width=width, facing="east")
        self.wire(x - 20, y + 30, x, y + 30)
        if en_tun:
            self.tunnel(x - 20, y + 50, en_tun, width=1, facing="east")
            self.wire(x - 20, y + 50, x, y + 50)
        self.tunnel(x - 20, y + 70, clk_tun, width=1, facing="east")
        self.wire(x - 20, y + 70, x, y + 70)
        if clr_tun:
            self.tunnel(x + 30, y + 110, clr_tun, width=1, facing="north")
            self.wire(x + 30, y + 110, x + 30, y + 90)
        self.wire(x + 60, y + 30, x + 80, y + 30)
        self.tunnel(x + 80, y + 30, q_tun, width=width, facing="west")

    def mux2(self, x: int, y: int, width: int, in0_tun: str, in1_tun: str, sel_tun: str, out_tun: str) -> None:
        attrs = [("enable", "false")]
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("2", (x, y), "Multiplexer", attrs)
        self.tunnel(x - 50, y - 10, in0_tun, width=width, facing="east")
        self.wire(x - 50, y - 10, x - 30, y - 10)
        self.tunnel(x - 50, y + 10, in1_tun, width=width, facing="east")
        self.wire(x - 50, y + 10, x - 30, y + 10)
        self.tunnel(x - 20, y + 40, sel_tun, width=1, facing="north")
        self.wire(x - 20, y + 40, x - 20, y + 20)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=width, facing="west")

    def mux_n(self, x: int, y: int, sel_bits: int, width: int, in_tuns: List[str], sel_tun: str, out_tun: str) -> None:
        n = 1 << sel_bits
        assert len(in_tuns) == n
        attrs = [("enable", "false"), ("select", str(sel_bits))]
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("2", (x, y), "Multiplexer", attrs)
        top_y = y - (n // 2) * 10
        for i, tun in enumerate(in_tuns):
            iy = top_y + i * 10
            self.tunnel(x - 60, iy, tun, width=width, facing="east")
            self.wire(x - 60, iy, x - 40, iy)
        sel_y = top_y + n * 10
        self.tunnel(x - 20, sel_y + 20, sel_tun, width=sel_bits, facing="north")
        self.wire(x - 20, sel_y + 20, x - 20, sel_y)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=width, facing="west")

    def cmp_eq_const(self, x: int, y: int, width: int, in_tun: str, val: int, out_tun: str) -> None:
        self.tunnel(x - 60, y - 10, in_tun, width=width, facing="east")
        self.wire(x - 60, y - 10, x - 40, y - 10)
        self.const(x - 60, y + 10, val, width=width, facing="east")
        self.wire(x - 60, y + 10, x - 40, y + 10)
        attrs = [("width", str(width))] if width != 1 else []
        self.comp("3", (x, y), "Comparator", attrs)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=1, facing="west")

    def cmp_full(self, x: int, y: int, width: int, a_tun: str, b_tun: str, eq_tun: Optional[str] = None, lt_tun: Optional[str] = None, gt_tun: Optional[str] = None, mode: str = "twosComplement") -> None:
        self.tunnel(x - 60, y - 10, a_tun, width=width, facing="east")
        self.wire(x - 60, y - 10, x - 40, y - 10)
        self.tunnel(x - 60, y + 10, b_tun, width=width, facing="east")
        self.wire(x - 60, y + 10, x - 40, y + 10)
        attrs = []
        if mode != "twosComplement":
            attrs.append(("mode", mode))
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("3", (x, y), "Comparator", attrs)
        if gt_tun:
            self.wire(x, y - 10, x + 20, y - 10)
            self.tunnel(x + 20, y - 10, gt_tun, width=1, facing="west")
        if eq_tun:
            self.wire(x, y, x + 40, y)
            self.tunnel(x + 40, y, eq_tun, width=1, facing="west")
        if lt_tun:
            self.wire(x, y + 10, x + 20, y + 10)
            self.tunnel(x + 20, y + 10, lt_tun, width=1, facing="west")

    def gate2(self, x: int, y: int, kind: str, in0_tun: str, in1_tun: str, out_tun: str, width: int = 1) -> None:
        # size=30, inputs=2 -> in0=(x-30, y-10), in1=(x-30, y+10), out=(x, y)
        attrs = [("size", "30")]
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("1", (x, y), kind, attrs)
        self.tunnel(x - 50, y - 10, in0_tun, width=width, facing="east")
        self.wire(x - 50, y - 10, x - 30, y - 10)
        self.tunnel(x - 50, y + 10, in1_tun, width=width, facing="east")
        self.wire(x - 50, y + 10, x - 30, y + 10)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=width, facing="west")

    def gate_n(self, x: int, y: int, kind: str, in_tuns: List[str], out_tun: str, width: int = 1) -> None:
        if len(in_tuns) == 1:
            self.tunnel(x - 20, y, in_tuns[0], width=width, facing="east")
            self.wire(x - 20, y, x + 20, y)
            self.tunnel(x + 20, y, out_tun, width=width, facing="west")
            return
        if len(in_tuns) == 2:
            self.gate2(x, y, kind, in_tuns[0], in_tuns[1], out_tun, width=width)
            return
        # Binary tree of 2-input gates to avoid multi-input spacing subtleties
        cur = list(in_tuns)
        lvl = 0
        while len(cur) > 1:
            nxt = []
            for idx in range(0, len(cur), 2):
                if idx + 1 == len(cur):
                    nxt.append(cur[idx])
                else:
                    tmp = f"_{out_tun}_t{lvl}_{idx}"
                    self.gate2(x + lvl * 140, y + (idx // 2) * 50, kind, cur[idx], cur[idx + 1], tmp, width=width)
                    nxt.append(tmp)
            cur = nxt
            lvl += 1
        # Alias final tmp to out_tun
        self.tunnel(x + lvl * 140 - 40, y, cur[0], width=width, facing="east")
        self.wire(x + lvl * 140 - 40, y, x + lvl * 140, y)
        self.tunnel(x + lvl * 140, y, out_tun, width=width, facing="west")

    def not_gate(self, x: int, y: int, in_tun: str, out_tun: str, width: int = 1) -> None:
        # Default NOT Gate size=20 -> in=(x-20, y), out=(x, y)
        attrs = [] if width == 1 else [("width", str(width))]
        self.comp("1", (x, y), "NOT Gate", attrs)
        self.tunnel(x - 40, y, in_tun, width=width, facing="east")
        self.wire(x - 40, y, x - 20, y)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=width, facing="west")

    def adder(self, x: int, y: int, width: int, a_tun: str, b_tun: str, out_tun: str) -> None:
        attrs = [("width", str(width))] if width != 1 else []
        self.comp("3", (x, y), "Adder", attrs)
        self.tunnel(x - 60, y - 10, a_tun, width=width, facing="east")
        self.wire(x - 60, y - 10, x - 40, y - 10)
        self.tunnel(x - 60, y + 10, b_tun, width=width, facing="east")
        self.wire(x - 60, y + 10, x - 40, y + 10)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=width, facing="west")

    def subtractor(self, x: int, y: int, width: int, a_tun: str, b_tun: str, out_tun: str) -> None:
        attrs = [("width", str(width))] if width != 1 else []
        self.comp("3", (x, y), "Subtractor", attrs)
        self.tunnel(x - 60, y - 10, a_tun, width=width, facing="east")
        self.wire(x - 60, y - 10, x - 40, y - 10)
        self.tunnel(x - 60, y + 10, b_tun, width=width, facing="east")
        self.wire(x - 60, y + 10, x - 40, y + 10)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=width, facing="west")

    def multiplier(self, x: int, y: int, width: int, a_tun: str, b_tun: str, out_tun: str) -> None:
        attrs = [("width", str(width))] if width != 1 else []
        self.comp("3", (x, y), "Multiplier", attrs)
        self.tunnel(x - 60, y - 10, a_tun, width=width, facing="east")
        self.wire(x - 60, y - 10, x - 40, y - 10)
        self.tunnel(x - 60, y + 10, b_tun, width=width, facing="east")
        self.wire(x - 60, y + 10, x - 40, y + 10)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=width, facing="west")

    def shifter(self, x: int, y: int, width: int, shift_type: str, data_tun: str, dist_tun: str, out_tun: str) -> None:
        attrs = [("shift", shift_type)]
        if width != 1:
            attrs.append(("width", str(width)))
        self.comp("3", (x, y), "Shifter", attrs)
        self.tunnel(x - 60, y - 10, data_tun, width=width, facing="east")
        self.wire(x - 60, y - 10, x - 40, y - 10)
        self.tunnel(x - 60, y + 10, dist_tun, width=4, facing="east")
        self.wire(x - 60, y + 10, x - 40, y + 10)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=width, facing="west")

    def bit_ext(self, x: int, y: int, in_w: int, out_w: int, ext_type: str, in_tun: str, out_tun: str) -> None:
        attrs = [("in_width", str(in_w)), ("out_width", str(out_w))]
        if ext_type != "sign":
            attrs.append(("type", ext_type))
        self.comp("0", (x, y), "Bit Extender", attrs)
        self.tunnel(x - 60, y, in_tun, width=in_w, facing="east")
        self.wire(x - 60, y, x - 40, y)
        self.wire(x, y, x + 20, y)
        self.tunnel(x + 20, y, out_tun, width=out_w, facing="west")

    def splitter_split(self, x: int, y: int, total_w: int, in_tun: str, slices: List[Tuple[int, int, str]]) -> None:
        """Split `in_tun` (total_w bits) into slices `[(lo, hi, out_tun), ...]`."""
        attrs = [("appear", "right"), ("facing", "east"), ("fanout", str(len(slices))), ("incoming", str(total_w))]
        for idx, (lo, hi, _) in enumerate(slices):
            for b in range(lo, hi + 1):
                attrs.append((f"bit{b}", str(idx)))
        self.comp("0", (x, y), "Splitter", attrs)
        self.tunnel(x - 20, y, in_tun, width=total_w, facing="east")
        self.wire(x - 20, y, x, y)
        for idx, (lo, hi, out_tun) in enumerate(slices):
            sy = y + (idx + 1) * 10
            self.wire(x + 20, sy, x + 40, sy)
            self.tunnel(x + 40, sy, out_tun, width=(hi - lo + 1), facing="west")

    def splitter_join(self, x: int, y: int, total_w: int, out_tun: str, slices: List[Tuple[int, int, str]]) -> None:
        """Combine slices `[(lo, hi, in_tun), ...]` into `out_tun` (total_w bits)."""
        attrs = [("appear", "right"), ("facing", "east"), ("fanout", str(len(slices))), ("incoming", str(total_w))]
        for idx, (lo, hi, _) in enumerate(slices):
            for b in range(lo, hi + 1):
                attrs.append((f"bit{b}", str(idx)))
        self.comp("0", (x, y), "Splitter", attrs)
        self.tunnel(x - 20, y, out_tun, width=total_w, facing="east")
        self.wire(x - 20, y, x, y)
        for idx, (lo, hi, in_tun) in enumerate(slices):
            sy = y + (idx + 1) * 10
            self.wire(x + 20, sy, x + 40, sy)
            self.tunnel(x + 40, sy, in_tun, width=(hi - lo + 1), facing="west")

    def render(self) -> str:
        lines = [f'  <circuit name="{self.name}">', f'    <a name="circuit" val="{self.name}"/>']
        if self.appear_xml:
            lines.append(self.appear_xml)
        lines.extend(self.comps)
        lines.extend(self.wires)
        lines.append("  </circuit>")
        return "\n".join(lines)


def _wrap_project(circuits: List[CircuitDoc], main_name: str = "main") -> str:
    header = f'''<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<project source="5.0.0" version="1.0">
  This file is intended to be loaded by Logisim-evolution v5.0.0(https://github.com/logisim-evolution/).
  <lib desc="#Wiring" name="0"/>
  <lib desc="#Gates" name="1"/>
  <lib desc="#Plexers" name="2"/>
  <lib desc="#Arithmetic" name="3"/>
  <lib desc="#Memory" name="4"/>
  <lib desc="#I/O" name="5"/>
  <lib desc="#Base" name="8"/>
  <main name="{main_name}"/>
  <options>
    <a name="gateUndefined" val="ignore"/>
    <a name="simlimit" val="1000"/>
    <a name="simrand" val="0"/>
  </options>
  <mappings/>
  <toolbar/>'''
    body = "\n".join(c.render() for c in circuits)
    return header + "\n" + body + "\n</project>\n"


# ---------------------------------------------------------------------------
# Reusable RV16 Hardware Subcircuits
# ---------------------------------------------------------------------------

def _build_alu16() -> CircuitDoc:
    # Inputs: A(16), B(16), ALUOp(3)
    # Outputs: Result(16), Zero(1), Lt(1)
    ports = [
        ("in", "A", "100,100", 50, 70, 56, 73),
        ("in", "B", "100,150", 50, 90, 56, 93),
        ("in", "ALUOp", "100,200", 50, 110, 56, 113),
        ("out", "Result", "600,100", 170, 70, 164, 73),
        ("out", "Zero", "600,150", 170, 90, 164, 93),
        ("out", "Lt", "600,200", 170, 110, 164, 113),
    ]
    c = CircuitDoc("ALU16", (120, 80, ports))
    c.pin_in(100, 100, "A", 16, "A")
    c.pin_in(100, 150, "B", 16, "B")
    c.pin_in(100, 200, "ALUOp", 3, "ALUOp")

    # Extract B[3:0] for shift distance
    c.splitter_split(120, 260, 16, "B", [(0, 3, "ShAmt"), (4, 15, "_Bhi")])

    # 0: ADD, 1: SUB, 2: AND, 3: OR, 4: XOR, 5: SLT, 6: SLL, 7: SRL
    c.adder(300, 100, 16, "A", "B", "op0")
    c.subtractor(300, 170, 16, "A", "B", "op1")
    c.gate2(300, 240, "AND Gate", "A", "B", "op2", width=16)
    c.gate2(300, 310, "OR Gate", "A", "B", "op3", width=16)
    c.gate2(300, 380, "XOR Gate", "A", "B", "op4", width=16)
    c.cmp_full(300, 460, 16, "A", "B", eq_tun="Zero", lt_tun="Lt")
    c.bit_ext(440, 470, 1, 16, "zero", "Lt", "op5")
    c.shifter(300, 540, 16, "ll", "A", "ShAmt", "op6")
    c.shifter(300, 610, 16, "lr", "A", "ShAmt", "op7")

    c.mux_n(520, 200, 3, 16, [f"op{i}" for i in range(8)], "ALUOp", "Result")

    c.pin_out(600, 100, "Result", 16, "Result")
    c.pin_out(600, 150, "Zero", 1, "Zero")
    c.pin_out(600, 200, "Lt", 1, "Lt")
    return c


def _build_decoder16() -> CircuitDoc:
    # Input: Instr(16)
    # Outputs: Rd(3), Rs1(3), Rs2(3), ALUOp(3), Imm6Ext(16), Imm9Lui(16), Addr12(12),
    #          RegWrite(1), MemRead(1), MemWrite(1), ALUSrc(1), IsBranch(1), BrType(2),
    #          IsJump(1), IsJAL(1), IsJALR(1), IsLUI(1), IsMUL(1), IsHALT(1), ReadsRs1(1), ReadsRs2(1)
    in_ports = [("in", "Instr", "100,100", 50, 170, 56, 173)]
    out_defs = [
        ("Rd", 3), ("Rs1", 3), ("Rs2", 3), ("ALUOp", 3),
        ("Imm6Ext", 16), ("Imm9Lui", 16), ("Addr12", 12),
        ("RegWrite", 1), ("MemRead", 1), ("MemWrite", 1), ("ALUSrc", 1),
        ("IsBranch", 1), ("BrType", 2), ("IsJump", 1), ("IsJAL", 1),
        ("IsJALR", 1), ("IsLUI", 1), ("IsMUL", 1), ("IsHALT", 1),
        ("ReadsRs1", 1), ("ReadsRs2", 1),
    ]
    h = 20 + len(out_defs) * 10 + 10
    ports = list(in_ports)
    for idx, (nm, _) in enumerate(out_defs):
        py = 60 + idx * 10
        ports.append(("out", nm, f"1400,{100 + idx * 40}", 210, py, 204, py + 3))
    c = CircuitDoc("Decoder16", (160, h, ports))
    c.pin_in(100, 100, "Instr", 16, "Instr")

    # Split instruction fields
    c.splitter_split(120, 180, 16, "Instr", [
        (0, 2, "func"), (3, 5, "f5_3"), (6, 8, "f8_6"), (9, 11, "f11_9"), (12, 15, "op"),
    ])
    c.splitter_split(120, 270, 16, "Instr", [(0, 5, "imm6"), (6, 15, "_hi10")])
    c.splitter_split(120, 330, 16, "Instr", [(0, 8, "imm9"), (9, 15, "_hi7")])
    c.splitter_split(120, 390, 16, "Instr", [(0, 11, "Addr12"), (12, 15, "_hi4")])

    c.bit_ext(280, 270, 6, 16, "sign", "imm6", "Imm6Ext")
    c.const_tunnel(240, 360, 0, 7, "zero7")
    c.splitter_join(320, 330, 16, "Imm9Lui", [(0, 6, "zero7"), (7, 15, "imm9")])

    # Decode op == 0..15
    for opv in range(16):
        c.cmp_eq_const(480, 100 + opv * 50, 4, "op", opv, f"op{opv}")

    # Semantic aliases (spaced vertically so multi-level trees never collide!)
    # op0=R, op1=MUL, op2=ADDI, op3=ANDI, op4=ORI, op5=SLTI, op6=LW, op7=SW,
    # op8=BEQ, op9=BNE, op10=JALR, op11=LUI, op12=BLT, op13=JAL, op14=J, op15=HALT
    c.gate_n(700, 100, "OR Gate", ["op0", "op1", "op2", "op3", "op4", "op5", "op6", "op10", "op11", "op13"], "RegWrite")
    c.gate_n(700, 360, "OR Gate", ["op8", "op9", "op12"], "IsBranch")
    c.gate_n(700, 480, "OR Gate", ["op13", "op14"], "IsJump")
    c.gate_n(700, 560, "OR Gate", ["op2", "op3", "op4", "op5", "op6", "op7"], "ALUSrc")
    c.gate_n(700, 740, "OR Gate", ["op7", "op8", "op9", "op12"], "Use11_9_Rs2")
    c.gate_n(700, 860, "OR Gate", ["op0", "op1", "op2", "op3", "op4", "op5", "op6", "op7", "op8", "op9", "op10", "op12"], "ReadsRs1")
    c.gate_n(700, 1180, "OR Gate", ["op0", "op1", "op7", "op8", "op9", "op12"], "ReadsRs2")

    # Pass-through flags
    for src_t, dst_t, ry in [
        ("op6", "MemRead", 1380), ("op7", "MemWrite", 1410), ("op13", "IsJAL", 1440),
        ("op10", "IsJALR", 1470), ("op11", "IsLUI", 1500), ("op1", "IsMUL", 1530),
        ("op15", "IsHALT", 1560), ("f8_6", "Rs1", 1590),
    ]:
        w = 3 if dst_t == "Rs1" else 1
        c.tunnel(700, ry, src_t, width=w, facing="east")
        c.wire(700, ry, 740, ry)
        c.tunnel(740, ry, dst_t, width=w, facing="west")

    # Rd = IsJAL ? 7 : f11_9
    c.const_tunnel(620, 1650, 7, 3, "const_7_3b")
    c.mux2(740, 1650, 3, "f11_9", "const_7_3b", "IsJAL", "Rd")

    # Rs2 = Use11_9_Rs2 ? f11_9 : f5_3
    c.mux2(740, 1730, 3, "f5_3", "f11_9", "Use11_9_Rs2", "Rs2")

    # BrType: op9(BNE)->1, op12(BLT)->2, else 0
    c.splitter_join(740, 1810, 2, "BrType", [(0, 0, "op9"), (1, 1, "op12")])

    # ALUOp[2:0]: R-type uses func; ANDI=2, ORI=3, SLTI=5, else ADD(0)
    c.const_tunnel(600, 1880, 0, 3, "c0_3")
    c.const_tunnel(600, 1910, 2, 3, "c2_3")
    c.const_tunnel(600, 1940, 3, 3, "c3_3")
    c.const_tunnel(600, 1970, 5, 3, "c5_3")
    c.mux2(740, 1900, 3, "c0_3", "c2_3", "op3", "alu_a")
    c.mux2(740, 1960, 3, "alu_a", "c3_3", "op4", "alu_b")
    c.mux2(740, 2020, 3, "alu_b", "c5_3", "op5", "alu_c")
    c.mux2(740, 2080, 3, "alu_c", "func", "op0", "ALUOp")

    for idx, (nm, w) in enumerate(out_defs):
        c.pin_out(1400, 100 + idx * 40, nm, w, nm)
    return c


def _build_regfile(trigger: str = "rising", name: str = "RegFile8x16") -> CircuitDoc:
    in_defs = [("Rs1Addr", 3), ("Rs2Addr", 3), ("RdAddr", 3), ("WrData", 16), ("RegWrite", 1), ("Clk", 1), ("Clr", 1)]
    out_defs = [("RD1", 16), ("RD2", 16)] + [(f"R{i}", 16) for i in range(1, 8)]
    h = 20 + max(len(in_defs), len(out_defs)) * 10 + 10
    ports = []
    for idx, (nm, _) in enumerate(in_defs):
        py = 60 + idx * 10
        ports.append(("in", nm, f"100,{100 + idx * 50}", 50, py, 56, py + 3))
    for idx, (nm, _) in enumerate(out_defs):
        py = 60 + idx * 10
        ports.append(("out", nm, f"800,{100 + idx * 50}", 170, py, 164, py + 3))
    c = CircuitDoc(name, (120, h, ports))

    for idx, (nm, w) in enumerate(in_defs):
        c.pin_in(100, 100 + idx * 50, nm, w, nm)

    c.const_tunnel(200, 80, 0, 16, "R0")

    for r in range(1, 8):
        ry = 140 + (r - 1) * 140
        c.cmp_eq_const(260, ry, 3, "RdAddr", r, f"sel_{r}")
        c.gate2(380, ry, "AND Gate", "RegWrite", f"sel_{r}", f"we_{r}")
        c.reg(480, ry - 30, 16, "WrData", f"R{r}", clk_tun="Clk", en_tun=f"we_{r}", clr_tun="Clr", trigger=trigger, label=f"x{r}")

    c.mux_n(700, 200, 3, 16, [f"R{i}" for i in range(8)], "Rs1Addr", "RD1")
    c.mux_n(700, 420, 3, 16, [f"R{i}" for i in range(8)], "Rs2Addr", "RD2")

    for idx, (nm, w) in enumerate(out_defs):
        c.pin_out(800, 100 + idx * 50, nm, w, nm)
    return c


def _place_subcircuit(
    c: CircuitDoc,
    sub: CircuitDoc,
    x: int,
    y: int,
    port_tunnels: Dict[str, Tuple[str, int]],
) -> None:
    """Place a custom-appearance subcircuit at (x, y) and connect every port to a Tunnel."""
    # Parse anchor and ports from sub.appear_xml
    import re
    am = re.search(r'<circ-anchor[^>]*x="(\d+)" y="(\d+)"', sub.appear_xml)
    ax, ay = int(am.group(1)), int(am.group(2))
    c.comp("", (x, y), sub.name)
    for m in re.finditer(r'<circ-port dir="(in|out)" pin="[^"]+" x="(\d+)" y="(\d+)"/>\s*<text[^>]*>([^<]+)</text>', sub.appear_xml):
        direction, px, py, label = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        wx = x + (px - ax)
        wy = y + (py - ay)
        if label in port_tunnels:
            tun, w = port_tunnels[label]
            if direction == "in":
                c.tunnel(wx - 20, wy, tun, width=w, facing="east")
                c.wire(wx - 20, wy, wx, wy)
            else:
                c.wire(wx, wy, wx + 20, wy)
                c.tunnel(wx + 20, wy, tun, width=w, facing="west")


# ---------------------------------------------------------------------------
# Single-Cycle CPU Generator
# ---------------------------------------------------------------------------

def build_single_cycle_circ(out_path: str) -> None:
    alu = _build_alu16()
    dec = _build_decoder16()
    rf = _build_regfile(trigger="rising", name="RegFile8x16")
    main = CircuitDoc("main")

    # Clock & Clear
    main.comp("0", (100, 60), "Clock", [("label", "CLK")])
    main.wire(100, 60, 120, 60)
    main.tunnel(120, 60, "CLK", width=1, facing="west")
    main.const_tunnel(100, 100, 0, 1, "CLR")

    # Constants
    main.const_tunnel(100, 140, 1, 12, "c1_12")
    main.const_tunnel(100, 170, 1, 16, "c1_16")
    main.const_tunnel(100, 200, 1, 1, "ONE")
    main.const_tunnel(100, 230, 0xFFF, 12, "MMIO_ADDR")

    # PC Register (12-bit)
    main.not_gate(200, 120, "Halted", "NotHalted")
    main.reg(240, 200, 12, "NextPC", "PC", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR", label="PC")
    main.adder(420, 220, 12, "PC", "c1_12", "PC_plus1")
    main.bit_ext(540, 220, 12, 16, "zero", "PC_plus1", "PC_plus1_16")

    # Instruction ROM (IMEM)
    main.comp("4", (200, 380), "ROM", [
        ("addrWidth", "12"), ("dataWidth", "16"), ("label", "IMEM"),
    ], body_attrs={"contents": "addr/data: 12 16\n0\n"})
    main.tunnel(180, 390, "PC", 12, "east"); main.wire(180, 390, 200, 390)
    main.wire(440, 440, 460, 440); main.tunnel(460, 440, "Instr", 16, "west")

    # Decoder16
    _place_subcircuit(main, dec, 760, 420, {
        "Instr": ("Instr", 16), "Rd": ("Rd", 3), "Rs1": ("Rs1", 3), "Rs2": ("Rs2", 3),
        "ALUOp": ("ALUOp", 3), "Imm6Ext": ("Imm6Ext", 16), "Imm9Lui": ("Imm9Lui", 16),
        "Addr12": ("Addr12", 12), "RegWrite": ("RegWrite", 1), "MemRead": ("MemRead", 1),
        "MemWrite": ("MemWrite", 1), "ALUSrc": ("ALUSrc", 1), "IsBranch": ("IsBranch", 1),
        "BrType": ("BrType", 2), "IsJump": ("IsJump", 1), "IsJAL": ("IsJAL", 1),
        "IsJALR": ("IsJALR", 1), "IsLUI": ("IsLUI", 1), "IsMUL": ("IsMUL", 1),
        "IsHALT": ("IsHALT", 1),
    })

    # RegFile
    main.gate2(240, 620, "AND Gate", "RegWrite", "NotHalted", "RF_WE")
    _place_subcircuit(main, rf, 420, 620, {
        "Rs1Addr": ("Rs1", 3), "Rs2Addr": ("Rs2", 3), "RdAddr": ("Rd", 3),
        "WrData": ("WBData", 16), "RegWrite": ("RF_WE", 1), "Clk": ("CLK", 1), "Clr": ("CLR", 1),
        "RD1": ("RD1", 16), "RD2": ("RD2", 16),
        **{f"R{i}": (f"x{i}", 16) for i in range(1, 8)},
    })

    # ALU + MUL
    main.mux2(240, 820, 16, "RD2", "Imm6Ext", "ALUSrc", "ALU_B")
    _place_subcircuit(main, alu, 480, 820, {
        "A": ("RD1", 16), "B": ("ALU_B", 16), "ALUOp": ("ALUOp", 3),
        "Result": ("ALURes", 16), "Zero": ("ALUZero", 1), "Lt": ("ALULt", 1),
    })
    main.multiplier(480, 960, 16, "RD1", "RD2", "MULRes")

    # Data RAM + MMIO 0xFFF
    main.splitter_split(620, 820, 16, "ALURes", [(0, 11, "MemAddr12"), (12, 15, "_alu_hi")])
    main.cmp_full(620, 900, 12, "MemAddr12", "MMIO_ADDR", eq_tun="IsMMIO")
    main.not_gate(740, 900, "IsMMIO", "NotMMIO")
    main.gate_n(820, 880, "AND Gate", ["MemWrite", "NotMMIO", "NotHalted"], "RAM_WE")
    main.gate_n(820, 1000, "AND Gate", ["MemWrite", "IsMMIO", "NotHalted"], "MMIO_WE")

    main.comp("4", (1180, 820), "RAM", [
        ("addrWidth", "12"), ("asyncread", "true"), ("dataWidth", "16"), ("enables", "line"), ("label", "DMEM"),
    ])
    main.tunnel(1160, 830, "MemAddr12", 12, "east"); main.wire(1160, 830, 1180, 830)
    main.tunnel(1160, 870, "RAM_WE", 1, "east"); main.wire(1160, 870, 1180, 870)
    main.tunnel(1160, 890, "CLK", 1, "east"); main.wire(1160, 890, 1180, 890)
    main.tunnel(1160, 910, "RD2", 16, "east"); main.wire(1160, 910, 1180, 910)
    main.wire(1420, 910, 1440, 910); main.tunnel(1440, 910, "RAM_Out", 16, "west")

    main.reg(1180, 990, 16, "RD2", "OutPort", clk_tun="CLK", en_tun="MMIO_WE", clr_tun="CLR", label="OutPort")
    main.mux2(1540, 920, 16, "RAM_Out", "OutPort", "IsMMIO", "MemDataOut")

    # WB Mux: MemRead -> MemDataOut; IsLUI -> Imm9Lui; IsMUL -> MULRes; IsJAL|IsJALR -> PC_plus1_16; else ALURes
    main.gate2(1180, 1140, "OR Gate", "IsJAL", "IsJALR", "IsLink")
    main.mux2(1320, 1140, 16, "ALURes", "PC_plus1_16", "IsLink", "wb0")
    main.mux2(1320, 1200, 16, "wb0", "MULRes", "IsMUL", "wb1")
    main.mux2(1320, 1260, 16, "wb1", "Imm9Lui", "IsLUI", "wb2")
    main.mux2(1320, 1320, 16, "wb2", "MemDataOut", "MemRead", "WBData")

    # Branch & Jump target resolution
    main.not_gate(620, 1080, "ALUZero", "ALUNe")
    main.mux_n(740, 1100, 2, 1, ["ALUZero", "ALUNe", "ALULt", "ALULt"], "BrType", "BrCond")
    main.gate2(840, 1100, "AND Gate", "IsBranch", "BrCond", "BrTaken")
    main.splitter_split(620, 1180, 16, "Imm6Ext", [(0, 11, "Imm6_12"), (12, 15, "_imm_hi")])
    main.adder(740, 1200, 12, "PC_plus1", "Imm6_12", "BrTarget")
    main.adder(740, 1260, 12, "RD1_12", "Imm6_12", "JalrTarget")
    main.splitter_split(620, 1260, 16, "RD1", [(0, 11, "RD1_12"), (12, 15, "_hi2")])

    main.mux2(880, 1200, 12, "PC_plus1", "BrTarget", "BrTaken", "npc0")
    main.mux2(880, 1260, 12, "npc0", "Addr12", "IsJump", "npc1")
    main.mux2(880, 1320, 12, "npc1", "JalrTarget", "IsJALR", "NextPC")

    # Halted Flip-Flop & Cycle Counter
    main.gate2(240, 1140, "AND Gate", "IsHALT", "NotHalted", "HaltTrig")
    main.reg(360, 1110, 1, "ONE", "Halted", clk_tun="CLK", en_tun="HaltTrig", clr_tun="CLR", label="Halted")
    main.adder(240, 1280, 16, "Cycles", "c1_16", "NextCycles")
    main.reg(360, 1260, 16, "NextCycles", "Cycles", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR", label="Cycles")

    # Output Pins for --tty verification (ordered cleanly)
    out_pins = [
        ("PC", 12), ("Cycles", 16), ("OutPort", 16),
        ("x1", 16), ("x2", 16), ("x3", 16), ("x4", 16), ("x5", 16), ("x6", 16), ("x7", 16),
    ]
    for idx, (nm, w) in enumerate(out_pins):
        main.pin_out(1720, 100 + idx * 50, nm, w, nm)
    main.pin_out(1720, 700, "halt", 1, "Halted")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_wrap_project([alu, dec, rf, main], main_name="main"))


# ---------------------------------------------------------------------------
# 5-Stage Pipelined CPU Generator (with Forwarding, Load-Use, 0/1/2-bit Predictor + BTB,
# Multi-Cycle 16-cycle MUL, and 16-line L1 Direct-Mapped Cache + 4-cycle Slow RAM)
# ---------------------------------------------------------------------------

def _build_multicycle_mul() -> CircuitDoc:
    # Iterative 16-cycle shift-and-add multiplier:
    # Inputs: Start(1), MemBusy(1), MulSlowEn(1), A(16), B(16), Clk(1), Clr(1)
    # Outputs: ExBusy(1), Product(16)
    in_defs = [("Start", 1), ("MemBusy", 1), ("MulSlowEn", 1), ("A", 16), ("B", 16), ("Clk", 1), ("Clr", 1)]
    out_defs = [("ExBusy", 1), ("Product", 16)]
    ports = [
        ("in", nm, f"100,{100 + idx * 40}", 50, 60 + idx * 10, 56, 63 + idx * 10)
        for idx, (nm, _) in enumerate(in_defs)
    ] + [
        ("out", nm, f"1200,{100 + idx * 50}", 170, 60 + idx * 10, 164, 63 + idx * 10)
        for idx, (nm, _) in enumerate(out_defs)
    ]
    c = CircuitDoc("MultiCycleMul16", (120, 100, ports))
    for idx, (nm, w) in enumerate(in_defs):
        c.pin_in(100, 100 + idx * 40, nm, w, nm)

    c.const_tunnel(200, 60, 0, 5, "c0_5")
    c.const_tunnel(200, 90, 1, 5, "c1_5")
    c.const_tunnel(200, 120, 15, 5, "c15_5")
    c.const_tunnel(200, 150, 1, 4, "c1_4")
    c.const_tunnel(200, 180, 0, 16, "c0_16")

    c.not_gate(260, 240, "MemBusy", "NotMemBusy")
    c.cmp_eq_const(260, 300, 5, "Cnt", 0, "CntZero")
    c.cmp_eq_const(260, 350, 5, "Cnt", 15, "Cnt15")
    c.not_gate(380, 350, "Cnt15", "NotCnt15")

    # ExBusy = Start & MulSlowEn & NotCnt15
    c.gate_n(480, 340, "AND Gate", ["Start", "MulSlowEn", "NotCnt15"], "ExBusy")
    # Update registers when Start & MulSlowEn & NotMemBusy
    c.gate_n(480, 410, "AND Gate", ["Start", "MulSlowEn", "NotMemBusy"], "StepEn")

    # NextCnt: if Cnt15 -> 0, elif CntZero -> 1, else Cnt + 1
    c.adder(480, 480, 5, "Cnt", "c1_5", "CntPlus1")
    c.mux2(580, 480, 5, "CntPlus1", "c1_5", "CntZero", "nc0")
    c.mux2(680, 480, 5, "nc0", "c0_5", "Cnt15", "NextCnt")
    c.reg(780, 450, 5, "NextCnt", "Cnt", clk_tun="Clk", en_tun="StepEn", clr_tun="Clr", label="MulCnt")

    # On CntZero, initialize from A and B; else from ShiftA, ShiftB, Acc
    c.mux2(300, 560, 16, "ShiftA", "A", "CntZero", "CurA")
    c.mux2(300, 620, 16, "ShiftB", "B", "CntZero", "CurB")
    c.mux2(300, 680, 16, "Acc", "c0_16", "CntZero", "CurAcc")

    c.splitter_split(420, 620, 16, "CurB", [(0, 0, "CurB0"), (1, 15, "_hi")])
    c.adder(520, 680, 16, "CurAcc", "CurA", "AccAdded")
    c.mux2(640, 680, 16, "CurAcc", "AccAdded", "CurB0", "NextAcc")
    c.shifter(520, 760, 16, "ll", "CurA", "c1_4", "NextShiftA")
    c.shifter(520, 820, 16, "lr", "CurB", "c1_4", "NextShiftB")

    c.reg(780, 580, 16, "NextShiftA", "ShiftA", clk_tun="Clk", en_tun="StepEn", clr_tun="Clr", label="MulA")
    c.reg(780, 740, 16, "NextShiftB", "ShiftB", clk_tun="Clk", en_tun="StepEn", clr_tun="Clr", label="MulB")
    c.reg(780, 900, 16, "NextAcc", "Acc", clk_tun="Clk", en_tun="StepEn", clr_tun="Clr", label="MulAcc")

    # Comb product when MulSlowEn == 0
    c.multiplier(960, 740, 16, "A", "B", "CombProd")
    c.mux2(1080, 740, 16, "CombProd", "NextAcc", "MulSlowEn", "Product")

    c.pin_out(1200, 100, "ExBusy", 1, "ExBusy")
    c.pin_out(1200, 150, "Product", 16, "Product")
    return c


def _build_branch_predictor() -> CircuitDoc:
    # 8-entry Branch Predictor (Mode 0=StaticNT, 1=1-Bit, 2=2-Bit initialized to 01 WN) + 8-entry BTB
    in_defs = [
        ("BPMode", 2), ("BTBEn", 1), ("IF_PC", 12), ("EX_PC", 12),
        ("EX_Update", 1), ("EX_Taken", 1), ("EX_Target", 12), ("Clk", 1), ("Clr", 1),
    ]
    out_defs = [("PredTaken", 1), ("BTBHit", 1), ("BTBTarget", 12)]
    ports = [
        ("in", nm, f"100,{100 + idx * 40}", 50, 60 + idx * 10, 56, 63 + idx * 10)
        for idx, (nm, _) in enumerate(in_defs)
    ] + [
        ("out", nm, f"1600,{100 + idx * 40}", 190, 60 + idx * 10, 184, 63 + idx * 10)
        for idx, (nm, _) in enumerate(out_defs)
    ]
    c = CircuitDoc("BranchPred8x2", (140, 120, ports))
    for idx, (nm, w) in enumerate(in_defs):
        c.pin_in(100, 100 + idx * 40, nm, w, nm)

    c.splitter_split(220, 160, 12, "IF_PC", [(0, 2, "IF_Idx"), (3, 11, "IF_Tag")])
    c.splitter_split(220, 220, 12, "EX_PC", [(0, 2, "EX_Idx"), (3, 11, "EX_Tag")])

    c.const_tunnel(200, 280, 1, 1, "ONE")
    c.const_tunnel(200, 310, 0, 2, "SN")
    c.const_tunnel(200, 340, 1, 2, "WN")
    c.const_tunnel(200, 370, 2, 2, "WT")
    c.const_tunnel(200, 400, 3, 2, "ST")
    c.cmp_eq_const(240, 450, 2, "BPMode", 1, "Mode1")
    c.cmp_eq_const(240, 490, 2, "BPMode", 2, "Mode2")
    c.gate2(360, 470, "AND Gate", "EX_Update", "EX_Taken", "BTB_Upd")

    for i in range(8):
        ey = 580 + i * 440
        c.cmp_eq_const(240, ey, 3, "EX_Idx", i, f"ex_hit_{i}")
        c.gate2(360, ey, "AND Gate", "EX_Update", f"ex_hit_{i}", f"upd_{i}")

        # Init flag -> defaults 2-bit entry to WN (01) and 1-bit entry to 0
        c.reg(460, ey - 30, 1, "ONE", f"init_{i}", clk_tun="Clk", en_tun=f"upd_{i}", clr_tun="Clr")
        c.mux2(580, ey, 2, "WN", f"raw2_{i}", f"init_{i}", f"eff2_{i}")

        # 2-bit next state lookup: [0->(0,1), 1->(0,2), 2->(1,3), 3->(2,3)]
        c.mux_n(700, ey - 30, 2, 2, ["SN", "SN", "WN", "WT"], f"eff2_{i}", f"dec_{i}")
        c.mux_n(700, ey + 40, 2, 2, ["WN", "WT", "ST", "ST"], f"eff2_{i}", f"inc_{i}")
        c.mux2(800, ey, 2, f"dec_{i}", f"inc_{i}", "EX_Taken", f"next2_{i}")
        c.reg(900, ey - 30, 2, f"next2_{i}", f"raw2_{i}", clk_tun="Clk", en_tun=f"upd_{i}", clr_tun="Clr")
        c.splitter_split(640, ey + 110, 2, f"eff2_{i}", [(0, 0, f"_b0_{i}"), (1, 1, f"msb2_{i}")])

        # 1-bit entry
        c.reg(900, ey + 130, 1, "EX_Taken", f"bit1_{i}", clk_tun="Clk", en_tun=f"upd_{i}", clr_tun="Clr")

        # BTB entry: Valid(1), Tag(9), Target(12)
        c.gate2(360, ey + 180, "AND Gate", "BTB_Upd", f"ex_hit_{i}", f"btb_we_{i}")
        c.reg(1060, ey - 30, 1, "ONE", f"btb_v_{i}", clk_tun="Clk", en_tun=f"btb_we_{i}", clr_tun="Clr")
        c.reg(1060, ey + 120, 9, "EX_Tag", f"btb_tag_{i}", clk_tun="Clk", en_tun=f"btb_we_{i}", clr_tun="Clr")
        c.reg(1060, ey + 270, 12, "EX_Target", f"btb_tgt_{i}", clk_tun="Clk", en_tun=f"btb_we_{i}", clr_tun="Clr")

    # Read muxes indexed by IF_Idx
    c.mux_n(1240, 180, 3, 1, [f"bit1_{i}" for i in range(8)], "IF_Idx", "Pred1")
    c.mux_n(1240, 300, 3, 1, [f"msb2_{i}" for i in range(8)], "IF_Idx", "Pred2")
    c.const_tunnel(1160, 420, 0, 1, "ZERO")
    c.mux2(1340, 220, 1, "ZERO", "Pred1", "Mode1", "p_m1")
    c.mux2(1420, 260, 1, "p_m1", "Pred2", "Mode2", "PredTaken")

    c.mux_n(1240, 480, 3, 1, [f"btb_v_{i}" for i in range(8)], "IF_Idx", "if_btb_v")
    c.mux_n(1240, 620, 3, 9, [f"btb_tag_{i}" for i in range(8)], "IF_Idx", "if_btb_tag")
    c.mux_n(1240, 780, 3, 12, [f"btb_tgt_{i}" for i in range(8)], "IF_Idx", "BTBTarget")
    c.cmp_full(1360, 620, 9, "if_btb_tag", "IF_Tag", eq_tun="TagMatch")
    c.gate_n(1440, 560, "AND Gate", ["BTBEn", "if_btb_v", "TagMatch"], "BTBHit")

    c.pin_out(1600, 100, "PredTaken", 1, "PredTaken")
    c.pin_out(1600, 140, "BTBHit", 1, "BTBHit")
    c.pin_out(1600, 180, "BTBTarget", 12, "BTBTarget")
    return c


def _build_l1_cache() -> CircuitDoc:
    # 16-line direct-mapped write-through L1 Data Cache + 4-cycle slow RAM + MMIO 0xFFF bypass
    # Inputs: CacheEn(1), Addr(12), WriteData(16), MemRead(1), MemWrite(1), RAM_Dout(16), OutPort(16), Clk(1), Clr(1)
    # Outputs: MemBusy(1), RAM_WE(1), MMIO_WE(1), MemDataOut(16), CacheHitPulse(1), CacheMissPulse(1)
    in_defs = [
        ("CacheEn", 1), ("Addr", 12), ("WriteData", 16), ("MemRead", 1), ("MemWrite", 1),
        ("RAM_Dout", 16), ("OutPort", 16), ("Clk", 1), ("Clr", 1),
    ]
    out_defs = [("MemBusy", 1), ("RAM_WE", 1), ("MMIO_WE", 1), ("MemDataOut", 16), ("HitPulse", 1), ("MissPulse", 1)]
    ports = [
        ("in", nm, f"100,{100 + idx * 40}", 50, 60 + idx * 10, 56, 63 + idx * 10)
        for idx, (nm, _) in enumerate(in_defs)
    ] + [
        ("out", nm, f"2200,{100 + idx * 40}", 190, 60 + idx * 10, 184, 63 + idx * 10)
        for idx, (nm, _) in enumerate(out_defs)
    ]
    c = CircuitDoc("L1DataCache16", (140, 120, ports))
    for idx, (nm, w) in enumerate(in_defs):
        c.pin_in(100, 100 + idx * 40, nm, w, nm)

    c.const_tunnel(200, 60, 0xFFF, 12, "MMIO_A")
    c.const_tunnel(200, 90, 1, 1, "ONE")
    c.const_tunnel(200, 120, 0, 2, "c0_2")
    c.const_tunnel(200, 150, 1, 2, "c1_2")

    c.splitter_split(220, 200, 12, "Addr", [(0, 3, "Idx"), (4, 11, "Tag")])
    c.cmp_full(240, 280, 12, "Addr", "MMIO_A", eq_tun="IsMMIO")
    c.not_gate(360, 280, "IsMMIO", "NotMMIO")

    # 16 cache lines: Valid(1), Tag(8), Data(16)
    for i in range(16):
        ly = 420 + i * 440
        c.cmp_eq_const(240, ly, 4, "Idx", i, f"line_sel_{i}")
        c.gate2(360, ly, "AND Gate", f"line_sel_{i}", "FillEn", f"fill_{i}")
        c.gate2(360, ly + 60, "AND Gate", f"line_sel_{i}", "WtUpdEn", f"wt_{i}")
        c.gate2(480, ly + 30, "OR Gate", f"fill_{i}", f"wt_{i}", f"data_we_{i}")
        c.mux2(580, ly + 30, 16, "RAM_Dout", "WriteData", f"wt_{i}", f"din_{i}")

        c.reg(700, ly - 30, 1, "ONE", f"v_{i}", clk_tun="Clk", en_tun=f"fill_{i}", clr_tun="Clr")
        c.reg(700, ly + 120, 8, "Tag", f"t_{i}", clk_tun="Clk", en_tun=f"fill_{i}", clr_tun="Clr")
        c.reg(700, ly + 270, 16, f"din_{i}", f"d_{i}", clk_tun="Clk", en_tun=f"data_we_{i}", clr_tun="Clr")

    # Read selected line
    c.mux_n(940, 200, 4, 1, [f"v_{i}" for i in range(16)], "Idx", "LineV")
    c.mux_n(940, 420, 4, 8, [f"t_{i}" for i in range(16)], "Idx", "LineT")
    c.mux_n(940, 680, 4, 16, [f"d_{i}" for i in range(16)], "Idx", "LineD")

    c.cmp_full(1060, 420, 8, "LineT", "Tag", eq_tun="TagEq")
    c.gate2(1180, 380, "AND Gate", "LineV", "TagEq", "LineHit")
    c.not_gate(1280, 380, "LineHit", "LineMiss")

    # NeedWait = CacheEn & NotMMIO & ((MemRead & LineMiss) | MemWrite)
    c.gate2(1180, 480, "AND Gate", "MemRead", "LineMiss", "IsReadMiss")
    c.gate2(1280, 520, "OR Gate", "IsReadMiss", "MemWrite", "SlowMemOp")
    c.gate_n(1380, 480, "AND Gate", ["CacheEn", "NotMMIO", "SlowMemOp"], "NeedWait")

    # 2-bit WaitCnt: 0 -> 1 -> 2 -> 3 (WaitCnt < 3 => MemBusy = NeedWait & NotWait3)
    c.cmp_eq_const(1180, 620, 2, "WaitCnt", 3, "Wait3")
    c.cmp_eq_const(1180, 670, 2, "WaitCnt", 0, "Wait0")
    c.not_gate(1280, 620, "Wait3", "NotWait3")
    c.gate2(1380, 620, "AND Gate", "NeedWait", "NotWait3", "MemBusy")

    c.adder(1180, 740, 2, "WaitCnt", "c1_2", "WaitNext1")
    c.mux2(1280, 740, 2, "WaitNext1", "c0_2", "Wait3", "WaitNext")
    c.reg(1400, 710, 2, "WaitNext", "WaitCnt", clk_tun="Clk", en_tun="NeedWait", clr_tun="Clr", label="WaitCnt")

    # Fill / Write Enables on final cycle (or immediate if CacheEn == 0)
    c.not_gate(1180, 840, "MemBusy", "NotMemBusy")
    c.gate_n(1280, 840, "AND Gate", ["CacheEn", "NotMMIO", "MemRead", "LineMiss", "Wait3"], "FillEn")
    c.gate_n(1280, 1020, "AND Gate", ["CacheEn", "NotMMIO", "MemWrite", "LineHit", "Wait3"], "WtUpdEn")

    # RAM_WE = MemWrite & NotMMIO & (~CacheEn | Wait3)
    c.not_gate(1180, 1200, "CacheEn", "NotCacheEn")
    c.gate2(1280, 1200, "OR Gate", "NotCacheEn", "Wait3", "RamWriteGo")
    c.gate_n(1380, 1200, "AND Gate", ["MemWrite", "NotMMIO", "RamWriteGo"], "RAM_WE")
    c.gate2(1380, 1340, "AND Gate", "MemWrite", "IsMMIO", "MMIO_WE")

    # Data output selection:
    # If IsMMIO -> OutPort; else if CacheEn & LineHit & MemRead -> LineD; else -> RAM_Dout
    c.gate_n(1180, 1440, "AND Gate", ["CacheEn", "NotMMIO", "MemRead", "LineHit"], "UseCacheRead")
    c.mux2(1600, 1440, 16, "RAM_Dout", "LineD", "UseCacheRead", "mem_d0")
    c.mux2(1740, 1440, 16, "mem_d0", "OutPort", "IsMMIO", "MemDataOut")

    # Hit/Miss pulse on cycle 0 of read
    c.gate_n(1720, 380, "AND Gate", ["CacheEn", "NotMMIO", "MemRead", "LineHit"], "HitPulse")
    c.gate_n(1720, 520, "AND Gate", ["CacheEn", "NotMMIO", "MemRead", "LineMiss", "Wait0"], "MissPulse")

    for idx, (nm, w) in enumerate(out_defs):
        c.pin_out(2200, 100 + idx * 40, nm, w, nm)
    return c


def _build_pipe_core(
    alu: CircuitDoc,
    dec: CircuitDoc,
    rf: CircuitDoc,
    mul_unit: CircuitDoc,
    bp: CircuitDoc,
    cache: CircuitDoc,
) -> CircuitDoc:
    in_defs = [("FwdEn", 1), ("BPMode", 2), ("BTBEn", 1), ("MulSlowEn", 1), ("CacheEn", 1)]
    out_defs = [
        ("PC", 12), ("Cycles", 16), ("Stalls", 16), ("Mispredicts", 16),
        ("CacheHits", 16), ("CacheMisses", 16), ("OutPort", 16),
        ("x1", 16), ("x2", 16), ("x3", 16), ("x4", 16), ("x5", 16), ("x6", 16), ("x7", 16),
        ("halt", 1),
    ]
    ports = [
        ("in", nm, f"100,{100 + idx * 40}", 50, 60 + idx * 10, 56, 63 + idx * 10)
        for idx, (nm, _) in enumerate(in_defs)
    ] + [
        ("out", nm, f"4400,{100 + idx * 40}", 210, 60 + idx * 10, 204, 63 + idx * 10)
        for idx, (nm, _) in enumerate(out_defs)
    ]
    c = CircuitDoc("RV16_Pipe_Core", (160, 200, ports))
    for idx, (nm, w) in enumerate(in_defs):
        c.pin_in(100, 100 + idx * 40, nm, w, nm)

    # Global Clock & Constants
    c.comp("0", (100, 340), "Clock", [("label", "CLK")])
    c.wire(100, 340, 120, 340); c.tunnel(120, 340, "CLK", 1, "west")
    c.const_tunnel(100, 380, 0, 1, "CLR")
    c.const_tunnel(100, 410, 0, 1, "ZERO")
    c.const_tunnel(100, 440, 1, 1, "ONE")
    c.const_tunnel(100, 470, 1, 12, "c1_12")
    c.const_tunnel(100, 500, 1, 16, "c1_16")
    c.const_tunnel(100, 530, 0, 12, "c0_12")
    c.const_tunnel(100, 560, 0, 16, "c0_16")
    c.const_tunnel(100, 590, 0, 3, "c0_3")
    c.const_tunnel(100, 620, 0, 2, "c0_2")

    c.not_gate(260, 340, "Halted", "NotHalted")
    c.not_gate(260, 380, "MemBusy", "NotMemBusy")
    c.not_gate(260, 420, "ExBusy", "NotExBusy")
    c.not_gate(260, 460, "FwdEn", "NotFwdEn")

    # ======================================================================
    # 1. IF STAGE
    # ======================================================================
    # PC Update Enable: ~Halted & ~MemBusy & ~ExBusy & (~StallID | EX_Redirect)
    c.not_gate(260, 520, "StallID", "NotStallID")
    c.gate2(380, 520, "OR Gate", "NotStallID", "EX_Redirect", "PC_AdvOk")
    c.gate_n(500, 520, "AND Gate", ["NotHalted", "NotMemBusy", "NotExBusy", "PC_AdvOk"], "PC_En")
    c.reg(640, 480, 12, "NextPC", "PC", clk_tun="CLK", en_tun="PC_En", clr_tun="CLR", label="PC")

    c.adder(820, 500, 12, "PC", "c1_12", "IF_PC_plus1")

    # Instruction ROM
    main_rom_y = 620
    c.comp("4", (220, main_rom_y), "ROM", [("addrWidth", "12"), ("dataWidth", "16"), ("label", "IMEM")], body_attrs={"contents": "addr/data: 12 16\n0\n"})
    c.tunnel(200, main_rom_y + 10, "PC", 12, "east"); c.wire(200, main_rom_y + 10, 220, main_rom_y + 10)
    c.wire(460, main_rom_y + 60, 480, main_rom_y + 60); c.tunnel(480, main_rom_y + 60, "IF_IR", 16, "west")

    # Quick pre-decode of IF_IR[15:12] to know if IF instruction is branch/halt for BTB & HaltFetch
    c.splitter_split(520, 680, 16, "IF_IR", [(0, 11, "_if_lo"), (12, 15, "IF_Op")])
    c.cmp_eq_const(680, 680, 4, "IF_Op", 8, "if_beq")
    c.cmp_eq_const(680, 720, 4, "IF_Op", 9, "if_bne")
    c.cmp_eq_const(680, 760, 4, "IF_Op", 12, "if_blt")
    c.cmp_eq_const(680, 800, 4, "IF_Op", 15, "IF_IsHalt")
    c.gate_n(780, 720, "OR Gate", ["if_beq", "if_bne", "if_blt"], "IF_IsBranch")

    # Branch Predictor + BTB
    _place_subcircuit(c, bp, 1180, 660, {
        "BPMode": ("BPMode", 2), "BTBEn": ("BTBEn", 1), "IF_PC": ("PC", 12), "EX_PC": ("IDEX_PC", 12),
        "EX_Update": ("EX_BrCommit", 1), "EX_Taken": ("EX_BrTaken", 1), "EX_Target": ("EX_BrTarget", 12),
        "Clk": ("CLK", 1), "Clr": ("CLR", 1),
        "PredTaken": ("IF_PredTaken", 1), "BTBHit": ("IF_BTBHit", 1), "BTBTarget": ("IF_BTBTarget", 12),
    })

    # BTB 0-cycle prediction take
    c.gate_n(1280, 660, "AND Gate", ["IF_IsBranch", "IF_PredTaken", "IF_BTBHit"], "IF_TakeBTB")

    # HaltFetched state: latches 1 when IF_IsHalt fetched while advancing, clears on EX_Redirect
    c.gate_n(360, 1140, "AND Gate", ["IF_IsHalt", "IFID_WriteOk", "NotHaltFetched"], "SetHaltFetched")
    c.mux2(720, 1140, 1, "HaltFetched", "ONE", "SetHaltFetched", "hf0")
    c.mux2(840, 1140, 1, "hf0", "ZERO", "EX_Redirect", "NextHaltFetched")
    c.gate2(360, 1260, "OR Gate", "SetHaltFetched", "EX_Redirect", "HF_En_raw")
    c.gate_n(500, 1260, "AND Gate", ["HF_En_raw", "NotMemBusy", "NotExBusy", "NotHalted"], "HF_En")
    c.reg(960, 1120, 1, "NextHaltFetched", "HaltFetched", clk_tun="CLK", en_tun="HF_En", clr_tun="CLR", label="HaltFetched")
    c.not_gate(1120, 1150, "HaltFetched", "NotHaltFetched")

    # NextPC priority: EX_Redirect -> ID_Redirect -> IF_TakeBTB -> IF_PC_plus1
    c.mux2(1000, 500, 12, "IF_PC_plus1", "IF_BTBTarget", "IF_TakeBTB", "if_npc0")
    c.mux2(1140, 500, 12, "if_npc0", "ID_RedirPC", "ID_Redirect", "if_npc1")
    c.mux2(1280, 500, 12, "if_npc1", "EX_RedirPC", "EX_Redirect", "NextPC")

    # IF/ID Pipeline Register
    # Flush IF/ID if EX_Redirect or (ID_Redirect & ~StallID); hold if MemBusy | ExBusy | StallID
    c.gate2(360, 1400, "AND Gate", "ID_Redirect", "NotStallID", "ID_Flush")
    c.gate2(500, 1400, "OR Gate", "EX_Redirect", "ID_Flush", "Flush_IFID")
    c.not_gate(640, 1400, "Flush_IFID", "NotFlush_IFID")
    c.gate2(500, 1460, "OR Gate", "Flush_IFID", "NotStallID", "IFID_CanWrite")
    c.gate_n(640, 1460, "AND Gate", ["NotHalted", "NotMemBusy", "NotExBusy", "IFID_CanWrite"], "IFID_En")
    c.gate_n(1000, 1340, "AND Gate", ["NotFlush_IFID", "NotStallID", "NotMemBusy", "NotExBusy"], "IFID_WriteOk")

    c.gate2(1240, 1400, "AND Gate", "NotFlush_IFID", "NotHaltFetched", "Next_IFID_Valid")
    c.mux2(1380, 1400, 16, "c0_16", "IF_IR", "Next_IFID_Valid", "Next_IFID_IR")

    c.reg(1600, 480, 1, "Next_IFID_Valid", "IFID_Valid", clk_tun="CLK", en_tun="IFID_En", clr_tun="CLR", label="IFID_V")
    c.reg(1600, 620, 12, "PC", "IFID_PC", clk_tun="CLK", en_tun="IFID_En", clr_tun="CLR", label="IFID_PC")
    c.reg(1600, 760, 16, "Next_IFID_IR", "IFID_IR", clk_tun="CLK", en_tun="IFID_En", clr_tun="CLR", label="IFID_IR")
    c.reg(1600, 900, 1, "IF_PredTaken", "IFID_PredTaken", clk_tun="CLK", en_tun="IFID_En", clr_tun="CLR")
    c.reg(1600, 1040, 1, "IF_BTBHit", "IFID_BTBHit", clk_tun="CLK", en_tun="IFID_En", clr_tun="CLR")
    c.reg(1600, 1180, 12, "IF_BTBTarget", "IFID_BTBTarget", clk_tun="CLK", en_tun="IFID_En", clr_tun="CLR")

    # ======================================================================
    # 2. ID STAGE
    # ======================================================================
    _place_subcircuit(c, dec, 1800, 560, {
        "Instr": ("IFID_IR", 16), "Rd": ("ID_Rd", 3), "Rs1": ("ID_Rs1", 3), "Rs2": ("ID_Rs2", 3),
        "ALUOp": ("ID_ALUOp", 3), "Imm6Ext": ("ID_Imm6Ext", 16), "Imm9Lui": ("ID_Imm9Lui", 16),
        "Addr12": ("ID_Addr12", 12), "RegWrite": ("ID_RegWrite_raw", 1), "MemRead": ("ID_MemRead_raw", 1),
        "MemWrite": ("ID_MemWrite_raw", 1), "ALUSrc": ("ID_ALUSrc", 1), "IsBranch": ("ID_IsBranch_raw", 1),
        "BrType": ("ID_BrType", 2), "IsJump": ("ID_IsJump_raw", 1), "IsJAL": ("ID_IsJAL", 1),
        "IsJALR": ("ID_IsJALR_raw", 1), "IsLUI": ("ID_IsLUI", 1), "IsMUL": ("ID_IsMUL_raw", 1),
        "IsHALT": ("ID_IsHALT_raw", 1), "ReadsRs1": ("ID_ReadsRs1_raw", 1), "ReadsRs2": ("ID_ReadsRs2_raw", 1),
    })

    # Gate ID control signals by IFID_Valid
    for sig in ("RegWrite", "MemRead", "MemWrite", "IsBranch", "IsJump", "IsJALR", "IsMUL", "IsHALT", "ReadsRs1", "ReadsRs2"):
        pass
    for idx, sig in enumerate(("RegWrite", "MemRead", "MemWrite", "IsBranch", "IsJump", "IsJALR", "IsMUL", "IsHALT", "ReadsRs1", "ReadsRs2")):
        c.gate2(2040, 480 + idx * 50, "AND Gate", "IFID_Valid", f"ID_{sig}_raw", f"ID_{sig}")

    # Register File (falling-edge write = writes in first half-cycle!)
    c.gate2(1800, 1080, "AND Gate", "WB_RegWrite", "WB_Valid", "RF_WE")
    _place_subcircuit(c, rf, 2000, 1080, {
        "Rs1Addr": ("ID_Rs1", 3), "Rs2Addr": ("ID_Rs2", 3), "RdAddr": ("WB_Rd", 3),
        "WrData": ("WB_Val", 16), "RegWrite": ("RF_WE", 1), "Clk": ("CLK", 1), "Clr": ("CLR", 1),
        "RD1": ("ID_RD1", 16), "RD2": ("ID_RD2", 16),
        **{f"R{i}": (f"x{i}", 16) for i in range(1, 8)},
    })

    # Hazard Detection Unit (placed cleanly at y = 1280..1760)
    c.cmp_eq_const(1800, 1280, 3, "IDEX_Rd", 0, "idex_rd_0")
    c.not_gate(1900, 1280, "idex_rd_0", "idex_rd_nz")
    c.cmp_full(1800, 1340, 3, "ID_Rs1", "IDEX_Rd", eq_tun="id_rs1_eq_ex")
    c.cmp_full(1800, 1400, 3, "ID_Rs2", "IDEX_Rd", eq_tun="id_rs2_eq_ex")
    c.gate2(1940, 1340, "AND Gate", "ID_ReadsRs1", "id_rs1_eq_ex", "id_dep1_ex")
    c.gate2(1940, 1400, "AND Gate", "ID_ReadsRs2", "id_rs2_eq_ex", "id_dep2_ex")
    c.gate2(2060, 1370, "OR Gate", "id_dep1_ex", "id_dep2_ex", "id_dep_ex")
    c.gate_n(2200, 1340, "AND Gate", ["IDEX_Valid", "IDEX_RegWrite", "idex_rd_nz", "id_dep_ex"], "RAW_Ex")
    c.gate2(2560, 1340, "AND Gate", "RAW_Ex", "IDEX_MemRead", "LoadUseStall")

    c.cmp_eq_const(1800, 1520, 3, "EXMEM_Rd", 0, "exmem_rd_0")
    c.not_gate(1900, 1520, "exmem_rd_0", "exmem_rd_nz")
    c.cmp_full(1800, 1580, 3, "ID_Rs1", "EXMEM_Rd", eq_tun="id_rs1_eq_mem")
    c.cmp_full(1800, 1640, 3, "ID_Rs2", "EXMEM_Rd", eq_tun="id_rs2_eq_mem")
    c.gate2(1940, 1580, "AND Gate", "ID_ReadsRs1", "id_rs1_eq_mem", "id_dep1_mem")
    c.gate2(1940, 1640, "AND Gate", "ID_ReadsRs2", "id_rs2_eq_mem", "id_dep2_mem")
    c.gate2(2060, 1610, "OR Gate", "id_dep1_mem", "id_dep2_mem", "id_dep_mem")
    c.gate_n(2200, 1580, "AND Gate", ["EXMEM_Valid", "EXMEM_RegWrite", "exmem_rd_nz", "id_dep_mem"], "RAW_Mem")
    c.gate2(2560, 1580, "OR Gate", "RAW_Ex", "RAW_Mem", "NoFwdRaw")
    c.gate2(2700, 1580, "AND Gate", "NotFwdEn", "NoFwdRaw", "RawStall")

    c.gate2(2700, 1340, "AND Gate", "FwdEn", "LoadUseStall", "LUStall_gated")
    c.gate2(2840, 1460, "OR Gate", "LUStall_gated", "RawStall", "StallID_raw")
    c.not_gate(2840, 1380, "EX_Redirect", "NotExRedir")
    c.gate2(2980, 1420, "AND Gate", "StallID_raw", "NotExRedir", "StallID")

    # ID-stage Redirect (J, JAL, or Predicted-Taken branch without matching BTB)
    c.adder(2220, 560, 12, "IFID_PC", "c1_12", "ID_PC_plus1")
    c.bit_ext(2220, 620, 12, 16, "zero", "ID_PC_plus1", "ID_PC_plus1_16")
    c.splitter_split(2220, 680, 16, "ID_Imm6Ext", [(0, 11, "ID_Imm6_12"), (12, 15, "_id_hi")])
    c.adder(2360, 680, 12, "ID_PC_plus1", "ID_Imm6_12", "ID_BrTarget")

    c.cmp_full(2500, 680, 12, "IFID_BTBTarget", "ID_BrTarget", eq_tun="ID_BTBMatch")
    c.gate2(2620, 680, "AND Gate", "IFID_BTBHit", "ID_BTBMatch", "ID_BTBOk")
    c.not_gate(2740, 680, "ID_BTBOk", "ID_NeedBrRedir")
    c.gate_n(2860, 680, "AND Gate", ["ID_IsBranch", "IFID_PredTaken", "ID_NeedBrRedir"], "ID_BrRedirect")
    c.gate2(2860, 800, "OR Gate", "ID_IsJump", "ID_BrRedirect", "ID_Redirect_raw")
    c.gate_n(2980, 800, "AND Gate", ["ID_Redirect_raw", "NotStallID", "NotExRedir"], "ID_Redirect")
    c.mux2(2980, 580, 12, "ID_BrTarget", "ID_Addr12", "ID_IsJump", "ID_RedirPC")

    # ID/EX Pipeline Register (flush when EX_Redirect or StallID; hold when MemBusy or ExBusy)
    c.gate2(2260, 1140, "OR Gate", "EX_Redirect", "StallID", "Flush_IDEX")
    c.not_gate(2400, 1140, "Flush_IDEX", "NotFlush_IDEX")
    c.gate_n(2540, 1140, "AND Gate", ["NotHalted", "NotMemBusy", "NotExBusy"], "IDEX_AdvEn")
    c.gate2(2540, 1060, "AND Gate", "NotFlush_IDEX", "IFID_Valid", "Next_IDEX_Valid")

    # WB-capture muxes for IDEX_ValA / IDEX_ValB during MemBusy
    c.cmp_eq_const(2260, 860, 3, "WB_Rd", 0, "wb_rd_0")
    c.not_gate(2380, 860, "wb_rd_0", "wb_rd_nz")
    c.gate_n(2500, 860, "AND Gate", ["WB_Valid", "WB_RegWrite", "wb_rd_nz"], "WB_WrActive")
    c.cmp_full(2260, 960, 3, "IDEX_Rs1", "WB_Rd", eq_tun="idex_rs1_wb")
    c.cmp_full(2260, 1020, 3, "IDEX_Rs2", "WB_Rd", eq_tun="idex_rs2_wb")
    c.gate_n(2860, 960, "AND Gate", ["MemBusy", "IDEX_Valid", "WB_WrActive", "IDEX_ReadsRs1", "idex_rs1_wb"], "Cap_ValA")
    c.gate_n(2860, 1140, "AND Gate", ["MemBusy", "IDEX_Valid", "WB_WrActive", "IDEX_ReadsRs2", "idex_rs2_wb"], "Cap_ValB")

    c.mux2(3380, 960, 16, "ID_RD1", "WB_Val", "Cap_ValA", "Next_IDEX_ValA")
    c.mux2(3380, 1140, 16, "ID_RD2", "WB_Val", "Cap_ValB", "Next_IDEX_ValB")
    c.gate2(3380, 1040, "OR Gate", "IDEX_AdvEn", "Cap_ValA", "IDEX_ValA_En_raw")
    c.gate2(3380, 1220, "OR Gate", "IDEX_AdvEn", "Cap_ValB", "IDEX_ValB_En_raw")
    c.gate2(3500, 1040, "AND Gate", "IDEX_ValA_En_raw", "NotExBusy", "IDEX_ValA_En")
    c.gate2(3500, 1220, "AND Gate", "IDEX_ValB_En_raw", "NotExBusy", "IDEX_ValB_En")

    # Control signals flushed to 0 on Flush_IDEX
    for idx, name_sig in enumerate(("RegWrite", "MemRead", "MemWrite", "IsBranch", "IsJAL", "IsJALR", "IsLUI", "IsMUL", "IsHALT", "ReadsRs1", "ReadsRs2")):
        c.gate2(3380, 480 + 40 * idx, "AND Gate", "NotFlush_IDEX", f"ID_{name_sig}", f"Next_IDEX_{name_sig}")

    c.reg(3640, 480, 1, "Next_IDEX_Valid", "IDEX_Valid", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR", label="IDEX_V")
    c.reg(3640, 620, 12, "IFID_PC", "IDEX_PC", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 760, 12, "ID_PC_plus1", "IDEX_PC_plus1", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 900, 16, "Next_IDEX_ValA", "IDEX_ValA", clk_tun="CLK", en_tun="IDEX_ValA_En", clr_tun="CLR")
    c.reg(3640, 1040, 16, "Next_IDEX_ValB", "IDEX_ValB", clk_tun="CLK", en_tun="IDEX_ValB_En", clr_tun="CLR")
    c.reg(3640, 1180, 16, "ID_Imm6Ext", "IDEX_Imm6Ext", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 1320, 16, "ID_Imm9Lui", "IDEX_Imm9Lui", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 1460, 3, "ID_Rd", "IDEX_Rd", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 1600, 3, "ID_Rs1", "IDEX_Rs1", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 1740, 3, "ID_Rs2", "IDEX_Rs2", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 1880, 3, "ID_ALUOp", "IDEX_ALUOp", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 2020, 1, "ID_ALUSrc", "IDEX_ALUSrc", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 2160, 2, "ID_BrType", "IDEX_BrType", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 2300, 1, "IFID_PredTaken", "IDEX_PredTaken", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")
    c.reg(3640, 2440, 12, "ID_BrTarget", "IDEX_PredTarget", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")

    for idx, sig in enumerate(("RegWrite","MemRead","MemWrite","IsBranch","IsJAL","IsJALR","IsLUI","IsMUL","IsHALT","ReadsRs1","ReadsRs2")):
        c.reg(3800, 480 + idx * 140, 1, f"Next_IDEX_{sig}", f"IDEX_{sig}", clk_tun="CLK", en_tun="IDEX_AdvEn", clr_tun="CLR")

    # ======================================================================
    # 3. EX STAGE (Forwarding, ALU, Multi-Cycle MUL, Branch Resolution)
    # ======================================================================
    c.not_gate(1800, 1760, "EXMEM_MemRead", "EXMEM_NotLoad")
    c.gate_n(1920, 1760, "AND Gate", ["FwdEn", "EXMEM_Valid", "EXMEM_RegWrite", "EXMEM_NotLoad", "exmem_rd_nz"], "FwdExCan")
    c.gate_n(1920, 1940, "AND Gate", ["FwdEn", "WB_Valid", "WB_RegWrite", "wb_rd_nz"], "FwdWbCan")

    c.cmp_full(1800, 2060, 3, "IDEX_Rs1", "EXMEM_Rd", eq_tun="ex_rs1_m")
    c.cmp_full(1800, 2140, 3, "IDEX_Rs1", "WB_Rd", eq_tun="ex_rs1_w")
    c.cmp_full(1800, 2220, 3, "IDEX_Rs2", "EXMEM_Rd", eq_tun="ex_rs2_m")
    c.cmp_full(1800, 2300, 3, "IDEX_Rs2", "WB_Rd", eq_tun="ex_rs2_w")

    c.gate_n(2040, 2060, "AND Gate", ["FwdExCan", "IDEX_ReadsRs1", "ex_rs1_m"], "FwdA_EX")
    c.gate_n(2040, 2180, "AND Gate", ["FwdWbCan", "IDEX_ReadsRs1", "ex_rs1_w"], "FwdA_WB")
    c.gate_n(2040, 2300, "AND Gate", ["FwdExCan", "IDEX_ReadsRs2", "ex_rs2_m"], "FwdB_EX")
    c.gate_n(2040, 2420, "AND Gate", ["FwdWbCan", "IDEX_ReadsRs2", "ex_rs2_w"], "FwdB_WB")

    c.mux2(2440, 1980, 16, "IDEX_ValA", "WB_Val", "FwdA_WB", "ex_va0")
    c.mux2(2560, 1980, 16, "ex_va0", "EXMEM_ALUOut", "FwdA_EX", "EX_ValA")
    c.mux2(2440, 2120, 16, "IDEX_ValB", "WB_Val", "FwdB_WB", "ex_vb0")
    c.mux2(2560, 2120, 16, "ex_vb0", "EXMEM_ALUOut", "FwdB_EX", "EX_ValB")

    # ALU & Multi-cycle MUL
    c.mux2(2680, 2060, 16, "EX_ValB", "IDEX_Imm6Ext", "IDEX_ALUSrc", "EX_ALU_B")
    _place_subcircuit(c, alu, 2860, 1980, {
        "A": ("EX_ValA", 16), "B": ("EX_ALU_B", 16), "ALUOp": ("IDEX_ALUOp", 3),
        "Result": ("EX_ALURes", 16), "Zero": ("EX_Zero", 1), "Lt": ("EX_Lt", 1),
    })

    c.gate2(2640, 2160, "AND Gate", "IDEX_Valid", "IDEX_IsMUL", "EX_MulStart")
    _place_subcircuit(c, mul_unit, 2860, 2160, {
        "Start": ("EX_MulStart", 1), "MemBusy": ("MemBusy", 1), "MulSlowEn": ("MulSlowEn", 1),
        "A": ("EX_ValA", 16), "B": ("EX_ValB", 16), "Clk": ("CLK", 1), "Clr": ("CLR", 1),
        "ExBusy": ("ExBusy", 1), "Product": ("EX_MULRes", 16),
    })

    # ALUOut mux: LUI -> Imm9Lui; JAL|JALR -> PC_plus1_16; MUL -> EX_MULRes; else EX_ALURes
    c.bit_ext(2700, 2280, 12, 16, "zero", "IDEX_PC_plus1", "IDEX_PC_plus1_16")
    c.gate2(2700, 2340, "OR Gate", "IDEX_IsJAL", "IDEX_IsJALR", "EX_IsLink")
    c.mux2(3040, 1980, 16, "EX_ALURes", "IDEX_PC_plus1_16", "EX_IsLink", "ex_out0")
    c.mux2(3040, 2060, 16, "ex_out0", "EX_MULRes", "IDEX_IsMUL", "ex_out1")
    c.mux2(3040, 2140, 16, "ex_out1", "IDEX_Imm9Lui", "IDEX_IsLUI", "EX_ALUOut")

    # Branch & JALR resolution in EX
    c.not_gate(3040, 2220, "EX_Zero", "EX_Ne")
    c.mux_n(3140, 2220, 2, 1, ["EX_Zero", "EX_Ne", "EX_Lt", "EX_Lt"], "IDEX_BrType", "EX_BrCond")
    c.gate2(3260, 2220, "AND Gate", "IDEX_IsBranch", "EX_BrCond", "EX_BrTaken")
    c.gate_n(3260, 2300, "AND Gate", ["IDEX_Valid", "IDEX_IsBranch", "NotMemBusy", "NotExBusy"], "EX_BrCommit")

    c.splitter_split(2920, 2360, 16, "IDEX_Imm6Ext", [(0, 11, "EX_Imm6_12"), (12, 15, "_ex_hi")])
    c.splitter_split(2920, 2420, 16, "EX_ValA", [(0, 11, "EX_ValA_12"), (12, 15, "_ex_va_hi")])
    c.adder(3060, 2360, 12, "IDEX_PC_plus1", "EX_Imm6_12", "EX_BrTarget")
    c.adder(3060, 2420, 12, "EX_ValA_12", "EX_Imm6_12", "EX_JalrTarget")

    # Misprediction = EX_BrCommit & ((EX_BrTaken != PredTaken) | (EX_BrTaken & PredTaken & (PredTarget != BrTarget)))
    c.gate2(3600, 2240, "XOR Gate", "EX_BrTaken", "IDEX_PredTaken", "BrDirMismatch")
    c.cmp_full(3600, 2320, 12, "IDEX_PredTarget", "EX_BrTarget", eq_tun="BrTgtMatch")
    c.not_gate(3700, 2320, "BrTgtMatch", "BrTgtMismatch")
    c.gate_n(3760, 2260, "AND Gate", ["EX_BrTaken", "IDEX_PredTaken", "BrTgtMismatch"], "BrBothTakenBadTgt")
    c.gate2(3960, 2240, "OR Gate", "BrDirMismatch", "BrBothTakenBadTgt", "BrMispRaw")
    c.gate2(4080, 2240, "AND Gate", "EX_BrCommit", "BrMispRaw", "EX_Mispredict")

    c.gate_n(3760, 2380, "AND Gate", ["IDEX_Valid", "IDEX_IsJALR", "NotMemBusy", "NotExBusy"], "EX_JalrRedirect")
    c.gate2(4080, 2340, "OR Gate", "EX_Mispredict", "EX_JalrRedirect", "EX_Redirect")

    c.mux2(3960, 2440, 12, "IDEX_PC_plus1", "EX_BrTarget", "EX_BrTaken", "ex_br_corr_pc")
    c.mux2(4080, 2440, 12, "ex_br_corr_pc", "EX_JalrTarget", "EX_JalrRedirect", "EX_RedirPC")

    # EX/MEM Pipeline Register (bubble on ExBusy; hold on MemBusy)
    c.gate_n(3960, 1740, "AND Gate", ["NotHalted", "NotMemBusy"], "EXMEM_En")
    c.gate2(3960, 1820, "AND Gate", "NotExBusy", "IDEX_Valid", "Next_EXMEM_Valid")
    for idx_s, sig in enumerate(("RegWrite", "MemRead", "MemWrite", "IsHALT")):
        c.gate2(3960, 1880 + 50 * idx_s, "AND Gate", "NotExBusy", f"IDEX_{sig}", f"Next_EXMEM_{sig}")

    c.reg(4100, 1700, 1, "Next_EXMEM_Valid", "EXMEM_Valid", clk_tun="CLK", en_tun="EXMEM_En", clr_tun="CLR", label="EXMEM_V")
    c.reg(4100, 1840, 16, "EX_ALUOut", "EXMEM_ALUOut", clk_tun="CLK", en_tun="EXMEM_En", clr_tun="CLR")
    c.reg(4100, 1980, 16, "EX_ValB", "EXMEM_StoreData", clk_tun="CLK", en_tun="EXMEM_En", clr_tun="CLR")
    c.reg(4100, 2120, 3, "IDEX_Rd", "EXMEM_Rd", clk_tun="CLK", en_tun="EXMEM_En", clr_tun="CLR")
    for idx, sig in enumerate(("RegWrite", "MemRead", "MemWrite", "IsHALT")):
        c.reg(4240, 1700 + idx * 140, 1, f"Next_EXMEM_{sig}", f"EXMEM_{sig}", clk_tun="CLK", en_tun="EXMEM_En", clr_tun="CLR")

    # ======================================================================
    # 4. MEM STAGE (L1 Direct-Mapped Data Cache + RAM + MMIO 0xFFF)
    # ======================================================================
    c.splitter_split(1800, 2500, 16, "EXMEM_ALUOut", [(0, 11, "MEM_Addr12"), (12, 15, "_mem_hi")])
    c.gate2(1800, 2580, "AND Gate", "EXMEM_Valid", "EXMEM_MemRead", "MEM_ReadGo")
    c.gate2(1800, 2630, "AND Gate", "EXMEM_Valid", "EXMEM_MemWrite", "MEM_WriteGo")

    _place_subcircuit(c, cache, 2060, 2540, {
        "CacheEn": ("CacheEn", 1), "Addr": ("MEM_Addr12", 12), "WriteData": ("EXMEM_StoreData", 16),
        "MemRead": ("MEM_ReadGo", 1), "MemWrite": ("MEM_WriteGo", 1),
        "RAM_Dout": ("RAM_Dout", 16), "OutPort": ("OutPort", 16), "Clk": ("CLK", 1), "Clr": ("CLR", 1),
        "MemBusy": ("MemBusy", 1), "RAM_WE": ("RAM_WE_raw", 1), "MMIO_WE": ("MMIO_WE_raw", 1),
        "MemDataOut": ("MEM_DataOut", 16), "HitPulse": ("CacheHitPulse", 1), "MissPulse": ("CacheMissPulse", 1),
    })

    c.gate2(2220, 2660, "AND Gate", "RAM_WE_raw", "NotHalted", "RAM_WE")
    c.gate2(2220, 2720, "AND Gate", "MMIO_WE_raw", "NotHalted", "MMIO_WE")

    c.comp("4", (2360, 2500), "RAM", [
        ("addrWidth", "12"), ("asyncread", "true"), ("dataWidth", "16"), ("enables", "line"), ("label", "DMEM"),
    ])
    c.tunnel(2340, 2510, "MEM_Addr12", 12, "east"); c.wire(2340, 2510, 2360, 2510)
    c.tunnel(2340, 2550, "RAM_WE", 1, "east"); c.wire(2340, 2550, 2360, 2550)
    c.tunnel(2340, 2570, "CLK", 1, "east"); c.wire(2340, 2570, 2360, 2570)
    c.tunnel(2340, 2590, "EXMEM_StoreData", 16, "east"); c.wire(2340, 2590, 2360, 2590)
    c.wire(2600, 2590, 2620, 2590); c.tunnel(2620, 2590, "RAM_Dout", 16, "west")

    c.reg(2360, 2660, 16, "EXMEM_StoreData", "OutPort", clk_tun="CLK", en_tun="MMIO_WE", clr_tun="CLR", label="OutPort")

    # MEM/WB Pipeline Register (bubble on MemBusy)
    c.gate2(2760, 2500, "AND Gate", "NotMemBusy", "EXMEM_Valid", "Next_WB_Valid")
    c.gate2(2760, 2550, "AND Gate", "NotMemBusy", "EXMEM_RegWrite", "Next_WB_RegWrite")
    c.gate2(2760, 2600, "AND Gate", "NotMemBusy", "EXMEM_IsHALT", "Next_WB_IsHALT")

    c.reg(2900, 2460, 1, "Next_WB_Valid", "WB_Valid", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR", label="MEMWB_V")
    c.reg(2900, 2600, 1, "Next_WB_RegWrite", "WB_RegWrite", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR")
    c.reg(2900, 2740, 1, "EXMEM_MemRead", "WB_MemRead", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR")
    c.reg(2900, 2880, 1, "Next_WB_IsHALT", "WB_IsHALT", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR")
    c.reg(3060, 2460, 3, "EXMEM_Rd", "WB_Rd", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR")
    c.reg(3060, 2600, 16, "EXMEM_ALUOut", "WB_ALUOut", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR")
    c.reg(3060, 2740, 16, "MEM_DataOut", "WB_MemData", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR")

    # ======================================================================
    # 5. WB STAGE & PERFORMANCE COUNTERS
    # ======================================================================
    c.mux2(3260, 2600, 16, "WB_ALUOut", "WB_MemData", "WB_MemRead", "WB_Val")
    c.gate_n(3100, 3040, "AND Gate", ["WB_Valid", "WB_IsHALT", "NotHalted"], "HaltTrigger")
    c.reg(3440, 3010, 1, "ONE", "Halted", clk_tun="CLK", en_tun="HaltTrigger", clr_tun="CLR", label="Halted")

    # Cycle Counter
    c.adder(2480, 2900, 16, "Cycles", "c1_16", "NextCycles")
    c.reg(2600, 2880, 16, "NextCycles", "Cycles", clk_tun="CLK", en_tun="NotHalted", clr_tun="CLR", label="Cycles")

    # Stall Counter (counts cycles stalled by StallID | ExBusy | MemBusy)
    c.gate_n(2080, 3020, "OR Gate", ["StallID", "ExBusy", "MemBusy"], "AnyStall")
    c.gate2(2460, 3020, "AND Gate", "AnyStall", "NotHalted", "StallCntEn")
    c.adder(2480, 3080, 16, "Stalls", "c1_16", "NextStalls")
    c.reg(2600, 3060, 16, "NextStalls", "Stalls", clk_tun="CLK", en_tun="StallCntEn", clr_tun="CLR", label="Stalls")

    # Mispredict Counter
    c.gate2(2460, 3200, "AND Gate", "EX_Mispredict", "NotHalted", "MispCntEn")
    c.adder(2480, 3260, 16, "Mispredicts", "c1_16", "NextMisps")
    c.reg(2600, 3240, 16, "NextMisps", "Mispredicts", clk_tun="CLK", en_tun="MispCntEn", clr_tun="CLR", label="Mispredicts")

    # Cache Hit / Miss Counters
    c.gate2(2760, 3020, "AND Gate", "CacheHitPulse", "NotHalted", "HitCntEn")
    c.adder(2760, 3080, 16, "CacheHits", "c1_16", "NextHits")
    c.reg(2880, 3060, 16, "NextHits", "CacheHits", clk_tun="CLK", en_tun="HitCntEn", clr_tun="CLR")

    c.gate2(2760, 3200, "AND Gate", "CacheMissPulse", "NotHalted", "MissCntEn")
    c.adder(2760, 3260, 16, "CacheMisses", "c1_16", "NextMisses")
    c.reg(2880, 3240, 16, "NextMisses", "CacheMisses", clk_tun="CLK", en_tun="MissCntEn", clr_tun="CLR")

    # Output Pins
    for idx, (nm, w) in enumerate(out_defs):
        tun = "Halted" if nm == "halt" else nm
        c.pin_out(4400, 100 + idx * 40, nm, w, tun)
    return c


def _build_pipe_wrapper(
    name: str,
    core: CircuitDoc,
    fwd: int,
    bp_mode: int,
    btb: int,
    mul_slow: int,
    cache_en: int,
) -> CircuitDoc:
    w = CircuitDoc(name)
    w.const_tunnel(100, 100, fwd, 1, "FwdEn")
    w.const_tunnel(100, 140, bp_mode, 2, "BPMode")
    w.const_tunnel(100, 180, btb, 1, "BTBEn")
    w.const_tunnel(100, 220, mul_slow, 1, "MulSlowEn")
    w.const_tunnel(100, 260, cache_en, 1, "CacheEn")

    out_defs = [
        ("PC", 12), ("Cycles", 16), ("Stalls", 16), ("Mispredicts", 16),
        ("CacheHits", 16), ("CacheMisses", 16), ("OutPort", 16),
        ("x1", 16), ("x2", 16), ("x3", 16), ("x4", 16), ("x5", 16), ("x6", 16), ("x7", 16),
        ("halt", 1),
    ]
    _place_subcircuit(w, core, 460, 240, {
        "FwdEn": ("FwdEn", 1), "BPMode": ("BPMode", 2), "BTBEn": ("BTBEn", 1),
        "MulSlowEn": ("MulSlowEn", 1), "CacheEn": ("CacheEn", 1),
        **{nm: (nm, width) for nm, width in out_defs},
    })
    for idx, (nm, width) in enumerate(out_defs):
        w.pin_out(760, 100 + idx * 40, nm, width, nm)
    return w


def build_pipelined_circ(out_path: str) -> None:
    alu = _build_alu16()
    dec = _build_decoder16()
    rf = _build_regfile(trigger="falling", name="RegFile8x16")
    mul_unit = _build_multicycle_mul()
    bp = _build_branch_predictor()
    cache = _build_l1_cache()
    core = _build_pipe_core(alu, dec, rf, mul_unit, bp, cache)

    # main = Config C2 (Forwarding=1, 2-Bit Predictor=2, BTB=0, MulSlow=1, Cache=0)
    wrappers = [
        _build_pipe_wrapper("main", core, fwd=1, bp_mode=2, btb=0, mul_slow=1, cache_en=0),
        _build_pipe_wrapper("Config_A_NoFwd", core, fwd=0, bp_mode=0, btb=0, mul_slow=1, cache_en=0),
        _build_pipe_wrapper("Config_B_Fwd_StaticNT", core, fwd=1, bp_mode=0, btb=0, mul_slow=1, cache_en=0),
        _build_pipe_wrapper("Config_C1_1Bit", core, fwd=1, bp_mode=1, btb=0, mul_slow=1, cache_en=0),
        _build_pipe_wrapper("Config_D_BTB", core, fwd=1, bp_mode=2, btb=1, mul_slow=1, cache_en=0),
        _build_pipe_wrapper("Config_E_Cache", core, fwd=1, bp_mode=2, btb=0, mul_slow=1, cache_en=1),
    ]

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(_wrap_project([alu, dec, rf, mul_unit, bp, cache, core, *wrappers], main_name="main"))


def generate_all_circuits(circuits_dir: str = "circuits") -> None:
    build_single_cycle_circ(os.path.join(circuits_dir, "rv16_single_cycle.circ"))
    build_pipelined_circ(os.path.join(circuits_dir, "rv16_pipelined.circ"))
