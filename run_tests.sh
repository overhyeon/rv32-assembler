#!/usr/bin/env bash
# 전체 검증을 한 번에 실행한다.  사용법: ./run_tests.sh
set -u
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
fail=0
step() { echo; echo "════════ $1 ════════"; }

step "1. 예제 어셈블 (bin / lst / elf 생성)"
for f in examples/*.s; do $PY rvasm.py "$f" --elf || fail=1; done

step "2. 과제 슬라이드의 인코딩 예시 값"
$PY tests/test_slide_values.py || fail=1

step "3. LLVM 공식 툴체인과 바이트 단위 비교 (예제)"
$PY tests/llvm_compare.py examples/*.s || fail=1

step "4. LLVM 비교 퍼즈 테스트 (모든 명령·가상 명령·지시어, 무작위 30개 프로그램)"
tmp=$(mktemp -d)
for s in $(seq 1 30); do $PY tests/fuzz_gen.py "$s" 500 > "$tmp/fuzz_$s.s"; done
$PY tests/llvm_compare.py tests/fuzz_sample.s "$tmp"/fuzz_*.s | tail -n 3
$PY tests/llvm_compare.py tests/fuzz_sample.s "$tmp"/fuzz_*.s > "$tmp/log" || { fail=1; grep FAIL "$tmp/log"; }
echo "통과: $(grep -c '^\[ OK \]' "$tmp/log") / 31"
rm -rf "$tmp"

step "5. 뮤테이션 테스트 (일부러 심은 버그를 비교 테스트가 잡는가)"
$PY tests/test_mutation.py || fail=1

step "6. 오류 검출 테스트 (오류 케이스 + 예제 오류 주입 + 경고)"
$PY tests/test_errors.py || fail=1

step "7. 실행 테스트 (rv32sim 에 .bin 을 0x10000 으로 올려 시나리오 실행)"
$PY tests/test_run.py || fail=1

echo
if [ $fail -eq 0 ]; then echo "✅ 모든 검증 통과"; else echo "❌ 실패한 검증이 있음"; fi
exit $fail
