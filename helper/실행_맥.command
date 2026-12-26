#!/bin/bash
# 롤퀘스트 체험판 도우미 (맥, 소스 버전)
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 가 없습니다. 실행 파일 버전을 쓰거나 터미널에서 xcode-select --install 로 무료 설치 후 다시 실행해 주세요."
  read -r -p "엔터를 누르면 닫힙니다." _
  exit 1
fi
exec python3 rollquest_helper.py "$@"
