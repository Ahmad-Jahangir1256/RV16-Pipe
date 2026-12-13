# T3: Sum of 8-Element Array
# Expected: x5 = 138 (0x008A), OutPort = [138]

.data
.org 0x010
arr:
    .word 12, 25, 7, 19, 31, 4, 18, 22

.text
main:
    LI   x1, 0x010          # pointer
    ADDI x2, x0, 8          # remaining count
    ADDI x5, x0, 0          # sum = 0

loop:
    LW   x3, 0(x1)          # load element
    ADDI x1, x1, 1          # advance pointer (also breaks load-use!)
    ADD  x5, x5, x3         # sum += elem
    ADDI x2, x2, -1         # count--
    BNE  x2, x0, loop

    LI   x6, 0xFFF
    SW   x5, 0(x6)          # emit 138
    HALT
