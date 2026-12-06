# 오류 11: .bss 에 값 넣기 — .bss 에는 .space 만 쓸 수 있음
.text
_start: nop
.bss
buf:    .word 1
