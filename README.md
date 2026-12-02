# rvasm — 최소 기능 RV32IM 어셈블러 (+ Zicsr, RV32F)

시스템 소프트웨어 어셈블러 과제 제출물입니다.
단일 어셈블리 소스(`.s`)를 읽어 **CPUlator `rv32-de10-lite` 의 `0x00010000` 에 raw 로 로드해 바로 실행할 수 있는 바이너리(`.bin`)** 를 만듭니다. 링커·재배치 없이 2-pass 로 모든 주소를 확정합니다.

- 작성자: **이상현** (학번: 20223187) — 개인 과제 (1인 수행)
- 과목: 시스템 소프트웨어 / 기한: 2026-12-07

> **AI 사용**: 이 저장소는 AI(Claude)를 사용해 만들었습니다. 개발·검증에 사용한 주요 프롬프트와 진행 과정은 [`docs/PROMPTS.md`](docs/PROMPTS.md) 에 있습니다.

---

## 1. 저장소 구성

| 경로 | 내용 |
|---|---|
| `rvasm.py` | **어셈블러 본체** (Python 3, 표준 라이브러리만 사용, 단일 파일) |
| `run_tests.sh` | 전체 검증을 한 번에 실행하는 스크립트 (7단계) — `bash run_tests.sh` |
| `examples/asm_example1~4.s` | 교수님이 배포한 동작 확인 예제 4개 (원본 그대로, 수정 없음) |
| `examples/slide_demo.s` | 과제 슬라이드의 `prog.lst` 예시와 같은 프로그램 |
| `examples/*.bin` `*.lst` `*.elf` | 위 예제를 rvasm 으로 어셈블한 결과물 |
| `tests/llvm_compare.py` | rvasm 출력과 **LLVM 공식 툴체인**(llvm-mc + ld.lld) 출력을 바이트 단위로 비교 |
| `tests/fuzz_gen.py` | 모든 명령·가상 명령·지시어를 무작위로 섞은 소스 생성기 (퍼즈 테스트용) |
| `tests/fuzz_sample.s` | 퍼즈 생성기로 만든 샘플 (seed 2026, 600줄) |
| `tests/test_slide_values.py` | 과제 슬라이드에 적힌 인코딩 예시 값과 일치하는지 검사 |
| `tests/test_errors.py` | 오류 검출 테스트: 오류 케이스 40개 + **예제에 오류 주입** 11개 + 경고 4개 |
| `tests/test_mutation.py` | 어셈블러에 일부러 버그를 심어 비교 테스트가 잡는지 확인 (검증 방법의 검증) |
| `tests/rv32sim.py` | 실행 검증용 소형 RV32IM 시뮬레이터 (DE10-Lite 장치 일부 흉내) |
| `tests/test_run.py` | `.bin` 을 시뮬레이터에 0x10000 으로 올려 예제별 시나리오 실행 |
| [`docs/DESIGN.md`](docs/DESIGN.md) | **어셈블러 동작 디테일**: 구조, Pass 1/2, 인코딩, 가상 명령, 지시어, 설계 결정 |
| [`docs/VERIFICATION.md`](docs/VERIFICATION.md) | **검증 과정과 결과**: 검증 전략, 결과, 개발 중 발견한 오류와 수정 내역 |
| [`docs/PROMPTS.md`](docs/PROMPTS.md) | **AI 프롬프트 기록**: 초기 생성·검증에 사용한 프롬프트 원문 |
| 동작 영상 | https://www.youtube.com/watch?v=tfO0NhSLDTM — 예제 1(스톱워치)·예제 4(명령 해석기)를 어셈블 → .bin raw 로드 → 실행 |

## 2. 사용법

```bash
python3 rvasm.py prog.s                 # → prog.bin, prog.lst
python3 rvasm.py prog.s --elf           # → prog.elf 도 생성 (선택)
python3 rvasm.py prog.s -o out.bin -l out.lst
```

- `prog.bin` : text ‖ 0 패딩 ‖ data (data 는 16바이트 정렬). 파일 오프셋 = 주소 − 0x00010000. `.bss` 는 포함하지 않음
- `prog.lst` : `주소  기계어  원본 소스` + 가상 명령 확장 결과 + 심볼 테이블 (T/D/B, `.equ`, G)
- 오류가 하나라도 있으면 `파일:줄: 오류: 메시지` 와 원본 줄을 출력하고 **`.bin` 을 만들지 않음** (종료 코드 1)

요구 사항: Python 3.8 이상. (검증 3~5단계만 LLVM 18 의 `llvm-mc`, `ld.lld`, `llvm-objcopy` 필요. 없으면 그 단계는 건너뜀)

## 3. CPUlator 에서 실행하기

1. https://cpulator.01xz.net/?sys=rv32-de10-lite 접속
2. **File → Load/Save Memory...** → File format 의 **Format: `Raw`**, Load 의 **Start address: `10000`** (hex) → **Load from file ...** 에서 `examples/asm_exampleN.bin` 선택
   - Messages 창에 `Load memory from file: Loaded 716 bytes starting at address 00010000` (예제 1) 처럼 나오면 성공
3. 왼쪽 Registers 의 **pc** 칸에 `10000` 입력 → **Continue** (F3)
   - 예제 1 확인: sp=`04000000`, 7세그 `00 00 00`, Interval Timer `Cont. Run`, pc 가 `IDLE`(0x10064) 루프 → Push button 0 으로 시작/정지, 1 로 리셋
4. **다른 예제를 올리거나 다시 시작할 때는 브라우저 페이지를 새로고침해 CPUlator 를 초기화**한 뒤 1번부터 반복. 초기화 없이 pc 만 바꾸면 이전 실행의 호출 기록이 남아 `Stack pointer moved beyond current stack frame` 경고가 날 수 있음 (VERIFICATION.md §3 #11)
5. (교차 확인) 같은 `.s` 를 CPUlator 편집기에서 *Compile and Load* 한 뒤 Disassembly 창의 기계어를 `examples/asm_exampleN.lst` 와 비교

> `--elf` 로 만든 `.elf` 는 진입점(`_start`)과 심볼이 들어 있어 CPUlator 의 ELF 로드 기능으로도 올릴 수 있습니다 (raw 로드가 기본, ELF 는 보조).

## 4. 구현 범위

| 구분 | 구현 |
|---|---|
| CPU 명령 (과제 범위) | **56개 전부** — RV32I 40 + M 8 + Zicsr 6 + mret, wfi |
| CPU 명령 (추가) | **RV32F 28개** (flw/fsw, 산술, FMA, 비교, 변환, 이동, fclass, 반올림 모드 지정) |
| 가상 명령 | **42개** — 과제 20개 + `bgtz bltz blez bgez seqz snez sltz sgtz tail lla csrs csrc csrwi`, `jal label`, `jalr rs`, `fmv.s fneg.s fabs.s frcsr fscsr frrm fsrm frflags fsflags` |
| 지시어 | 과제 11개 + `.section .rodata .string .zero .balign .p2align .set .equiv .half/.short/.2byte/.4byte/.long .dword .float .double`, `NAME = expr` |
| 문법 (과제에서 "안 해도 됨" 이었던 것) | 수식 `(1 << IRQ) \| 3`, `SCREEN_H*512/4`, `-'a'+10`, `label+4`, `.`, `%hi() %lo() %pcrel_hi()`, 지역 라벨 `1:` `1b` `1f`, 한 줄에 여러 명령(`;`), 문자 이스케이프 |
| 출력 | `.bin` (필수), `.lst` (주소·기계어·소스·확장·심볼표), `.elf` (선택) |
| 미리 정의 심볼 | `TEXT_START` `_data_start` `_bss_start` `_bss_end` `_stack_top` (+ `_text_start` `_end`) |

과제 안내("AI를 쓰는 경우엔, 예제의 내용이 모두 돌아야 함")에 따라 슬라이드에서 "구현하지 않아도 되는 것"이었던 항목도 예제가 쓰는 것은 모두 지원합니다. 배포 예제 4개는 **원본을 한 글자도 고치지 않고** 어셈블됩니다.

## 5. 검증 요약 (`bash run_tests.sh`)

| 단계 | 내용 | 결과 |
|---|---|---|
| 1 | 예제 5개 어셈블 (bin/lst/elf) | 경고 0, 오류 0 |
| 2 | 과제 슬라이드 인코딩 예시 값 | **21/21** 일치 |
| 3 | LLVM 공식 툴체인과 바이트 비교 — 예제 | **5/5 바이트 단위 동일** |
| 4 | LLVM 비교 퍼즈 — 무작위 프로그램 31개 (약 16,000 명령, 모든 명령 종류) | **31/31 바이트 단위 동일** |
| 5 | 뮤테이션 — 일부러 심은 버그 7종 | **7/7 검출** |
| 6 | 오류 검출 — 케이스 40 + 예제 오류 주입 11 + 경고 4 | **55/55** |
| 7 | 실행 — 시뮬레이터에서 예제 시나리오 | **33/33** |
| 8 | **실제 CPUlator** 에서 예제 4개 raw 로드·실행 | **4/4 정상 동작** (캡처: VERIFICATION.md §4) |

자세한 내용과 개발 중 발견·수정한 문제는 [`docs/VERIFICATION.md`](docs/VERIFICATION.md) 를 보세요.

## 6. 예제 어셈블 결과

| 예제 | 내용 | .bin | text | data |
|---|---|---|---|---|
| `asm_example1.s` | 스톱워치 (타이머·KEY 인터럽트) | 716 B | 680 B @ 0x10000 | 28 B @ 0x102B0 |
| `asm_example2.s` | 반응 속도 측정기 (mtime, JTAG UART) | 796 B | 664 B @ 0x10000 | 124 B @ 0x102A0 |
| `asm_example3.s` | 공 튀기기 (VGA 더블 버퍼링) | 884 B | 800 B @ 0x10000 | 84 B @ 0x10320 |
| `asm_example4.s` | 명령 해석기 (JTAG UART 셸, 타이머) | 2380 B | 1916 B @ 0x10000 | 460 B @ 0x10780 |
| `slide_demo.s` | 슬라이드 리스팅 예시 | 52 B | 44 B @ 0x10000 | 4 B @ 0x10030 |
