.text
    ADDI x1, x0, 4
loop:
    ADDI x5, x5, 6
    ADDI x1, x1, -1
    BNE x1, x0, loop
    SW x5, 20(x0)
    LW x2, 20(x0)
    HALT
