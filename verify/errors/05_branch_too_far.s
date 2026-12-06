# 오류 5: 분기 거리 초과 — beq 는 ±4 KiB 까지만 갈 수 있음
.text
_start: beq  a0, a1, far
        .space 5000
far:    nop
