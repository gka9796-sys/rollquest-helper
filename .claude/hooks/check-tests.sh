#!/usr/bin/env bash
# Claude가 작업을 끝내려 할 때 helper/ 가 바뀌었으면 시험을 돌린다. 실패하면 Claude를 다시 일하게 한다(exit 2).
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)" || exit 0
if git diff --quiet HEAD -- helper && [ -z "$(git ls-files --others --exclude-standard helper)" ]; then
  exit 0   # helper/ 변경 없음: 시험 생략
fi
cd helper || exit 0
PY=$(command -v python3 || command -v python) || exit 0
if ! out=$("$PY" tests/test_units.py 2>&1 && "$PY" tests/test_e2e.py 2>&1); then
  echo "시험 실패: 고친 뒤 끝내세요." >&2
  echo "$out" | tail -n 30 >&2
  exit 2
fi
exit 0
