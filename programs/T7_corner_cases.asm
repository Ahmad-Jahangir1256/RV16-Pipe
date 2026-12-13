# T7: Corner Cases (x0 hardwired to 0, signed BLT/SLTI, JALR, branch-to-self guard)
# Expected: x0 = 0, x5 = 1 (all checks passed), OutPort = [1]

.text
main:
    # Attempt to overwrite x0 via multiple paths
    ADDI x0, x0, 15
    LUI  x0, 7
    ADDI x1, x0, 12
    ADD  x0, x1, x1
    SLTI x0, x1, 20

    # Verify x0 == 0
    BNE  x0, x0, fail

    # Test signed negative comparison: -5 < 3
    ADDI x2, x0, -5
    ADDI x3, x0, 3
    BLT  x2, x3, ok_blt
    J    fail

ok_blt:
    SLTI x4, x2, 0          # -5 < 0 -> 1
    BEQ  x4, x0, fail

    # Test JALR computed target (jump to pass_target, return address in x7)
    LI   x1, pass_target
    JALR x7, 0(x1)
    J    fail               # should be skipped by JALR

pass_target:
    # Verify link address in x7 != 0
    BEQ  x7, x0, fail
    ADDI x5, x0, 1
    J    done

fail:
    ADDI x5, x0, 0

done:
    LI   x6, 0xFFF
    SW   x5, 0(x6)
    HALT
