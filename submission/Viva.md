# RV16-Pipe rehearsal card

## Opening

Can a CPU finish the same program in fewer cycles and still get the right answer? I tested that question with a 16-bit processor. Watch for the number 24 when I run the same loop in two simulators.

## Follow the slides

| Slide | What to point to | What to explain |
|---|---|---|
| 1 | RV16-Pipe | RISC-V inspired, with a custom encoding. |
| 2 | Last six bits | 000100 is four. One more makes five. |
| 3 | Cycle 3 | The first instruction executes while the second decodes. |
| 4 | x3 | The next ALU instruction takes the result directly. T1 saves 18 cycles. |
| 5 | Wait | A load computes an address before memory supplies the data. |
| 6 | Exit | A single exit can reverse a one-bit guess. A two-bit counter can retain the earlier pattern. |
| 7 | Feedback paths | Forwarding serves a dependent instruction early. Writeback updates the register file. |
| 8 | Sum column | Pause the slides and run both tools. |
| 9 | 24 and 0018 | The address is 20. The value is 24. One hexadecimal sixteen plus eight equals 24. |
| 10 | Cycle counts | Compare one design change at a time. |

## Before speaking

Open Live.circ and Open-CPU-Sim.cmd in the demo folder. Keep simulation ticks off until slide 8. Use PowerPoint Presenter View to see the timed prompts. The PDF is a backup without notes.

## Live run

1. CPU Sim uses RV16.cpu and common.a. Reset, assemble, load and run. Point to console output 24. CPU-Sim.cmd also runs the same program in a terminal.
2. Logisim uses Live.circ with the loop already in ROM. In main, enable ticks. Watch x1 count down and x5 accumulate. At halt, stop ticks. Check Cycles = 26, x1 = 0, x5 = x2 = 0x0018. The display radix may differ.
3. For a live edit, change the first CPU Sim operand from 516 to 517. In Logisim enter the core and edit the first IMEM word from 2204 to 2205. Reset the registers and run again. Five additions give 30 (0x001E). Restore the original values or reopen the original files without saving.
4. If a launcher fails, stop after the first attempt. Use the recorded common.txt trace and slide 9 to explain the last verified run. Identify it as recorded evidence.

## Viva questions

**Why do you need a separate load into x2?** x5 already holds the sum before the store. Reading the same RAM location into another register tests the memory path.

**Why does OutPort show zero?** Only a store to 0xFFF produces port output. This demo writes ordinary RAM at decimal 20. CPU Sim prints the loaded value through an observation microinstruction.

**Why is the branch offset -3?** BNE is at word 3. Fetch has advanced the PC to 4. Returning to word 1 requires adding -3.

**Why can a store stall?** It needs both a base address and a value. Either can depend on a pending load.

**Why is the final PC ahead of HALT?** Fetch can advance before HALT reaches writeback. Younger work must not change architectural state.

**Do fewer cycles prove faster execution?** Time equals cycle count times clock period. The comparisons measure cycles. Physical delay needs separate timing analysis.

**What did you actually test?** Nine programs on seven Logisim configurations gave 63 comparisons. CPU Sim ran the same nine programs and the shared loop independently. Its checker compares all registers and every printed output event with the Python single-cycle model.

**What if someone asks about extra features?** The optional BTB stores targets, the cache exploits data reuse and the iterative multiplier trades multiple cycles for fewer instructions. Keep these for questions.

## Closing

Forwarding helped most on dependent arithmetic. Prediction helped on the branch-heavy loop. The readback test showed that both simulators preserved the same result.
