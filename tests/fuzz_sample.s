# fuzz seed=2026 n=600
.equ K_SMALL, 123
.equ K_BIG, 0x12345FFF
.set K_NEG, -77
K_EXPR = (K_SMALL << 4) | 3
.globl _start
.text
_start:
1:
2:
L0:
  lui a3, %hi(K_BIG)
  addi a3, a3, %lo(K_BIG)
  lw x21, (K_SMALL * 2 - 6)(x30)
  jal zero, L10
L1:
  beqz x30, L40
  li x7, ~0
L2:
  li x1, -'a' + 10
  jal L16
  lw x22, (K_SMALL * 2 - 6)(x28)
  srai x26, x28, 16
  csrrci fp, fflags, 30
  sh x2, -1973(tp)
  bleu x14, s9, L33
  csrc mcause, x26
  andi x2, x31, 984
L3:
  not s2, ra
  fmv.s f25, f22
  sh x2, 1436(x21)
  sh s6, 110(x27)
  sgtz x4, x3
L4:
  sll x26, x10, x20
  sb x13, -764(x13)
  fcvt.w.s x7, f15
  remu x11, s9, t2
  lw a5, (K_SMALL * 2 - 6)(a5)
L5:
  lw x6, (K_SMALL * 2 - 6)(gp)
  sltz x17, s7
  lw x18, (K_SMALL * 2 - 6)(x0)
  or x29, x21, x1
  lw a1, (K_SMALL * 2 - 6)(s6)
  lui x1, %hi(K_BIG)
  addi x1, x1, %lo(K_BIG)
  ecall
1:
  ret
  auipc s9, 0xbfdc2
  lw x28, (K_SMALL * 2 - 6)(x7)
  lbu zero, 855(x20)
  sltiu x15, x1, -918
  remu s11, x7, t0
  fcvt.w.s s11, f19
  lw x23, (fp)
  csrc mscratch, x12
  lbu x2, 646(a5)
  blez s2, L69
  lhu a5, 146(x5)
  neg sp, x11
  sgtz s6, x28
  sra a5, x2, x9
L6:
  bgtu x15, a0, L71
  slt s3, x10, t3
  lw a0, (x21)
  lw a7, (K_SMALL * 2 - 6)(a3)
L7:
  xor t4, x28, x11
  call L41
  li t1, K_BIG
  lui x6, %hi(K_BIG)
  addi x6, x6, %lo(K_BIG)
  lui x9, %hi(K_BIG)
  addi x9, x9, %lo(K_BIG)
  li s11, 0x800
L8:
  bltz a6, L65
  csrci mtvec, 3
  csrrwi a7, mepc, 22
  xor s3, x20, x30
  csrrwi x14, mhartid, 5
  lw s2, -1719(x28)
L9:
  lw x0, (K_SMALL * 2 - 6)(x10)
  sb x22, 1500(s9)
  bgeu x31, s11, L47
  bgtz x22, L58
  csrrci x24, mhartid, 30
L10:
  sb a0, 851(s4)
L11:
  bnez x22, L3
  auipc x14, 0xcbee3
L12:
  auipc x30, 0x46a10
L13:
  blt x26, x16, L75
L14:
  lw x9, (K_SMALL * 2 - 6)(x0)
  bgtu a2, x3, L37
L15:
  ori x25, a3, 1116
  bleu sp, s3, L40
  slti x0, sp, -1670
  lw a5, (K_SMALL * 2 - 6)(x10)
  tail L31
  divu t6, s7, x24
  jr x16
  ble x5, t5, L66
  lw gp, (K_SMALL * 2 - 6)(x13)
  frrm a1
  lhu s9, (fp)
  lbu a1, (sp)
  lhu t6, 1837(s3)
  csrsi mhartid, 22
  jal x6, L76
  lw s6, (K_SMALL * 2 - 6)(x7)
1:
  li s4, 1 << 20 | 7
  jr s0
  bltz x5, L19
  bltz a5, L12
  xori x3, x24, 1589
  jalr x8, s5, -1216
  csrrc x19, mscratch, x9
  la a6, D1
  bltu x6, x16, L33
  jal s6, L65
  sh s5, 1478(a6)
  csrci 0x7C0, 22
  flw f28, -1938(x21)
  xori x31, t2, 1628
  mulhu s7, x22, s0
  jal x22, L13
  lhu x7, 66(x23)
  li x7, 'Z'
  fmul.s fs4, ft1, f26
  li a4, K_BIG
  addi x17, tp, -927
  and x20, x15, x24
  csrrwi x2, frm, 10
  xori x20, x29, 1565
  and a2, a6, x23
  ble s10, x9, L20
  slt s8, x27, x17
L16:
  addi x14, a1, 216
  jalr a1, 439(a4)
  jalr a5, 1149(x0)
  lw a7, (K_SMALL * 2 - 6)(x4)
  remu x12, t3, x3
  csrrwi x2, mip, 25
  slti x7, a5, 69
  xori x8, x4, 398
  sll x5, x23, a1
  fcvt.w.s a5, fa3
  bnez a1, L50
  bltu x30, x1, L40
  li s6, 1 << 20 | 7
  csrrci x20, mip, 29
L17:
  csrrc a1, frm, t0
  bgtu s0, x17, L67
  sgtz a1, x9
  blt x2, ra, L36
  auipc x3, 0xeb6b8
  ori a6, x2, 134
  ori x15, x19, -1986
1:
  sub x8, a6, sp
L18:
  slt x24, t1, s9
  csrci mtval, 25
L19:
  snez t5, s7
  csrrwi s10, mstatus, 0
  beqz x23, L63
L20:
  sw t6, -1681(a0)
  beqz a1, L19
  bgez sp, L43
  sw s5, -379(s0)
  sh t2, -993(x30)
  sltz a5, x30
  fence
  bgez t4, L42
L21:
  fmv.w.x fs11, t1
  lui a7, %hi(K_BIG)
  addi a7, a7, %lo(K_BIG)
L22:
  mv a3, s6
L23:
  fneg.s f13, fa3
  jalr sp, a7, -294
  blt a6, a4, L16
  fmv.w.x fs10, ra
L24:
  lw x19, (K_SMALL * 2 - 6)(x4)
  lw x7, (K_SMALL * 2 - 6)(t0)
  mul x21, t6, a6
  divu x11, x17, fp
  xori x6, t2, 2044
  jal x23, L21
  fscsr x18
  fscsr tp
  add x26, x2, x9
L25:
  slli a4, s10, 15
L26:
  beqz x1, L3
  bgt x10, x21, L8
1:
  srai x11, x4, 16
  sltiu x30, x12, -22
  addi s5, x12, 333
  lw s5, (K_SMALL * 2 - 6)(s0)
  and x10, t6, s1
  csrs frm, x24
  lui ra, %hi(K_BIG)
  addi ra, ra, %lo(K_BIG)
  lw fp, (K_SMALL * 2 - 6)(t0)
  fabs.s fs0, fs6
  auipc a4, 0x1efa1
  li s2, K_SMALL
  xor fp, x2, x11
  lw sp, (K_SMALL * 2 - 6)(s4)
  bleu s0, x30, L48
  jalr x26
2:
  li s8, K_EXPR
L27:
  jalr x30
  sb ra, -1463(a1)
  lw t1, (K_SMALL * 2 - 6)(s10)
  mul t0, x28, x30
  li s6, (K_SMALL + 5) * 3
  fmv.s f20, ft7
L28:
  lw x10, (K_SMALL * 2 - 6)(x28)
  csrrw x9, mhartid, x16
  jal L3
  li x13, K_BIG
  xor x28, s1, t1
  frcsr x12
  lhu a1, (x27)
L29:
  not a1, x24
  mul x31, x20, t1
  lw s11, (K_SMALL * 2 - 6)(x28)
  jal s7, L43
  bgt x28, s8, L3
  flw fa7, -765(x25)
  slt x18, x16, x29
  auipc x25, 0x7b33c
  srli x26, x23, 3
  lh x17, 523(x21)
  sh t6, 1546(x10)
  sltiu x4, x31, 1852
  sh x4, -139(x22)
  sb x7, 56(x18)
L30:
  srai t5, s11, 6
  mul x7, zero, x7
  sb x21, 1894(sp)
  csrrs s9, 0x340, a0
  ret
  blez a4, L56
  not t0, a0
  sgtz x25, x29
  flt.s s4, fs4, fa2
  la s7, L2
  bgtz gp, L57
  csrr x6, mcause
  ecall
  beqz x2, L25
  bnez a0, L51
  lw x11, (K_SMALL * 2 - 6)(x17)
  bnez s1, L2
  jal x9, L23
  li x30, 'Z'
  bgtu x25, x7, L64
  sll ra, fp, a2
L31:
  lb s10, -1558(x23)
  csrw mtvec, t5
  srai a2, x1, 19
  seqz sp, a0
  mul x10, t4, s3
  divu t1, a1, x0
  slti x22, x13, -947
  lw a2, (K_SMALL * 2 - 6)(a5)
  la s6, L0
  li s10, K_BIG
  li s4, K_NEG
  jal a5, L29
  j 2f
  lw x18, (K_SMALL * 2 - 6)(a5)
  ebreak
L32:
  li x9, K_SMALL
  mret
  beqz s1, L23
  srli x1, x4, 22
  jalr s8, x3, -1811
  lw x6, (K_SMALL * 2 - 6)(t3)
  lw s0, (K_SMALL * 2 - 6)(a3)
  sltiu x29, x1, -1004
L33:
  and s0, sp, x12
  sll a3, x17, x8
  csrrs x3, mtvec, zero
  bleu x4, a2, L46
  bgt x10, t4, L29
  sub a4, a2, sp
  beq x31, ra, L1
  li a5, 1 << 20 | 7
  csrrci x8, 0x340, 18
  auipc s2, 0x7d891
  slti gp, zero, -778
  remu a4, x22, x10
  la x18, S0
  auipc x13, 0xd541d
  lw x14, (K_SMALL * 2 - 6)(a2)
  csrrw a6, mie, t0
  lw x30, 603(x14)
  sub t6, tp, s11
  blt s3, x25, L43
L34:
  sw x2, 205(sp)
  bltu a3, x11, L73
  addi s8, x2, -1757
  lhu gp, 738(x23)
  sra x16, t5, x4
  lbu fp, 711(x26)
  li x11, -2147483648
  andi x24, t1, -223
  lw x18, (K_SMALL * 2 - 6)(x13)
  lw a7, (K_SMALL * 2 - 6)(s8)
  li x0, K_BIG
  xor s11, x30, s3
  la s1, L1
L35:
  csrci 0x7C0, 8
  lw x10, (K_SMALL * 2 - 6)(s9)
  la s11, L0
L36:
  xori ra, a7, 1678
  lb x20, -727(a1)
  sgtz a2, x0
  mulh x9, x3, x9
  lui a6, 0x707f2
  xori s7, x10, 1064
  lw x8, (K_SMALL * 2 - 6)(ra)
  slti x14, t5, 480
  fabs.s ft5, ft4
  lui t3, %hi(K_BIG)
  addi t3, t3, %lo(K_BIG)
L37:
  li x6, K_EXPR
  addi x28, x4, -1950
  fsgnjx.s ft9, fs11, ft1
  sw a4, -684(x19)
  sltz x17, x20
  sltiu x27, x2, -54
  lw tp, (K_SMALL * 2 - 6)(s11)
  mulhu fp, t4, x2
  jal s6, L63
  tail L21
  flt.s t4, f22, f18
L38:
  j L75
L39:
  auipc x22, 0xbd06d
L40:
  lw s4, (K_SMALL * 2 - 6)(x15)
  fsw fa7, -609(a1)
  lui s2, %hi(K_BIG)
  addi s2, s2, %lo(K_BIG)
  csrrc t1, mip, s11
L41:
  ebreak
  sh ra, 746(x9)
  remu x7, x13, x0
  jal gp, L65
  blez x7, L9
  div x22, x15, t6
  csrrc x20, 0x7C0, a1
  or a0, x4, x16
L42:
  lui x21, 0x2b54d
  jal a3, L49
  wfi
L43:
  li s0, 0x703b2000
L44:
  jalr a2
  lw x18, (K_SMALL * 2 - 6)(x0)
  lui x5, %hi(K_BIG)
  addi x5, x5, %lo(K_BIG)
  jal x30, L0
2:
  lb a2, -367(a3)
  jal s3, L44
  jal L31
  lw x26, (K_SMALL * 2 - 6)(x18)
  divu x19, s1, t6
  csrc mcause, x9
  csrs mepc, x1
  fsub.s ft5, f28, f3, rtz
  csrwi mtvec, 21
  lw x0, -86(x8)
  sgtz x15, t5
  csrrci x28, 0x7C0, 24
  jalr a0, s0, -2003
  csrs fcsr, x6
  sgtz s7, x8
  sltu t3, s4, x11
  li x7, K_SMALL
  fnmadd.s fs11, fa4, ft8, f31, rmm
  csrrc x1, mcause, s11
3:
  lui a0, %hi(K_BIG)
  addi a0, a0, %lo(K_BIG)
  sra s0, s11, x21
  lw t4, (K_SMALL * 2 - 6)(a7)
  srl t1, x13, x24
  bne x27, x15, L46
  lw x28, (K_SMALL * 2 - 6)(zero)
  lw a1, -361(s3)
  blt t1, x27, L66
  lw a2, 769(x2)
  bltz s6, L47
  bge s10, x29, L33
L45:
2:
  and x4, t2, x31
  lw x30, (K_SMALL * 2 - 6)(x4)
L46:
  ecall
  csrrwi x26, mtval, 21
  sll x1, x1, x6
  neg x1, s11
  fnmadd.s ft0, f22, ft10, fs9
  li x31, 1 << 20 | 7
  bgez x11, L51
  li x24, 0x5a9e718d
  sll a6, x15, t2
  lw s8, (K_SMALL * 2 - 6)(s9)
  bgez x16, L68
  la x10, S0
1:
  fsgnj.s f27, f5, fa5
  jal a0, L19
L47:
  sll s8, x2, ra
  csrc mstatus, x16
  feq.s x17, f19, ft5
  lw s7, (K_SMALL * 2 - 6)(a7)
  addi s8, x10, -1308
  sh x13, 1128(fp)
  lb ra, -1458(a0)
  li zero, K_SMALL
  lb a2, 948(s2)
  ebreak
  lw t2, (K_SMALL * 2 - 6)(x19)
  divu t4, x31, x3
  bgez x21, L59
  li x28, K_EXPR
  bgeu a2, a4, L46
  la s3, B0
  bne x30, x12, L16
  ret
  mul t6, x0, x11
  addi s1, s5, 846
  la zero, D0
  li s10, 2048
  lh s0, 1055(x29)
L48:
  jalr x31, sp, -689
  add x4, s6, t4
  lw x27, (K_SMALL * 2 - 6)(x23)
  mulhu gp, s0, x18
  lhu x28, -1888(t1)
  mret
2:
  lhu x10, 433(a5)
  li t6, K_SMALL
  divu a5, a3, x23
  ble x22, x23, L3
  mulhsu sp, ra, x0
  lw t4, (K_SMALL * 2 - 6)(a6)
  lbu x9, -1310(x0)
  bgeu x5, s2, L44
  bgez x15, L27
  li a3, ~0
  lui x8, %hi(K_BIG)
  addi x8, x8, %lo(K_BIG)
  slli x10, x14, 26
L49:
  lw a7, 1775(t0)
  sltu x20, x1, x0
  srli x13, zero, 21
  beq t6, s8, L3
  lhu s10, (s6)
  lw x25, (K_SMALL * 2 - 6)(x15)
  jal x26, L76
  bgeu x13, s3, L15
  blez x17, L32
  lw a3, (K_SMALL * 2 - 6)(x10)
  sltz s1, x26
  j L35
L50:
  jal a5, L14
  csrrci a7, mscratch, 27
  sltz x7, s7
  jal L64
L51:
  neg s4, a2
L52:
  xori a7, a5, 279
  li s7, 0x800
  bltu t1, tp, L11
  jal x6, L70
  rem x11, x18, s4
  csrs mie, x31
  csrrs x7, frm, t1
  li a4, K_SMALL
  li a1, K_SMALL
L53:
  srli a5, x14, 26
  slti x20, x2, -1066
  xori x5, ra, 949
L54:
  xori x12, t5, 670
  li x2, K_EXPR
  fence
  bne x13, x13, L68
  blt a5, tp, L44
  jalr s5, -206(s11)
  lb gp, 835(s7)
  jalr a3
  divu t4, tp, a6
  li x5, K_SMALL
  csrrci x5, mie, 13
  div x0, s10, s3
  lui x31, 0xa2fe4
  lh a3, -1592(x1)
  lw x25, (K_SMALL * 2 - 6)(gp)
  li tp, 0x800
  slt a1, s1, sp
  lw x24, (K_SMALL * 2 - 6)(t4)
  lw x6, (K_SMALL * 2 - 6)(x1)
  bge x11, x2, L3
  ori x22, a2, 1543
L55:
  csrrc x24, mepc, x12
  mulhsu s0, t0, a0
  ori x30, a7, -895
  sw x1, -1526(t5)
  bge x13, x15, L54
  sh x14, -1034(x1)
  andi s9, zero, 1098
  jr ra
  lw a2, (K_SMALL * 2 - 6)(x24)
  li ra, K_NEG
  sb x14, -570(x17)
  lw x12, (K_SMALL * 2 - 6)(x0)
L56:
  beqz zero, L72
  lw x9, (K_SMALL * 2 - 6)(a4)
  lw s0, -1554(x13)
  or s9, s11, x27
  sw t5, 442(x29)
  srl x19, s2, x31
  div t3, fp, x22
  jal x2, L54
3:
  fclass.s t3, f6
L57:
  lb s0, -2016(x12)
  lw t4, (K_SMALL * 2 - 6)(sp)
L58:
  beq x7, gp, L59
  sll s11, a7, x15
  lw x15, (K_SMALL * 2 - 6)(x28)
  lw x17, (K_SMALL * 2 - 6)(x16)
L59:
  bleu x26, x15, L2
  lb a6, 1025(x8)
L60:
  mulhu a6, x8, x7
  sltiu x13, a7, -1038
  lw a7, (K_SMALL * 2 - 6)(x17)
  li t3, ~0
  lh x10, (t2)
  remu x27, s9, x23
L61:
  li s6, K_EXPR
L62:
  srl x28, t1, s0
  jal a3, L3
  lw x11, (K_SMALL * 2 - 6)(x24)
  li t2, K_NEG
  lw t4, (K_SMALL * 2 - 6)(t3)
  slli x19, x2, 29
  xor sp, x6, t6
  ecall
  fcvt.wu.s x1, fs1, rup
3:
  li t4, K_NEG
  csrrw x18, mtval, t6
  lw s0, (K_SMALL * 2 - 6)(s6)
  call L47
  not t4, x23
L63:
  xori s8, s10, -1524
  lh x26, 368(x18)
  li tp, ~0
  sw x16, 1131(x21)
  auipc tp, 0xf70a5
L64:
  csrrw t3, mcause, gp
  csrci fflags, 23
  lui x12, %hi(K_BIG)
  addi x12, x12, %lo(K_BIG)
  lw x21, (K_SMALL * 2 - 6)(x3)
  srl x12, s2, x11
  li x22, K_SMALL
  lb x11, -1047(x27)
  sb sp, 378(x13)
  lb s9, -1797(x5)
  bnez ra, L57
  jal L21
  bne ra, s4, L17
L65:
  jalr x26, -1652(a1)
  blez x21, L19
3:
  li s6, -'a' + 10
  fcvt.wu.s s1, f9, rmm
  li t4, -2147483648
  remu x18, x2, x15
  bltu x23, x3, L73
L66:
  mulhu t6, a5, x9
  slli x31, x7, 30
  lhu x24, -2034(x15)
  li x25, 0x800
  frcsr s2
  lh x2, -470(s7)
  xori s6, x7, -1561
  sb x26, -1834(x20)
  and ra, x10, x18
  csrrwi gp, mtval, 8
  lw a0, (K_SMALL * 2 - 6)(x30)
  li x2, 0xfffffb15
L67:
  bge s3, x25, L72
  nop
  slli x1, x12, 4
  bne x22, x15, L70
  flw ft5, 812(x6)
  lw tp, (K_SMALL * 2 - 6)(x12)
  slli s11, x14, 25
  mv x24, x28
L68:
  sw gp, 1377(gp)
  lw t4, (K_SMALL * 2 - 6)(x12)
  fmv.s ft11, f13
  lui x11, 0x35c80
L69:
  sltz s6, x12
  lw s7, (K_SMALL * 2 - 6)(x25)
  andi x30, x23, -1365
  lhu x5, 643(gp)
  auipc a2, 0x774ee
  csrrsi x23, mscratch, 24
  sb t5, -1434(x1)
  csrrwi a1, mstatus, 17
  slti x14, x27, 1877
  sgtz a4, tp
  bltu s7, x18, L44
  la t0, L2
  sw x5, -396(t2)
  csrrs x31, fflags, s0
  mret
  lbu t3, (s4)
L70:
  csrrwi s3, frm, 22
L71:
  bltu x31, t6, L17
  csrrwi s11, frm, 26
  lhu x23, 737(t6)
  csrrs x13, mscratch, zero
  mret
  la a6, L0
  lw x23, (K_SMALL * 2 - 6)(a0)
1:
  lw s4, (K_SMALL * 2 - 6)(tp)
  ret
  jalr x5, t2, -598
  auipc s10, 0x128bd
  lbu x2, (s5)
L72:
L73:
L74:
L75:
L76:
1:
2:
3:
  .align 2
.data
D0: .word 1, -1, 0xFFFFFFFF, D0, _start, K_EXPR
  .byte 1, 255, -128, 'A', '\n'
  .align 1
  .half 0x1234, -1
D1: .ascii "ab\tc\\\""
  .asciz "rtos"
  .string "x\x41\101"
  .balign 8
  .dword 0x1122334455667788
  .float 1.5, -2.25
  .p2align 2
  .space 7
  .space 3, 0xAB
  .align 3
.section .rodata
S0: .word 0xCAFEBABE
.text
  nop
  la a0, _bss_start
  la a1, _data_start
.bss
B0: .space 100
  .align 4
B1: .space 4
