# RV16-Pipe presentation guide

## Running order and setup

Ahmad Jahangir  /  CSL 327  /  Target time 9 minutes 5 seconds

Read the quoted paragraphs aloud. The teal cues are actions for you. Rehearse the transitions once with a timer. Keep this guide on paper or a second screen.

### Before the audience arrives

1. On the prepared Windows laptop, double-click Start-RV16.exe in the project folder. Allow about 15 seconds. Keep only the updated Live.circ window open. It has a tall processor block and straight wires.

2. Check that CPU Sim shows RV16.cpu and common.a. The first line must read ADDI 516. In Logisim, select main, turn ticks off and reset with Ctrl+R. Confirm cycles start at zero.

3. In the browser, choose Demo · Four-pass loop at http://127.0.0.1:8765/. The first instruction ends in 4. Know where Step Forward and Jump to Halted End are.

4. Put the slideshow and demo windows on the audience display. Test Alt+Tab. Open submission/RV16-Pipe.pptx and press F5. Keep Slides.pdf and demo/CPU-Sim.cmd available as backups.

### Where to switch

**0:00–5:15**   Stay in PowerPoint for slides 1–7.

**5:15–5:40**   Slide 8. Ask for a prediction before leaving the slide.

**5:40–6:10**   CPU Sim. Show console output 24.

**6:10–6:55**   Logisim. Show x1 = 0, x2 = x5 = 24 and cycle 26.

**6:55–7:30**   Workbench. Step through the pipeline, then jump to halt.

**7:30–8:20**   Return to slide 8, advance to 9, then change 4 to 5 in the workbench.

**8:20–9:05**   Return to slide 9 and advance to 10. Finish and invite questions.

## From assembly to a working processor

### Slide 1   /   0:00–0:35   /   RV16-Pipe

**Face the audience. Pause after the question.**

> Assalamualaikum, everyone. I'm Ahmad Jahangir. My project is RV16-Pipe, a 16-bit processor I designed and simulated.

> Imagine a program that takes 35 clock cycles. If I could bring that down to 17, how would I prove the processor still gave the right answer?

> I'll show you where I removed unnecessary waiting, where I deliberately kept a delay, and how I checked the result in two simulators.

### Slide 2   /   0:35–1:20   /   What I built

**Advance. Point down the three rows as you name each tool.**

> My processor runs assembly programs. I designed a small instruction set inspired by RISC-V and wrote an assembler that converts each instruction into a 16-bit machine word.

> Take the instruction that sets a counter to four. My assembler encodes it as hexadecimal 2204. CPU Sim shows me how the processor reads that instruction and changes a register.

> In Logisim, I built the registers, memory, arithmetic unit and control logic. I also built a workbench so I could follow a program one clock cycle at a time. Let me show you what happens in one cycle.

### Slide 3   /   1:20–2:05   /   Five stages

**Advance. Trace the first row across, then point down the cycle 3 column.**

> Think of an assembly line. Different stations work on different items at the same time. Here, each item is an instruction.

> Fetch reads it. Decode identifies the operation and reads registers. Execute performs the calculation. Memory handles a load or store. Writeback saves a register result when needed.

> Look at cycle three. The first instruction is executing while the second is decoding. Once the pipeline fills, ideally one instruction can finish every cycle. But what if the second instruction needs the result of the first?

## Why fewer cycles matter

### Slide 4   /   2:05–2:50   /   A dependency on x3

**Advance. Point first to the destination x3 in ADD and then to the source x3 in SUB.**

> Suppose x1 holds ten and x2 holds three. ADD produces thirteen. The next instruction needs that thirteen to subtract three and get ten.

> The problem is timing. SUB can read x3 while the register still holds its old value. That's a read-after-write hazard.

> I could make SUB wait until ADD writes back. But the arithmetic unit has already calculated thirteen. I added a path that sends it directly to the next calculation. That's forwarding.

> These two lines are part of a longer arithmetic test. How much difference did that extra path make?

### Slide 5   /   2:50–3:35   /   Comparing the two runs

**Advance. Point to 35, then 17. Pause and point to 33.**

> I ran the same program twice with the same branch prediction setting. I changed only forwarding.

> Without forwarding, it took 35 cycles. With forwarding, it took 17. Both runs produced 33. That's the answer from the entire program, including the operations after the two lines we just saw.

> I saved 18 cycles, about 51 percent on this benchmark. To say how many seconds I saved, I'd also need to measure the clock period.

> There's a limit to forwarding, though. What if the value I want hasn't arrived yet?

### Keep the three results separate

**T1 returns 33.** The short ADD and SUB example explains the dependency. The full arithmetic chain gives the benchmark result.

**T2 returns 59.** The next slide shows a different program that checks load dependencies.

**The live loop returns 24.** This is the program you'll run on slide 8.

## Two cases where timing protects the result

### Slide 6   /   3:35–4:30   /   Load and store

**Advance. Point to the risk, then the fix, then the check.**

> Imagine addressing an envelope correctly but putting the wrong letter inside. A store also needs two things, the correct address and the correct value.

> In this test a load brings 25 into x4. The next instruction wants to store x4 somewhere else. The address is ready, but the value is still coming from memory. The processor could write the old x4 to the correct location.

> I made the controller check the register supplying the store data. When it depends on a pending load, fetch and decode pause for one cycle while the load moves forward.

> This test needs two pauses. One protects an addition and one protects the store. The program reads 25 back, adds 34 and gives the expected result of 59.

### Slide 7   /   4:30–5:15   /   Finishing the final write

**Advance. Point to SW before pointing to HALT.**

> Even stopping the processor takes some care. We're back to the arithmetic program that produces 33. The last store sends 33 to the output port. HALT comes immediately after it.

> When HALT reaches decode, that older store may still be executing. Stopping the clock right there could lose the final result.

> I stop fetching new instructions and let the older ones finish. The processor signals halt when HALT reaches writeback. This is called draining the pipeline.

> Now let's run a different program and check its result together.

**Advance to slide 8. Stay in PowerPoint until the audience predicts the answer.**

## Live demo   /   CPU Sim and Logisim

### Slide 8   /   5:15–5:40   /   Ask for a prediction

**Trace the rows in the table. Leave the question mark visible.**

> The counter starts at four. Each pass adds six to x5, subtracts one from x1 and repeats if x1 is nonzero. Finally, the processor stores the sum at memory word 20 and loads it into x2. What should x2 contain?

**Pause for two seconds. If nobody answers, say “Four sixes make 24. Let's check.”**

### 5:40–6:10   /   Alt+Tab to CPU Sim

**Show common.a. Reset the machine if needed. From Execute, assemble, load and run. Point to the console.**

> The numbers here are packed operand fields. The first line, ADDI 516, sets the counter to four. This is the same program we just read on the slide.

> The console prints 24 after the load. Now let's see what happens when the instructions overlap in the circuit.

**If the editor fails, run demo/CPU-Sim.cmd. Show “Output: 24” and “Execution halted.”**

### 6:10–6:55   /   Alt+Tab to Logisim

**Select main in Live.circ. With ticks off, press Ctrl+R to reset. Point to x1, x5 and x2. Press Ctrl+K once to start ticks.**

> Watch these three registers. The counter in x1 falls, the sum in x5 rises, and x2 gets the value read back from memory. The updates happen at different cycles because the instructions overlap.

**At halt, turn ticks off with Ctrl+K. Point to Cycles, x1, x5 and x2.**

> We finished at cycle 26. The counter is zero. The sum is 24, and the register loaded from memory also contains 24. The output port stays zero because this program writes to ordinary RAM.

> Following individual wires can be difficult, so I built a workbench that lets me slow this down.

## Live demo   /   The workbench and the edit

### 6:55–7:30   /   Alt+Tab to the workbench

**Select Demo · Four-pass loop. Use Return to first cycle and Step Forward until cycle 6. Point to the branch redirect and bypass path.**

> Each colored stage shows the instruction currently passing through it. Here the branch sends execution back to the loop. The bypass path shows how a later operation gets a result directly.

**Click Jump to Halted End. Show Registers and non-zero data memory.**

> The workbench shows 24 in x5, x2 and RAM word 20. The address is hexadecimal 014, which is decimal 20. The value stored there is hexadecimal 0018, which is decimal 24.

### Slide 9   /   7:30–7:50   /   Compare the displays

**Alt+Tab back to the slideshow on slide 8. Press Right once. Point to the two results.**

> CPU Sim printed 24. The low eight bits in Logisim read 00011000. The two active bits represent sixteen and eight. They agree. What would happen if I changed the loop count from four to five?

### 7:50–8:20   /   Alt+Tab back to the workbench

**In the first ADDI only, change the final 4 to 5. Leave the increment at 6.**

ADDI x1, x0, 4   becomes   ADDI x1, x0, 5

> I'm changing one operand. We now expect five groups of six, so the new answer should be 30.

**Click Assemble & run, then Jump to Halted End. Check x2, x5 and RAM word 20 before speaking.**

> The workbench now shows 30 in both registers and memory. One change to the program produced the new result we predicted.

**Return to slide 9 with Alt+Tab. Press Right once. Restore the original 4 after the talk.**

## Closing and recovery plan

### Slide 10   /   8:20–9:05   /   Evidence beyond one loop

**Point to 9, 7 and 63. Look up before the final paragraph.**

> One loop can't exercise every decision in my controller. I tested nine programs covering arithmetic, memory, branches, sorting, Fibonacci and multiplication.

> I compared one single-cycle circuit and six pipeline configurations against matching Python models. All 63 runs agreed on the checks shown here, including halt, cycle count, register values and final output.

> The biggest lesson was knowing when to wait. I saved 18 cycles by forwarding a ready result. I kept a delay when data was still arriving. And I let the final write finish before stopping the processor.

> Thank you. I'm happy to take questions.

**Leave slide 10 on screen. Let the instructor speak first.**

### If something goes wrong

**CPU Sim shows a different answer.** Confirm RV16.cpu and common.a are loaded. Restore ADDI 516, reset and rerun. If needed, use the console launcher.

**Logisim fails to open.** Use the prepared workbench and slide 9. Say “The circuit isn't opening live, so I'll show the saved Logisim result alongside the visualization.” The saved trace is demo/common.txt.

**The circuit runs too fast.** Stop ticks, reset, choose a slower tick frequency in Simulate, then resume. If it has already halted, explain the final values first.

**The browser is unavailable.** Stay with the two simulators. Change the first CPU Sim operand to 517, reset, assemble, load and run. Expect 30. Restore 516 without overwriting the original file.

**Time is short.** Keep both simulator runs. Ask for the five-pass prediction verbally and go straight to slide 10. Never describe a prediction as an observed result.

## Viva   /   Short answers to rehearse

### 1. Is this a standard RISC-V processor?

It uses my own 16-bit encoding inspired by RISC-V. Standard RISC-V binaries cannot run directly on it.

### 2. Why choose 16 bits?

It kept the circuit manageable while supporting arithmetic, branches and memory access. Three register bits select one of eight registers. A 12-bit address selects one of 4,096 words in each memory.

### 3. How do the two simulators differ?

CPU Sim follows microinstructions sequentially. Logisim models the digital circuit and overlapping stages. I compare program results across them. Pipeline cycle counts come from the circuit.

### 4. What did you build yourself?

I designed the instruction encoding, wrote the assembler and reference models, built the simulated processor and created a workbench to inspect its execution. My tests compare the designs on the same workloads.

### 5. Why can a store need a stall?

The address can be ready before the value. I check the register that supplies the store data as well as the base address. In T2 the load supplies 25 to the following store.

### 6. Why can't forwarding solve every dependency?

A load computes the address before memory returns the data. The controller holds fetch and decode and inserts an empty execute slot, called a bubble. The older load continues.

### 7. What does branch prediction do?

It guesses the next path before the branch resolves. On T6, static prediction missed 21 times, one-bit missed 13 and two-bit missed 9. A strongly taken two-bit counter still predicts taken after one unexpected exit.

### 8. What happens after a wrong prediction?

The processor discards younger instructions on the wrong path and redirects the program counter. Those instructions must not change registers or memory.

## Viva   /   Numbers and live changes

### 9. Why read into x2 if x5 already contains 24?

x5 holds the arithmetic result. Loading into a separate register checks the memory path. The store targets word 20. The output port is mapped to 0xFFF, so it remains zero.

### 10. Why does CPU Sim show ADDI 516?

The complete word is 0x2204. The leading 2 selects ADDI. The remaining operand field is 0x204, or 516 decimal. It encodes destination x1, source x0 and immediate 4.

### 11. Does halving the cycle count prove twice the speed?

Execution time equals cycles multiplied by clock period. T1 used 18 fewer cycles out of 35, a 51.4 percent reduction. Extra forwarding logic can affect clock period, so I would need physical timing measurements.

### 12. What would you improve next?

I would implement the design on an FPGA, measure clock frequency and compare hardware cost against the cycle savings from forwarding and prediction.

### If the instructor requests a change in both tools

**CPU Sim.** Change ADDI 516 to ADDI 517. Reset, assemble, load and run.

**Logisim.** Stop ticks. Enter the core, edit the first IMEM word from 2204 to 2205, return to main and reset. Start ticks. Expect 30, or 0x001E. Restore the original word and operand, or reopen the originals without saving changes.

### Last-minute memory check

**T1**   35 to 17 cycles. Both runs output 33. The two-line example alone produces 10.

**T2**   Two stalls. Read back 25, add 34 and get 59.

**T6**   Static to two-bit prediction reduces cycles from 134 to 127.

**Live loop**   4 passes, 26 cycles, x1 = 0, x2 = x5 = 24. Five passes give 30.

**Switches**   Slide 8 / CPU Sim / Logisim / Workbench / Slide 9 / Workbench / Slide 10.
