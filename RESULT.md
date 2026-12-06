# 검증 결과 (RESULT)

어셈블러가 맞게 동작하는지 다음 네 가지로 확인했습니다.

| # | 무엇을 | 어떻게 | 결과 |
|---|---|---|---|
| 1 | 배포 예제 4개 | 어셈블 → `.bin` 을 CPUlator 에 raw 로드(0x00010000) → 실행 | 4/4 정상 동작 |
| 2 | 명령 인코딩 전체 | `verify/all_instructions.s` (명령 56개 + 가상 명령 20개 + 지시어 11개) 를 어셈블해 CPUlator 자체 어셈블 결과와 비교 | 실제 명령 56개 전부 일치, 차이는 모두 설명 가능 |
| 3 | 슬라이드 예시 값 | 과제 PDF 에 적힌 인코딩 예시와 비교 | 전부 일치 |
| 4 | 오류 검출 | `verify/errors/*.s` 12개 (일부러 오류를 넣은 소스) | 12/12 정확한 줄에서 검출, `.bin` 생성 안 함 |

---

## 1. 배포 예제: 어셈블 결과

```
python3 rvasm.py examples/asm_example1.s
```

| 예제 | 내용 | text | 패딩 | data (`_data_start`) | `.bin` 크기 | 결과 |
|---|---|---:|---:|---|---:|---|
| `asm_example1.s` | 스톱워치 (타이머·KEY 인터럽트) | 680 B | 8 B | 28 B (0x102B0) | 716 B | 성공 |
| `asm_example2.s` | 반응 속도 측정기 (mtime, JTAG UART) | 664 B | 8 B | 124 B (0x102A0) | 796 B | 성공 |
| `asm_example3.s` | 공 튀기기 (VGA 더블 버퍼링) | 800 B | 0 B | 84 B (0x10320) | 884 B | 성공 |
| `asm_example4.s` | 명령 해석기 (JTAG UART, 타이머) | 1916 B | 4 B | 460 B (0x10780) | 2380 B | 성공 |

- 패딩 = `.data` 를 16바이트 경계에 맞추기 위해 text 와 data 사이에 넣은 0 바이트
- 예제 원본은 한 글자도 수정하지 않았습니다.
- 각 예제의 `.lst` (주소 · 기계어 · 소스 · 심볼 테이블)는 `examples/` 에 있습니다.

## 2. 배포 예제: CPUlator 실행 결과

**방법**: CPUlator `rv32-de10-lite` 에서 브라우저 새로고침(초기화) → **File → Load/Save Memory...** → Format `Raw`, Start address `10000` → Load from file → `.bin` 선택 → pc 칸에 `10000` 입력 후 Enter → **Continue**

| 예제 | 로드 메시지 | 확인한 동작 | 결과 |
|---|---|---|---|
| 1 스톱워치 | `Loaded 716 bytes starting at address 00010000` | 시작 직후 sp=`04000000`, 7세그 `00 00 00`, Interval Timer `Cont. Run`, pc 가 `IDLE` 루프(0x10064) → **KEY0** 누르면 LEDR0 켜지고 1/100초 단위로 증가 → **KEY0** 다시 누르면 정지 → **KEY1** 누르면 `00 00 00` 으로 리셋 | ✅ |
| 2 반응 속도 | `Loaded 796 bytes starting at address 00010000` | UART 에 안내 출력 → **KEY0** → `Wait for LEDR9...` 후 임의 지연 뒤 **LEDR9 켜짐** → **KEY0** → `Reaction time: … ms` 출력, LEDR9 꺼짐, 7세그에 시간 표시(9999 상한) | ✅ |
| 3 공 튀기기 | `Loaded 884 bytes starting at address 00010000` | VGA 픽셀 버퍼가 검은 바탕으로 지워지고 빨간 8×8 공이 벽에 튕기며 이동, 문자 버퍼에 `BOUNCE:` 횟수, `SPEED :`, 안내 문구 | ✅ |
| 4 명령 해석기 | `Loaded 2380 bytes starting at address 00010000` | `HELP` → 명령 목록 / `LED 0x155` → LEDR8-0 = 0x155 / `HEX 1234` → 7세그 `1234` / `SW` (SW7·3·1 켬) → `SW9-0 = 0x8A (138)` / `TIMER 500` → LEDR9 가 0.5초마다 토글 | ✅ |

**실행 영상**: https://www.youtube.com/watch?v=tfO0NhSLDTM
- 0:00 예제 1 어셈블(716 B) → raw 로드 → 실행 → KEY0 시작/정지
- 1:35 새로고침 → 예제 4 어셈블(2380 B) → 로드 → 실행 → `HELP`, `LED 0x155`, `HEX 1234`, `SW`, `TIMER 500`

**실행 화면**

| | |
|---|---|
| 예제 1 실행 직후 | ![](images/cpulator_example1_running.png) |
| 예제 1 KEY0 → 동작 중 | ![](images/cpulator_ex1_key0_running.png) |
| 예제 1 KEY1 → 리셋 | ![](images/cpulator_ex1_key1_reset.png) |
| 예제 2 LEDR9 켜짐 | ![](images/cpulator_ex2_ledr9_on.jpg) |
| 예제 2 결과 | ![](images/cpulator_ex2_result.png) |
| 예제 3 VGA | ![](images/cpulator_ex3_vga.jpg) |
| 예제 4 명령 해석기 | ![](images/cpulator_ex4_shell.jpg) |

## 3. 명령 인코딩 전체: `verify/all_instructions.s` ↔ CPUlator

과제 슬라이드의 검증 방법("CPUlator 의 Disassembly 창과 한 줄씩 비교")을 따랐습니다.

1. `verify/all_instructions.s` — 과제 표의 **CPU 명령 56개, 가상 명령 20개, 지시어 11개를 모두 한 번씩** 쓰는 소스 (R/I/S/B/U/J, CSR, 시스템, 앞·뒤 라벨 분기, 음수·경계 즉시값, `.equ` 오프셋, imm 생략 `(a0)` 포함)
2. `python3 rvasm.py verify/all_instructions.s` → `all_instructions.lst`, `.bin`
3. 같은 소스를 CPUlator 편집기에 넣고 **Compile and Load** → CPUlator 자체 어셈블러(GNU as) 가 만든 기계어를 메모리에서 추출
4. 두 결과를 명령 단위로 비교 → `verify/cpulator_compare.txt`

![](images/cpulator_all_instructions_disasm.jpg)

**결과: 82개 중 77개 일치**

| 구간 | 내용 | 결과 |
|---|---|---|
| 0x10000 ~ 0x10130 | 실제 명령 **56개 전부** (56 워드) + 가상 명령 `li`(작은 수 1워드, hi 보정 2워드) `mv nop not neg j jr ret beqz bnez bgt ble bgtu bleu csrr csrw csrsi csrci` (20 워드) + `li t0, LEDR` 의 `lui` (1 워드) | **77개 모두 같음** |
| 0x10134 ~ | `li t0, LEDR` 의 `addi`, `call`, `la` | 다름 (아래 이유) |

다른 부분은 어셈블러 오류가 아니라 **과제 규칙과 일반 어셈블러(GNU as)의 가상 명령 확장 방식 차이**입니다. 그래서 비교가 어긋나지 않도록 이 세 명령을 파일 맨 끝에 두었습니다.

| 가상 명령 | rvasm (과제 규칙) | CPUlator (GNU as + 링커) |
|---|---|---|
| `li t0, 0xFF200000` | 12비트 밖이면 lo == 0 이어도 `lui` + `addi` (과제 PDF: "lo == 0 이어도 생략하지 않음") | lo 가 0 이라 `lui` 하나 → 이후 주소가 4바이트 당겨짐 |
| `call func` | `jal ra, func` 1개 (과제 PDF: "call 은 ±1 MiB 이내 가정 (1명령)") | `auipc`+`jalr` 를 링커가 거리를 보고 `jal ra` 로 줄임 (주소 차이로 오프셋만 다름) |
| `la a0, msg` | PC 상대 `auipc` + `addi` (과제 PDF 규칙) | `msg` 가 0x140 번지라 링커가 `addi a0, zero, 0x140` 한 개로 줄임 |

data 영역도 비교했습니다: `.asciz "hi"` → `68 69 00`, `.ascii "AB"` → `41 42`, `.align 2` 패딩, `.word 0x12345678` → `78 56 34 12`(리틀 엔디언), `.half`, `.byte 1, 255, 'A'` → `01 FF 41`, `.space 3` 이 같게 나옵니다. `.word msg` 는 data 의 위치가 달라(rvasm 0x10150, CPUlator 0x140) 그 주소값만 다릅니다.

## 4. 과제 슬라이드의 인코딩 예시 값

| 소스 | 슬라이드 값 | rvasm |
|---|---|---|
| `sw t0, 8(sp)` | `0x00512423` | `0x00512423` ✅ |
| `beq a0, a1, +8` | `0x00B50463` | `0x00B50463` ✅ |
| `li t0, 0x12345FFF` | `lui 0x12346` + `addi -1` | `123462B7` `FFF28293` ✅ |
| `la t0, sym` (PC=0x10008, sym=0x10400) | `auipc t0, 0` + `addi t0, t0, 0x3F8` | `00000297` `3F828293` ✅ |
| `nop` / `ecall` / `ebreak` / `fence` / `mret` / `wfi` | 고정 인코딩 | `00000013` `00000073` `00100073` `0FF0000F` `30200073` `10500073` ✅ |
| prog.lst 예시 (`li sp, _stack_top` … `j loop`) | 11개 기계어 | 11개 모두 일치 ✅ |

## 5. 오류 검출: `verify/errors/*.s`

과제 PDF 의 "반드시 잡아야 하는 오류" 를 하나씩 넣은 소스를 어셈블했습니다. 전체 출력은 `verify/errors/RESULT.txt` 에 있습니다.

| 파일 | 넣은 오류 | rvasm 출력 | `.bin` |
|---|---|---|---|
| `01_undefined_label.s` | `j nowhere` | `4행: 정의되지 않은 심볼 'nowhere'` | 생성 안 함 |
| `02_duplicate_label.s` | `loop:` 두 번 | `5행: 중복 라벨 'loop' (처음 정의: 4행)` | 생성 안 함 |
| `03_imm_out_of_range.s` | `addi t0, t0, 5000` | `3행: 즉시값 5000 가 12비트 부호 있는 범위(-2048~2047)를 벗어남` | 생성 안 함 |
| `04_offset_out_of_range.s` | `lw t0, 4096(sp)` | `3행: 즉시값 4096 가 12비트 부호 있는 범위(-2048~2047)를 벗어남` | 생성 안 함 |
| `05_branch_too_far.s` | 5000바이트 너머로 `beq` | `3행: 분기 오프셋 5004 가 13비트 부호 있는 범위(-4096~4095)를 벗어남` | 생성 안 함 |
| `06_branch_odd_offset.s` | 홀수 주소로 `beq` | `3행: 분기 오프셋 3 가 홀수` | 생성 안 함 |
| `07_bad_register.s` | `lw x32, 0(sp)` | `3행: 잘못된 레지스터 'x32'` | 생성 안 함 |
| `08_operand_count.s` | `add t0, t1` | `3행: 'add' 의 피연산자 개수가 2개 (필요: 3개)` | 생성 안 함 |
| `09_unknown_instruction.s` | `fadd.d` | `3행: 지원하지 않는 명령 'fadd.d'` | 생성 안 함 |
| `10_unknown_directive.s` | `.macro` / `.endm` | `3행, 4행: 지원하지 않는 지시어` | 생성 안 함 |
| `11_bss_with_value.s` | `.bss` 에 `.word` | `5행: .bss 안에서는 .word 를 쓸 수 없음 (.space 만 허용)` | 생성 안 함 |
| `12_multiple_errors.s` | 한 파일에 오류 4개 | 3·4·5·6행 오류 4개를 **한 번에** 보고 | 생성 안 함 |

- 오류가 있으면 종료 코드 1 과 함께 `오류 N개 — 출력 파일을 만들지 않음` 을 출력합니다.
- 이 검증 중 `09` 에서 같은 오류가 두 번 보고되는 버그를 발견해 수정했습니다 ([PROCESS.md](PROCESS.md) §C #4).

## 6. 추가 확인 (개발 중)

- 개발 중 LLVM 공식 툴체인(`llvm-mc` + `ld.lld`)으로 같은 소스를 어셈블해 `.bin` 을 바이트 단위로 비교했습니다. 예제 4개와 `all_instructions.s` 모두 동일했습니다(과제 규칙과 다른 `li`/`call` 확장만 LLVM 쪽 소스를 맞춰 비교). 비교에 쓴 스크립트는 레포를 간결하게 하려고 포함하지 않았습니다.
- 오류 수정 후에도 예제 4개의 `.bin` 이 한 바이트도 바뀌지 않았음을 확인했습니다.
- 과제 범위 밖의 추가 기능을 정리한 뒤(PROCESS.md §A-11), 예제 4개와 `all_instructions.s` 의 `.bin` 이 정리 전과 바이트 단위로 같고, 무작위로 만든 프로그램 40개(명령 약 17,900개, 명령 56개·가상 명령 전부 포함)도 정리 전 버전과 모두 같게 어셈블됨을 확인했습니다.
