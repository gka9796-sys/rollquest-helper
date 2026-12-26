@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 롤퀘스트 체험판 도우미
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 rollquest_helper.py %*
  goto :end
)
where python >nul 2>nul
if %errorlevel%==0 (
  python rollquest_helper.py %*
  goto :end
)
echo 이 PC에 파이썬이 없어 소스 버전을 실행할 수 없습니다.
echo 실행 파일 버전(롤퀘스트도우미.exe)을 쓰거나, Microsoft Store에서 무료 Python 3.12를 설치한 뒤 다시 실행해 주세요.
:end
pause
