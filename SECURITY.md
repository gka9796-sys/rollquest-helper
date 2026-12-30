# 보안·투명성 선언 (Security & Transparency)

롤퀘스트 도우미(`rollquest-helper`)가 **무엇을 읽고, 무엇을 저장하고, 무엇을 절대 하지 않는지**를 한곳에 적었습니다.
코드는 100% 공개되어 있으니, 아래 "직접 검증하는 방법"으로 직접 확인할 수 있습니다.

## 한눈에

| 항목 | 내용 |
|---|---|
| 클라이언트 접근 | **읽기 전용** — 롤 클라이언트 로컬 API(LCU)로 **GET 요청만** 보냅니다. 게임 상태를 바꾸는 POST·PUT·PATCH·DELETE 요청은 코드에 없습니다. |
| 연결 범위 | **내 PC 안에서만** — `https://127.0.0.1:<클라이언트 포트>` (로컬). 밖으로 나가는 요청은 없습니다. |
| 비밀번호 | **묻지도, 받지도, 저장하지도 않습니다.** 라이엇 계정 비밀번호를 입력하는 칸이 없습니다. |
| 클라이언트 자격 증명 | 롤 클라이언트가 실행 중일 때 프로세스/`lockfile`에서 로컬 API 포트와 임시 토큰을 읽어 **메모리에서만** 사용하고 저장하지 않습니다. (클라이언트를 껐다 켜면 바뀌는 값) |
| 외부 서버 전송 | **0건** — 계정 서버·분석 도구·광고·원격 측정(telemetry) 없음. |
| 소스 공개 | **100% 공개** (이 저장소). 빌드는 GitHub Actions 무료 러너에서 공개 스크립트로만 이루어집니다. |
| 게임 조작 | **없음** — 챔피언 선택·큐 잡기·구매·채팅 등 아무 동작도 대신 하지 않습니다. 게임 화면 위에 덮는 오버레이도 없습니다. |
| 다른 플레이어 정보 | **없음** — 전적 분석, MMR 계산, 상대 정보 수집 기능이 없습니다. |
| 휴대폰 보기(선택) | 같은 와이파이 안에서만 열리는 로컬 웹 페이지입니다. 켤 때만 별도 주소(접속 키 포함)가 생기고, **끄면 즉시 막힙니다.** 휴대폰에서는 보기만 됩니다. |

## 무엇을 읽나요? (LCU GET 경로 전부)

`helper/rollquest_helper.py` 의 `LCU_ENDPOINTS` / `EVENT_ENDPOINTS` / `MATCH_ENDPOINTS` 에 있는 경로가 전부입니다.

| 용도 | GET 경로 |
|---|---|
| 내 계정 표시 | `/lol-summoner/v1/current-summoner` |
| 롤 미션 | `/lol-missions/v1/missions` |
| 롤 미션 시리즈 | `/lol-missions/v1/series` |
| 롤체 미션(목표) | `/lol-objectives/v1/objectives/tft` |
| 롤체 패스 | `/lol-tft-pass/v1/active-passes` |
| 롤 이벤트 | `/lol-event-hub/v1/events` |
| 이벤트 패스 경험치 | `/lol-event-hub/v1/events/{eventId}/reward-track/xp` |
| 이벤트 패스 보상 목록 | `/lol-event-hub/v1/events/{eventId}/reward-track/items` |
| 최근 경기 **번호만**(판 수 세기용) | `/lol-match-history/v1/products/lol/current-summoner/matches`, `/lol-match-history/v1/products/tft/{puuid}/matches` |

- 경기 기록은 **판 수를 세기 위해 경기 번호와 게임 길이·유형만** 쓰고, 경기 내용·플레이어 정보는 저장하지 않습니다.
- LCU는 라이엇이 세 번째 프로그램용으로 공식 지원하는 API가 아닙니다(로컬 전용·비공식). 그래서 클라이언트 업데이트로 경로가 바뀌면 동작하지 않을 수 있습니다.

## 무엇을 저장하나요? (내 PC에만)

| | 윈도우 | 맥 |
|---|---|---|
| 저장 위치 | `%APPDATA%\RollQuestHelper\accounts` | `~/Library/Application Support/RollQuestHelper/accounts` |

저장하는 것:
- 계정 표시 이름·태그(`게임이름#태그`), 소환사 레벨, 프로필 아이콘 번호
- 미션 제목·설명·진행률·보상·마감 시각 (클라이언트가 준 값)
- 패스 레벨·경험치, 이벤트 패스 레벨·경험치
- 계정별 "판당 평균 경험치"를 계산하기 위한 기록: 읽은 시각, 그 사이 새로 끝난 경기 **번호**와 늘어난 경험치
- 화면의 **이 계정 기록 지우기** 버튼으로 계정 폴더의 파일을 바로 지울 수 있습니다.

저장하지 않는 것: 라이엇 비밀번호, 클라이언트 토큰, 쿠키, 채팅, 키 입력, 스크린샷, 위치, 이메일, 전화번호, 기기 지문.

## 연결 방식

1. 실행 중인 `LeagueClientUx` 프로세스의 실행 인자(`--app-port`, `--remoting-auth-token`) 또는 설치 폴더의 `lockfile`에서 **로컬 API 포트와 임시 토큰**을 찾습니다.
2. `https://127.0.0.1:<포트>` 로 `Authorization: Basic ...` 헤더와 함께 **GET**만 보냅니다. (자기 서명 인증서라서 검증을 건너뜁니다 — 로컬 루프백이기 때문입니다.)
3. 클라이언트가 꺼져 있으면 아무것도 하지 않고 "클라이언트를 찾지 못했습니다"라고 알려 줍니다.
4. 도우미 화면은 `http://127.0.0.1:<포트>/` 로 열리는 로컬 웹 페이지입니다. 외부 글꼴·이미지·스크립트를 불러오지 않습니다.

## 직접 검증하는 방법

```bash
# 1) 저장소 어디에서도 외부 주소를 부르지 않는지 (로컬 주소만 나와야 함)
grep -nE "https?://" helper/rollquest_helper.py helper/web/index.html
#   → 127.0.0.1 / localhost 및 같은 와이파이용 주소만 나옵니다.

# 2) 클라이언트로 나가는 요청이 GET 뿐인지
grep -n "class LcuReader" -A 20 helper/rollquest_helper.py
#   → method="GET" 한 곳뿐입니다.

# 3) 쓰기 메서드 문자열이 없는지
grep -nE '"POST"|"PUT"|"PATCH"|"DELETE"' helper/rollquest_helper.py
#   → 아무것도 나오지 않습니다. (도우미 자체 화면 서버가 받는 /api/refresh 등은
#     do_POST 라는 파이썬 메서드 이름으로 처리하며, 클라이언트로 보내는 요청이 아닙니다.)

# 4) 실행 파일 없이 시험 돌리기 (실제 클라이언트 대신 가짜 LCU 서버로 시험)
cd helper && python tests/test_units.py && python tests/test_e2e.py
```

- 실행 중인 도우미가 밖으로 통신하는지 보려면: 작업 관리자/리소스 모니터(윈도우) 또는 `lsof -i`(맥)에서
  `python`/`롤퀘스트도우미` 프로세스가 **127.0.0.1 및 같은 와이파이 주소에만** 연결하는 것을 확인할 수 있습니다.
- 5분 자동 읽기와 휴대폰 보기 모두 같은 GET 경로만 사용합니다.

## 범위와 한계 (솔직하게)

- **체험판**입니다. 라이엇 개발자 포털에 개인용 앱 **RollQuest**(App ID 930146, 2026-12-26 승인)로 등록된 소수(10명 미만) 체험용이며, 공개 배포 전에는 라이엇의 **Production API 키** 승인이 필요합니다.
- 공식 제품이 아니라 비공식 도구이며, 라이엇 게임즈의 보증을 받지 않습니다.
- 코드 서명 인증서를 사지 않았으므로 윈도우·맥에서 실행할 때 경고 창이 뜰 수 있습니다. (소스에서 직접 실행하거나 Actions 빌드 결과를 쓰는 방법도 있습니다.)
- LCU는 비공식 API라 클라이언트 업데이트에 따라 미션 필드가 바뀌면 표시가 틀릴 수 있습니다. 화면 캡처와 함께 알려 주세요.

## 문제 신고

보안 문제나 원치 않는 동작을 발견하면 이 저장소의 **Issues**에 알려 주세요. (공개 저장소이므로 비밀번호·토큰 같은 민감한 값을 본문에 적지 마세요.)

---

## English summary

`rollquest-helper` is a small Windows/macOS trial helper that reads **your own** League of Legends / Teamfight Tactics missions and battle pass progress from the local League Client API (LCU) on `https://127.0.0.1`.

- **Read-only**: every request to the League Client is `GET` (see `LcuReader.get`, `method="GET"`). No POST/PUT/PATCH/DELETE is ever sent to the client.
- **No password, no account login**: the app never asks for your Riot password. The ephemeral local API port/token is read from the running client and kept in memory only.
- **No external servers**: no telemetry, analytics, ads or cloud sync. Data is stored only under `%APPDATA%\RollQuestHelper\accounts` (Windows) or `~/Library/Application Support/RollQuestHelper/accounts` (macOS) and can be deleted from the app.
- **100% open source**: this repository. Builds are produced by GitHub Actions from the public workflow.
- **No game actions**: it never clicks, queues, buys, chats or draws overlays over the game.
- Optional phone view is a LAN-only local page that stops working the moment it is turned off.
- Trial only: Riot Personal app **RollQuest** (App ID 930146, approved 2026-12-26), fewer than 10 testers. Not endorsed by Riot Games.
