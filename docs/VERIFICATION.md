# 검증 과정과 결과

> 과제 안내: *"검증 과정과 에러가 난 부분과 어떻게 수정했는지"* 를 문서로 남길 것

이 문서는 **무엇을, 왜, 어떻게 검증했고, 그 과정에서 무엇이 틀렸고 어떻게 고쳤는지** 를 기록합니다.
모든 검증은 `bash run_tests.sh` 한 번으로 다시 실행할 수 있습니다.

---

## 1. 검증 전략: 서로 독립적인 7개의 축

어셈블러 출력이 "맞다" 를 한 가지 방법으로만 확인하면, 그 방법 자체가 틀렸을 때 알 수 없습니다. 그래서 **서로 다른 근거** 로 7번 확인합니다.

| # | 무엇과 비교하나 | 잡을 수 있는 오류 | 도구 |
|---|---|---|---|
| 1 | — (어셈블 성공 여부) | 문법·지원 범위 누락 | `rvasm.py` |
| 2 | **과제 슬라이드에 적힌 값** | 포맷/비트 배치의 기본 오류 | `test_slide_values.py` |
| 3 | **LLVM 공식 툴체인** (예제) | 실제 예제에서의 모든 인코딩·주소·배치 오류 | `llvm_compare.py` |
| 4 | **LLVM** (무작위 퍼즈 31개) | 예제에 안 나오는 명령/피연산자/경계값 | `fuzz_gen.py` + `llvm_compare.py` |
| 5 | **일부러 심은 버그** | 검증 방법 자체의 구멍 | `test_mutation.py` |
| 6 | **틀린 소스** | 오류 검출 누락, 잘못된 줄 번호, 오류인데 .bin 생성 | `test_errors.py` |
| 7 | **실행 결과** (시뮬레이터) | 인코딩은 맞아도 의미가 틀린 경우 (예: `jal` 의 rd) | `rv32sim.py` + `test_run.py` |
| (8) | **CPUlator** (수동) | 실제 환경에서의 최종 동작 | 동영상 |

---

## 2. 각 단계 상세와 결과

### 2.1 과제 슬라이드 예시 값 (21/21)

슬라이드에 적힌 인코딩 예시를 그대로 테스트로 옮겼습니다.

| 소스 | 기대값 (슬라이드) | rvasm |
|---|---|---|
| `sw t0, 8(sp)` | `0x00512423` | ✅ |
| `beq a0, a1, +8` | `0x00B50463` | ✅ |
| `li t0, 0x12345FFF` | `lui 0x12346` + `addi -1` | ✅ `123462B7 FFF28293` |
| `la t0, sym` (PC=0x10008, sym=0x10400) | `auipc t0,0` + `addi t0,t0,0x3F8` | ✅ `00000297 3F828293` |
| `li sp, _stack_top` / `li t0, LEDR` / `la t1, count` / `j loop` | prog.lst 예시의 11개 기계어 | ✅ 전부 일치 |
| `nop ecall ebreak fence mret wfi` | 고정 인코딩 | ✅ |
| `csrw mtvec, t0` / `csrsi mstatus, 8` | CSR 슬라이드 | ✅ |

### 2.2 LLVM 공식 툴체인과 바이트 단위 비교 (예제 5/5)

**아이디어**: 같은 소스를 (A) rvasm 과 (B) LLVM 18 (`llvm-mc` → `ld.lld` → `llvm-objcopy -O binary`) 로 각각 어셈블해서 `.bin` 이 **한 바이트도 다르지 않은지** 확인합니다. LLVM 은 실제 RISC-V 컴파일러(clang)가 쓰는 어셈블러이므로 정답지 역할을 합니다.

(B) 쪽 링커 스크립트는 과제의 메모리 배치를 그대로 재현합니다 (`.text` 0x10000, `.data` 16B 정렬, `_stack_top` 등 심볼 정의).

**과제 규칙과 LLVM 이 원래 다른 부분** 은 (B) 쪽 소스만 바꿔서 맞춥니다. 값의 계산은 여전히 LLVM 이 합니다.

| 항목 | 과제 규칙 | LLVM 기본 동작 | (B) 에서 바꾼 것 |
|---|---|---|---|
| `li` (lo==0) | 항상 `lui`+`addi` | `lui` 하나 | `lui rd,%hi(x)` / `addi rd,rd,%lo(x)` 로 풀어 씀 |
| `call`/`tail` | `jal` 1명령 | `auipc`+`jalr` 2명령 | `jal ra/x0, L` |
| `la` | auipc+addi | (non-PIC 에서 같음) | `lla` |

결과:

```
[ OK ] asm_example1.s     716 B  — LLVM 과 바이트 단위로 동일
[ OK ] asm_example2.s     796 B  — LLVM 과 바이트 단위로 동일
[ OK ] asm_example3.s     884 B  — LLVM 과 바이트 단위로 동일
[ OK ] asm_example4.s    2380 B  — LLVM 과 바이트 단위로 동일
[ OK ] slide_demo.s        52 B  — LLVM 과 바이트 단위로 동일
```

### 2.3 퍼즈 테스트 (31/31)

예제 4개는 전체 명령의 일부만 씁니다 (예: `srai`, `mulhsu`, 2KiB 넘는 분기, `mepc` 쓰기가 없음). 그래서 **모든 명령·가상 명령·지시어를 무작위 레지스터·경계값 즉시값으로 섞은 프로그램** 을 만들어 LLVM 과 비교했습니다.

생성기(`fuzz_gen.py`)가 넣는 것:
- R/I/S/B/U/J/CSR/시스템/F 명령 전부, 모든 레지스터 이름(`x0~x31`, ABI, `fp`)
- 즉시값 경계 −2048, 2047, 0x800, −2^31, 0xFFFFFFFF, 0xFFFFF800 등
- `li` 에 상수·`.equ`·수식·문자 상수, `%hi/%lo`, 지역 라벨 `1b/1f`, 앞/뒤 참조 분기
- `.word label`, `.byte/.half/.ascii/.asciz/.string/.dword/.float/.space/.align/.balign/.p2align`, `.section .rodata`, `.bss`

seed 1~30 (각 500줄) + `fuzz_sample.s`(seed 2026, 600줄) = **31개 프로그램, 약 16,000 명령** → **31/31 바이트 동일**.

### 2.4 뮤테이션 테스트 — 검증 방법의 검증 (7/7)

"LLVM 과 같다" 는 테스트가 정말로 버그를 잡는지 확인하려고, 어셈블러에 **전형적인 실수를 일부러 하나씩 심고** 비교 테스트를 돌렸습니다.

| 심은 버그 | 검출한 파일 |
|---|---|
| `sub` 의 funct7 을 0 으로 (add 와 같아짐) | 예제 2, 4, fuzz |
| B-type `imm[11]`/`imm[12]` 자리 바꿈 | **fuzz 만** |
| li/la 의 hi 보정(+0x800) 누락 | 예제 2, 3, 4, fuzz |
| S-type 즉시값 분할 누락 | 예제 1~4, fuzz |
| `srai` 의 `imm[11:5]=0100000` 누락 | **fuzz 만** |
| CSR `mepc` 번호 오타 (0x341→0x340) | **fuzz 만** |
| data 섹션 16바이트 정렬 누락 | 예제 1, 2, 4, slide, fuzz |

**배운 점**: 굵게 표시한 3개 버그는 **예제 4개만으로는 잡히지 않습니다.** 예제에 ±2KiB 넘는 분기(imm[11] 이 1 이 되는 경우), `srai`, `mepc` 가 없기 때문입니다. "예제가 돌아간다" 만으로는 어셈블러가 맞다고 할 수 없고, 퍼즈 테스트가 필요한 이유입니다.

### 2.5 오류 검출 테스트 (55/55)

**(a) 단독 오류 케이스 40개** — 과제 슬라이드의 "반드시 잡아야 하는 오류" 전부와 그 밖의 경계 사례. 기대한 메시지와 **줄 번호** 까지 확인합니다.

```
[ OK ] 미정의 라벨        → 1행: 정의되지 않은 심볼 'nowhere'
[ OK ] 중복 라벨          → 2행: 중복 라벨 'loop' (처음 정의: 1행)
[ OK ] addi 즉시값 초과   → 1행: 즉시값 5000 가 12비트 부호 있는 범위(-2048~2047)를 벗어남
[ OK ] lw 오프셋 초과     → 1행: 즉시값 4096 가 12비트 부호 있는 범위(-2048~2047)를 벗어남
[ OK ] 분기 거리 초과     → 1행: 분기 오프셋 5004 가 13비트 부호 있는 범위(-4096~4095)를 벗어남
[ OK ] 분기 홀수 오프셋   → 1행: 분기 오프셋 3 가 홀수
[ OK ] 잘못된 레지스터    → 1행: 잘못된 레지스터 'x32'
[ OK ] 피연산자 부족      → 1행: 'add' 의 피연산자 개수가 2개 (필요: 3개)
[ OK ] 지원 안 하는 확장  → 1행: 지원하지 않는 명령 'fadd.d'
[ OK ] .bss 에 .word      → 2행: .bss 안에서는 .word 를 쓸 수 없음 (.space 만 허용)
... (전체 40개는 test_errors.py 출력 참고)
```

**(b) 예제에 오류 주입 11개** — 정상 동작하는 `asm_example1.s` 의 한 줄을 고장 내고, ① 그 **정확한 줄** 에서 오류가 나는지 ② **.bin 이 만들어지지 않는지** 확인합니다.

| 줄 | 원래 | 고장 낸 내용 | rvasm 출력 |
|---|---|---|---|
| 48 | `j IDLE` | `j IDEL` (오타) | `broken.s:48: 오류: 정의되지 않은 심볼 'IDEL'` |
| 76 | `DO_KEY:` | `DO_TIMER:` | `broken.s:76: 오류: 중복 라벨 'DO_TIMER' (처음 정의: 73행)` |
| 56 | `addi sp, sp, -32` | `-3200` | `broken.s:56: 오류: 즉시값 -3200 가 12비트 …` |
| 143 | `lw t1, 12(t0)` | `2048(t0)` | `broken.s:143: 오류: 즉시값 2048 가 12비트 …` |
| 57 | `sw ra, 28(sp)` | `28(xp)` | `broken.s:57: 오류: 잘못된 레지스터 'xp'` |
| 184 | `or a2, a2, a0` | `or a2, a2` | `broken.s:184: 오류: 'or' 의 피연산자 개수가 2개 (필요: 3개)` |
| 206 | `divu t2, a0, t1` | `divv …` | `broken.s:206: 오류: 알 수 없는 명령 'divv'` |
| 219 | `.align 2` | `.section .tdata` | `broken.s:219: 오류: 지원하지 않는 섹션 '.tdata'` |
| 180 | `slli a2, a0, 16` | `… 40` | `broken.s:180: 오류: 시프트 양(shamt) 40 가 범위(0~31)를 벗어남` |
| 26 | `csrw mtvec, t0` | `csrw mtvc, t0` | `broken.s:26: 오류: 알 수 없는 CSR 'mtvc'` |
| 44 | `(1 << IRQ_TIMER) \| …` | `IRQ_TIMR` | `broken.s:44: 오류: 정의되지 않은 심볼 'IRQ_TIMR'` |

11개 모두 `.bin 생성 안 됨: True`.

**(c) 경고 4개** — 정렬 안 된 `.half`/`.word`/명령, `_start` 가 첫 명령이 아님 → 어셈블은 성공하고 경고만 출력.

### 2.6 실행 테스트 — 시뮬레이터 (33/33)

인코딩이 LLVM 과 같아도 **가상 명령의 의미를 잘못 정하면**(예: `jal label` 의 rd) 프로그램은 동작하지 않습니다. 그래서 `.bin` 을 실제로 실행해 봤습니다.

`tests/rv32sim.py` 는 CPUlator 처럼 `.bin` 을 **0x10000 에 raw 로 올리고 PC=0x10000 에서 실행** 하는 작은 RV32IM+Zicsr 시뮬레이터입니다. DE10-Lite 장치(LEDR, HEX, SW, KEY+인터럽트, JTAG UART, 인터벌 타이머+인터럽트, mtime, 픽셀/문자 버퍼, 더블 버퍼 swap)를 주소 그대로 흉내 냅니다. 시간은 "명령 1개 = N 틱" 으로 빠르게 돌립니다.

| 예제 | 시나리오 | 결과 |
|---|---|---|
| slide_demo | count 증가, LEDR 출력, sp = 0x40000 | 3/3 |
| 1 스톱워치 | 처음 00:00.00 → KEY0 시작 → 약 1.50초 → KEY0 정지(시간 멈춤) → 60초 넘겨 분 자리 증가 → KEY1 리셋 | 6/6 |
| 2 반응 속도 | 배너, HEX "----" → KEY0 → 임의 지연(≈2.5초) 뒤 LEDR9 → 237ms 뒤 KEY0 → `Reaction time: 238 ms`, HEX `0238` → 일찍 누르면 `FAIL` | 6/6 |
| 3 공 튀기기 | 문자 버퍼 `BOUNCE:` `SPEED :` → 속도 8 (SW=7) → 앞 버퍼에 빨간 8×8 공(64픽셀) → BOUNCE 증가 → KEY0 초록 → KEY1 리셋 | 8/8 |
| 4 명령 해석기 | UART 입력 `HELP / LED 0x155 / HEX 1234 / SW / led 7 / TIMER 5 / FOO / HEX zz` → LEDR=0x155, HEX "1234", `SW9-0 = 0x2A5 (677)`, LEDR9 주기 토글(타이머 인터럽트), 오류 안내 | 10/10 |

**`jal label` 의 rd 실험**: 슬라이드 표대로 `jal label → jal a0, label` 로 바꾸고 실행 테스트를 돌리면, 예제 1 이 첫 서브루틴에서 `ret`(→ `ra`=0) 하는 순간 **주소 0 으로 튀어 멈춥니다** (`지원하지 않는 opcode 0x0 at pc=0x0`). 그래서 표준대로 `ra` 로 구현했습니다.

> 시뮬레이터는 회귀 테스트용이며 CPUlator 를 대신하지 않습니다. 최종 확인은 CPUlator 에서 합니다(§4).

---

## 3. 개발 중 발견한 문제와 수정 (시간 순)

실제로 겪은 문제를 그대로 적습니다. **어셈블러 버그** 와 **테스트 쪽 실수** 를 구분했습니다.

| # | 증상 | 원인 | 수정 | 구분 |
|---|---|---|---|---|
| 1 | 예제가 `(1 << IRQ_TIMER) \| (1 << IRQ_KEY)`, `SCREEN_H * 512 / 4`, `-'a' + 10`, `csrs`, `bgtz`, `bltz`, 피연산자 1개 `jal` 을 씀 | 과제 슬라이드의 "지원 안 해도 됨" 범위를 예제가 사용 | 수식 계산기(C 우선순위), 가상 명령 추가 — **예제 원본은 수정하지 않음** | 설계 |
| 2 | `--elf` 실행 시 `ValueError: negative count` | ELF 헤더(52)+프로그램 헤더(32)=84 바이트인데 데이터 시작을 64 로 둠 | 데이터 오프셋을 0x1000 으로 (p_offset ≡ p_vaddr mod p_align 도 만족) | 어셈블러 |
| 3 | 리스팅에서 라벨 줄과 명령이 따로 찍히고, `.data` 줄 주소가 text 끝으로 나옴 | 문장 단위로 출력, 섹션 지시어를 이전 섹션 위치로 기록 | 원본 **줄 단위** 로 묶어 출력, 섹션 전환 지시어는 새 섹션 주소로 기록, 패딩 줄 위치 수정, `.equ` 는 값 표시 | 어셈블러(출력) |
| 4 | `fsrm a1` → `알 수 없는 CSR 'rm'` | `fsrm` 에서 앞 두 글자를 잘라 CSR 이름을 만들었더니 `rm` (원래 `frm`) | 이름 → CSR 표(`_FCSR_OF`)로 명시적 매핑 | 어셈블러 |
| 5 | 퍼즈 비교에서 LLVM 이 `0b1010_1010` 을 거부 | rvasm 은 숫자 안의 `_` 를 허용하지만 LLVM 은 아님 | 퍼즈 생성기에서 `_` 제거 (rvasm 의 확장 기능은 유지) | 테스트 |
| 6 | 퍼즈 2개가 rvasm 오류 `지역 라벨 1b: 앞쪽에 '1:' 이 없음` | 생성기가 `1:` 을 정의하기 전에 `j 1b` 를 만듦 — **어셈블러가 오류를 올바르게 잡은 것** | 생성기가 시작 부분에 `1:` `2:` 를 먼저 둠 | 테스트 |
| 7 | 오류 주입 "중복 라벨" 이 71행이 아닌 73행에서 보고됨 | 71행에 `DO_TIMER:` 를 넣으면 원래 73행의 것이 **두 번째** 정의가 됨 — 어셈블러 동작이 맞음 | 테스트를 두 번째 정의가 되는 76행에 주입하도록 수정 | 테스트 |
| 8 | 슬라이드 la 예시 테스트 불일치 (`0x3FC` vs `0x3F8`) | 테스트에서 `.space 0x400-12` 로 계산 (nop,nop,la = 16바이트) | `.space 0x400-16` | 테스트 |
| 9 | 예제 2 "FAIL" 표시 검사 실패 (`FA1L`) | 7세그먼트에서 `I` 와 `1` 은 같은 패턴(0x06) | 원시 값 `0x71770638`(= 소스의 `SEG_FAIL`)과 비교 | 테스트 |
| 10 | 예제 2 UART `FAIL: too early!` 검사 실패 | `run_until` 이 "FAIL" 네 글자가 보이자마자 멈춰 문자열이 덜 나옴 | 줄 끝(`too early!\n`)까지 기다림 | 테스트 |
| 11 | CPUlator 에서 예제 4 실행 시 `Stack pointer moved beyond current stack frame. sp at beginning of current function was 03fffff0` 후 정지 | CPUlator 의 디버깅 검사(호출/복귀를 추적해 함수 시작 sp 보다 sp 가 커지면 경고). 시뮬레이터에 같은 검사를 붙여 확인: **처음부터 실행하면 위반 0건**, 그러나 예제 4 가 `READ_LINE → GET_JTAG` 에서 입력 대기 중(sp=0x03fffff0)일 때 **초기화 없이 pc 만 10000 으로 바꿔 재시작**하면 첫 명령 `li sp, STACK_TOP`(sp→0x04000000) 에서 똑같은 값으로 재현됨 | 예제를 바꾸거나 다시 시작할 때 **브라우저 새로고침으로 CPUlator 를 초기화** 후 로드 (README 에 안내 추가). 어셈블러·예제 코드는 수정 불필요 | 실행 환경 |

---

## 4. CPUlator 수동 검증 (동영상)

자동 검증과 별도로 CPUlator 에서 직접 확인합니다. 동영상은 예제 2개(예: 1 스톱워치, 4 명령 해석기)에 대해 찍습니다.

**절차**
1. `python3 rvasm.py examples/asm_example1.s` → `asm_example1.bin` 생성
2. https://cpulator.01xz.net/?sys=rv32-de10-lite → File → Load/Save Memory... → Format `Raw`, Start address `10000` → Load from file ...
3. PC = `0x00010000` → Continue
4. KEY0/KEY1 을 눌러 동작 확인 (스톱워치) / JTAG UART 창에 `HELP`, `LED 0x155`, `HEX 1234`, `SW`, `TIMER 500` 입력 (명령 해석기)
5. (교차 확인) 같은 `.s` 를 CPUlator 편집기에서 Compile and Load → Disassembly 창의 기계어와 `asm_example1.lst` 를 비교

**결과 기록** — 2026-12-02, 실제 CPUlator (`rv32-de10-lite`) 에서 예제 4개 모두 확인

각 예제마다 **페이지를 새로고침해 초기화** → File → Load/Save Memory (Raw, `10000`) 로 `.bin` 로드 → pc `10000` → Continue.

| 예제 | 로드 메시지 | 확인한 동작 | 결과 |
|---|---|---|---|
| 1 스톱워치 | `Loaded 716 bytes starting at address 00010000` | 시작 직후 sp=`04000000`, 7세그 `00 00 00`, Interval Timer `Cont. Run`, pc=`00010064`(IDLE 루프) → **KEY0** 누르자 LEDR0 켜지고 `00 05 40` → `00 05 9x` 로 증가 → **KEY1** 누르자 `00 00 00` 으로 리셋, LEDR0 꺼짐 | ✅ |
| 2 반응 속도 | `Loaded 796 bytes starting at address 00010000` | UART 에 배너·`Press KEY0 to start.` → **KEY0** → `Wait for LEDR9...` 뒤 임의 지연 후 **LEDR9 켜짐** → **KEY0** → `Reaction time: 20232 ms` 출력, LEDR9 꺼짐, 7세그 `9999`(코드의 상한 처리), 다음 라운드 안내 | ✅ |
| 3 공 튀기기 | `Loaded 884 bytes starting at address 00010000` | VGA 픽셀 버퍼가 검은 바탕으로 지워지고 **빨간 8×8 공**이 움직임, 문자 버퍼에 `BOUNCE: 0005`, `SPEED : 1`, `KEY0 color  KEY1 reset  SW2-0 speed` | ✅ |
| 4 명령 해석기 | `Loaded 2380 bytes starting at address 00010000` | 배너 출력 → `help` → 명령 목록 / `led 0x155` → `LEDR8-0 = 0x155` 와 LED 패턴 / `hex 1234` → 7세그 `1234` / `sw` → `SW9-0 = 0x0 (0)` / `timer 500` → `LEDR9 toggles every 500 ms`, Interval Timer `Cont. Run`, LEDR9 깜빡임. **Stack pointer 경고 없음** (§3 #11 의 경고는 초기화 없이 재시작했을 때만 발생) | ✅ |

| | |
|---|---|
| 예제 1 실행 직후 | ![](images/cpulator_example1_running.png) |
| 예제 1 KEY0 → 동작 중 | ![](images/cpulator_ex1_key0_running.png) |
| 예제 1 KEY1 → 리셋 | ![](images/cpulator_ex1_key1_reset.png) |
| 예제 2 LEDR9 켜짐 | ![](images/cpulator_ex2_ledr9_on.jpg) |
| 예제 2 결과 | ![](images/cpulator_ex2_result.png) |
| 예제 3 VGA | ![](images/cpulator_ex3_vga.jpg) |
| 예제 4 셸 | ![](images/cpulator_ex4_shell.jpg) |

**동영상 링크** (제출 폼에도 기재): https://www.youtube.com/watch?v=tfO0NhSLDTM

- 0:00 예제 1 어셈블 (`python3 rvasm.py examples/asm_example1.s` → 716 B) → CPUlator raw 로드 → pc 10000 → 실행 → KEY0 시작/정지
- 1:35 새로고침 → 예제 4 어셈블 (2380 B) → 로드 → 실행 → `HELP`, `LED 0x155`, `HEX 1234`, `SW`(0x8A = 138), `TIMER 500`


---

## 5. 다시 실행하기

```bash
bash run_tests.sh            # 전체 (LLVM 이 없으면 3~5단계는 건너뜀)
python3 tests/test_errors.py # 오류 검출만
python3 tests/test_run.py    # 실행 테스트만
python3 tests/llvm_compare.py examples/*.s
python3 tests/fuzz_gen.py 123 800 > /tmp/f.s && python3 tests/llvm_compare.py /tmp/f.s
```
