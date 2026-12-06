# 오류 2: 중복 라벨 — loop 가 두 번 정의됨
.text
_start:
loop:   addi t0, t0, 1
loop:   addi t1, t1, 1
        j    loop
