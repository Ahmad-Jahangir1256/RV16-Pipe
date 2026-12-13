# T8b: Vector Dot Product using Software Shift-and-Add Multiply
# Computes exact same dot product as T8a: [3, 7, 11, 15] . [5, 9, 13, 17] = 476 (0x01DC)

.data
.org 0x010
vec_a:
    .word 3, 7, 11, 15
vec_b:
    .word 5, 9, 13, 17

.text
main:
    LI   sp, 0xFFE
    LI   x1, 0x010          # &vec_a
    LI   x2, 0x014          # &vec_b
    ADDI x3, x0, 4          # count = 4
    ADDI x5, x0, 0          # sum = 0

dot_loop:
    ADDI sp, sp, -4
    SW   x1, 0(sp)
    SW   x2, 1(sp)
    SW   x3, 2(sp)
    SW   x5, 3(sp)

    LW   x1, 0(x1)          # arg a
    LW   x2, 0(x2)          # arg b
    CALL sw_mul             # returns product in x4

    LW   x1, 0(sp)
    LW   x2, 1(sp)
    LW   x3, 2(sp)
    LW   x5, 3(sp)
    ADDI sp, sp, 4

    ADD  x5, x5, x4         # sum += product
    ADDI x1, x1, 1
    ADDI x2, x2, 1
    ADDI x3, x3, -1
    BNE  x3, x0, dot_loop

    LI   x6, 0xFFF
    SW   x5, 0(x6)          # emit 476
    HALT

# sw_mul: multiplies x1 (multiplicand) by x2 (multiplier), result in x4 (uses x3, x5 as temps)
sw_mul:
    ADDI x4, x0, 0          # prod = 0
    ADDI x3, x0, 1          # shift amount = 1
sw_mul_loop:
    BEQ  x2, x0, sw_mul_done
    ANDI x5, x2, 1
    BEQ  x5, x0, sw_mul_skip
    ADD  x4, x4, x1
sw_mul_skip:
    SLL  x1, x1, x3         # a <<= 1
    SRL  x2, x2, x3         # b >>= 1
    J    sw_mul_loop
sw_mul_done:
    RET
