#!/usr/bin/env python3
"""
rv32sim.py — 실행 검증용 작은 RV32IM + Zicsr 시뮬레이터 (DE10-Lite 장치 일부 흉내)

목적: rvasm 이 만든 .bin 을 CPUlator 처럼 0x00010000 에 raw 로 올리고 PC=0x10000 에서
      실행해, 예제 프로그램이 "의도한 대로 동작하는지" 를 자동으로 확인한다.
      (CPUlator 에서의 최종 확인을 대신하지 않는다 — 회귀 테스트용)

흉내 내는 장치 (주소는 CPUlator rv32-de10-lite 와 같음)
  SDRAM          0x00000000 ~ 0x03FFFFFF
  픽셀 버퍼      0x08000000 (front 기본값),  문자 버퍼 0x09000000
  LEDR 0xFF200000 · HEX3-0 0xFF200020 · HEX5-4 0xFF200030 · SW 0xFF200040
  KEY 0xFF200050 (data, +8 interruptmask, +12 edgecapture: 1을 쓰면 지움)  IRQ 18
  JTAG UART 0xFF201000 (data: RVALID=bit15, control +4: WSPACE=상위 16비트)
  인터벌 타이머 0xFF202000 (status/control/periodl/periodh)               IRQ 16
  mtime 0xFF202100 (하위/상위 32비트)
  픽셀 버퍼 DMA 0xFF203020 (Buffer, Backbuffer, Resolution, Status.S)

시간: 명령 1개 = ticks_per_instr 틱 (기본 1, 50 MHz 기준). 테스트에서는 키워서 빨리 돌린다.
"""
import struct

MASK = 0xFFFFFFFF


def sx(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


class SimError(Exception):
    pass


class Machine:
    def __init__(self, image, load_addr=0x10000, ticks_per_instr=1, sw=0,
                 uart_input=b"", vsync_instrs=2000):
        self.ram = bytearray(0x04000000)
        self.ram[load_addr:load_addr + len(image)] = image
        self.pix = bytearray(512 * 256 * 2)       # 0x08000000 (front)
        self.chr = bytearray(128 * 64)            # 0x09000000
        self.x = [0] * 32
        self.pc = load_addr
        self.csr = {0x300: 0, 0x304: 0, 0x305: 0, 0x340: 0, 0x341: 0, 0x342: 0,
                    0x343: 0, 0x344: 0, 0xF14: 0}
        self.instret = 0
        self.tpi = ticks_per_instr
        # 장치 상태
        self.ledr = 0
        self.hex30 = 0
        self.hex54 = 0
        self.sw = sw
        self.key_mask = 0
        self.key_edge = 0
        self.uart_in = bytearray(uart_input)
        self.uart_out = bytearray()
        self.t_status = 0      # bit0 TO, bit1 RUN
        self.t_control = 0     # bit0 ITO, bit1 CONT, bit2 START, bit3 STOP
        self.t_period = 0
        self.t_count = 0
        self.pb_front = 0x08000000
        self.pb_back = 0x08000000
        self.pb_swap_at = None
        self.vsync_instrs = vsync_instrs
        self.dcache = {}
        self.events = []       # (instret, 함수)

    # ── 시간 ──────────────────────────────────────────────────────────────
    @property
    def mtime(self):
        return self.instret * self.tpi

    def at(self, instret, fn):
        self.events.append((instret, fn))
        self.events.sort(key=lambda e: e[0])

    def press_key(self, k):
        """CPUlator 처럼 '눌렀다 뗐을 때' Edgecapture 비트가 선다"""
        self.key_edge |= 1 << k

    # ── 메모리 ────────────────────────────────────────────────────────────
    def region(self, a):
        if a < 0x04000000:
            return self.ram, a
        if 0x08000000 <= a < 0x08000000 + len(self.pix):
            return self.pix, a - 0x08000000
        if 0x09000000 <= a < 0x09000000 + len(self.chr):
            return self.chr, a - 0x09000000
        if 0x03F00000 <= a < 0x04000000:
            return self.ram, a
        return None, a

    def load(self, a, n, signed=False):
        a &= MASK
        buf, off = self.region(a)
        if buf is not None:
            v = int.from_bytes(buf[off:off + n], "little")
        else:
            v = self.io_read(a) >> (8 * (a & 3)) & ((1 << (8 * n)) - 1)
        return sx(v, 8 * n) & MASK if signed else v

    def store(self, a, n, v):
        a &= MASK
        v &= (1 << (8 * n)) - 1
        buf, off = self.region(a)
        if buf is not None:
            buf[off:off + n] = v.to_bytes(n, "little")
            if buf is self.ram and off in self.dcache:
                self.dcache.pop(off & ~3, None)
            return
        self.io_write(a & ~3, v << (8 * (a & 3)))

    def io_read(self, a):
        a &= ~3
        if a == 0xFF200000:
            return self.ledr
        if a == 0xFF200020:
            return self.hex30
        if a == 0xFF200030:
            return self.hex54
        if a == 0xFF200040:
            return self.sw
        if a == 0xFF200050:
            return 0
        if a == 0xFF200058:
            return self.key_mask
        if a == 0xFF20005C:
            return self.key_edge
        if a == 0xFF201000:
            if self.uart_in:
                c = self.uart_in.pop(0)
                return (len(self.uart_in) << 16) | 0x8000 | c
            return 0
        if a == 0xFF201004:
            return 64 << 16
        if a == 0xFF202000:
            return self.t_status
        if a == 0xFF202004:
            return self.t_control
        if a == 0xFF202008:
            return self.t_period & 0xFFFF
        if a == 0xFF20200C:
            return self.t_period >> 16
        if a == 0xFF202100:
            return self.mtime & MASK
        if a == 0xFF202104:
            return self.mtime >> 32
        if a == 0xFF203020:
            return self.pb_front
        if a == 0xFF203024:
            return self.pb_back
        if a == 0xFF203028:
            return (240 << 16) | 320
        if a == 0xFF20302C:
            return 1 if self.pb_swap_at is not None else 0
        raise SimError(f"알 수 없는 장치 읽기 {a:#010x} (pc={self.pc:#x})")

    def io_write(self, a, v):
        if a == 0xFF200000:
            self.ledr = v & 0x3FF
        elif a == 0xFF200020:
            self.hex30 = v
        elif a == 0xFF200030:
            self.hex54 = v & 0xFFFF
        elif a == 0xFF200058:
            self.key_mask = v & 0xF
        elif a == 0xFF20005C:
            self.key_edge &= ~v
        elif a == 0xFF201000:
            self.uart_out.append(v & 0xFF)
        elif a == 0xFF201004:
            pass
        elif a == 0xFF202000:
            self.t_status &= ~1                   # TO 지우기
        elif a == 0xFF202004:
            self.t_control = v & 0xF
            if v & 4:
                self.t_status |= 2
                self.t_count = self.t_period
            if v & 8:
                self.t_status &= ~2
        elif a == 0xFF202008:
            self.t_period = (self.t_period & 0xFFFF0000) | (v & 0xFFFF)
            self.t_status &= ~2
        elif a == 0xFF20200C:
            self.t_period = (self.t_period & 0xFFFF) | ((v & 0xFFFF) << 16)
            self.t_status &= ~2
        elif a == 0xFF203020:                     # swap 요청
            self.pb_swap_at = self.instret + self.vsync_instrs
        elif a == 0xFF203024:
            self.pb_back = v
        else:
            raise SimError(f"알 수 없는 장치 쓰기 {a:#010x} ← {v:#x} (pc={self.pc:#x})")

    def pixel(self, buf_addr, x, y):
        b, off = self.region(buf_addr + (y << 9) + (x << 1))
        return int.from_bytes(b[off:off + 2], "little")

    def text_at(self, x, y, n):
        off = (y << 7) + x
        return bytes(self.chr[off:off + n]).decode("latin1")

    # ── 장치 시간 진행 / 인터럽트 ─────────────────────────────────────────
    def tick_devices(self):
        if self.t_status & 2:
            self.t_count -= self.tpi
            if self.t_count <= 0:
                self.t_status |= 1
                if self.t_control & 2:
                    self.t_count += self.t_period + 1
                else:
                    self.t_status &= ~2
        if self.pb_swap_at is not None and self.instret >= self.pb_swap_at:
            self.pb_front, self.pb_back = self.pb_back, self.pb_front
            self.pb_swap_at = None
        mip = 0
        if (self.t_status & 1) and (self.t_control & 1):
            mip |= 1 << 16
        if self.key_edge & self.key_mask:
            mip |= 1 << 18
        self.csr[0x344] = mip
        if (self.csr[0x300] & 8) and (mip & self.csr[0x304]):
            pend = mip & self.csr[0x304]
            irq = (pend & -pend).bit_length() - 1
            self.csr[0x341] = self.pc
            self.csr[0x342] = 0x80000000 | irq
            ms = self.csr[0x300]
            self.csr[0x300] = (ms & ~0x88) | ((ms & 8) << 4)   # MPIE=MIE, MIE=0
            self.pc = self.csr[0x305] & ~3

    # ── 실행 ─────────────────────────────────────────────────────────────
    def run(self, n):
        x = self.x
        for _ in range(n):
            while self.events and self.events[0][0] <= self.instret:
                self.events.pop(0)[1](self)
            self.tick_devices()
            pc = self.pc
            w = int.from_bytes(self.ram[pc:pc + 4], "little") if pc < 0x04000000 \
                else self.load(pc, 4)
            npc = (pc + 4) & MASK
            op = w & 0x7F
            rd = (w >> 7) & 31
            f3 = (w >> 12) & 7
            rs1 = (w >> 15) & 31
            rs2 = (w >> 20) & 31
            f7 = w >> 25
            a, b = x[rs1], x[rs2]
            r = None
            if op == 0x33:
                if f7 == 1:
                    sa, sb = sx(a, 32), sx(b, 32)
                    if f3 == 0:
                        r = a * b
                    elif f3 == 1:
                        r = (sa * sb) >> 32
                    elif f3 == 2:
                        r = (sa * b) >> 32
                    elif f3 == 3:
                        r = (a * b) >> 32
                    elif f3 == 4:
                        r = MASK if b == 0 else (sa if (sa == -2**31 and sb == -1)
                                                 else int(sa / sb))
                    elif f3 == 5:
                        r = MASK if b == 0 else a // b
                    elif f3 == 6:
                        r = a if b == 0 else (0 if (sa == -2**31 and sb == -1)
                                              else sa - int(sa / sb) * sb)
                    else:
                        r = a if b == 0 else a % b
                else:
                    sh = b & 31
                    r = {0: (a - b) if f7 == 0x20 else (a + b), 1: a << sh,
                         2: int(sx(a, 32) < sx(b, 32)), 3: int(a < b), 4: a ^ b,
                         5: (sx(a, 32) >> sh) if f7 == 0x20 else (a >> sh),
                         6: a | b, 7: a & b}[f3]
            elif op == 0x13:
                imm = sx(w >> 20, 12)
                sh = imm & 31
                r = {0: a + imm, 1: a << sh, 2: int(sx(a, 32) < imm),
                     3: int(a < (imm & MASK)), 4: a ^ (imm & MASK),
                     5: (sx(a, 32) >> sh) if f7 == 0x20 else (a >> sh),
                     6: a | (imm & MASK), 7: a & (imm & MASK)}[f3]
            elif op == 0x03:
                addr = a + sx(w >> 20, 12)
                n = {0: 1, 1: 2, 2: 4, 4: 1, 5: 2}[f3]
                r = self.load(addr, n, signed=f3 < 4)
            elif op == 0x23:
                imm = sx(((w >> 25) << 5) | ((w >> 7) & 31), 12)
                self.store(a + imm, {0: 1, 1: 2, 2: 4}[f3], b)
            elif op == 0x63:
                imm = sx((((w >> 31) & 1) << 12) | (((w >> 7) & 1) << 11) |
                         (((w >> 25) & 0x3F) << 5) | (((w >> 8) & 0xF) << 1), 13)
                sa, sb = sx(a, 32), sx(b, 32)
                take = {0: a == b, 1: a != b, 4: sa < sb, 5: sa >= sb,
                        6: a < b, 7: a >= b}[f3]
                if take:
                    npc = (pc + imm) & MASK
            elif op == 0x37:
                r = w & 0xFFFFF000
            elif op == 0x17:
                r = pc + (w & 0xFFFFF000)
            elif op == 0x6F:
                imm = sx((((w >> 31) & 1) << 20) | (((w >> 12) & 0xFF) << 12) |
                         (((w >> 20) & 1) << 11) | (((w >> 21) & 0x3FF) << 1), 21)
                r = pc + 4
                npc = (pc + imm) & MASK
            elif op == 0x67:
                r = pc + 4
                npc = (a + sx(w >> 20, 12)) & ~1 & MASK
            elif op == 0x0F:
                pass
            elif op == 0x73:
                if f3 == 0:
                    if w == 0x30200073:                       # mret
                        npc = self.csr[0x341]
                        ms = self.csr[0x300]
                        self.csr[0x300] = (ms & ~8) | ((ms >> 4) & 8) | 0x80
                    elif w in (0x10500073,):                  # wfi
                        pass
                    else:
                        raise SimError(f"ecall/ebreak at {pc:#x}")
                else:
                    c = w >> 20
                    old = self.csr.get(c, 0)
                    src = rs1 if f3 & 4 else a
                    if f3 & 3 == 1:
                        new = src
                    elif f3 & 3 == 2:
                        new = old | src
                    else:
                        new = old & ~src
                    if not (f3 & 3 != 1 and rs1 == 0):
                        if c != 0x344:
                            self.csr[c] = new & MASK
                    r = old
            else:
                raise SimError(f"지원하지 않는 opcode {op:#x} (w={w:#010x}) at pc={pc:#x}")
            if r is not None and rd:
                x[rd] = r & MASK
            self.pc = npc
            self.instret += 1

    def run_until(self, cond, limit):
        step = 200
        done = 0
        while done < limit:
            self.run(step)
            done += step
            if cond(self):
                return True
        return False


SEG = {0x3F: "0", 0x06: "1", 0x5B: "2", 0x4F: "3", 0x66: "4", 0x6D: "5", 0x7D: "6",
       0x07: "7", 0x7F: "8", 0x6F: "9", 0x77: "A", 0x7C: "b", 0x39: "C", 0x5E: "d",
       0x79: "E", 0x71: "F", 0x38: "L", 0x40: "-", 0x00: " "}


def hex_text(m):
    """HEX5..HEX0 를 사람이 읽는 문자열로"""
    digs = [(m.hex54 >> 8) & 0x7F, m.hex54 & 0x7F,
            (m.hex30 >> 24) & 0x7F, (m.hex30 >> 16) & 0x7F,
            (m.hex30 >> 8) & 0x7F, m.hex30 & 0x7F]
    return "".join(SEG.get(d, "?") for d in digs)


def load_bin(path):
    with open(path, "rb") as f:
        return f.read()


def word(m, addr):
    return struct.unpack("<I", m.ram[addr:addr + 4])[0]
