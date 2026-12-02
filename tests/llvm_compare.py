#!/usr/bin/env python3
"""
llvm_compare.py — rvasm 출력과 LLVM 공식 툴체인(llvm-mc + ld.lld) 출력을 바이트 단위로 비교한다.

  같은 소스를  (A) rvasm.py           → .bin
               (B) llvm-mc + ld.lld   → ELF → llvm-objcopy -O binary → .bin
  으로 만들어 완전히 같은지 확인한다.

LLVM 과 과제 규칙이 의도적으로 다른 부분은 (B) 쪽 소스만 미리 바꿔서 맞춘다.
  - li : 과제 규칙은 "12비트 밖이면 항상 lui+addi (lo==0 이어도)"
         LLVM 은 lo==0 이면 lui 하나만 쓴다
         → (B) 에서는 li 를  lui %hi(x) / addi %lo(x)  또는  addi zero, x  로 풀어 쓴다
           (어느 쪽인지는 rvasm 의 Pass 1 결정을 따른다. 값 자체는 LLVM 이 계산)
  - call/tail : 과제 규칙은 jal 1명령, LLVM 은 auipc+jalr 2명령
         → (B) 에서는 jal ra, X / jal x0, X 로 쓴다
  - la  : (B) 에서는 lla (auipc+addi, PC 상대) 로 쓴다

사용법:  python3 tests/llvm_compare.py  file1.s [file2.s ...]
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import rvasm  # noqa: E402

LINKER_SCRIPT = """
ENTRY(_start)
SECTIONS {
  . = 0x10000;
  .text : { *(.text) }
  . = ALIGN(16);
  _data_start = .;
  .data : { *(.data) *(.rodata) }
  . = ALIGN(16);
  _bss_start = .;
  .bss : { *(.bss) }
  _bss_end = .;
  _stack_top = 0x40000;
  TEXT_START = 0x10000;
}
"""


def have_llvm():
    return all(shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy"))


def reference_source(src):
    """LLVM 용 소스로 바꾼다 (li / call / tail / la 만)"""
    asm = rvasm.Assembler()
    if not asm.assemble(src):
        raise RuntimeError(f"rvasm 오류: {asm.errors[:3]}")
    lines = src.splitlines()
    for st in asm.stmts:
        if st.op not in ("li", "call", "tail", "la"):
            continue
        raw = rvasm.strip_comment(lines[st.lineno - 1])
        labels = []
        while True:
            m = rvasm.LABEL_RE.match(raw)
            if not m:
                break
            labels.append(m.group(1) + ":")
            raw = raw[m.end():]
        a = st.args
        if st.op == "li":
            if st.li_long:
                body = (f"lui {a[0]}, %hi({a[1]})\n"
                        f"        addi {a[0]}, {a[0]}, %lo({a[1]})")
            else:
                body = f"addi {a[0]}, zero, {a[1]}"
        elif st.op == "call":
            body = f"jal ra, {a[0]}"
        elif st.op == "tail":
            body = f"jal zero, {a[0]}"
        else:
            body = f"lla {a[0]}, {a[1]}"
        lines[st.lineno - 1] = " ".join(labels) + " " + body
    # .equ 가 lui %hi() 안에서 쓰이려면 정의가 앞에 있어야 하므로 그대로 둔다
    return "\n".join(lines) + "\n"


def llvm_build(src, workdir):
    s = os.path.join(workdir, "ref.s")
    o = os.path.join(workdir, "ref.o")
    e = os.path.join(workdir, "ref.elf")
    b = os.path.join(workdir, "ref.bin")
    ld = os.path.join(workdir, "link.ld")
    with open(s, "w", encoding="utf-8") as f:
        f.write("        .option norelax\n" + src)
    with open(ld, "w") as f:
        f.write(LINKER_SCRIPT)
    subprocess.run(["llvm-mc", "-triple=riscv32", "-mattr=+m,+f,+zicsr",
                    "-filetype=obj", s, "-o", o], check=True, capture_output=True, text=True)
    subprocess.run(["ld.lld", "-T", ld, o, "-o", e], check=True,
                   capture_output=True, text=True)
    subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text",
                    "--only-section=.data", e, b], check=True)
    with open(b, "rb") as f:
        return f.read()


def first_diff(a, b):
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            return i
    return min(len(a), len(b))


def compare(path, verbose=True):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    asm = rvasm.Assembler()
    if not asm.assemble(src):
        print(f"[FAIL] {path}: rvasm 오류 {asm.errors[:3]}")
        return False
    mine = asm.image()
    with tempfile.TemporaryDirectory() as d:
        try:
            ref = llvm_build(reference_source(src), d)
        except subprocess.CalledProcessError as e:
            print(f"[FAIL] {path}: LLVM 빌드 실패\n{e.stderr}")
            return False
    if mine == ref:
        if verbose:
            print(f"[ OK ] {os.path.basename(path):<24} {len(mine):6d} B  "
                  f"(명령 {asm.sec_size['text'] // 4}개 영역, data {asm.sec_size['data']} B) "
                  f"— LLVM 과 바이트 단위로 동일")
        return True
    i = first_diff(mine, ref)
    print(f"[FAIL] {path}: 크기 rvasm={len(mine)} llvm={len(ref)}, "
          f"첫 차이 오프셋 {i:#x} (주소 {0x10000 + i:#x})")
    w = i & ~3
    print(f"       rvasm: {mine[w:w + 4].hex()}   llvm: {ref[w:w + 4].hex()}")
    for st in asm.stmts:
        for off, b, desc in st.out:
            if asm.base[st.section] + off <= 0x10000 + i < asm.base[st.section] + off + len(b):
                print(f"       소스 {st.lineno}행: {st.src.strip()}")
    return False


def main(argv):
    if not have_llvm():
        print("llvm-mc / ld.lld / llvm-objcopy 가 없어 비교를 건너뜀")
        return 0
    ok = all([compare(p) for p in argv])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
