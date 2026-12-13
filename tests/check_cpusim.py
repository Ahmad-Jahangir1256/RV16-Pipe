"""Verify CPU Sim console events and instrument HALT to read all eight registers."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rv16 import SingleCycleSim, assemble


def check(src, machine, code, readback=False):
    model = assemble(src.read_text(encoding='utf8'))
    ref = SingleCycleSim(model.imem, model.dmem).run()
    xml = machine.read_text(encoding='utf8')
    for i in reversed(range(8)):
        pos = xml.index('<IO ')
        xml = xml[:pos]+f'<IO name="probe{i}" id="probe{i}" direction="output" type="integer" buffer="x{i}" connection="[Console]"/>\n'+xml[pos:]
        pos = xml.index('>', xml.index('<MachineInstruction name="HALT"'))+1
        xml = xml[:pos]+f'<Microinstruction microRef="probe{i}"/>'+xml[pos:]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'observe.cpu'
        path.write_text(xml,encoding='utf8')
        proc = subprocess.run([os.getenv('JAVA8_EXE','java'),'-jar',os.environ['CPUSIM_JAR'],
                               '-m',path,'-t',code,'-c'], capture_output=True,text=True,timeout=15,check=True)
    values = [int(v)&65535 for v in re.findall(r'Output:\s*(-?\d+)',proc.stdout)]
    expected = [ref.dmem[20]] if readback else ref.out_log
    if values != expected+ref.regs or 'Execution halted' not in proc.stdout:
        raise AssertionError((src.name,expected,ref.regs,proc.stdout,proc.stderr))
    print(src.stem, 'output', expected, 'registers', ref.regs)


if __name__=='__main__':
    demo=ROOT/'demo'
    check(demo/'common.asm',demo/'RV16.cpu',demo/'common.a',True)
    for src in sorted((ROOT/'programs').glob('*.asm')):
        code=demo/'cpusim'/(src.stem+'.a')
        machine=code.with_suffix('.cpu')
        check(src,machine if machine.exists() else ROOT/'circuits/rv16_cpusim.cpu',code)
