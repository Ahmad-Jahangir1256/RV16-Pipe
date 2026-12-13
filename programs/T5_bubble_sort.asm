# T5: Bubble Sort of 8 Words
# Expected: DMEM[0x010..0x017] = [3, 8, 11, 15, 27, 42, 64, 89], OutPort = same, x5 = 89

.data
.org 0x010
arr:
    .word 42, 11, 89, 3, 27, 15, 64, 8

.text
main:
    ADDI x1, x0, 7          # outer = n - 1 = 7

outer_loop:
    BEQ  x1, x0, emit_sorted
    LI   x2, 0x010          # ptr = &arr[0]
    MV   x3, x1             # inner = outer

inner_loop:
    LW   x4, 0(x2)          # a = arr[j]
    LW   x5, 1(x2)          # b = arr[j+1]
    BLT  x5, x4, do_swap    # if b < a: swap
    J    no_swap

do_swap:
    SW   x5, 0(x2)
    SW   x4, 1(x2)

no_swap:
    ADDI x2, x2, 1
    ADDI x3, x3, -1
    BNE  x3, x0, inner_loop
    ADDI x1, x1, -1
    J    outer_loop

emit_sorted:
    LI   x2, 0x010
    ADDI x3, x0, 8
    LI   x6, 0xFFF

emit_loop:
    LW   x5, 0(x2)
    ADDI x2, x2, 1
    SW   x5, 0(x6)
    ADDI x3, x3, -1
    BNE  x3, x0, emit_loop
    HALT
