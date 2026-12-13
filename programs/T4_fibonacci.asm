# T4: Fibonacci (First 10 Terms) with Stack & JAL/RET Subroutine
# Expected: DMEM[0x020..0x029] = [1,1,2,3,5,8,13,21,34,55], OutPort = same, x5 = 55

.text
main:
    LI   sp, 0xFFE          # initialize stack at 0xFFE
    LI   x1, 0x020          # output RAM array base
    ADDI x2, x0, 1          # a = 1
    ADDI x3, x0, 1          # b = 1
    ADDI x4, x0, 10         # count = 10

fib_loop:
    SW   x2, 0(x1)          # store term in RAM
    MV   x5, x2             # x5 holds latest emitted term
    CALL emit_word          # JAL subroutine writing x5 to 0xFFF
    ADD  x5, x2, x3         # next = a + b
    MV   x2, x3             # a = b
    MV   x3, x5             # b = next
    ADDI x1, x1, 1          # arr++
    ADDI x4, x4, -1         # count--
    BNE  x4, x0, fib_loop

    LW   x5, -1(x1)         # x5 = F(10) = 55
    HALT

emit_word:
    ADDI sp, sp, -1
    SW   x4, 0(sp)          # save x4 on stack
    LI   x4, 0xFFF
    SW   x5, 0(x4)          # write to MMIO OutPort
    LW   x4, 0(sp)          # restore x4
    ADDI sp, sp, 1
    RET
