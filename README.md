# RV32IM Assembler (rvasm)

- 작성자: **이상현** (학번: 20223187) — 개인 과제
- 과목: 시스템 소프트웨어 / 기한: 2026-12-07
- AI 사용: Claude 사용 — 사용 과정은 [`AI_PROMPT.md`](AI_PROMPT.md)

텍스트 어셈블리 소스(`.s`)를 읽어 **CPUlator `rv32-de10-lite` 의 `0x00010000` 에 raw 로 로드해 바로 실행할 수 있는 바이너리(`.bin`)** 를 만드는 2-pass 어셈블러입니다. 링커와 재배치 없이 모든 주소를 어셈블러가 확정합니다.

## 1. 파일 구성

| 경로 | 내용 |
|---|---|
| `rvasm.py` | **어셈블러** (Python 3, 표준 라이브러리만 사용) |
| [`PROCESS.md`](PROCESS.md) | **과정 문서**: 개발 순서, 어셈블러 동작 디테일(파서·Pass 1·Pass 2·인코딩·가상 명령·지시어·출력), 개발 중 발견한 문제와 수정 내역 |
| [`RESULT.md`](RESULT.md) | **결과 문서**: 예제 어셈블 결과, CPUlator 실행 결과(캡처·영상), 전체 명령 인코딩 비교, 오류 검출 결과 |
| [`AI_PROMPT.md`](AI_PROMPT.md) | AI 사용 기록 (단계별 프롬프트와 결과) |
| `examples/asm_example1~4.s` | 배포 예제 (원본 그대로) — 1 스톱워치, 2 반응 속도 측정기, 3 공 튀기기, 4 명령 해석기 |
| `examples/*.bin`, `*.lst` | 위 예제의 어셈블 결과 (raw 바이너리, 리스팅) |
| `verify/all_instructions.s` | **검증용 어셈블리**: 명령 56개 + 가상 명령 20개 + 지시어 11개를 모두 사용 (`.lst`, `.bin` 포함) |
| `verify/cpulator_compare.txt` | 위 파일의 기계어를 CPUlator 자체 어셈블 결과와 명령 단위로 비교한 결과 |
| `verify/errors/*.s` | **오류 검증용 어셈블리** 12개 (과제의 "반드시 잡아야 하는 오류"를 하나씩 넣은 소스) |
| `verify/errors/RESULT.txt` | 위 12개를 어셈블한 실제 출력 |
| `images/` | CPUlator 실행 화면 캡처 |

**실행 영상**: https://www.youtube.com/watch?v=tfO0NhSLDTM (예제 1, 예제 4: 어셈블 → `.bin` raw 로드 → 실행)

## 2. 사용법

```bash
python3 rvasm.py examples/asm_example1.s          # → examples/asm_example1.bin, .lst
python3 rvasm.py prog.s -o out.bin -l out.lst     # 출력 이름 지정
```

- `.bin` : text ‖ 0 패딩 ‖ data (data 는 16바이트 경계). 파일 오프셋 = 주소 − 0x00010000. `.bss` 는 포함하지 않음
- `.lst` : 주소 · 기계어 · 원본 소스, 가상 명령의 확장 결과, 심볼 테이블
- 오류가 있으면 `파일:줄: 오류: 메시지` 를 모두 출력하고 `.bin` 을 만들지 않음 (종료 코드 1)
- 과제 범위 밖의 명령·지시어(실수 명령, `.section`, `.macro` 등)는 "지원하지 않는 명령/지시어" 오류로 처리
- 요구 사항: Python 3.8 이상

## 3. CPUlator 에서 실행하기

1. https://cpulator.01xz.net/?sys=rv32-de10-lite 접속 (다른 예제를 올릴 때는 **페이지를 새로고침**해 초기화)
2. **File → Load/Save Memory...** → Format: **Raw**, Load 의 Start address: **10000** → **Load from file ...** → `.bin` 선택
   - Messages 창에 `Loaded 716 bytes starting at address 00010000` 같은 메시지가 나오면 성공
3. 왼쪽 Registers 의 **pc** 칸에 `10000` 입력 후 **Enter** → **Continue**

## 4. 구현 범위

| 구분 | 내용 |
|---|---|
| CPU 명령 | **56개 전부** — RV32I 40, M 확장 8, Zicsr 6 + `mret`, `wfi` |
| 가상 명령 | 과제 표 20개 |
| 지시어 | 과제 표 11개 (`.text .data .bss .globl/.global .equ .byte .half .word .ascii .asciz .space .align`) |
| 문법 | 주석, 라벨, 10/16/2진수, 문자 상수, `.equ` 상수, 메모리 피연산자 `imm(rs1)`·`(rs1)` |
| 예제 실행을 위해 필요한 것 | 배포 예제가 쓰는 상수 수식 (`(1 << IRQ) \| 3`, `SCREEN_H * 512 / 4`, `-'a' + 10`), 가상 명령 `csrs` `bgtz` `bltz`, 피연산자 1개 `jal` — 과제 안내 "AI를 쓰는 경우엔 예제의 내용이 모두 돌아야 함" |
| 미리 정의 심볼 | `TEXT_START` `_data_start` `_bss_start` `_bss_end` `_stack_top` |

## 5. 검증 요약

| 검증 | 결과 |
|---|---|
| 배포 예제 4개를 CPUlator 에 raw 로드해 실행 | 4/4 정상 동작 |
| `verify/all_instructions.s` ↔ CPUlator 자체 어셈블 결과 | 실제 명령 56개 전부 일치 (차이 5워드는 `li`/`call`/`la` 확장 규칙 차이로 설명됨) |
| 과제 슬라이드의 인코딩 예시 값 | 전부 일치 |
| `verify/errors/*.s` 오류 검출 | 12/12 정확한 줄에서 검출, `.bin` 생성 안 함 |

자세한 내용은 [`RESULT.md`](RESULT.md), 개발 중 발견한 문제와 수정 내역은 [`PROCESS.md`](PROCESS.md) §C 에 있습니다.
