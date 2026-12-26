# rollquest-helper 작업 메모 (Claude Code용)

코드를 읽으면 알 수 있는 내용(폴더 구조, 함수 설명)은 여기 적지 않습니다. 읽어도 모르는 것만 적습니다.

## 확인 명령 (작업이 끝났다고 말하기 전에 반드시 실행하고, 실행한 명령과 결과를 보고에 붙이기)
- 전체 시험: `cd helper && python tests/test_units.py && python tests/test_e2e.py` (약 3초, 실제 롤 클라이언트 없이 가짜 LCU로 돌아감)
- 빌드된 실행 파일 시험: `ROLLQUEST_APP_CMD=dist/RollQuestHelper python tests/test_e2e.py`
- 윈도우·맥 실행 파일은 GitHub Actions `helper-build`(무료 러너)에서만 만든다. 내 컴퓨터에서 배포용 파일을 만들지 않는다.

## 꼭 지킬 것 (코드만 봐서는 모르는 결정)
- 라이엇 LCU에는 **읽기(GET)만** 보낸다. 게임 상태를 바꾸는 POST·PUT·DELETE 요청은 추가하지 않는다.
- 라이엇 개발자 포털 개인용 앱으로 등록·승인됨(App ID 930146, 2026-12-26). **소수 체험판**(초대받은 10명 미만)용이며, 홍보·유료 판매·대규모 공개 배포 문구를 추가하지 않는다. 소스 공개(투명성) 목적으로 저장소는 public이다.
- 2027-02-20까지 결제·광고·유료 기능 등 수익화 코드는 넣지 않는다.
- 비용 0원: 유료 서비스·유료 API·코드 서명 인증서를 쓰지 않는다.
- API 키·비밀번호·토큰은 코드·커밋·문서에 넣지 않는다.
- 버전을 올리면 `helper/rollquest_helper.py`의 `VERSION`과 `helper/README_KO.md` 첫 줄을 함께 바꾼다.
- 사용자에게 보이는 글(화면·README)은 초보자도 읽을 수 있는 쉬운 한국어로 쓴다.

## 작업 시작·끝 (세션이 바뀌어도 이어지게)
- 시작: `git log --oneline -10` 과 `PROGRESS.md`를 읽고, 위 전체 시험을 한 번 돌려 지금 상태가 깨져 있지 않은지 먼저 본다.
- 끝: 시험 통과를 확인하고, `PROGRESS.md` 맨 위에 한 줄(날짜·한 일·남은 일)을 추가한 뒤 커밋한다. 자세한 순서는 `session-handoff` 스킬.
