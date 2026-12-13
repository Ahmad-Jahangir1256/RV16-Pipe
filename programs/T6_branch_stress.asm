# T6: Branch Predictor Stress (Alternating T/NT + Biased Inner Loop)
# Exercises Static Not-Taken vs 1-Bit vs 2-Bit Saturating Counter predictors
# Expected: x5 = 24, OutPort = [24]

.text
main:
    ADDI x1, x0, 4          # outer = 4
    ADDI x5, x0, 0          # accumulator

outer:
    # Part A: Biased loop (taken 4 times, not-taken 1 time) -> 2-bit beats 1-bit on exit/re-entry!
    ADDI x2, x0, 5
inner_biased:
    ADDI x5, x5, 1
    ADDI x2, x2, -1
    BNE  x2, x0, inner_biased

    # Part B: Alternating parity check on outer (even -> add 2, odd -> skip)
    ANDI x3, x1, 1
    BNE  x3, x0, skip_even
    ADDI x5, x5, 2
skip_even:
    ADDI x1, x1, -1
    BNE  x1, x0, outer

    LI   x6, 0xFFF
    SW   x5, 0(x6)          # emit 4*5 + 2*2 = 24
    HALT
