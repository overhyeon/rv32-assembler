# all_instructions.s — 과제 표의 CPU 명령 56개, 가상 명령 20개, 지시어 11개를 모두 한 번씩 쓰는 검증용 소스
#
# 목적: 어셈블한 기계어(all_instructions.lst)를 CPUlator 의 자체 어셈블 결과(Disassembly 창)와
#       한 줄씩 비교해 인코딩이 맞는지 확인한다. (실행용 프로그램이 아니라 인코딩 확인용)
# 실행: python3 rvasm.py verify/all_instructions.s

.equ    LEDR, 0xFF200000                # .equ
.equ    SMALL, 100
.globl  _start                          # .globl

        .text                           # .text
_start:
# ── R형: RV32I 10개 ───────────────────────────────────────────────
        add     t0, a0, a1
        sub     t1, a2, a3
        sll     t2, t0, t1
        slt     s0, t0, t1
        sltu    s1, t0, t1
        xor     a4, a0, a1
        srl     a5, a0, a1
        sra     a6, a0, a1
        or      a7, a0, a1
        and     s2, a0, a1
# ── R형: M 확장 8개 ──────────────────────────────────────────────
        mul     s3, a0, a1
        mulh    s4, a0, a1
        mulhsu  s5, a0, a1
        mulhu   s6, a0, a1
        div     s7, a0, a1
        divu    s8, a0, a1
        rem     s9, a0, a1
        remu    s10, a0, a1
# ── I형: 즉시값 연산 9개 ─────────────────────────────────────────
        addi    sp, sp, -16
        slti    t0, a0, 2047
        sltiu   t0, a0, -2048
        xori    t0, a0, 0x7FF
        ori     t0, a0, 0x0F0
        andi    t0, a0, 0xFF
        slli    t0, a0, 31
        srli    t0, a0, 16
        srai    t0, a0, 1
# ── I형: 로드 5개 ────────────────────────────────────────────────
        lb      t0, -1(sp)
        lh      t0, 2(sp)
        lw      t0, 12(sp)
        lbu     t0, (a0)                # imm 생략 = 0
        lhu     t0, SMALL(a0)           # .equ 상수 오프셋
# ── S형: 스토어 3개 ──────────────────────────────────────────────
        sb      t1, -1(sp)
        sh      t1, 2(sp)
        sw      t1, 12(sp)
# ── B형: 분기 6개 (앞/뒤 라벨) ──────────────────────────────────
back:
        beq     a0, a1, fwd
        bne     a0, a1, back
        blt     a0, a1, fwd
        bge     a0, a1, back
        bltu    a0, a1, fwd
        bgeu    a0, a1, back
fwd:
# ── U형 2개, J형 1개, jalr ──────────────────────────────────────
        lui     t0, 0xFF200
        auipc   t1, 0
        jal     ra, back
        jalr    x0, 0(ra)
# ── 시스템 3개 ──────────────────────────────────────────────────
        ecall
        ebreak
        fence
# ── CSR 6개 + mret, wfi ─────────────────────────────────────────
        csrrw   t0, mtvec, t1
        csrrs   t0, mstatus, x0
        csrrc   t0, mie, t1
        csrrwi  t0, mscratch, 31
        csrrsi  x0, mstatus, 8
        csrrci  x0, mstatus, 8
        mret
        wfi
# ── 가상 명령 20개 ──────────────────────────────────────────────
        li      a0, SMALL               # 12비트 안 → addi 1개
        li      t1, 0x12345FFF          # 12비트 밖, lo 가 음수 → hi 보정 (lui 0x12346 + addi -1)
        mv      a1, a0
        nop
        not     a2, a1
        neg     a3, a1
        j       fwd
        jr      ra
        ret
        beqz    a0, fwd
        bnez    a0, back
        bgt     a0, a1, fwd             # → blt a1, a0
        ble     a0, a1, back            # → bge a1, a0
        bgtu    a0, a1, fwd             # → bltu a1, a0
        bleu    a0, a1, back            # → bgeu a1, a0
        csrr    t0, mcause
        csrw    mtvec, t0
        csrsi   mstatus, 8
        csrci   mstatus, 8
# ── 과제 규칙과 일반 어셈블러(GNU as)의 확장 방식이 다른 가상 명령 (CPUlator 비교 시 여기부터 주소가 달라짐)
        li      t0, LEDR                # 과제 규칙: lo == 0 이어도 lui + addi (GNU as 는 lui 하나)
        call    func                    # 과제 규칙: jal ra (GNU as 는 auipc + jalr 2개)
        la      a0, msg                 # auipc + addi (PC 상대, data 위치에 따라 값이 달라짐)
func:
        ret

# ── 지시어 ──────────────────────────────────────────────────────
        .data                           # .data
msg:    .asciz  "hi"                    # .asciz → 68 69 00
        .ascii  "AB"                    # .ascii → 41 42 (끝에 0 없음)
        .align  2                       # .align → 4바이트 경계로
num:    .word   0x12345678, msg         # .word (값, 라벨 주소)
half:   .half   0x1234                  # .half
byte:   .byte   1, 255, 'A'             # .byte
        .space  3                       # .space → 0 세 바이트
        .bss                            # .bss
buf:    .space  64                      # 파일에 들어가지 않음
