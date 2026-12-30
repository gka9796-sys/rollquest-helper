# rollquest-helper

**롤퀘스트 도우미** — 롤/롤체 클라이언트에서 **내 미션·배틀패스 진행**을 **읽기 전용(로컬 GET)** 으로 읽어 보여 주는 윈도우·맥 체험판 프로그램입니다.

- 사용법: [helper/README_KO.md](helper/README_KO.md)
- 받기: Releases → [`v0.3.0-trial`](../../releases/tag/v0.3.0-trial) (윈도우 · 맥 애플 실리콘)
- 보안·투명성: [SECURITY.md](SECURITY.md)
- 개인정보처리방침: [PRIVACY.md](PRIVACY.md) · 이용약관: [TERMS.md](TERMS.md)
- Overwolf 전환 로드맵: [docs/OVERWOLF_ROADMAP.md](docs/OVERWOLF_ROADMAP.md)

## 안전 약속 한눈에

| 항목 | 내용 |
|---|---|
| 읽기 전용 | 내 PC의 롤 클라이언트 로컬 API(LCU)로 **GET 요청만** 보냅니다. 게임 상태를 바꾸는 요청은 없습니다. |
| 비밀번호 0 | 라이엇 계정 비밀번호를 묻지도, 받지도, 저장하지도 않습니다. 클라이언트의 임시 로컬 토큰은 메모리에서만 씁니다. |
| 외부 서버 0 | 밖으로 나가는 통신·계정 서버·분석·광고·telemetry 없음. 모든 처리는 내 PC 안에서만. |
| 소스 100% 공개 | 이 저장소 그대로. 빌드도 GitHub Actions 무료 러너에서 공개 스크립트로만 만듭니다. |
| 게임 조작 0 | 자동 선택·자동 수락·구매·채팅·오버레이 없음. 내 미션을 보여 주기만 합니다. |
| 내 PC에만 저장 | 계정별 미션·패스 기록은 `%APPDATA%\RollQuestHelper\accounts` (윈도우) / `~/Library/Application Support/RollQuestHelper/accounts` (맥). 화면에서 바로 지울 수 있습니다. |

직접 확인하는 방법(코드 grep·시험 실행·네트워크 확인)은 [SECURITY.md](SECURITY.md)에 적어 두었습니다.

## 빌드·검증 방법 (누구나 0원으로)

```bash
# 1) 시험 — 실제 롤 클라이언트 없이 가짜 LCU 서버로 돈다 (약 3초, openssl 필요)
cd helper && python tests/test_units.py && python tests/test_e2e.py

# 2) 직접 빌드 (윈도우·맥, 표준 라이브러리 + PyInstaller만 사용 — 유료 도구·코드 서명 없음)
cd helper
python -m pip install pyinstaller==6.11.1
python -m PyInstaller --noconfirm --clean --onefile --console --name RollQuestHelper \
  --add-data "web:web" rollquest_helper.py
```

- 공식 빌드는 GitHub **Actions → `helper-build`** (윈도우·맥 무료 러너)에서 자동으로 만들어집니다.
- 클라이언트 없이 화면만 보려면: `python helper/rollquest_helper.py --demo --no-browser`.

## 지금 상태 (체험판)

- 라이엇 개발자 포털 **개인용 앱 RollQuest — App ID 930146** (2026-12-26 승인).
- 개인용 키는 **초대받은 소수(10명 미만) 체험용**만 허용됩니다. 공개 배포·앱스토어 등록·일반 홍보는 라이엇 **Production API 키** 승인 전까지 하지 않습니다.
- 비상업·무수익·읽기 전용(GET) 동작만 넣습니다. 광고·결제·유료 기능 없음.
- 수정 이력은 [PROGRESS.md](PROGRESS.md).

## Overwolf 전환 로드맵 (요약)

사용자 PC에 `.exe`를 직접 받는 부담(코드 서명 없음 경고)을 없애기 위해, **Overwolf 공식 Appstore 입점**을 목표로 합니다.
다만 아래 3가지가 걸려 있어 **지금은 계정을 만들지 않고** 준비물만 마쳤습니다.

1. **Riot Production API 키** — Overwolf는 라이엇 게임 앱을 Riot 승인 + Production 키 없이는 공개할 수 없습니다. 웹사이트(이용약관·개인정보처리방침 페이지 포함)와 도메인 검증이 필요합니다.
2. **Overwolf 개발자 계정 개설비 US$20** (1회, 비환불, 첫 정산 때 상환) — 결제가 필요해 보류 중.
3. **Overwolf 자체 수익화 필수** — 2026-11-01부터 모든 앱이 Overwolf 광고 또는 Tebex 구독 중 하나를 넣어야 심사를 통과합니다.

자세한 조건, GEP(게임 이벤트)와 LCU 직접 읽기의 차이, 이미 만들어 둔 `manifest.json`·`.opk` 스캐폴드 설명은 [docs/OVERWOLF_ROADMAP.md](docs/OVERWOLF_ROADMAP.md)에 있습니다.

## English summary

`rollquest-helper` is a small Windows/macOS trial helper that reads **your own** League of Legends / Teamfight Tactics missions and battle pass progress from the local League Client API (`https://127.0.0.1`) — **GET only, no password, no external servers, 100% open source, no game actions**. See [SECURITY.md](SECURITY.md), [PRIVACY.md](PRIVACY.md) and [TERMS.md](TERMS.md). Trial only: Riot Personal app RollQuest (App ID 930146). Roadmap to the Overwolf Appstore: [docs/OVERWOLF_ROADMAP.md](docs/OVERWOLF_ROADMAP.md).

---

RollQuest isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
