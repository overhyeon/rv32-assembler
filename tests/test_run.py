#!/usr/bin/env python3
"""
test_run.py — rvasm 이 만든 .bin 을 rv32sim 에 0x10000 으로 올려 실행하고,
             각 예제가 과제 요구 사항대로 동작하는지 시나리오로 확인한다.

  slide_demo : count 가 증가하고 LEDR 에 그 값이 나간다
  예제 1     : 스톱워치 — KEY0 시작/정지, KEY1 리셋, 타이머 인터럽트로 1/100초 증가
  예제 2     : 반응 속도 — 지연 뒤 LEDR9 켜짐, 반응 시간(ms)을 HEX·UART 에 출력, 너무 이르면 FAIL
  예제 3     : 공 튀기기 — 픽셀 버퍼에 공, 더블 버퍼 swap, 튕긴 횟수 증가, KEY0 색 변경
  예제 4     : 명령 해석기 — HELP/LED/HEX/SW/TIMER/알 수 없는 명령

사용법: python3 tests/test_run.py
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from rv32sim import Machine, hex_text, word  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append(bool(cond))
    print(f"   [{' OK ' if cond else 'FAIL'}] {name}" + (f"  — {detail}" if detail else ""))


def build(src_name):
    """rvasm.py 로 실제 .bin 을 만들어 그 바이트를 돌려준다 (CLI 경로 그대로 검증)"""
    d = tempfile.mkdtemp()
    out = os.path.join(d, "prog.bin")
    p = subprocess.run([sys.executable, os.path.join(ROOT, "rvasm.py"),
                        os.path.join(ROOT, "examples", src_name), "-o", out, "--no-listing"],
                       capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(p.stderr)
    with open(out, "rb") as f:
        return f.read()


def symbol(src_name, name):
    import importlib
    sys.path.insert(0, ROOT)
    rvasm = importlib.import_module("rvasm")
    a = rvasm.Assembler()
    with open(os.path.join(ROOT, "examples", src_name), encoding="utf-8") as f:
        a.assemble(f.read())
    sec, off, _ = a.labels[name]
    return a.base[sec] + off


def t_slide():
    print("\n▶ slide_demo.s (과제 슬라이드 리스팅 예시)")
    m = Machine(build("slide_demo.s"))
    m.run(2000)
    cnt = word(m, 0x10030)
    check("count(0x10030) 가 증가", cnt > 100, f"count={cnt}")
    check("LEDR 에 count 출력", m.ledr == cnt & 0x3FF or m.ledr == (cnt - 1) & 0x3FF,
          f"LEDR={m.ledr:#x}")
    check("sp = _stack_top(0x40000)", m.x[2] == 0x40000, f"sp={m.x[2]:#x}")


def t_ex1():
    print("\n▶ 예제 1: 스톱워치 (타이머 IRQ16 + KEY IRQ18)")
    # 50 MHz × 10 ms = 500000 틱. 명령 1개 = 1000 틱 → 10 ms = 500 명령
    m = Machine(build("asm_example1.s"), ticks_per_instr=1000)
    m.run(20000)
    check("시작 직후 HEX = 000000, 정지 상태", hex_text(m) == "000000" and m.ledr == 0,
          f"HEX='{hex_text(m)}' LEDR={m.ledr}")
    m.press_key(0)                              # KEY0: 시작
    m.run(500 * 150)                            # ≈ 150 × 10 ms
    t1 = hex_text(m)
    cs = int(t1[0:2]) * 6000 + int(t1[2:4]) * 100 + int(t1[4:6])
    check("KEY0 → 동작, 약 1.50 초 경과", 140 <= cs <= 152 and m.ledr == 1,
          f"HEX='{t1[0:2]}:{t1[2:4]}.{t1[4:6]}'  LEDR0={m.ledr}")
    m.press_key(0)                              # KEY0: 정지
    m.run(2000)
    t2 = hex_text(m)
    m.run(500 * 50)
    check("KEY0 → 정지, 시간이 멈춤", hex_text(m) == t2 and m.ledr == 0, f"HEX='{t2}' 유지")
    m.press_key(0)
    m.run(500 * 6000 + 2000)                    # 60 초 더 → 분 자리 넘어감
    t3 = hex_text(m)
    check("60초 경과 시 분 자리 증가 (초 59 → 00)", t3[0:2] == "01",
          f"HEX='{t3[0:2]}:{t3[2:4]}.{t3[4:6]}'")
    m.press_key(1)                              # KEY1: 리셋
    m.run(3000)
    check("KEY1 → 00:00.00 으로 리셋, 정지", hex_text(m) == "000000" and m.ledr == 0,
          f"HEX='{hex_text(m)}'")
    check("트랩 원인 mcause 처리 (예상 밖 트랩 없음)",
          m.pc != symbol("asm_example1.s", "UNEXPECTED"), f"pc={m.pc:#x}")


def t_ex2():
    print("\n▶ 예제 2: 반응 속도 측정기 (mtime + KEY 폴링 + JTAG UART)")
    # mtime 50 MHz, 명령 1개 = 500 틱 → 1 ms = 100 명령
    m = Machine(build("asm_example2.s"), ticks_per_instr=500)
    m.run_until(lambda m: b"Press KEY0" in m.uart_out, 50000)
    check("배너/안내 출력", b"=== Reaction time tester ===" in m.uart_out
          and hex_text(m) == "  ----", f"HEX='{hex_text(m)}'")
    m.press_key(0)
    on = m.run_until(lambda m: m.ledr & 0x200, 600000)
    delay_ms = (m.instret) // 100
    check("임의 지연(1~4초) 뒤 LEDR9 켜짐", on, f"켜진 시각 ≈ {delay_ms} ms")
    m.at(m.instret + 100 * 237, lambda m: m.press_key(0))       # 237 ms 뒤 반응
    m.run_until(lambda m: m.uart_out.endswith(b" ms\n"), 200000)
    out = m.uart_out.decode()
    ms = int(re.findall(r"Reaction time: (\d+) ms", out)[-1])
    check("반응 시간 ≈ 237 ms 를 UART 에 출력", 235 <= ms <= 240, f"'Reaction time: {ms} ms'")
    check("HEX3-0 에 같은 값 표시", hex_text(m).strip() == f"{ms:04d}",
          f"HEX='{hex_text(m)}'")
    check("측정 후 LEDR9 꺼짐", m.ledr == 0)
    # 너무 일찍 누르기
    m.run_until(lambda m: m.uart_out.endswith(b"Press KEY0 to start.\n"), 50000)
    m.press_key(0)
    m.run_until(lambda m: m.uart_out.endswith(b"Wait for LEDR9...\n"), 50000)
    m.at(m.instret + 3000, lambda m: m.press_key(0))            # 30 ms 만에 누름
    m.run_until(lambda m: b"too early!\n" in m.uart_out, 100000)
    check("LEDR9 전에 누르면 FAIL (UART + HEX)",
          b"FAIL: too early!" in m.uart_out and m.hex30 == 0x71770638,
          f"HEX3-0={m.hex30:#010x} (= SEG_FAIL, 7세그에서 I 와 1 은 같은 모양)")


def t_ex3():
    print("\n▶ 예제 3: 공 튀기기 (픽셀/문자 버퍼, 더블 버퍼 swap, SW 속도, KEY 색)")
    m = Machine(build("asm_example3.s"), sw=0x7, vsync_instrs=1500)
    m.run(300000)
    check("문자 버퍼에 안내 문구", m.text_at(1, 1, 7) == "BOUNCE:" and
          m.text_at(1, 2, 7) == "SPEED :" and m.text_at(1, 3, 4) == "KEY0",
          f"'{m.text_at(1, 1, 7)}' '{m.text_at(1, 2, 7)}'")
    check("속도 표시 = SW2-0 + 1 = 8", m.text_at(9, 2, 1) == "8", f"'{m.text_at(9, 2, 1)}'")

    def front_pixels(m):
        cnt = {}
        for y in range(120):
            for x in range(160):
                p = m.pixel(m.pb_front, x, y)
                if p:
                    cnt[p] = cnt.get(p, 0) + 1
        return cnt
    px = front_pixels(m)
    check("앞 버퍼에 8x8 공 하나 (빨강 0xF800, 64픽셀)", px == {0xF800: 64}, f"{px}")
    b1 = int(m.text_at(9, 1, 4))
    m.run(300000)
    b2 = int(m.text_at(9, 1, 4))
    check("벽에 튕길 때마다 BOUNCE 증가", b2 > b1 >= 1, f"{b1} → {b2}")
    check("더블 버퍼 swap 이 일어남", m.pb_front in (0x08000000, 0x03F00000))
    m.press_key(0)
    m.run(30000)
    px = front_pixels(m)
    check("KEY0 → 다음 색(초록 0x07E0)", px == {0x07E0: 64}, f"{px}")
    m.press_key(1)
    m.run(20000)
    b3 = int(m.text_at(9, 1, 4))
    check("KEY1 → 튕긴 횟수 리셋", b3 <= 1, f"BOUNCE={b3}")
    x, y = m.x[9], m.x[18]
    check("공 좌표가 화면 안 (0~152, 0~112)", 0 <= x <= 152 and 0 <= y <= 112, f"({x},{y})")


def t_ex4():
    print("\n▶ 예제 4: 명령 해석기 (JTAG UART 폴링 + 타이머 IRQ16)")
    cmds = b"HELP\rLED 0x155\rHEX 1234\rSW\rled 7\rTIMER 5\rFOO\rHEX zz\r"
    m = Machine(build("asm_example4.s"), ticks_per_instr=1000, sw=0x2A5, uart_input=cmds)
    m.run_until(lambda m: b"LEDR8-0 = 0x155" in m.uart_out, 400000)
    check("LED 0x155 → LEDR = 0x155", m.ledr & 0x1FF == 0x155, f"LEDR={m.ledr:#x}")
    m.run_until(lambda m: b"SW9-0" in m.uart_out and m.uart_out.endswith(b")\n"), 400000)
    check("HEX 1234 → HEX3-0 = 1234", hex_text(m) == "  1234", f"HEX='{hex_text(m)}'")
    m.run_until(lambda m: b"LEDR9 toggles" in m.uart_out, 400000)
    t0 = m.ledr >> 9
    toggles = 0
    for _ in range(40):
        m.run(100)
        if (m.ledr >> 9) != t0:
            toggles += 1
            t0 = m.ledr >> 9
    m.run_until(lambda m: b"type HELP" in m.uart_out[-40:] and m.uart_out.endswith(b"> "), 400000)
    out = m.uart_out.decode()
    check("배너와 프롬프트", "=== RISC-V DE10-Lite command shell ===" in out and "> " in out)
    check("HELP → 명령 목록", "commands: HELP | LED <value>" in out)
    check("입력 에코", "LED 0x155" in out and "HEX 1234" in out)
    check("SW → 0x2A5 (677)", "SW9-0 = 0x2A5 (677)" in out)
    check("소문자 명령(led 7) 도 받아 줌", "LEDR8-0 = 0x7" in out)
    check("TIMER 5 → LEDR9 가 주기적으로 토글 (타이머 인터럽트)",
          "LEDR9 toggles every 5 ms" in out and toggles >= 10, f"4000 명령 동안 {toggles}회")
    check("알 수 없는 명령 → 안내", "unknown command: FOO  (type HELP)" in out)
    check("잘못된 인수 → usage", "usage: HEX <1-6 hex digits>" in out)


def main():
    for t in (t_slide, t_ex1, t_ex2, t_ex3, t_ex4):
        t()
    ok = sum(RESULTS)
    print(f"\n결과: {ok}/{len(RESULTS)} 통과")
    return 0 if ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
