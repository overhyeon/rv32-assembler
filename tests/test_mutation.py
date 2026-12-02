#!/usr/bin/env python3
"""
test_mutation.py — "검증 방법의 검증"

어셈블러에 일부러 전형적인 버그를 심었을 때, LLVM 대조 테스트(llvm_compare)가
정말로 그 버그를 잡아내는지 확인한다. 잡아내지 못하면 비교 테스트가 무의미하다는 뜻.

사용법: python3 tests/test_mutation.py
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import rvasm  # noqa: E402
import llvm_compare  # noqa: E402


def bad_enc_b(off, rs2, rs1, f3, op):
    """버그: imm[11] 과 imm[12] 위치를 바꿔 넣음"""
    o = off & 0x1FFF
    return (((o >> 11) & 1) << 31) | (((o >> 5) & 0x3F) << 25) | (rs2 << 20) | \
        (rs1 << 15) | (f3 << 12) | (((o >> 1) & 0xF) << 8) | (((o >> 12) & 1) << 7) | op


def bad_split(v):
    """버그: lo 가 음수가 될 때의 +0x800 보정을 빠뜨림"""
    return (v >> 12) & 0xFFFFF, v & 0xFFF if v & 0xFFF < 0x800 else (v & 0xFFF) - 0x1000


def bad_enc_s(imm, rs2, rs1, f3, op):
    """버그: S-type 즉시값을 I-type 처럼 한 덩어리로 넣음"""
    return ((imm & 0xFFF) << 20) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | op


MUTANTS = [
    ("sub 의 funct7 을 0 으로 (add 와 같아짐)",
     lambda: rvasm.R_OPS.__setitem__("sub", (0x00, 0))),
    ("B-type imm[11]/imm[12] 자리 바꿈", lambda: setattr(rvasm, "enc_b", bad_enc_b)),
    ("li/la 의 hi 보정(+0x800) 누락", lambda: setattr(rvasm, "split_hi_lo", bad_split)),
    ("S-type 즉시값 분할 누락", lambda: setattr(rvasm, "enc_s", bad_enc_s)),
    ("srai 의 imm[11:5]=0100000 누락",
     lambda: rvasm.I_SHIFT.__setitem__("srai", (0x00, 5))),
    ("CSR 번호 mepc 오타 (0x341→0x340)",
     lambda: rvasm.CSRS.__setitem__("mepc", 0x340)),
    ("data 섹션 16바이트 정렬 누락",
     lambda: setattr(rvasm, "SECTION_ALIGN", 4)),
]


def snapshot():
    return (dict(rvasm.R_OPS), dict(rvasm.I_SHIFT), dict(rvasm.CSRS), rvasm.enc_b,
            rvasm.split_hi_lo, rvasm.enc_s, rvasm.SECTION_ALIGN)


def restore(s):
    rvasm.R_OPS.clear()
    rvasm.R_OPS.update(s[0])
    rvasm.I_SHIFT.clear()
    rvasm.I_SHIFT.update(s[1])
    rvasm.CSRS.clear()
    rvasm.CSRS.update(s[2])
    rvasm.enc_b, rvasm.split_hi_lo, rvasm.enc_s, rvasm.SECTION_ALIGN = s[3:]


def main():
    if not llvm_compare.have_llvm():
        print("LLVM 이 없어 건너뜀")
        return 0
    files = [os.path.join(ROOT, "examples", f) for f in sorted(os.listdir(
        os.path.join(ROOT, "examples"))) if f.endswith(".s")]
    fuzz = os.path.join(HERE, "fuzz_sample.s")
    if os.path.exists(fuzz):
        files.append(fuzz)
    snap = snapshot()
    caught_all = True
    # 원본은 통과해야 한다
    with contextlib.redirect_stdout(io.StringIO()):
        base_ok = all(llvm_compare.compare(f, verbose=False) for f in files)
    print(f"[{' OK ' if base_ok else 'FAIL'}] 원본 어셈블러: 모든 파일이 LLVM 과 동일")
    for desc, mutate in MUTANTS:
        mutate()
        # SECTION_ALIGN 은 Assembler 생성 시 읽히므로 새 인스턴스에 반영됨
        detected = []
        with contextlib.redirect_stdout(io.StringIO()):
            for f in files:
                if not llvm_compare.compare(f, verbose=False):
                    detected.append(os.path.basename(f))
        restore(snap)
        caught = bool(detected)
        caught_all &= caught
        print(f"[{' OK ' if caught else 'FAIL'}] 버그 '{desc}' → "
              f"{'검출: ' + ', '.join(detected) if caught else '검출 못 함!'}")
    ok = base_ok and caught_all
    print(f"\n결과: {'모든 버그를 비교 테스트가 잡아냄' if ok else '검증에 구멍이 있음'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
