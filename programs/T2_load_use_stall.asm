# T2: Load-Use Hazard Detection (LW->ADD and LW->SW)
# Expected: x3 = 34, DMEM[0x012] = 25, x5 = 59, OutPort = [59], load_use_stalls = 2

.data
.org 0x010
vals:
    .word 17, 25, 0

.text
main:
    LI   x1, 0x010
    LW   x2, 0(x1)          # x2 = 17
    ADD  x3, x2, x2         # Stall 1: LW->ADD load-use; x3 = 34
    LW   x4, 1(x1)          # x4 = 25
    SW   x4, 2(x1)          # Stall 2: LW->SW store-data load-use; DMEM[0x012] = 25
    LW   x5, 2(x1)          # x5 = 25
    NOP                     # 1-cycle gap -> MEM->EX forwarding (0 stalls)
    ADD  x5, x5, x3         # x5 = 25 + 34 = 59
    LI   x6, 0xFFF
    SW   x5, 0(x6)          # emit 59
    HALT
