# T8a: Vector Dot Product using Hardware MUL (Multi-Cycle EX Unit)
# A = [3, 7, 11, 15], B = [5, 9, 13, 17]
# Dot product = 15 + 63 + 143 + 255 = 476 (0x01DC)

.data
.org 0x010
vec_a:
    .word 3, 7, 11, 15
vec_b:
    .word 5, 9, 13, 17

.text
main:
    LI   x1, 0x010          # &vec_a
    LI   x2, 0x014          # &vec_b
    ADDI x3, x0, 4          # count = 4
    ADDI x5, x0, 0          # sum = 0

dot_loop:
    LW   x4, 0(x1)          # a[i]
    LW   x6, 0(x2)          # b[i]
    MUL  x7, x4, x6         # hardware multi-cycle MUL
    ADD  x5, x5, x7         # sum += a[i] * b[i]
    ADDI x1, x1, 1
    ADDI x2, x2, 1
    ADDI x3, x3, -1
    BNE  x3, x0, dot_loop

    LI   x6, 0xFFF
    SW   x5, 0(x6)          # emit 476
    HALT
