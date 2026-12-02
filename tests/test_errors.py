#!/usr/bin/env python3
"""
test_errors.py — "일부러 틀린 소스" 를 넣어 어셈블러가 오류를 제대로 잡는지 확인한다.

  1) 단독 오류 케이스   : 한 줄짜리 잘못된 소스 → 기대한 오류 메시지 / 줄 번호가 나오는가
  2) 예제 오류 주입     : 정상 예제(asm_example1.s) 의 한 줄을 고장 내고
                          → 오류가 정확한 줄에서 잡히는가, .bin 을 만들지 않는가
  3) 경고 케이스        : 어셈블은 되지만 경고가 나와야 하는 경우

사용법: python3 tests/test_errors.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import rvasm  # noqa: E402

# (설명, 소스, 기대 오류 메시지 일부, 기대 줄 번호)
CASES = [
    # ── 과제 슬라이드의 "반드시 잡아야 하는 오류" ──
    ("미정의 라벨",          "j nowhere",                         "정의되지 않은 심볼 'nowhere'", 1),
    ("중복 라벨",            "loop: nop\nloop: nop",              "중복 라벨 'loop'", 2),
    ("addi 즉시값 초과",     "addi t0, t0, 5000",                 "12비트 부호 있는 범위", 1),
    ("addi 음수 초과",       "addi t0, t0, -2049",                "12비트 부호 있는 범위", 1),
    ("lw 오프셋 초과",       "lw t0, 4096(sp)",                   "12비트 부호 있는 범위", 1),
    ("sw 오프셋 초과",       "sw t0, -3000(sp)",                  "12비트 부호 있는 범위", 1),
    ("분기 거리 초과",       "beq a0, a1, far\n.space 5000\nfar: nop", "13비트 부호 있는 범위", 1),
    ("분기 홀수 오프셋",     "beq a0, a1, 0x10003",               "홀수", 1),
    ("jal 거리 초과",        "jal ra, 0x300000",                  "21비트 부호 있는 범위", 1),
    ("잘못된 레지스터 x32",  "lw x32, 0(sp)",                     "잘못된 레지스터 'x32'", 1),
    ("잘못된 레지스터 이름", "add t7, t0, t1",                    "잘못된 레지스터 't7'", 1),
    ("피연산자 부족",        "add t0, t1",                        "피연산자 개수가 2개", 1),
    ("피연산자 과다",        "addi t0, t1, 1, 2",                 "피연산자 개수가 4개", 1),
    ("알 수 없는 명령",      "foo t0, t1",                        "알 수 없는 명령 'foo'", 1),
    ("지원 안 하는 확장(D)", "fadd.d fa0, fa1, fa2",              "지원하지 않는 명령", 1),
    ("지원 안 하는 확장(A)", "amoadd.w a0, a1, (a2)",             "지원하지 않는 명령", 1),
    ("알 수 없는 지시어",    ".foo 1",                            "알 수 없는 지시어 '.foo'", 1),
    ("지원 안 하는 지시어",  ".macro m\n.endm",                   "지원하지 않는 지시어", 1),
    (".bss 에 .word",        ".bss\nx: .word 1",                  ".bss 안에서는 .word", 2),
    (".bss 에 명령",         ".bss\nnop",                         ".bss 영역에는 명령", 2),
    # ── 그 밖의 경계 / 문법 오류 ──
    ("shamt 범위",           "slli t0, t0, 32",                   "시프트 양", 1),
    ("lui 범위",             "lui t0, 0x100000",                  "상위 즉시값", 1),
    ("csr 즉시값 범위",      "csrrwi t0, mstatus, 32",            "uimm5", 1),
    ("알 수 없는 CSR",       "csrr t0, sstatus",                  "알 수 없는 CSR", 1),
    (".byte 범위",           ".data\n.byte 256",                  "범위", 2),
    (".half 범위",           ".data\n.half 70000",                "범위", 2),
    ("li 32비트 초과",       "li t0, 0x100000000",                "32비트 범위", 1),
    (".equ 재정의",          ".equ A, 1\n.equ A, 2",              "재정의 불가", 2),
    (".equ 순환 참조",       ".equ A, B\n.equ B, A\nli t0, A",    "자기 자신을 참조", 3),
    ("메모리 피연산자 형식", "lw t0, t1",                         "imm(rs1) 형식", 1),
    ("닫히지 않은 문자열",   ".data\n.asciz \"abc",               "따옴표", 2),
    ("잘못된 이스케이프",    ".data\n.asciz \"a\\q\"",            "이스케이프", 2),
    ("수식 오류",            "li t0, (1 + 2",                     "괄호", 1),
    ("0 으로 나눔",          "li t0, 4 / 0",                      "0 으로 나눔", 1),
    ("지역 라벨 없음",       "j 1f",                              "지역 라벨 1f", 1),
    ("레지스터를 라벨로",    "t0: nop",                           "레지스터 이름", 1),
    ("fence 인자",           "fence r, w",                        "fence", 1),
    ("실수 레지스터 자리",   "fadd.s a0, fa1, fa2",               "잘못된 실수 레지스터", 1),
    ("정의 안 된 globl",     ".globl main\nnop",                  ".globl 심볼 'main'", 0),
    (".align 범위",          ".align 20",                         "범위 밖", 1),
]

WARN_CASES = [
    ("정렬 안 된 .half",  ".data\n.byte 1\n.half 2", "2의 배수가 아닌 주소"),
    ("정렬 안 된 .word",  ".data\n.byte 1\n.word 2", "4의 배수가 아닌 주소"),
    ("정렬 안 된 명령",   ".byte 1\nnop",            "4바이트 경계"),
    ("_start 위치",       "nop\n_start: nop",        "_start 가 .text 의 첫 명령이 아님"),
]

# 예제 1 에 주입할 오류: (설명, 바꿀 줄 번호, 새 내용, 기대 메시지)
INJECT = [
    ("미정의 라벨 (오타)",      48,  "        j       IDEL",                    "'IDEL'"),
    ("중복 라벨",               76,  "DO_TIMER:",                               "중복 라벨 'DO_TIMER' (처음 정의: 73행)"),
    ("즉시값 범위 초과",        56,  "        addi    sp, sp, -3200",           "12비트"),
    ("로드 오프셋 범위 초과",   143, "        lw      t1, 2048(t0)",            "12비트"),
    ("잘못된 레지스터",         57,  "        sw      ra, 28(xp)",              "잘못된 레지스터 'xp'"),
    ("피연산자 개수",           184, "        or      a2, a2",                  "피연산자 개수"),
    ("알 수 없는 명령",         206, "        divv    t2, a0, t1",              "알 수 없는 명령 'divv'"),
    ("지원 안 하는 지시어",     219, "        .section .tdata",                 "지원하지 않는 섹션"),
    ("시프트 양 초과",          180, "        slli    a2, a0, 40",              "시프트 양"),
    ("CSR 이름 오타",           26,  "        csrw    mtvc, t0",                "알 수 없는 CSR 'mtvc'"),
    ("수식 안의 미정의 상수",   44,  "        li      t0, (1 << IRQ_TIMR) | (1 << IRQ_KEY)", "'IRQ_TIMR'"),
]


def run_case(src):
    asm = rvasm.Assembler()
    ok = asm.assemble(src)
    return ok, asm


def main():
    fails = 0
    print("── 1) 단독 오류 케이스 ──")
    for desc, src, want, line in CASES:
        ok, asm = run_case(src + "\n")
        hit = [e for e in asm.errors if want in e[1]]
        good = (not ok) and hit and (hit[0][0] == line)
        fails += not good
        msg = f"{hit[0][0]}행: {hit[0][1]}" if hit else f"받은 오류 {asm.errors}"
        print(f"[{' OK ' if good else 'FAIL'}] {desc:<20} → {msg}")

    print("\n── 2) 예제 오류 주입 (asm_example1.s) ──")
    path = os.path.join(ROOT, "examples", "asm_example1.s")
    with open(path, encoding="utf-8") as f:
        base = f.read().splitlines()
    with tempfile.TemporaryDirectory() as d:
        for desc, ln, new, want in INJECT:
            lines = list(base)
            old = lines[ln - 1].strip()
            lines[ln - 1] = new
            src = os.path.join(d, "broken.s")
            out = os.path.join(d, "broken.bin")
            with open(src, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            p = subprocess.run([sys.executable, os.path.join(ROOT, "rvasm.py"), src,
                                "-o", out, "--no-listing"], capture_output=True, text=True)
            good = (p.returncode != 0 and f"broken.s:{ln}:" in p.stderr and want in p.stderr
                    and not os.path.exists(out))
            fails += not good
            first = [x for x in p.stderr.splitlines() if "오류:" in x][:1]
            print(f"[{' OK ' if good else 'FAIL'}] {desc:<22} {ln:>3}행 '{old}' → '{new.strip()}'")
            print(f"        {first[0] if first else p.stderr.strip()}"
                  f"   (.bin 생성 안 됨: {not os.path.exists(out)})")

    print("\n── 3) 경고 케이스 (어셈블은 성공, 경고 출력) ──")
    for desc, src, want in WARN_CASES:
        ok, asm = run_case(src + "\n")
        good = ok and any(want in w[1] for w in asm.warnings)
        fails += not good
        print(f"[{' OK ' if good else 'FAIL'}] {desc:<18} → "
              f"{[w[1] for w in asm.warnings][:1]}")

    total = len(CASES) + len(INJECT) + len(WARN_CASES)
    print(f"\n결과: {total - fails}/{total} 통과")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
