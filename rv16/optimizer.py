"""Conservative RV16 rewrites, checked from reset on the supplied memory image."""
import re
from collections import Counter
from dataclasses import replace

from .assembler import assemble
from .isa import decode_instruction, s16
from .simulator import _exec_alu, PipelineConfig, PipelinedSim, SingleCycleSim


def _state(run):
    return run.halted, run.regs, run.dmem, run.out_log


def _rewrite(source, image):
    entries = image.entries
    lines = source.splitlines()
    ops = [decode_instruction(e.word) for e in entries]
    if not ops or any(e.addr != i or image.imem[i] != e.word
                      for i, e in enumerate(entries)):
        return source, []
    # Exclude computed jumps and code layouts with unlisted machine words.
    if any(o.is_jump or o.is_jalr for o in ops) or any(image.imem[len(ops):]):
        return source, []
    branches = [(i, o) for i, o in enumerate(ops) if o.is_branch]
    edits = []
    counts = Counter(e.line_no for e in entries)
    protected = {i for i, e in enumerate(entries) if counts[e.line_no] > 1}

    def change(i, command):
        line = entries[i].line_no - 1
        prefix = re.split(r'#|;|//', lines[line])[0]
        head = prefix[:prefix.rfind(':') + 1]
        lines[line] = head + '    ' + command

    if branches:
        # Only a single back edge, with no alternate entry into the body.
        if len(branches) != 1:
            return source, []
        i, branch = branches[0]
        if i < 3 or branch.mnemonic != 'BNE' or branch.imm >= -1 or branch.rs2:
            return source, []
        start = i + 1 + branch.imm
        if start < 1 or protected.intersection(range(start, i+1)):
            return source, []
        if branch.imm != -3:
            # Unroll a single fixed-count loop. Preserve all memory operations.
            c = branch.rs1
            dec = ops[i-1]
            if not (c and dec.mnemonic == 'ADDI' and dec.rd == dec.rs1 == c
                    and dec.imm == -1 and start < i-1):
                return source, []
            init = next((o for o in reversed(ops[:start]) if o.reg_write and o.rd == c), None)
            if not (init and init.mnemonic == 'ADDI' and init.rs1 == 0 and 2 <= init.imm <= 16):
                return source, []
            body = ops[start:i-1]
            if any(o.is_halt or o.rd == c and o.reg_write or
                   o.reads_rs1 and o.rs1 == c or o.reads_rs2 and o.rs2 == c for o in body):
                return source, []
            if len(body)*init.imm > 256:
                return source, []
            commands = [entries[j].asm for j in range(start,i-1)] * init.imm
            commands.append(f'ADDI x{c}, x0, 0')
            change(start, '\n    '.join(commands))
            for j in range(start+1,i+1):
                change(j, '')
            return '\n'.join(lines), [f'Unrolled {init.imm} passes and removed loop control.']
        if i-3 in protected:
            return source, []
        init, add, dec = ops[i-3:i]
        c = branch.rs1
        if not (c and init.mnemonic == add.mnemonic == dec.mnemonic == 'ADDI'
                and init.rd == dec.rd == dec.rs1 == c and init.rs1 == 0
                and dec.imm == -1 and init.imm > 1 and add.rd == add.rs1
                and add.rd not in (0, c)):
            return source, []
        # Batch an exact divisor so no remainder path or rounding is required.
        for batch in range(init.imm, 1, -1):
            delta = batch * add.imm
            if init.imm % batch == 0 and -32 <= delta <= 31:
                change(i-2, f'ADDI x{add.rd}, x{add.rd}, {delta}')
                change(i-1, f'ADDI x{c}, x{c}, -{batch}')
                edits.append(f'Combined {batch} additions per pass. Loop passes fell from '
                             f'{init.imm} to {init.imm // batch}.')
                break
    else:
        # No control transfers. Keep every final register and every memory
        # operation live. Never delete just one word of a pseudo-instruction.
        if re.search(r'(?im)^\s*\.(org|word)\b', source):
            return source, []
        # Propagate only constants produced by instructions. Loads stay unknown.
        known = {0: 0}
        folded = 0
        for j, o in enumerate(ops):
            if not o.reg_write or not o.rd:
                continue
            if (o.mem_read or (o.reads_rs1 and o.rs1 not in known)
                    or (o.reads_rs2 and o.rs2 not in known)):
                known.pop(o.rd, None)
                continue
            value = _exec_alu(o, known.get(o.rs1,0), known.get(o.rs2,0), j)
            known[o.rd] = value
            if (j not in protected and -32 <= s16(value) <= 31
                    and (o.rs1 or o.rs2) and not o.is_lui):
                change(j, f'ADDI x{o.rd}, x0, {s16(value)}')
                folded += 1
        if folded:
            edits.append(f'Folded {folded} constant calculations.')
            image = assemble('\n'.join(lines))
            ops = [decode_instruction(e.word) for e in image.entries]
        # Fuse adjacent immediate additions if the sum still fits signed 6 bits.
        # Removing the later line leaves the first register source intact.
        fused = set()
        for j in range(1, len(ops)):
            if j-1 in fused or j in protected or j-1 in protected:
                continue
            first, second = ops[j-1:j+1]
            total = first.imm + second.imm
            if (first.mnemonic == second.mnemonic == 'ADDI'
                    and first.rd == second.rd == second.rs1 and first.rd
                    and -32 <= total <= 31):
                change(j-1, f'ADDI x{first.rd}, x{first.rs1}, {total}')
                change(j, '')
                fused.add(j)
        if fused:
            edits.append(f'Fused {len(fused)} adjacent ADDI pairs.')
        live = set(range(1, 8))
        removed = 0
        for i in reversed(range(len(ops))):
            if i in fused:
                continue
            o = ops[i]
            redundant = (i+1 not in fused and o.mnemonic == 'ADDI' and o.rd == o.rs1 and o.imm == 0)
            if i not in protected and o.reg_write and not o.mem_read and (redundant or o.rd not in live):
                change(i, '')
                removed += 1
                continue
            if o.reg_write:
                live.discard(o.rd)
            if o.reads_rs1:
                live.add(o.rs1)
            if o.reads_rs2:
                live.add(o.rs2)
        if removed:
            edits.append(f'Removed {removed} redundant register writes.')
    return ('\n'.join(l.rstrip() for l in lines) + '\n', edits) if edits else (source, [])


def optimize(source, config=None):
    cfg = replace(config or PipelineConfig(), max_cycles=5000)
    original = assemble(source)

    def measure(image):
        ref = SingleCycleSim(image.imem, image.dmem, max_cycles=5000, keep_trace=False).run()
        pipe = PipelinedSim(image.imem, image.dmem, cfg, keep_trace=False).run()
        if not ref.halted or not pipe.halted:
            raise ValueError('Program did not halt within 5,000 cycles.')
        if _state(ref) != _state(pipe):
            raise ValueError('Reference and pipeline disagree. Optimization blocked.')
        return pipe

    before = measure(original)
    result = dict(source=source, changed=False, before=before.cycles,
                  after=before.cycles, speedup=1, target_met=False,
                  reason='No faster verified rewrite found. Original retained.')
    candidate, edits = _rewrite(source, original)
    if not edits:
        return result
    try:
        after = measure(assemble(candidate))
    except ValueError:
        return result
    if _state(before) == _state(after) and after.cycles < before.cycles:
        result.update(source=candidate, changed=True, after=after.cycles,
                      speedup=before.cycles / after.cycles,
                      target_met=before.cycles >= 2 * after.cycles,
                      reason=' '.join(edits))
    return result
