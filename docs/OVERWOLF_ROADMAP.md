# Overwolf 공식 Appstore 입점 로드맵

작성일: 2026-12-30 · 상태: **준비 완료, 계정 생성·결제는 보류**

## 왜 Overwolf인가

- 지금은 `롤퀘스트도우미.exe`를 직접 받아야 하고, 무료 코드 서명이 없어 윈도우·맥 보안 경고가 뜹니다.
- OP.GG·Porofessor 같은 롤 보조 앱은 **Overwolf 공개 스토어**로 배포됩니다. 설치·업데이트·신뢰 표시를 플랫폼이 맡습니다.
- Overwolf에는 롤 클라이언트 자격 증명을 주는 공식 런처 이벤트 기능(`lcu_info`)이 있어, **자동 읽기 100%** 를 그대로 유지할 수 있습니다.

## 지금 바로 입점할 수 없는 이유 (2026-12-30 공식 문서 확인)

| # | 조건 | 내용 | 출처 |
|---|---|---|---|
| 1 | **Riot Production API 키** | Overwolf는 라이엇 게임 타이틀 앱을 **Riot 승인 + Production API 키** 없이는 공개하지 않습니다. 아이디어 제출 후 Riot 승인 증빙을 요구합니다. | dev.overwolf.com Guidelines & Requirements · Game compliance → Riot Games |
| 2 | **개발자 계정 개설비 US$20** | 2026-11-01(Monetization Effective Date) 이후 만든 개발자 계정은 **1회 US$20**(세금 별도, 비환불)을 Tebex로 결제해야 아이디어 심사가 시작됩니다. 아이디어·앱이 거절돼도 환불 없음. 첫 수익 지급 때 전액 상환. | Overwolf Developer Terms §2.7 (2026-12-28 개정) |
| 3 | **Overwolf 자체 수익화 필수** | 2026-11-01부터 모든 앱이 **Overwolf 광고** 또는 **Tebex 구독** 중 하나 이상을 넣어야 승인됩니다. 제3자 수익화·비수익화 앱 불가. 광고는 개발자 70% / Overwolf 30%, 구독은 Overwolf 몫 0%(Tebex 5% 수수료 별도). 정산: NET 60, 최소 US$200, Payoneer, USD. | Developer Terms §2.5·§6.2 · Monetization overview |

그 밖에 지금 앱을 제출할 때 걸리는 규격(모두 반영 가능):

- 기본 언어 **영어** 필수 (한국어 등 다른 언어는 선택 옵션으로 제공) → 데스크톱 창 기본 영어 + 한국어 토글 구현
- **전체 데스크톱 창** 필수 (백그라운드 프로세스·오버레이만 있는 앱 불가) → `desktop` 창(최소 920×640) 구현
- 개인용 앱·비공개 앱 불가 → Appstore 공개용
- 자체 업데이트 코드 금지 → OPK 새 버전 업로드로만 업데이트
- ow-native 또는 ow-electron으로만 빌드 → **ow-native**(`manifest.json` + `.opk`) 사용
- Riot 면책 문구 필수, Riot 공식 로고 사용 금지 → 화면 하단에 Overwolf가 지정한 문구 그대로 표시

## GEP(게임 이벤트) vs LCU 직접 읽기

| 원천 | 무엇을 주나 | 미션·패스에 쓰나 |
|---|---|---|
| LoL 게임 이벤트 (Game ID 5426) | 경기 시작, 킬·데스·어시스트, 챔피언 능력, 아나운서 등 **인게임** 이벤트 | ✗ 미션·패스 정보 없음 |
| TFT 게임 이벤트 (Game ID 28164, PBE 28162) | 라운드·전투·경기 시작/종료 이벤트 | ✗ 패스 점수 없음 |
| **LoL 런처 이벤트 (Game ID 10902)** | `game_flow`, `summoner_info`, `champ_select`, `lobby_info`, `end_game`, `lcu_info`, `game_info`, `clash` | **`lcu_info`의 자격 증명(token·port)으로 로컬 LCU REST API를 GET 조회** → 미션·이벤트 패스 XP·TFT 패스 |

- `lcu_info` 는 Overwolf 가 실행 중인 롤 클라이언트의 로컬 API 자격 증명(포트·Basic 토큰)을 주는 기능입니다(GEP 135.0+, 런처 이벤트 샘플 앱 `lol-launcher-sample-app` 참고).
- 로컬 LCU 호출은 Overwolf API `overwolf.web.sendHttpRequest(url, "GET", headers, null, cb)` 로 합니다. 이 API는 **127.0.0.1 로컬 https 요청의 자기 서명 인증서 검증을 건너뛰도록** 만들어져 있습니다(권한 `Web`).
- 읽는 경로는 이 저장소의 도우미와 **동일**합니다. 전부 GET만 사용합니다.
- 참고: Riot은 LCU를 제3자용 공식 API로 지원하지 않습니다. Riot API를 쓰지 않더라도 제품 등록은 필요합니다.

## 이미 만든 것 (작업 폴더 `work/rollquest_overwolf/` — 이 저장소 밖)

- `overwolf_app/manifest.json` — ow-native v1 스키마, 공식 스키마(overwolf-manifest-schema.json) 검증 **36/36 통과**
  - `meta`: name RollQuest · author gka9796-sys · version 0.1.0 · 기본 영어
  - `game_targeting`: 5426(LoL), 28164(TFT) / `game_events`: [10902] / `launch_events`: GameLaunch(10902)
  - `windows`: `background`(컨트롤러) + `desktop`(전체 데스크톱 창 1120×760, 최소 920×640)
  - `permissions`: Web, Hotkeys (핫키 Ctrl+Shift+F9 — 창 보이기/숨기기)
  - 아이콘: `icons/icon_256.png`(11.8KB), `icon_gray_256.png`(8.4KB), `launcher_icon.ico`, `store_icon_200.png` — 퀘몽 마스코트로 생성
- `background.html` / `js/background.js` — 런처 이벤트 구독(`lcu_info`, `game_flow`) → 자격 증명 메모리 보관 → LCU GET 6종 + 이벤트 패스 xp/items → 데스크톱 창으로 전달
- `desktop.html` / `css/desktop.css` / `js/missions.js` / `js/desktop.js` — 롤퀘스트 스타일(미드나이트 네이비·에메랄드·골드) 데스크톱 UI, 영어 기본 + 한국어 토글, 읽기 전용 배지, Riot 면책 문구, FTUE(첫 실행 안내), 예시 데이터 미리보기
- `dist/rollquest-overwolf-0.1.0.opk` — 466KB, 파일 13개, 루트에 `manifest.json`
- 스토어 에셋 초안: 스크린샷 1200×675 JPG 4장(≤100KB), 타일 258×198, 스토어 아이콘 55×55, 히어로 1920×560
- 시험: 정적 검증 27/27 · 동작 시험 37/37 (Playwright 헤드리스 Chromium)

## 다음 단계 (순서대로)

- [ ] **1. 라이엇 Production 신청 (사용자)** — developer.riotgames.com → RollQuest 프로젝트 → Production.
      필요물: 작동하는 앱/사이트 링크, **이용약관·개인정보처리방침 페이지**(이 저장소의 `TERMS.md`·`PRIVACY.md`를 웹 페이지로), 도메인 소유 검증(문자열 업로드). 심사는 주 1회 배치, 최대 약 3주.
      ※ 개인용 키(930146)로는 공개 알파·베타 포함 공개 사용 불가.
- [ ] **2. 소개·약관 웹 페이지** — GitHub Pages 등 무료 호스팅에 앱 소개 + TERMS + PRIVACY 공개.
- [ ] **3. Overwolf 개발자 계정 (사용자)** — https://console.overwolf.com → Continue with Google(로그인 시 계정 생성) → 앱 아이디어 제출(영문) → **US$20 결제**.
- [ ] **4. OPK 업로드 + QA 심사** — `ow opk pack`(또는 ZIP→.opk) → 개발자 콘솔 업로드 → QA 체크리스트 통과.
- [ ] **5. 수익화 옵션 선택** — Overwolf 광고 또는 Tebex 구독(둘 중 하나 필수). 실업급여 수급기간(~2027-02-20) 중 수익 발생 여부는 사용자 판단 필요.

## 공식 출처

- Guidelines & Requirements — https://dev.overwolf.com/ow-native/getting-started/guidelines-and-requirements/
- Become a Developer — https://dev.overwolf.com/ow-native/getting-started/become-a-developer/
- Release Your App (OPK·QA 체크리스트) — https://dev.overwolf.com/ow-native/getting-started/release-your-app/
- The Manifest file — https://dev.overwolf.com/ow-native/reference/manifest/manifest-json/
- League of Legends Launcher Events (`lcu_info`) — https://dev.overwolf.com/ow-native/live-game-data-gep/supported-games/league-of-legends-launcher/
- overwolf.web API (`sendHttpRequest`) — https://dev.overwolf.com/ow-native/reference/web/ow-web/
- Riot Games compliance — https://dev.overwolf.com/ow-native/guides/game-compliance/riot-games
- Overwolf Developer Terms (2026-12-28) — https://legal.overwolf.com/docs/overwolf/developers/developer-terms/
- Monetization overview — https://dev.overwolf.com/ow-native/monetization/overview/
- Prepare Your Assets (스토어 에셋 규격) — https://dev.overwolf.com/ow-native/getting-started/onboarding-resources/prepare-your-assets/
- Riot Developer Portal — https://developer.riotgames.com/docs/portal
