"""Comprehensive automated test suite for RV16-Pipe toolchain, simulators, UI API, and Logisim hardware."""

from __future__ import annotations

import asyncio
import glob
import json
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from fastapi import HTTPException

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rv16 import (  # noqa: E402
    OPCODES,
    R_FUNCS,
    MultiCycleSim,
    PipelineConfig,
    PipelinedSim,
    SingleCycleSim,
    assemble,
    decode_instruction,
    disassemble,
    encode_instruction,
    run_all_configs,
)
from rv16.logisim_runner import find_logisim_exe, run_logisim_circuit  # noqa: E402
from ui.server import app  # noqa: E402


EXPECTED_OUTPUTS = {
    "T1_raw_forwarding": [33],
    "T2_load_use_stall": [59],
    "T3_array_sum": [138],
    "T4_fibonacci": [1, 1, 2, 3, 5, 8, 13, 21, 34, 55],
    "T5_bubble_sort": [3, 8, 11, 15, 27, 42, 64, 89],
    "T6_branch_stress": [24],
    "T7_corner_cases": [1],
    "T8a_hw_mul": [476],
    "T8b_sw_mul": [476],
}


class TestISA(unittest.TestCase):
    def test_rtype_and_mul_roundtrip(self) -> None:
        for func_name in R_FUNCS:
            word = encode_instruction(func_name, rd=5, rs1=2, rs2=6)
            info = decode_instruction(word)
            self.assertEqual(info.mnemonic, func_name)
            self.assertEqual(info.fmt, "R")
            self.assertEqual((info.rd, info.rs1, info.rs2), (5, 2, 6))
            self.assertTrue(info.reg_write)
            self.assertIn(func_name, disassemble(word))

        mul_w = encode_instruction("MUL", rd=3, rs1=1, rs2=4)
        mul_info = decode_instruction(mul_w)
        self.assertEqual(mul_info.mnemonic, "MUL")
        self.assertTrue(mul_info.is_mul)
        self.assertEqual((mul_info.rd, mul_info.rs1, mul_info.rs2), (3, 1, 4))

    def test_uniform_sb_encoding(self) -> None:
        for mnem in ("SW", "BEQ", "BNE", "BLT"):
            word = encode_instruction(mnem, rs2=6, rs1=3, imm=-5)
            self.assertEqual((word >> 9) & 0x7, 6, f"{mnem} rs2 must occupy bits [11:9]")
            self.assertEqual((word >> 6) & 0x7, 3, f"{mnem} rs1 must occupy bits [8:6]")
            info = decode_instruction(word)
            self.assertEqual(info.mnemonic, mnem)
            self.assertEqual((info.rs2, info.rs1, info.imm), (6, 3, -5))
            self.assertFalse(info.reg_write)
            self.assertTrue(info.reads_rs1 and info.reads_rs2)

    def test_itype_lui_jump_halt_roundtrip(self) -> None:
        for mnem in ("ADDI", "ANDI", "ORI", "SLTI", "LW", "JALR"):
            w = encode_instruction(mnem, rd=4, rs1=7, imm=-12)
            info = decode_instruction(w)
            self.assertEqual(info.mnemonic, mnem)
            self.assertEqual((info.rd, info.rs1, info.imm), (4, 7, -12))
            self.assertTrue(info.reg_write)

        lui_w = encode_instruction("LUI", rd=2, imm=0x1A5)
        lui_info = decode_instruction(lui_w)
        self.assertEqual(lui_info.mnemonic, "LUI")
        self.assertEqual((lui_info.rd, lui_info.imm), (2, 0x1A5))

        for mnem, reg_w in (("JAL", True), ("J", False)):
            jw = encode_instruction(mnem, addr=0x2B3)
            jinfo = decode_instruction(jw)
            self.assertEqual(jinfo.mnemonic, mnem)
            self.assertEqual(jinfo.addr, 0x2B3)
            self.assertEqual(jinfo.reg_write, reg_w)

        halt_w = encode_instruction("HALT")
        hinfo = decode_instruction(halt_w)
        self.assertEqual(hinfo.op, OPCODES["HALT"])
        self.assertTrue(hinfo.is_halt)

    def test_encoding_range_checks(self) -> None:
        with self.assertRaises(ValueError):
            encode_instruction("ADD", rd=8, rs1=0, rs2=0)
        with self.assertRaises(ValueError):
            encode_instruction("ADDI", rd=1, rs1=0, imm=32)
        with self.assertRaises(ValueError):
            encode_instruction("SW", rs2=1, rs1=0, imm=-33)
        with self.assertRaises(ValueError):
            encode_instruction("LUI", rd=1, imm=512)


class TestAssembler(unittest.TestCase):
    def test_li_edge_values_and_label_offsets(self) -> None:
        edge_values = [0, 1, -1, 31, -32, 32, 63, 64, 127, 128, 0x7FF, 0xFFE, 0xFFF, 0x8000, 0xABCD, 0xFFFF]
        for val in edge_values:
            src = f"""
            .text
                LI a0, 0x{val & 0xFFFF:X}
                J done
                NOP
            done:
                ADDI a1, zero, 7
                HALT
            """
            res = assemble(src)
            sim = SingleCycleSim(res.imem, res.dmem).run()
            self.assertTrue(sim.halted)
            self.assertEqual(sim.regs[1], val & 0xFFFF, f"LI failed for 0x{val & 0xFFFF:X}")
            self.assertEqual(sim.regs[2], 7, f"Label after LI misaligned for 0x{val & 0xFFFF:X}")

    def test_directives_and_hex_exports(self) -> None:
        src = """
        .data
        .org 0x010
        arr:
            .word 10, -5, 0xFFF
        .text
        main:
            LI t0, arr
            LW a0, 1(t0)
            LI s0, 0xFFF
            SW a0, 0(s0)
            HALT
        """
        res = assemble(src)
        self.assertEqual(res.labels["arr"], 0x010)
        self.assertEqual(res.labels["main"], 0)
        self.assertEqual(res.dmem[0x011], (-5) & 0xFFFF)
        self.assertTrue(res.to_logisim_v2_raw("imem").startswith("v2.0 raw\n"))
        self.assertTrue(res.to_logisim_v3_words("dmem").startswith("v3.0 hex words plain\n"))
        sim = SingleCycleSim(res.imem, res.dmem).run()
        self.assertEqual(sim.out_log, [(-5) & 0xFFFF])


class TestSimulators(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.programs = {}
        for path in sorted(glob.glob(str(ROOT_DIR / "programs" / "*.asm"))):
            stem = Path(path).stem
            with open(path, encoding="utf-8") as f:
                cls.programs[stem] = assemble(f.read())

    def test_all_programs_all_configs_exact_parity(self) -> None:
        self.assertEqual(set(self.programs.keys()), set(EXPECTED_OUTPUTS.keys()))
        all_results = {}
        for name, asm_res in self.programs.items():
            runs = run_all_configs(asm_res.imem, asm_res.dmem)
            all_results[name] = runs
            sc = runs["Single-Cycle"]
            self.assertTrue(sc.halted, f"{name} Single-Cycle did not halt")
            self.assertEqual(sc.out_log, EXPECTED_OUTPUTS[name], f"{name} unexpected output log")

            for cfg_name, res in runs.items():
                with self.subTest(program=name, config=cfg_name):
                    self.assertTrue(res.halted, f"{name} [{cfg_name}] did not halt")
                    self.assertEqual(res.out_log, sc.out_log, f"{name} [{cfg_name}] out_log mismatch")
                    self.assertEqual(res.regs, sc.regs, f"{name} [{cfg_name}] regs mismatch")
                    self.assertEqual(res.instructions, sc.instructions, f"{name} [{cfg_name}] dynamic insn count mismatch")

        # Key microarchitectural assertions
        self.assertEqual(all_results["T1_raw_forwarding"]["B: +Fwd + Load-Use + Static-NT"].raw_stalls, 0)
        self.assertGreater(all_results["T1_raw_forwarding"]["A: No-Fwd + Static-NT"].raw_stalls, 0)
        self.assertEqual(all_results["T2_load_use_stall"]["B: +Fwd + Load-Use + Static-NT"].load_use_stalls, 2)

        # 2-bit predictor beats 1-bit on alternating nested branch stress
        t6_c1 = all_results["T6_branch_stress"]["C1: +Fwd + 1-Bit Predictor"]
        t6_c2 = all_results["T6_branch_stress"]["C2: +Fwd + 2-Bit Predictor"]
        self.assertLess(t6_c2.branch_mispredicts, t6_c1.branch_mispredicts)

        # BTB cuts cycles on branch-heavy loops vs non-BTB C2
        for prog in ("T3_array_sum", "T4_fibonacci", "T5_bubble_sort", "T6_branch_stress"):
            self.assertLess(
                all_results[prog]["D: +2-Bit + BTB (0-cyc taken)"].cycles,
                all_results[prog]["C2: +Fwd + 2-Bit Predictor"].cycles,
            )

        # L1 D-Cache serves real hits on memory workloads
        t5_cache = all_results["T5_bubble_sort"]["E: +2-Bit + L1 Cache (4-cyc RAM)"]
        self.assertGreater(t5_cache.cache_reads, 0)
        self.assertGreater(t5_cache.cache_read_hits, 0)

        # HW MUL outperforms SW shift-add MUL while giving identical dot product
        t8a_c2 = all_results["T8a_hw_mul"]["C2: +Fwd + 2-Bit Predictor"]
        t8b_c2 = all_results["T8b_sw_mul"]["C2: +Fwd + 2-Bit Predictor"]
        self.assertEqual(t8a_c2.out_log, t8b_c2.out_log)
        self.assertLess(t8a_c2.instructions, t8b_c2.instructions)
        self.assertLess(t8a_c2.cycles, t8b_c2.cycles)


class TestCircuitsXMLAndAPI(unittest.TestCase):
    def test_xml_artifacts_valid(self) -> None:
        cpusim_tree = ET.parse(ROOT_DIR / "circuits" / "rv16_cpusim.cpu")
        self.assertEqual(cpusim_tree.getroot().tag, "Machine")

        sc_tree = ET.parse(ROOT_DIR / "circuits" / "rv16_single_cycle.circ")
        sc_names = {c.attrib.get("name") for c in sc_tree.getroot().findall("circuit")}
        self.assertIn("main", sc_names)

        pipe_tree = ET.parse(ROOT_DIR / "circuits" / "rv16_pipelined.circ")
        pipe_names = {c.attrib.get("name") for c in pipe_tree.getroot().findall("circuit")}
        for expected in (
            "main",
            "RV16_Pipe_Core",
            "Config_A_NoFwd",
            "Config_B_Fwd_StaticNT",
            "Config_C1_1Bit",
            "Config_D_BTB",
            "Config_E_Cache",
            "MultiCycleMul16",
            "L1DataCache16",
            "BranchPred8x2",
            "RegFile8x16",
            "ALU16",
            "Decoder16",
        ):
            self.assertIn(expected, pipe_names)

    def test_fastapi_endpoints(self) -> None:
        def asgi_call(method: str, path: str, json_body: dict | None = None):
            async def _run():
                body_bytes = json.dumps(json_body).encode("utf-8") if json_body is not None else b""
                headers = [(b"content-type", b"application/json")] if json_body is not None else []
                sent = False
                done = asyncio.Event()
                status_code = 500
                chunks = []

                async def receive():
                    nonlocal sent
                    if not sent:
                        sent = True
                        return {"type": "http.request", "body": body_bytes, "more_body": False}
                    await done.wait()
                    return {"type": "http.disconnect"}

                async def send(msg):
                    nonlocal status_code
                    if msg["type"] == "http.response.start":
                        status_code = msg["status"]
                    elif msg["type"] == "http.response.body":
                        chunks.append(msg.get("body", b""))
                        if not msg.get("more_body", False):
                            done.set()

                scope = {
                    "type": "http",
                    "asgi": {"version": "3.0"},
                    "http_version": "1.1",
                    "method": method,
                    "scheme": "http",
                    "path": path,
                    "raw_path": path.encode("ascii"),
                    "query_string": b"",
                    "headers": headers,
                    "server": ("testserver", 80),
                    "client": ("127.0.0.1", 12345),
                }
                await app(scope, receive, send)
                return status_code, b"".join(chunks).decode("utf-8", errors="replace")

            return asyncio.run(_run())

        status, html = asgi_call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("RV16-Pipe", html)

        for asset in ("/static/styles.css", "/static/svg_datapath.js", "/static/app.js"):
            a_status, a_body = asgi_call("GET", asset)
            self.assertEqual(a_status, 200, f"Static asset {asset} failed")
            self.assertGreater(len(a_body), 500, f"Static asset {asset} unexpectedly small")

        status, presets_raw = asgi_call("GET", "/api/presets")
        self.assertEqual(status, 200)
        pdata = json.loads(presets_raw)
        self.assertEqual(len(pdata["presets"]), 9)

        t5_src = next(p["source"] for p in pdata["presets"] if p["id"] == "T5_bubble_sort")
        status, sim_raw = asgi_call(
            "POST",
            "/api/simulate",
            {
                "source": t5_src,
                "baseline_mode": "multicycle",
                "forwarding": True,
                "branch_mode": "two_bit",
                "use_btb": True,
                "hw_mul": True,
                "mul_cycles": 16,
                "use_cache": True,
                "ram_latency": 4,
            },
        )
        self.assertEqual(status, 200)
        payload = json.loads(sim_raw)
        self.assertEqual(payload["pipeline"]["out_log"], EXPECTED_OUTPUTS["T5_bubble_sort"])
        self.assertEqual(payload["baseline"]["out_log"], EXPECTED_OUTPUTS["T5_bubble_sort"])
        self.assertGreater(len(payload["pipeline"]["trace"]), 0)
        first_pipe_frame = payload["pipeline"]["trace"][0]
        for key in ("stages", "btb", "cache", "mul_state", "counters", "dmem", "regs"):
            self.assertIn(key, first_pipe_frame)

        bad_status, _ = asgi_call("POST", "/api/simulate", {"source": "BADOP x1, x2"})
        self.assertEqual(bad_status, 400)

        if find_logisim_exe() and os.environ.get("RV16_SKIP_LOGISIM") != "1":
            t1_src = next(p["source"] for p in pdata["presets"] if p["id"] == "T1_raw_forwarding")
            v_status, v_raw = asgi_call(
                "POST",
                "/api/verify-logisim",
                {"source": t1_src, "forwarding": True, "branch_mode": "two_bit", "use_btb": False, "use_cache": False},
            )
            self.assertEqual(v_status, 200)
            v_payload = json.loads(v_raw)
            self.assertTrue(v_payload["all_matched"])


class TestLogisimHardwareParity(unittest.TestCase):
    @unittest.skipIf(os.environ.get("RV16_SKIP_LOGISIM") == "1", "Skipped via RV16_SKIP_LOGISIM=1")
    def test_all_programs_across_all_logisim_circuits(self) -> None:
        exe = find_logisim_exe()
        self.assertIsNotNone(exe, "logisim-evolution.exe not found")

        sc_circ = str(ROOT_DIR / "circuits" / "rv16_single_cycle.circ")
        pipe_circ = str(ROOT_DIR / "circuits" / "rv16_pipelined.circ")

        hw_configs = [
            ("Single-Cycle", sc_circ, "main", False, None),
            ("C2 (main)", pipe_circ, "main", True, PipelineConfig(forwarding=True, branch_mode="two_bit")),
            ("Config_A_NoFwd", pipe_circ, "Config_A_NoFwd", True, PipelineConfig(forwarding=False, branch_mode="static_nt")),
            ("Config_B_Fwd_StaticNT", pipe_circ, "Config_B_Fwd_StaticNT", True, PipelineConfig(forwarding=True, branch_mode="static_nt")),
            ("Config_C1_1Bit", pipe_circ, "Config_C1_1Bit", True, PipelineConfig(forwarding=True, branch_mode="one_bit")),
            ("Config_D_BTB", pipe_circ, "Config_D_BTB", True, PipelineConfig(forwarding=True, branch_mode="two_bit", use_btb=True)),
            ("Config_E_Cache", pipe_circ, "Config_E_Cache", True, PipelineConfig(forwarding=True, branch_mode="two_bit", use_cache=True)),
        ]

        for path in sorted(glob.glob(str(ROOT_DIR / "programs" / "*.asm"))):
            prog_name = Path(path).stem
            with open(path, encoding="utf-8") as f:
                asm_res = assemble(f.read())

            for label, circ_path, toplevel, is_pipe, cfg in hw_configs:
                # Abort the matrix on a launcher failure. Only result mismatches are subtests.
                if not is_pipe:
                    sim = SingleCycleSim(asm_res.imem, asm_res.dmem).run()
                else:
                    sim = PipelinedSim(asm_res.imem, asm_res.dmem, cfg).run()

                hw = run_logisim_circuit(
                    circ_path,
                    asm_res,
                    toplevel=toplevel,
                    is_pipelined=is_pipe,
                    timeout=30,
                )
                with self.subTest(program=prog_name, hardware=label):
                    self.assertTrue(hw.halted, f"{prog_name} [{label}] hardware did not halt")
                    self.assertEqual(hw.cycles, sim.cycles, f"{prog_name} [{label}] cycle mismatch")
                    self.assertEqual(hw.regs, sim.regs, f"{prog_name} [{label}] register mismatch")
                    expected_out = sim.out_log[-1] if sim.out_log else 0
                    self.assertEqual(hw.out_port, expected_out, f"{prog_name} [{label}] OutPort mismatch")
                    if is_pipe:
                        self.assertEqual(hw.mispredicts, sim.branch_mispredicts, f"{prog_name} [{label}] mispredict mismatch")
                        if cfg and cfg.use_cache:
                            self.assertEqual(hw.cache_hits, sim.cache_read_hits, f"{prog_name} [{label}] cache hits mismatch")


if __name__ == "__main__":
    unittest.main(verbosity=2)
