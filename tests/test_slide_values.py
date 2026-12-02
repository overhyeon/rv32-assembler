#!/usr/bin/env python3
"""test_slide_values.py — 과제 슬라이드에 적힌 인코딩 예시 값과 정확히 같은지 확인"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rvasm  # noqa: E402

# (소스, 기대 기계어 리스트, 출처)
CASES = [
    ("sw t0, 8(sp)", [0x00512423], "S-type 슬라이드"),
    ("beq a0, a1, 0x10008", [0x00B50463], "B-type 슬라이드 (beq a0, a1, +8)"),
    ("nop", [0x00000013], "가상 명령 표"),
    ("ecall", [0x00000073], "시스템 명령"),
    ("ebreak", [0x00100073], "시스템 명령"),
    ("fence", [0x0FF0000F], "시스템 명령"),
    ("mret", [0x30200073], "CSR·특권"),
    ("wfi", [0x10500073], "CSR·특권"),
    ("li t0, 0x12345FFF", [0x123462B7, 0xFFF28293], "li 확장 규칙 (hi=0x12346, lo=-1)"),
    ("li sp, _stack_top", [0x00040137, 0x00010113], "prog.lst 예시"),
    ("li t0, 0xFF200000", [0xFF2002B7, 0x00028293], "prog.lst 예시 (lo==0 이어도 addi 유지)"),
    ("li a0, 'A'", [0x04100513], "문자 상수 = 65"),
    ("li t1, 0b1010101010", [0x2AA00313], "2진수"),
    ("lui t0, 0xFF200", [0xFF2002B7], "U-type 예시"),
    ("auipc t1, 0", [0x00000317], "U-type 예시"),
    ("csrrw x0, mtvec, t0", [0x30529073], "CSR 예시"),
    ("csrw mtvec, t0", [0x30529073], "가상 명령 csrw"),
    ("csrrsi x0, mstatus, 8", [0x30046073], "CSR 예시 (MIE 켜기)"),
    ("csrsi mstatus, 8", [0x30046073], "가상 명령 csrsi"),
    ("lw t0, (a0)", [0x00052283], "imm 생략 = 0"),
]

fails = 0
for src, want, why in CASES:
    a = rvasm.Assembler()
    ok = a.assemble(src + "\n")
    got = [int.from_bytes(a.image()[i:i + 4], "little") for i in range(0, len(a.image()), 4)]
    good = ok and got == want
    fails += not good
    print(f"[{' OK ' if good else 'FAIL'}] {src:<26} → {' '.join(f'{w:08X}' for w in got):<18} ({why})")

# la 예시: PC=0x10008, symbol=0x10400 → auipc t0,0 ; addi t0,t0,0x3F8
a = rvasm.Assembler()
a.assemble("nop\nnop\nla t0, sym\n.space 0x400-16\nsym: nop\n")
img = a.image()
got = [int.from_bytes(img[i:i + 4], "little") for i in (8, 12)]
good = a.labels["sym"][1] + 0x10000 == 0x10400 and got == [0x00000297, 0x3F828293]
fails += not good
print(f"[{' OK ' if good else 'FAIL'}] {'la t0, sym (PC=0x10008)':<26} → "
      f"{' '.join(f'{w:08X}' for w in got):<18} (la 슬라이드: delta=0x3F8)")
print(f"\n결과: {len(CASES) + 1 - fails}/{len(CASES) + 1} 통과")
sys.exit(1 if fails else 0)
