# 오류 12: 여러 오류를 한 파일에 — 어셈블러가 멈추지 않고 모든 오류를 한 번에 보고하는지 확인
.text
_start: addi t0, t0, 3000
        add  t0, t1
        j    nowhere
        slli t0, t0, 40
