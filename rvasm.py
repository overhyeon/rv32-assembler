#!/usr/bin/env python3
"""
rvasm.py — RV32IM (+Zicsr) 어셈블러 (시스템 소프트웨어 과제)

  입력 : prog.s  (단일 소스 파일)
  출력 : prog.bin (text ‖ 0패딩 ‖ data, 0x00010000 에 로드하는 raw 이미지)
         prog.lst (주소 · 기계어 · 소스 리스팅 + 심볼 테이블)

  구조 : Pass 1 (주소 배정) → 섹션 배치 → Pass 2 (인코딩) → 출력
  오류가 하나라도 있으면 .bin 을 만들지 않는다.

사용법:
  python3 rvasm.py prog.s                # prog.bin, prog.lst 생성
  python3 rvasm.py prog.s -o out.bin -l out.lst
"""

import argparse
import os
import re
import struct
import sys

# ═══════════════════════════════════════════════════════════════════════════
# 1. 상수 / 테이블
# ═══════════════════════════════════════════════════════════════════════════

TEXT_START = 0x00010000
STACK_TOP = 0x00040000
SECTION_ALIGN = 16
NOP = 0x00000013
MASK32 = 0xFFFFFFFF

# ── 레지스터 ────────────────────────────────────────────────────────────────
REGS = {f"x{i}": i for i in range(32)}
_ABI = ["zero", "ra", "sp", "gp", "tp", "t0", "t1", "t2", "s0", "s1",
        "a0", "a1", "a2", "a3", "a4", "a5", "a6", "a7",
        "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11",
        "t3", "t4", "t5", "t6"]
REGS.update({n: i for i, n in enumerate(_ABI)})
REGS["fp"] = 8

# ── CSR 이름 → 번호 ─────────────────────────────────────────────────────────
CSRS = {
    "mstatus": 0x300, "mie": 0x304, "mtvec": 0x305, "mscratch": 0x340,
    "mepc": 0x341, "mcause": 0x342, "mtval": 0x343, "mip": 0x344, "mhartid": 0xF14,
}

# ── 실제 CPU 명령 56개 ─────────────────────────────────────────────────────
# R-type: name -> (funct7, funct3)          opcode 0110011
R_OPS = {
    "add": (0x00, 0), "sub": (0x20, 0), "sll": (0x00, 1), "slt": (0x00, 2),
    "sltu": (0x00, 3), "xor": (0x00, 4), "srl": (0x00, 5), "sra": (0x20, 5),
    "or": (0x00, 6), "and": (0x00, 7),
    "mul": (0x01, 0), "mulh": (0x01, 1), "mulhsu": (0x01, 2), "mulhu": (0x01, 3),
    "div": (0x01, 4), "divu": (0x01, 5), "rem": (0x01, 6), "remu": (0x01, 7),
}
# I-type 산술: name -> funct3               opcode 0010011
I_ARITH = {"addi": 0, "slti": 2, "sltiu": 3, "xori": 4, "ori": 6, "andi": 7}
# 시프트 즉시값: name -> (imm[11:5], funct3)
I_SHIFT = {"slli": (0x00, 1), "srli": (0x00, 5), "srai": (0x20, 5)}
# 로드: name -> funct3                      opcode 0000011
LOADS = {"lb": 0, "lh": 1, "lw": 2, "lbu": 4, "lhu": 5}
# 스토어: name -> funct3                    opcode 0100011
STORES = {"sb": 0, "sh": 1, "sw": 2}
# 분기: name -> funct3                      opcode 1100011
BRANCHES = {"beq": 0, "bne": 1, "blt": 4, "bge": 5, "bltu": 6, "bgeu": 7}
# CSR: name -> funct3                       opcode 1110011
CSR_REG = {"csrrw": 1, "csrrs": 2, "csrrc": 3}
CSR_IMM = {"csrrwi": 5, "csrrsi": 6, "csrrci": 7}
# 고정 인코딩
FIXED = {
    "ecall": 0x00000073, "ebreak": 0x00100073, "fence": 0x0FF0000F,
    "mret": 0x30200073, "wfi": 0x10500073,
}

OP_R, OP_IMM, OP_LOAD, OP_STORE = 0x33, 0x13, 0x03, 0x23
OP_BRANCH, OP_JAL, OP_JALR = 0x63, 0x6F, 0x67
OP_LUI, OP_AUIPC, OP_SYSTEM = 0x37, 0x17, 0x73

REAL_MNEMONICS = (set(R_OPS) | set(I_ARITH) | set(I_SHIFT) | set(LOADS) |
                  set(STORES) | set(BRANCHES) | set(CSR_REG) | set(CSR_IMM) |
                  set(FIXED) | {"lui", "auipc", "jal", "jalr"})

# 과제 표의 가상 명령 20개 + 배포 예제가 사용하는 csrs, bgtz, bltz
PSEUDO_MNEMONICS = {
    "li", "la", "mv", "nop", "not", "neg", "j", "jr", "call", "ret",
    "beqz", "bnez", "bgt", "ble", "bgtu", "bleu",
    "csrr", "csrw", "csrsi", "csrci",
    "csrs", "bgtz", "bltz",
}

# 지원하지 않는 확장(오류 메시지를 친절하게 하기 위함)
UNSUPPORTED_HINT = re.compile(r"^(f[a-z]|lr\.|sc\.|amo|c\.|sret|hfence|hlv|hsv|cbo)")

# ═══════════════════════════════════════════════════════════════════════════
# 2. 오류 / 소스 구조
# ═══════════════════════════════════════════════════════════════════════════


class AsmError(Exception):
    pass


class Undefined(AsmError):
    """아직(또는 끝까지) 정의되지 않은 심볼"""

    def __init__(self, name):
        super().__init__(f"정의되지 않은 심볼 '{name}'")
        self.name = name


class Stmt:
    """소스 한 문장(명령 또는 지시어)"""
    __slots__ = ("lineno", "src", "op", "args", "section", "offset", "size",
                 "li_long", "out", "bad")

    def __init__(self, lineno, src, op, args):
        self.lineno = lineno
        self.src = src
        self.op = op            # 소문자 니모닉 / 지시어
        self.args = args        # 피연산자 문자열 리스트
        self.section = None
        self.offset = 0
        self.size = 0
        self.li_long = None     # li 가 2명령으로 확장되는가 (Pass 1 에서 결정)
        self.out = []           # Pass 2 결과: [(offset, bytes, 설명)]
        self.bad = False        # Pass 1 에서 오류가 난 문장 (Pass 2 에서 다시 보고하지 않음)


# ═══════════════════════════════════════════════════════════════════════════
# 3. 렉싱: 주석 제거, 문장 분리, 피연산자 분리
# ═══════════════════════════════════════════════════════════════════════════

def _scan_quoted(s, i):
    """s[i] 가 따옴표일 때, 닫는 따옴표 다음 인덱스를 돌려준다"""
    q = s[i]
    i += 1
    while i < len(s):
        if s[i] == "\\":
            i += 2
            continue
        if s[i] == q:
            return i + 1
        i += 1
    raise AsmError("닫히지 않은 따옴표")


def strip_comment(line):
    """# 이후를 지운다. 문자열 / 문자 상수 안의 # 는 보존"""
    i = 0
    while i < len(line):
        c = line[i]
        if c in "\"'":
            i = _scan_quoted(line, i)
            continue
        if c == "#":
            return line[:i]
        i += 1
    return line


def split_top(s, sep):
    """따옴표·괄호 밖의 sep 로 나눈다"""
    parts, depth, cur, i = [], 0, [], 0
    while i < len(s):
        c = s[i]
        if c in "\"'":
            j = _scan_quoted(s, i)
            cur.append(s[i:j])
            i = j
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        if c == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    parts.append("".join(cur))
    return parts


LABEL_RE = re.compile(r"^\s*([A-Za-z_.][\w.]*)\s*:")
SYMBOL_RE = re.compile(r"^[A-Za-z_.][\w.]*$")


# ═══════════════════════════════════════════════════════════════════════════
# 4. 수식 계산기 (C 언어 우선순위)
#    | ^ & << >> + - * / % 단항(- ~ +) 괄호, 문자 상수
# ═══════════════════════════════════════════════════════════════════════════

_TOK_RE = re.compile(r"""
    \s*(?:
      (?P<num>0[xX][0-9a-fA-F]+|0[bB][01]+|\d+)
    | (?P<chr>'(?:\\.|[^'\\])')
    | (?P<id>[A-Za-z_.][\w.]*)
    | (?P<op><<|>>|[-+*/%&|^~()])
    )""", re.X)

_ESC = {"n": 10, "t": 9, "r": 13, "0": 0, "b": 8, "\\": 92, "'": 39, '"': 34}


def parse_char_literal(tok):
    body = tok[1:-1]
    if body.startswith("\\"):
        e = body[1:]
        if e in _ESC:
            return _ESC[e]
        raise AsmError(f"알 수 없는 이스케이프 {tok}")
    return ord(body)


def tokenize_expr(s):
    toks, pos = [], 0
    s = s.rstrip()
    while pos < len(s):
        m = _TOK_RE.match(s, pos)
        if not m or m.end() == pos:
            raise AsmError(f"수식을 해석할 수 없음: '{s[pos:].strip()}'")
        pos = m.end()
        kind = m.lastgroup
        toks.append((kind, m.group(kind)))
    return toks


class ExprEval:
    """
    수식 계산기 (C 언어 우선순위). 배포 예제의 상수 수식을 처리하기 위해 필요
      예) (1 << IRQ_TIMER) | (1 << IRQ_KEY),  SCREEN_H * 512 / 4,  -'a' + 10
    resolve(name) -> (value, is_address)  ; 정의 안 되었으면 Undefined
    """

    def __init__(self, resolve):
        self.resolve = resolve
        self.used_address = False

    def eval(self, s):
        self.toks = tokenize_expr(s)
        if not self.toks:
            raise AsmError("값이 비어 있음")
        self.i = 0
        v = self.p_or()
        if self.i != len(self.toks):
            raise AsmError(f"수식 끝에 남은 토큰: '{self.toks[self.i][1]}'")
        return v

    # ── 재귀 하강 ──
    def peek(self):
        return self.toks[self.i][1] if self.i < len(self.toks) else None

    def take(self):
        t = self.toks[self.i]
        self.i += 1
        return t

    def _bin(self, sub, ops):
        v = sub()
        while self.peek() in ops and self.toks[self.i][0] == "op":
            op = self.take()[1]
            r = sub()
            v = ops[op](v, r)
        return v

    def p_or(self):
        return self._bin(self.p_xor, {"|": lambda a, b: a | b})

    def p_xor(self):
        return self._bin(self.p_and, {"^": lambda a, b: a ^ b})

    def p_and(self):
        return self._bin(self.p_shift, {"&": lambda a, b: a & b})

    def p_shift(self):
        return self._bin(self.p_add, {"<<": lambda a, b: a << b,
                                      ">>": lambda a, b: a >> b})

    def p_add(self):
        return self._bin(self.p_mul, {"+": lambda a, b: a + b,
                                      "-": lambda a, b: a - b})

    def p_mul(self):
        def div(a, b):
            if b == 0:
                raise AsmError("0 으로 나눔")
            q = abs(a) // abs(b)
            return q if (a >= 0) == (b >= 0) else -q

        def mod(a, b):
            return a - div(a, b) * b
        return self._bin(self.p_unary, {"*": lambda a, b: a * b, "/": div, "%": mod})

    def p_unary(self):
        t = self.peek()
        if t is not None and self.toks[self.i][0] == "op" and t in "-+~":
            self.take()
            v = self.p_unary()
            return {"-": -v, "+": v, "~": ~v}[t]
        return self.p_atom()

    def p_atom(self):
        if self.i >= len(self.toks):
            raise AsmError("수식이 중간에 끝남")
        kind, val = self.take()
        if kind == "num":
            return int(val, 0)
        if kind == "chr":
            return parse_char_literal(val)
        if kind == "id":
            v, is_addr = self.resolve(val)
            if is_addr:
                self.used_address = True
            return v
        if val == "(":
            v = self.p_or()
            if self.peek() != ")":
                raise AsmError("괄호 ')' 가 맞지 않음")
            self.take()
            return v
        raise AsmError(f"예상치 못한 토큰 '{val}'")


# ═══════════════════════════════════════════════════════════════════════════
# 5. 비트 필드 / 인코더
# ═══════════════════════════════════════════════════════════════════════════

def check_signed(v, bits, what):
    lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
    if not lo <= v <= hi:
        raise AsmError(f"{what} {v} 가 {bits}비트 부호 있는 범위({lo}~{hi})를 벗어남")


def check_unsigned(v, bits, what):
    if not 0 <= v < (1 << bits):
        raise AsmError(f"{what} {v} 가 범위(0~{(1 << bits) - 1})를 벗어남")


def to_s32(v):
    """32비트 값으로 받아들인 뒤 부호 있는 정수로 (li, .word 등)"""
    if not -(1 << 31) <= v <= 0xFFFFFFFF:
        raise AsmError(f"값 {v:#x} 가 32비트 범위를 벗어남")
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v & 0x80000000 else v


def enc_r(f7, rs2, rs1, f3, rd, op):
    return (f7 << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def enc_i(imm, rs1, f3, rd, op):
    check_signed(imm, 12, "즉시값")
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def enc_s(imm, rs2, rs1, f3, op):
    check_signed(imm, 12, "오프셋")
    imm &= 0xFFF
    return (((imm >> 5) & 0x7F) << 25) | (rs2 << 20) | (rs1 << 15) | \
        (f3 << 12) | ((imm & 0x1F) << 7) | op


def enc_b(off, rs2, rs1, f3, op):
    if off & 1:
        raise AsmError(f"분기 오프셋 {off} 가 홀수")
    check_signed(off, 13, "분기 오프셋")
    o = off & 0x1FFF
    return (((o >> 12) & 1) << 31) | (((o >> 5) & 0x3F) << 25) | (rs2 << 20) | \
        (rs1 << 15) | (f3 << 12) | (((o >> 1) & 0xF) << 8) | \
        (((o >> 11) & 1) << 7) | op


def enc_u(imm20, rd, op):
    check_unsigned(imm20, 20, "상위 즉시값")
    return (imm20 << 12) | (rd << 7) | op


def enc_j(off, rd, op):
    if off & 1:
        raise AsmError(f"점프 오프셋 {off} 가 홀수")
    check_signed(off, 21, "점프 오프셋")
    o = off & 0x1FFFFF
    return (((o >> 20) & 1) << 31) | (((o >> 1) & 0x3FF) << 21) | \
        (((o >> 11) & 1) << 20) | (((o >> 12) & 0xFF) << 12) | (rd << 7) | op


def split_hi_lo(v):
    """32비트 값 v 를 lui/auipc 의 hi20 과 addi 의 lo12 로 나눈다"""
    hi = (v + 0x800) >> 12
    lo = v - (hi << 12)
    return hi & 0xFFFFF, lo


# ═══════════════════════════════════════════════════════════════════════════
# 6. 어셈블러 본체
# ═══════════════════════════════════════════════════════════════════════════

SECTIONS = ("text", "data", "bss")
SECTION_DIRECTIVES = {".text": "text", ".data": "data", ".bss": "bss"}
DATA_SIZES = {".byte": 1, ".half": 2, ".word": 4}
# 과제에서 "구현하지 않아도 되는 것" 으로 정한 지시어 → '지원하지 않는 지시어' 오류
UNSUPPORTED_DIRECTIVES = {".section", ".rodata", ".string", ".dword", ".float", ".double",
                          ".balign", ".p2align", ".org", ".macro", ".endm", ".include",
                          ".option", ".attribute", ".comm", ".lcomm", ".size", ".type", ".set"}


class Assembler:
    def __init__(self, text_start=TEXT_START, stack_top=STACK_TOP):
        self.text_start = text_start
        self.stack_top = stack_top
        self.errors = []          # (lineno, msg)
        self.warnings = []
        self.stmts = []
        self.labels = {}          # name -> (section, offset, lineno)
        self.equs = {}            # name -> (expr, lineno)
        self.equ_cache = {}
        self.globals = set()
        self.base = {}
        self.sec_size = {}
        self.sec_align = {s: SECTION_ALIGN for s in SECTIONS}
        self.symbols_ready = False

    # ── 오류 기록 ─────────────────────────────────────────────────────────
    def err(self, lineno, msg):
        self.errors.append((lineno, msg))

    def warn(self, lineno, msg):
        self.warnings.append((lineno, msg))

    # ── 0단계: 소스 → 문장 리스트 ───────────────────────────────────────────
    def parse(self, source):
        self.lines = source.splitlines()
        for lineno, raw in enumerate(self.lines, 1):
            try:
                piece = strip_comment(raw)
                while True:                       # 한 줄에 라벨이 여러 개 올 수 있음
                    m = LABEL_RE.match(piece)
                    if not m:
                        break
                    self.stmts.append(Stmt(lineno, raw, ":label", [m.group(1)]))
                    piece = piece[m.end():]
                piece = piece.strip()
                if not piece:
                    continue
                parts = piece.split(None, 1)
                op = parts[0].lower()
                rest = parts[1] if len(parts) > 1 else ""
                args = [x.strip() for x in split_top(rest, ",")] if rest.strip() else []
                self.stmts.append(Stmt(lineno, raw, op, args))
            except AsmError as e:
                self.err(lineno, str(e))

    # ── 심볼 조회 ────────────────────────────────────────────────────────
    def predefined(self):
        if not self.symbols_ready:
            return {"TEXT_START": (self.text_start, False),
                    "_stack_top": (self.stack_top, False)}
        return {
            "TEXT_START": (self.text_start, False),
            "_data_start": (self.base["data"], True),
            "_bss_start": (self.base["bss"], True),
            "_bss_end": (self.base["bss"] + self.sec_size["bss"], True),
            "_stack_top": (self.stack_top, False),
        }

    _ADDR_SYMS = {"_data_start", "_bss_start", "_bss_end"}

    def resolve(self, name, stack=()):
        if name in self.labels:
            if not self.symbols_ready:
                raise Undefined(name)
            sec, off, _ = self.labels[name]
            return self.base[sec] + off, True
        if name in self.equs:
            if name in self.equ_cache:
                return self.equ_cache[name]
            if name in stack:
                raise AsmError(f".equ '{name}' 이 자기 자신을 참조함")
            expr, _ = self.equs[name]
            ev = ExprEval(lambda n: self.resolve(n, stack + (name,)))
            v = ev.eval(expr)
            r = (v, ev.used_address)
            if not ev.used_address or self.symbols_ready:
                self.equ_cache[name] = r
            return r
        pre = self.predefined()
        if name in pre:
            return pre[name]
        if name in self._ADDR_SYMS:
            raise Undefined(name)
        if name in REGS or name in CSRS:
            raise AsmError(f"'{name}' 는 이 자리에 올 수 없음(값이 필요)")
        raise Undefined(name)

    def evaluate(self, expr, st=None, pc=0):
        return ExprEval(self.resolve).eval(expr)

    def evaluate_ex(self, expr, st=None):
        ev = ExprEval(self.resolve)
        v = ev.eval(expr)
        return v, ev.used_address

    # ── 피연산자 해석 ────────────────────────────────────────────────────
    @staticmethod
    def reg(s):
        r = REGS.get(s.strip().lower())
        if r is None:
            raise AsmError(f"잘못된 레지스터 '{s.strip()}'")
        return r

    def csr(self, s, st):
        name = s.strip().lower()
        if name in CSRS:
            return CSRS[name]
        try:
            v = self.evaluate(s, st)
        except Undefined:
            raise AsmError(f"알 수 없는 CSR '{s.strip()}'")
        check_unsigned(v, 12, "CSR 번호")
        return v

    _MEM_RE = re.compile(r"^(.*?)\(\s*([A-Za-z0-9_]+)\s*\)\s*$")

    def mem(self, s, st):
        """imm(rs1) / (rs1) → (imm, rs1)"""
        m = self._MEM_RE.match(s.strip())
        if not m:
            raise AsmError(f"메모리 피연산자는 imm(rs1) 형식이어야 함: '{s}'")
        off = m.group(1).strip()
        imm = self.evaluate(off, st) if off else 0
        return imm, self.reg(m.group(2))

    @staticmethod
    def nargs(st, *counts):
        if len(st.args) not in counts:
            want = " 또는 ".join(str(c) for c in counts)
            raise AsmError(f"'{st.op}' 의 피연산자 개수가 {len(st.args)}개 "
                           f"(필요: {want}개)")

    # ── 가상 명령 크기 결정 (Pass 1) ──────────────────────────────────────
    def li_is_long(self, st):
        """li 가 lui+addi 2명령인지. 주소(라벨)가 섞이거나 값이 아직 모르면 2명령"""
        try:
            v, is_addr = self.evaluate_ex(st.args[1], st)
        except Undefined:
            return True
        if is_addr:
            return True
        v = to_s32(v)
        return not -2048 <= v <= 2047

    def inst_size(self, st):
        op = st.op
        if op == "li":
            self.nargs(st, 2)
            st.li_long = self.li_is_long(st)
            return 8 if st.li_long else 4
        if op == "la":
            return 8
        if op in REAL_MNEMONICS or op in PSEUDO_MNEMONICS:
            return 4
        if UNSUPPORTED_HINT.match(op):
            raise AsmError(f"지원하지 않는 명령 '{op}' (실수·원자·압축 명령 등은 과제 범위 밖)")
        raise AsmError(f"알 수 없는 명령 '{op}'")

    # ── Pass 1 : 주소 배정 ───────────────────────────────────────────────
    def pass1(self):
        sec = "text"
        lc = {s: 0 for s in SECTIONS}
        for st in self.stmts:
            st.section = sec
            st.offset = lc[sec]
            try:
                if st.op == ":label":
                    self.define_label(st.args[0], sec, lc[sec], st.lineno)
                    continue
                if st.op.startswith("."):
                    new_sec = self.directive_pass1(st, sec, lc)
                    if new_sec:
                        sec = new_sec
                        st.section, st.offset = sec, lc[sec]
                    continue
                if sec == "bss":
                    raise AsmError(".bss 영역에는 명령을 둘 수 없음")
                st.size = self.inst_size(st)
                if lc[sec] % 4:
                    self.warn(st.lineno, "명령이 4바이트 경계에 있지 않음 (.align 2 필요)")
                lc[sec] += st.size
            except AsmError as e:
                st.bad = True
                self.err(st.lineno, str(e))
        self.sec_size = dict(lc)

    def define_label(self, name, sec, off, lineno):
        if name in self.labels:
            raise AsmError(f"중복 라벨 '{name}' (처음 정의: {self.labels[name][2]}행)")
        if name in self.equs:
            raise AsmError(f"'{name}' 은 이미 .equ 로 정의됨")
        if name in REGS:
            raise AsmError(f"레지스터 이름 '{name}' 은 라벨로 쓸 수 없음")
        self.labels[name] = (sec, off, lineno)

    def directive_pass1(self, st, sec, lc):
        op, a = st.op, st.args
        if op in SECTION_DIRECTIVES:
            return SECTION_DIRECTIVES[op]
        if op in (".globl", ".global"):
            if not a:
                raise AsmError(f"{op} 뒤에 심볼 이름이 필요")
            for s in a:
                self.globals.add(s.strip())
            return None
        if op == ".equ":
            self.nargs(st, 2)
            name = a[0].strip()
            if not SYMBOL_RE.match(name):
                raise AsmError(f"잘못된 이름 '{name}'")
            if name in self.equs or name in self.labels:
                raise AsmError(f"'{name}' 재정의 불가")
            if name.lower() in REGS:
                raise AsmError(f"레지스터 이름 '{name}' 은 .equ 로 쓸 수 없음")
            self.equs[name] = (a[1], st.lineno)
            return None
        # ── 크기를 갖는 지시어 ──
        if op in DATA_SIZES:
            if sec == "bss":
                raise AsmError(f".bss 안에서는 {op} 를 쓸 수 없음 (.space 만 허용)")
            if not a:
                raise AsmError(f"{op} 뒤에 값이 필요")
            n = DATA_SIZES[op]
            if n > 1 and lc[sec] % n:
                self.warn(st.lineno, f"{op} 가 {n}의 배수가 아닌 주소에 놓임 "
                                     f"(오프셋 {lc[sec]:#x}) — .align 을 확인하세요")
            st.size = n * len(a)
        elif op in (".ascii", ".asciz"):
            if sec == "bss":
                raise AsmError(f".bss 안에서는 {op} 를 쓸 수 없음")
            if not a:
                raise AsmError(f"{op} 뒤에 문자열이 필요")
            st.size = sum(len(parse_string(s)) + (op == ".asciz") for s in a)
        elif op == ".space":
            self.nargs(st, 1)
            n = self.const_eval(a[0], st, op)
            if n < 0:
                raise AsmError(".space 크기가 음수")
            st.size = n
        elif op == ".align":
            self.nargs(st, 1)
            k = self.const_eval(a[0], st, op)
            if not 0 <= k <= 12:
                raise AsmError(f".align {k} 범위 밖 (0~12)")
            n = 1 << k
            self.sec_align[sec] = max(self.sec_align[sec], n)
            st.size = (n - lc[sec] % n) % n
        elif op in UNSUPPORTED_DIRECTIVES:
            raise AsmError(f"지원하지 않는 지시어 '{op}'")
        else:
            raise AsmError(f"알 수 없는 지시어 '{op}'")
        lc[sec] += st.size
        return None

    def const_eval(self, expr, st, what):
        try:
            return self.evaluate(expr, st)
        except Undefined as e:
            raise AsmError(f"{what} 의 값은 앞에서 정의된 상수여야 함 ({e})")

    # ── 섹션 배치 ────────────────────────────────────────────────────────
    def layout(self):
        def up(v, a):
            return (v + a - 1) // a * a
        self.base["text"] = self.text_start
        self.base["data"] = up(self.base["text"] + self.sec_size["text"],
                               self.sec_align["data"])
        self.base["bss"] = up(self.base["data"] + self.sec_size["data"],
                              self.sec_align["bss"])
        self.symbols_ready = True
        self.equ_cache.clear()
        end = self.base["bss"] + self.sec_size["bss"]
        if end > self.stack_top:
            self.warn(0, f"프로그램 끝({end:#x}) 이 _stack_top({self.stack_top:#x}) 을 넘음")

    # ── Pass 2 : 인코딩 ──────────────────────────────────────────────────
    def pass2(self):
        for st in self.stmts:
            if st.op == ":label" or st.bad:
                continue
            try:
                if st.op.startswith("."):
                    self.directive_pass2(st)
                else:
                    pc = self.base[st.section] + st.offset
                    words = self.expand(st, pc)
                    if len(words) * 4 != st.size:
                        raise AsmError(f"내부 오류: 크기 불일치 {st.op}")
                    for k, (w, desc) in enumerate(words):
                        st.out.append((st.offset + 4 * k,
                                       struct.pack("<I", w & 0xFFFFFFFF), desc))
            except AsmError as e:
                self.err(st.lineno, str(e))

    def directive_pass2(self, st):
        op, a = st.op, st.args
        if op in DATA_SIZES:
            n = DATA_SIZES[op]
            buf = bytearray()
            for e in a:
                v = self.evaluate(e, st)
                lo, hi = -(1 << (8 * n - 1)), (1 << (8 * n)) - 1
                if not lo <= v <= hi:
                    raise AsmError(f"{op} 값 {v} 가 범위({lo}~{hi})를 벗어남")
                buf += (v & hi).to_bytes(n, "little")
            st.out.append((st.offset, bytes(buf), None))
        elif op in (".ascii", ".asciz"):
            buf = bytearray()
            for s in a:
                buf += parse_string(s)
                if op == ".asciz":
                    buf.append(0)
            st.out.append((st.offset, bytes(buf), None))
        elif op == ".space":
            if st.section != "bss" and st.size:
                st.out.append((st.offset, bytes(st.size), None))
        elif op == ".align":
            if st.section != "bss" and st.size:
                if st.section == "text" and st.size % 4 == 0 and st.offset % 4 == 0:
                    pad = struct.pack("<I", NOP) * (st.size // 4)  # text 는 nop 로 채움
                else:
                    pad = bytes(st.size)
                st.out.append((st.offset, pad, None))

    # ── 명령 확장 + 인코딩 ───────────────────────────────────────────────
    def expand(self, st, pc):
        """→ [(32비트 기계어, 설명 문자열)]"""
        op, a = st.op, st.args
        R, E = self.reg, lambda s: self.evaluate(s, st)

        # ── 가상 명령 → 실제 명령 ──
        if op == "nop":
            self.nargs(st, 0)
            return [(NOP, "addi x0, x0, 0")]
        if op == "li":
            rd, v = R(a[0]), to_s32(E(a[1]))
            if not st.li_long:
                return [(enc_i(v, 0, 0, rd, OP_IMM), f"addi {_ABI[rd]}, zero, {v}")]
            hi, lo = split_hi_lo(v)
            return [(enc_u(hi, rd, OP_LUI), f"lui {_ABI[rd]}, {hi:#x}"),
                    (enc_i(lo, rd, 0, rd, OP_IMM), f"addi {_ABI[rd]}, {_ABI[rd]}, {lo}")]
        if op == "la":
            self.nargs(st, 2)
            rd = R(a[0])
            delta = to_s32(E(a[1]) - pc)
            hi, lo = split_hi_lo(delta)
            return [(enc_u(hi, rd, OP_AUIPC), f"auipc {_ABI[rd]}, {hi:#x}"),
                    (enc_i(lo, rd, 0, rd, OP_IMM), f"addi {_ABI[rd]}, {_ABI[rd]}, {lo}")]
        if op == "mv":
            self.nargs(st, 2)
            return self.real("addi", [a[0], a[1], "0"], st, pc)
        if op == "not":
            self.nargs(st, 2)
            return self.real("xori", [a[0], a[1], "-1"], st, pc)
        if op == "neg":
            self.nargs(st, 2)
            return self.real("sub", [a[0], "x0", a[1]], st, pc)
        if op in ("beqz", "bnez", "bltz", "bgtz"):
            self.nargs(st, 2)
            rs, L = a[0], a[1]
            m = {"beqz": ("beq", rs, "x0"), "bnez": ("bne", rs, "x0"),
                 "bltz": ("blt", rs, "x0"), "bgtz": ("blt", "x0", rs)}[op]
            return self.real(m[0], [m[1], m[2], L], st, pc)
        if op in ("bgt", "ble", "bgtu", "bleu"):
            self.nargs(st, 3)
            real = {"bgt": "blt", "ble": "bge", "bgtu": "bltu", "bleu": "bgeu"}[op]
            return self.real(real, [a[1], a[0], a[2]], st, pc)
        if op == "j":
            self.nargs(st, 1)
            return self.real("jal", ["x0", a[0]], st, pc)
        if op == "jr":
            self.nargs(st, 1)
            return self.real("jalr", ["x0", f"0({a[0]})"], st, pc)
        if op == "ret":
            self.nargs(st, 0)
            return self.real("jalr", ["x0", "0(ra)"], st, pc)
        if op == "call":
            self.nargs(st, 1)
            return self.real("jal", ["ra", a[0]], st, pc)
        if op == "csrr":
            self.nargs(st, 2)
            return self.real("csrrs", [a[0], a[1], "x0"], st, pc)
        if op in ("csrw", "csrs"):
            self.nargs(st, 2)
            return self.real({"csrw": "csrrw", "csrs": "csrrs"}[op],
                             ["x0", a[0], a[1]], st, pc)
        if op in ("csrsi", "csrci"):
            self.nargs(st, 2)
            return self.real(op[:3] + "r" + op[3:], ["x0", a[0], a[1]], st, pc)
        return self.real(op, a, st, pc)

    def real(self, op, a, st, pc):
        """실제 명령 하나를 인코딩한다"""
        R = self.reg

        def E(s):
            return self.evaluate(s, st)

        def cnt(*n):
            if len(a) not in n:
                want = " 또는 ".join(str(c) for c in n)
                raise AsmError(f"'{op}' 의 피연산자 개수가 {len(a)}개 (필요: {want}개)")

        def name(r):
            return _ABI[r]

        if op in R_OPS:
            cnt(3)
            rd, rs1, rs2 = R(a[0]), R(a[1]), R(a[2])
            f7, f3 = R_OPS[op]
            return [(enc_r(f7, rs2, rs1, f3, rd, OP_R),
                     f"{op} {name(rd)}, {name(rs1)}, {name(rs2)}")]
        if op in I_ARITH:
            cnt(3)
            rd, rs1, imm = R(a[0]), R(a[1]), E(a[2])
            return [(enc_i(imm, rs1, I_ARITH[op], rd, OP_IMM),
                     f"{op} {name(rd)}, {name(rs1)}, {imm}")]
        if op in I_SHIFT:
            cnt(3)
            rd, rs1, sh = R(a[0]), R(a[1]), E(a[2])
            check_unsigned(sh, 5, "시프트 양(shamt)")
            f7, f3 = I_SHIFT[op]
            return [(enc_r(f7, sh, rs1, f3, rd, OP_IMM),
                     f"{op} {name(rd)}, {name(rs1)}, {sh}")]
        if op in LOADS:
            cnt(2)
            rd = R(a[0])
            imm, rs1 = self.mem(a[1], st)
            return [(enc_i(imm, rs1, LOADS[op], rd, OP_LOAD),
                     f"{op} {name(rd)}, {imm}({name(rs1)})")]
        if op in STORES:
            cnt(2)
            rs2 = R(a[0])
            imm, rs1 = self.mem(a[1], st)
            return [(enc_s(imm, rs2, rs1, STORES[op], OP_STORE),
                     f"{op} {name(rs2)}, {imm}({name(rs1)})")]
        if op in BRANCHES:
            cnt(3)
            rs1, rs2 = R(a[0]), R(a[1])
            off = E(a[2]) - pc
            return [(enc_b(off, rs2, rs1, BRANCHES[op], OP_BRANCH),
                     f"{op} {name(rs1)}, {name(rs2)}, {off:+d}")]
        if op == "jal":
            cnt(1, 2)
            if len(a) == 1:
                rd, L = 1, a[0]          # jal label ≡ jal ra, label
            else:
                rd, L = R(a[0]), a[1]
            off = E(L) - pc
            return [(enc_j(off, rd, OP_JAL), f"jal {name(rd)}, {off:+d}")]
        if op == "jalr":
            cnt(2)                       # jalr rd, imm(rs1)
            rd = R(a[0])
            imm, rs1 = self.mem(a[1], st)
            return [(enc_i(imm, rs1, 0, rd, OP_JALR),
                     f"jalr {name(rd)}, {imm}({name(rs1)})")]
        if op in ("lui", "auipc"):
            cnt(2)
            rd, imm = R(a[0]), E(a[1])
            return [(enc_u(imm, rd, OP_LUI if op == "lui" else OP_AUIPC),
                     f"{op} {name(rd)}, {imm & 0xFFFFF:#x}")]
        if op in CSR_REG:
            cnt(3)
            rd, c, rs1 = R(a[0]), self.csr(a[1], st), R(a[2])
            return [(enc_i_raw(c, rs1, CSR_REG[op], rd, OP_SYSTEM),
                     f"{op} {name(rd)}, {c:#x}, {name(rs1)}")]
        if op in CSR_IMM:
            cnt(3)
            rd, c, u = R(a[0]), self.csr(a[1], st), E(a[2])
            check_unsigned(u, 5, "CSR 즉시값(uimm5)")
            return [(enc_i_raw(c, u, CSR_IMM[op], rd, OP_SYSTEM),
                     f"{op} {name(rd)}, {c:#x}, {u}")]
        if op in FIXED:
            if a:
                raise AsmError(f"'{op}' 는 피연산자가 없음 (fence 는 인자 없이만 지원)")
            return [(FIXED[op], op)]
        raise AsmError(f"알 수 없는 명령 '{op}'")

    # ── 전체 실행 ────────────────────────────────────────────────────────
    def assemble(self, source):
        self.parse(source)
        self.pass1()
        self.layout()
        self.pass2()
        # 전역 심볼 검사
        for g in sorted(self.globals):
            if g not in self.labels and g not in self.equs:
                self.err(0, f".globl 심볼 '{g}' 이 정의되지 않음")
        if "_start" in self.labels:
            sec, off, ln = self.labels["_start"]
            if (sec, off) != ("text", 0):
                self.warn(ln, "_start 가 .text 의 첫 명령이 아님 "
                              "(CPU 는 0x00010000 부터 실행함)")
        self.errors.sort(key=lambda e: e[0])
        return not self.errors

    # ── 이미지 만들기 ────────────────────────────────────────────────────
    def section_bytes(self, sec):
        buf = bytearray(self.sec_size[sec])
        for st in self.stmts:
            if st.section == sec:
                for off, b, _ in st.out:
                    buf[off:off + len(b)] = b
        return bytes(buf)

    def image(self):
        """text ‖ 0패딩 ‖ data  (.bss 는 포함하지 않음)"""
        text = self.section_bytes("text")
        data = self.section_bytes("data")
        if not data:
            return text
        pad = self.base["data"] - self.base["text"] - len(text)
        return text + bytes(pad) + data

    # ── 리스팅 ──────────────────────────────────────────────────────────
    def listing(self, src_name):
        """각 줄: 주소  기계어(16진 8자리)  원본 소스. 가상 명령은 확장 결과를 모두 보인다"""
        rows_by_line, addr_by_line, sec_by_line, equ_by_line = {}, {}, {}, {}
        for st in self.stmts:
            base = self.base[st.section]
            addr_by_line.setdefault(st.lineno, base + st.offset)
            sec_by_line.setdefault(st.lineno, st.section)
            if st.op in (".equ", ".set", ".equiv") and len(st.args) == 2:
                try:
                    equ_by_line[st.lineno] = self.resolve(st.args[0].strip())[0] & MASK32
                except AsmError:
                    pass
            pseudo = st.op not in REAL_MNEMONICS
            for off, b, desc in st.out:
                rows_by_line.setdefault(st.lineno, []).append(
                    (st.section, base + off, b, desc, pseudo))
        text_end = self.base["text"] + self.sec_size["text"]
        pad = self.base["data"] - text_end if self.sec_size["data"] else 0
        out = [f"; rvasm listing — {src_name}",
               f"; .text {self.base['text']:08X}  {self.sec_size['text']:6d} B",
               f"; .data {self.base['data']:08X}  {self.sec_size['data']:6d} B",
               f"; .bss  {self.base['bss']:08X}  {self.sec_size['bss']:6d} B (파일에 없음)",
               f"; .bin  {len(self.image())} B  (= 파일 오프셋 + 0x{self.base['text']:08X})",
               "", "ADDRESS  CODE      SOURCE"]
        pad_done = False

        def annotate(line, desc):
            w = len(line) + sum(1 for ch in line if ord(ch) > 0x1100)  # 한글 폭 보정
            return line + " " * max(2, 72 - w) + "; " + desc

        for ln, raw in enumerate(self.lines, 1):
            src = raw.rstrip().expandtabs(8)
            if sec_by_line.get(ln) == "data" and pad and not pad_done:
                for p in range(0, pad, 4):
                    out.append(f"{text_end + p:08X} {'00000000':<9} (패딩: .data 16바이트 정렬)")
                pad_done = True
            if ln in equ_by_line:
                out.append(f"{'':8} ={equ_by_line[ln]:08X} {src}")
                continue
            items = rows_by_line.get(ln)
            if not items:
                if ln in addr_by_line and src.strip():
                    out.append(f"{addr_by_line[ln]:08X}           {src}")
                else:
                    out.append(f"                   {src}".rstrip())
                continue
            first = True
            for sec, addr, b, desc, pseudo in items:
                if desc is not None:                       # 명령 1개
                    w = struct.unpack("<I", b)[0]
                    if first:
                        line = f"{addr:08X} {w:08X}  {src}"
                        if pseudo:
                            line = annotate(line, desc)
                    else:
                        line = annotate(f"{addr:08X} {w:08X}", desc)
                    out.append(line.rstrip())
                    first = False
                    continue
                # 데이터: 4바이트씩
                if len(b) > 16 and not any(b):
                    out.append(f"{addr:08X} {'00 00 00 00':<11} "
                               f"{src if first else ''}".rstrip())
                    out.append(f"{'':8} ... ({len(b)} 바이트 모두 0)")
                    first = False
                    continue
                for i in range(0, len(b), 4):
                    hexs = " ".join(f"{x:02X}" for x in b[i:i + 4])
                    out.append(f"{addr + i:08X} {hexs:<11} "
                               f"{src if first else ''}".rstrip())
                    first = False
            if first:  # 출력 바이트가 없는 문장 (.bss .space 등)
                out.append(f"{addr_by_line[ln]:08X}           {src}")
        out += ["", "SYMBOLS", f"{'NAME':<24} {'VALUE':<8}  SEC  G"]
        rows = []
        for n, (sec, off, _) in self.labels.items():
            rows.append((0, self.base[sec] + off, n, sec[0].upper()))
        for n in self.equs:
            try:
                v, _ = self.resolve(n)
                rows.append((1, v & 0xFFFFFFFF, n, "="))
            except AsmError:
                pass
        for n, (v, _) in self.predefined().items():
            rows.append((2, v, n, "*"))
        for _, v, n, s in sorted(rows):
            g = "G" if n in self.globals else ""
            out.append(f"{n:<24} {v:08X}  {s:<3}  {g}".rstrip())
        out += ["", "; SEC: T=.text  D=.data  B=.bss  ==.equ 상수  *=미리 정의된 심볼  G=.globl"]
        return "\n".join(out) + "\n"


def enc_i_raw(imm12u, rs1, f3, rd, op):
    """CSR 명령: imm 자리에 부호 없는 12비트 CSR 번호"""
    return ((imm12u & 0xFFF) << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def parse_string(s):
    s = s.strip()
    if len(s) < 2 or s[0] != '"' or s[-1] != '"':
        raise AsmError(f"문자열은 \"...\" 형식이어야 함: {s}")
    body, out, i = s[1:-1], bytearray(), 0
    while i < len(body):
        c = body[i]
        if c == "\\":
            i += 1
            if i >= len(body) or body[i] not in _ESC:
                raise AsmError(f"알 수 없는 이스케이프 \\{body[i] if i < len(body) else ''}")
            out.append(_ESC[body[i]])
        else:
            out += c.encode("utf-8")
        i += 1
    return bytes(out)


# ═══════════════════════════════════════════════════════════════════════════
# 7. CLI
# ═══════════════════════════════════════════════════════════════════════════

def main(argv=None):
    ap = argparse.ArgumentParser(description="RV32IM 어셈블러")
    ap.add_argument("source", help="어셈블리 소스 (.s)")
    ap.add_argument("-o", "--output", help="출력 .bin (기본: 소스이름.bin)")
    ap.add_argument("-l", "--listing", help="출력 .lst (기본: 소스이름.lst)")
    ap.add_argument("--no-listing", action="store_true", help=".lst 를 만들지 않음")
    ap.add_argument("-W", "--no-warn", action="store_true", help="경고 숨김")
    args = ap.parse_args(argv)

    stem = os.path.splitext(args.source)[0]
    try:
        with open(args.source, encoding="utf-8") as f:
            src = f.read()
    except OSError as e:
        print(f"rvasm: {e}", file=sys.stderr)
        return 2

    asm = Assembler()
    ok = asm.assemble(src)
    name = os.path.basename(args.source)
    if not args.no_warn:
        for ln, msg in asm.warnings:
            print(f"{name}:{ln}: 경고: {msg}", file=sys.stderr)
    for ln, msg in asm.errors:
        where = f"{name}:{ln}" if ln else name
        print(f"{where}: 오류: {msg}", file=sys.stderr)
        if ln:
            print(f"    {asm.lines[ln - 1].strip()}", file=sys.stderr)
    if not ok:
        print(f"rvasm: 오류 {len(asm.errors)}개 — 출력 파일을 만들지 않음", file=sys.stderr)
        return 1

    out_bin = args.output or stem + ".bin"
    img = asm.image()
    with open(out_bin, "wb") as f:
        f.write(img)
    made = [f"{out_bin} ({len(img)} B)"]
    if not args.no_listing:
        out_lst = args.listing or stem + ".lst"
        with open(out_lst, "w", encoding="utf-8") as f:
            f.write(asm.listing(name))
        made.append(out_lst)
    print(f"rvasm: {name} → {', '.join(made)}  "
          f"[text {asm.sec_size['text']} B @ {asm.base['text']:#010x}, "
          f"data {asm.sec_size['data']} B @ {asm.base['data']:#010x}, "
          f"bss {asm.sec_size['bss']} B @ {asm.base['bss']:#010x}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
