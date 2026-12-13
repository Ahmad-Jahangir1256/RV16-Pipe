# T1: Dependent ALU Chain (EX->EX and MEM->EX RAW Forwarding)
# Expected: x5 = 33 (0x0021), OutPort(0xFFF) = [33], 0 load-use stalls

.text
main:
    ADDI x1, x0, 10         # x1 = 10
    ADDI x2, x0, 3          # x2 = 3
    ADD  x3, x1, x2         # x3 = 13 (RAW dist 1 & 2)
    SUB  x4, x3, x2         # x4 = 10 (EX->EX on x3)
    AND  x5, x3, x4         # x5 = 13 & 10 = 8
    OR   x5, x5, x2         # x5 = 8 | 3 = 11
    XOR  x5, x5, x1         # x5 = 11 ^ 10 = 1
    SLL  x5, x5, x2         # x5 = 1 << 3 = 8
    ADDI x5, x5, 25         # x5 = 33
    LI   x6, 0xFFF          # MMIO output port
    SW   x5, 0(x6)          # emit 33
    HALT
