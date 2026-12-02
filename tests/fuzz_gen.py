#!/usr/bin/env python3
"""
fuzz_gen.py — 지원하는 모든 명령/가상 명령/지시어를 무작위 피연산자로 섞은 .s 파일을 만든다.
llvm_compare.py 와 함께 쓰면 "모든 명령을 무작위 값으로 LLVM 과 대조" 하는 테스트가 된다.

사용법: python3 tests/fuzz_gen.py SEED N_INSTR > out.s
"""
import random
import sys

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(
    __import__("os").path.abspath(__file__))))
import rvasm  # noqa: E402

XR = list(rvasm._ABI) + [f"x{i}" for i in range(32)] + ["fp"]
FR = [f"f{i}" for i in range(32)] + list(rvasm._FABI)
CSRN = ["mstatus", "mie", "mtvec", "mscratch", "mepc", "mcause", "mtval", "mip",
        "mhartid", "fcsr", "frm", "fflags", "0x7C0", "0x340"]
RMS = ["rne", "rtz", "rdn", "rup", "rmm", "dyn"]


def gen(seed, n):
    R = random.Random(seed)
    x = lambda: R.choice(XR)          # noqa: E731
    f = lambda: R.choice(FR)          # noqa: E731
    i12 = lambda: R.randint(-2048, 2047)   # noqa: E731
    labels = [f"L{k}" for k in range(n // 8 + 2)]
    lab = lambda: R.choice(labels)    # noqa: E731
    out = [f"# fuzz seed={seed} n={n}",
           ".equ K_SMALL, 123", ".equ K_BIG, 0x12345FFF", ".set K_NEG, -77",
           "K_EXPR = (K_SMALL << 4) | 3",
           ".globl _start", ".text", "_start:", "1:", "2:"]
    placed = 0
    for k in range(n):
        if R.random() < 0.12 and placed < len(labels):
            out.append(f"{labels[placed]}:")
            placed += 1
        if R.random() < 0.03:
            out.append(f"{R.randint(1, 3)}:")
        c = R.randrange(40)
        if c < 4:
            op = R.choice(list(rvasm.R_OPS))
            out.append(f"  {op} {x()}, {x()}, {x()}")
        elif c < 7:
            op = R.choice(list(rvasm.I_ARITH))
            out.append(f"  {op} {x()}, {x()}, {i12()}")
        elif c < 8:
            op = R.choice(list(rvasm.I_SHIFT))
            out.append(f"  {op} {x()}, {x()}, {R.randint(0, 31)}")
        elif c < 10:
            op = R.choice(list(rvasm.LOADS))
            out.append(f"  {op} {x()}, {i12()}({x()})")
        elif c < 11:
            op = R.choice(list(rvasm.LOADS))
            out.append(f"  {op} {x()}, ({x()})")
        elif c < 13:
            op = R.choice(list(rvasm.STORES))
            out.append(f"  {op} {x()}, {i12()}({x()})")
        elif c < 15:
            op = R.choice(list(rvasm.BRANCHES))
            out.append(f"  {op} {x()}, {x()}, {lab()}")
        elif c < 16:
            out.append(f"  jal {x()}, {lab()}")
        elif c < 17:
            out.append(R.choice([f"  jalr {x()}, {i12()}({x()})", f"  jalr {x()}",
                                 f"  jalr {x()}, {x()}, {i12()}"]))
        elif c < 18:
            out.append(f"  {R.choice(['lui', 'auipc'])} {x()}, {R.randint(0, 0xFFFFF):#x}")
        elif c < 19:
            out.append(f"  {R.choice(['csrrw', 'csrrs', 'csrrc'])} {x()}, {R.choice(CSRN)}, {x()}")
        elif c < 20:
            out.append(f"  {R.choice(['csrrwi', 'csrrsi', 'csrrci'])} {x()}, "
                       f"{R.choice(CSRN)}, {R.randint(0, 31)}")
        elif c < 21:
            out.append("  " + R.choice(["ecall", "ebreak", "fence", "mret", "wfi", "nop"]))
        elif c < 24:   # li 다양한 값
            v = R.choice([i12(), R.randint(-2**31, 2**31 - 1), R.randint(0, 2**32 - 1),
                          R.randint(0, 0xFFFFF) << 12, 0x7FFFFFFF, -2**31, 2047, -2048,
                          2048, -2049, 0x800, 0xFFFFF800])
            e = R.choice([str(v), hex(v & 0xFFFFFFFF), "K_SMALL", "K_BIG", "K_NEG",
                          "K_EXPR", "(K_SMALL + 5) * 3", "1 << 20 | 7", "-'a' + 10",
                          "'Z'", "~0", "0b10101010"])
            out.append(f"  li {x()}, {e}")
        elif c < 25:
            out.append(f"  la {x()}, {R.choice(labels[:3] + ['D0', 'D1', 'B0', 'S0'])}")
        elif c < 27:
            r = x()
            p = R.choice([f"mv {r}, {x()}", f"not {r}, {x()}", f"neg {r}, {x()}",
                          f"seqz {r}, {x()}", f"snez {r}, {x()}", f"sltz {r}, {x()}",
                          f"sgtz {r}, {x()}"])
            out.append("  " + p)
        elif c < 29:
            p = R.choice(["beqz", "bnez", "blez", "bgez", "bltz", "bgtz"])
            out.append(f"  {p} {x()}, {lab()}")
        elif c < 30:
            p = R.choice(["bgt", "ble", "bgtu", "bleu"])
            out.append(f"  {p} {x()}, {x()}, {lab()}")
        elif c < 31:
            out.append("  " + R.choice([f"j {lab()}", f"jr {x()}", "ret", f"call {lab()}",
                                        f"tail {lab()}", f"jal {lab()}",
                                        f"j {R.choice(['1b', '1f', '2f'])}"]))
        elif c < 32:
            out.append("  " + R.choice([f"csrr {x()}, {R.choice(CSRN)}",
                                        f"csrw {R.choice(CSRN)}, {x()}",
                                        f"csrs {R.choice(CSRN)}, {x()}",
                                        f"csrc {R.choice(CSRN)}, {x()}",
                                        f"csrwi {R.choice(CSRN)}, {R.randint(0, 31)}",
                                        f"csrsi {R.choice(CSRN)}, {R.randint(0, 31)}",
                                        f"csrci {R.choice(CSRN)}, {R.randint(0, 31)}"]))
        elif c < 33:   # %hi/%lo 직접 사용
            r = x()
            out.append(f"  lui {r}, %hi(K_BIG)")
            out.append(f"  addi {r}, {r}, %lo(K_BIG)")
        elif c < 35:   # F 확장
            p = R.choice([
                f"flw {f()}, {i12()}({x()})", f"fsw {f()}, {i12()}({x()})",
                f"{R.choice(list(rvasm.F_ARITH))} {f()}, {f()}, {f()}",
                f"{R.choice(list(rvasm.F_ARITH))} {f()}, {f()}, {f()}, {R.choice(RMS)}",
                f"{R.choice(list(rvasm.F_SGNJ))} {f()}, {f()}, {f()}",
                f"{R.choice(list(rvasm.F_CMP))} {x()}, {f()}, {f()}",
                f"{R.choice(list(rvasm.F_FMA))} {f()}, {f()}, {f()}, {f()}",
                f"{R.choice(list(rvasm.F_FMA))} {f()}, {f()}, {f()}, {f()}, {R.choice(RMS)}",
                f"fsqrt.s {f()}, {f()}", f"fcvt.w.s {x()}, {f()}",
                f"fcvt.wu.s {x()}, {f()}, {R.choice(RMS)}", f"fcvt.s.w {f()}, {x()}",
                f"fcvt.s.wu {f()}, {x()}", f"fmv.x.w {x()}, {f()}",
                f"fmv.w.x {f()}, {x()}", f"fclass.s {x()}, {f()}",
                f"fmv.s {f()}, {f()}", f"fneg.s {f()}, {f()}", f"fabs.s {f()}, {f()}",
                f"frcsr {x()}", f"fscsr {x()}", f"frrm {x()}", f"fsflags {x()}"])
            out.append("  " + p)
        else:          # 메모리 피연산자에 .equ 상수 / 수식
            out.append(f"  lw {x()}, (K_SMALL * 2 - 6)({x()})")
    for l in labels[placed:]:
        out.append(f"{l}:")
    out.append("1:\n2:\n3:")
    out.append("  .align 2")
    out += [".data", "D0: .word 1, -1, 0xFFFFFFFF, D0, _start, K_EXPR",
            "  .byte 1, 255, -128, 'A', '\\n'", "  .align 1",
            "  .half 0x1234, -1", "D1: .ascii \"ab\\tc\\\\\\\"\"",
            "  .asciz \"rtos\"", "  .string \"x\\x41\\101\"",
            "  .balign 8", "  .dword 0x1122334455667788", "  .float 1.5, -2.25",
            "  .p2align 2", "  .space 7", "  .space 3, 0xAB", "  .align 3",
            ".section .rodata", "S0: .word 0xCAFEBABE",
            ".text", "  nop", "  la a0, _bss_start", "  la a1, _data_start",
            ".bss", "B0: .space 100", "  .align 4", "B1: .space 4"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    sys.stdout.write(gen(seed, n))
