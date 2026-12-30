# -*- coding: utf-8 -*-
"""가짜 LCU를 띄우고 도우미 전체 흐름을 시험합니다. 실행: python tests/test_e2e.py"""
import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error, socket

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(HERE), "rollquest_helper.py")
# 빌드된 실행 파일을 시험할 때: ROLLQUEST_APP_CMD=dist/RollQuestHelper.exe
CMD = [os.environ["ROLLQUEST_APP_CMD"]] if os.environ.get("ROLLQUEST_APP_CMD") else [sys.executable, "-I", APP]
results = []
def check(name, cond, extra=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (" — " + str(extra) if extra and not cond else ""))

work = tempfile.mkdtemp(prefix="rq_mock_")
data = tempfile.mkdtemp(prefix="rq_data_")
mock = subprocess.Popen([sys.executable, "-I", os.path.join(HERE, "mock_lcu.py"), work], stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
line = mock.stdout.readline(); check("가짜 클라이언트 시작", line.startswith("MOCK_READY"), line)
env = dict(os.environ, ROLLQUEST_LOCKFILE=os.path.join(work, "lockfile"), ROLLQUEST_DATA_DIR=data)

# 1) 한 번 읽기 (--once)
r = subprocess.run(CMD + ["--once"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
check("--once 읽기 성공", r.returncode == 0 and "테스트계정#KR1" in r.stdout, r.stdout + r.stderr)
files = sorted(f for f in os.listdir(os.path.join(data, "accounts")) if f.endswith(".json"))
check("계정 파일 1개 저장", len(files) == 1, files)
snap = json.load(open(os.path.join(data, "accounts", files[0]), encoding="utf-8"))
titles = [m["title"] for m in snap["missions"]]
check("지금 기간 미션만 남김 (주간·일일·롤체)", sorted(titles) == sorted(["주간: 구조물로 2,500 획득", "일일: 첫 승리", "롤체 4판 하기"]), titles)
check("끝난·시작 전·마감없는 완료 미션 제외", "나만의 가사 쓰기" not in titles and "다음 주 미션" not in titles and "튜토리얼 완료" not in titles)
check("미완료가 먼저, 마감 빠른 순", snap["missions"][0]["title"] == "롤체 4판 하기", titles)
check("진행률 읽음", any(o["current"] == 1300 and o["total"] == 2500 for m in snap["missions"] for o in m["objectives"]))
check("롤체 패스 읽음", snap["tft_passes"] and snap["tft_passes"][0]["level"] == 7)
ev = snap.get("lol_events") or []
check("롤 패스: 끝난 이벤트 제외, 진행 중 1개", len(ev) == 1 and ev[0]["name"] == "시즌 패스", ev)
check("롤 패스: 다음 레벨까지 300 XP", ev and ev[0]["xp_to_level"] == 300, ev)
check("롤 패스: 무료 다음 보상(14단계)까지 800 XP", ev and ev[0]["next_reward"]["level"] == 14 and ev[0]["xp_to_reward"] == 800, ev)
check("롤체 패스: 다음 단계까지 400점", snap["tft_passes"][0]["points_to_next"] == 400 and snap["tft_passes"][0]["next_reward"] == "작은 전설이 알", snap["tft_passes"])
check("남은 미션 보상 경험치 합계 (롤 300, 롤체 500)", snap["mission_xp_open"] == {"LoL": 300, "TFT": 500}, snap["mission_xp_open"])
raw_text = open(os.path.join(data, "accounts", files[0]), encoding="utf-8").read()
check("토큰 저장 안 함", "mocktoken123" not in raw_text)
check("puuid·accountId 저장 안 함", "SECRET-PUUID" not in raw_text and "accountId" not in raw_text)
check("설명의 HTML 태그 제거", all("<" not in m["detail"] for m in snap["missions"]))
check("첫 읽기: 기록 없음 → 기본값 45.5", snap["per_game"]["LoL"] == {"value": 45.5, "games": 0, "basis": "default"}, snap["per_game"])
check("첫 읽기: 롤체 기본값 없음(입력 요청)", snap["per_game"]["TFT"]["basis"] == "default" and snap["per_game"]["TFT"]["value"] is None, snap["per_game"])
def write_state(st): json.dump(st, open(os.path.join(work, "state.json"), "w"))
def reread():
    rr = subprocess.run(CMD + ["--once"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return json.load(open(os.path.join(data, "accounts", files[0]), encoding="utf-8")), rr
# 2판 더 함 + 미션1(300 BXP) 완료, 경험치 +560 → 미션 300 빼면 판당 130
write_state({"lol_games": [105, 104, 101, 102, 103], "xp": {"currentLevel": 13, "currentLevelXP": 260, "totalLevelXP": 500}, "m1_done": True})
snap2, _ = reread()
check("2판 기록: 아직 3판 미만 → 기본값 유지", snap2["per_game"]["LoL"]["basis"] == "default" and snap2["per_game"]["LoL"]["games"] == 2, snap2["per_game"])
# 2판 더, 경험치 +300 → 총 4판 560 → 판당 140
write_state({"lol_games": [107, 106, 105, 104, 101, 102, 103], "xp": {"currentLevel": 14, "currentLevelXP": 60, "totalLevelXP": 500}, "m1_done": True})
snap3, _ = reread()
check("4판 기록: 내 최근 4판 평균 140 XP 사용", snap3["per_game"]["LoL"] == {"value": 140, "games": 4, "basis": "recent"}, snap3["per_game"])
hist = open(os.path.join(data, "accounts", files[0].replace(".json", ".history")), encoding="utf-8").read()
check("판 기록에도 puuid·토큰 없음", "SECRET-PUUID" not in hist and "mocktoken123" not in hist)
check("사용자 정의 게임은 판 수에서 제외", '"9"' not in hist)
log = open(os.path.join(work, "requests.log")).read().split("\n")
check("클라이언트에 GET만 보냄", all(l.startswith("GET ") for l in log if l), log)

# 2) 화면 서버
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
port = free_port()
srv = subprocess.Popen(CMD + ["--no-browser", "--port", str(port)], env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
srv.stdout.readline()
base = "http://127.0.0.1:%d" % port
def req(path, method="GET", headers=None, host=None):
    rq = urllib.request.Request((host or base) + path, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(rq, timeout=30) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
s, body = req("/"); check("화면 열림", s == 200 and "롤퀘스트 체험판 도우미" in body)
s, body = req("/qrcode.js"); check("QR 스크립트 제공", s == 200 and "qrcode" in body)
s, body = req("/api/accounts"); check("계정 목록 API", s == 200 and json.loads(body)["accounts"][0]["account"]["gameName"] == "테스트계정")
s, body = req("/api/refresh", "POST"); check("헤더 없는 POST 거부", s == 403)
s, body = req("/api/refresh", "POST", {"X-RollQuest": "1", "Origin": "https://evil.example"}); check("다른 사이트 출처 POST 거부", s == 403)
s, body = req("/api/refresh", "POST", {"X-RollQuest": "1"}); check("화면에서 읽기 버튼 동작", s == 200 and json.loads(body)["ok"], body)

# 3) 휴대폰 보기: 다른 기기 흉내 (이 PC의 내부 IP로 접속)
ip = None
try:
    sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); sk.connect(("10.255.255.255", 1)); ip = sk.getsockname()[0]; sk.close()
except OSError: pass
if ip and not ip.startswith("127."):
    try:
        s, _ = req("/api/accounts", host="http://%s:%d" % (ip, port))
    except Exception:
        s = "닫힘"
    check("휴대폰 보기 꺼짐 → 다른 기기에서 접속 불가", s in (403, "닫힘"), s)
    s, body = req("/api/phone?on=1", "POST", {"X-RollQuest": "1"}); purl = json.loads(body)["phone_url"]
    k = purl.split("k=")[1]; lan = purl.split("/?")[0]
    check("휴대폰 보기는 켤 때만 별도 창구", lan != "http://%s:%d" % (ip, port), purl)
    s, _ = req("/api/accounts?k=wrong", host=lan); check("틀린 접속 키 거부", s == 403)
    s, body = req("/api/accounts?k=" + k, host=lan); check("맞는 접속 키 → 보기 가능", s == 200 and json.loads(body)["viewer"] == "phone")
    s, _ = req("/api/refresh?k=" + k, "POST", {"X-RollQuest": "1"}, host=lan); check("휴대폰에서 읽기·조작 불가", s == 403)
    req("/api/phone?on=0", "POST", {"X-RollQuest": "1"}); time.sleep(1)
    try:
        s, _ = req("/api/accounts?k=" + k, host=lan)
    except Exception:
        s = "닫힘"
    check("휴대폰 보기 끄면 즉시 차단", s in (403, "닫힘"), s)
else:
    print("SKIP 휴대폰 보기 시험 (내부 IP 없음)")

# 4) 클라이언트 꺼짐
mock.terminate(); mock.wait()
os.remove(os.path.join(work, "lockfile"))
r = subprocess.run(CMD + ["--once"], env=dict(env, ROLLQUEST_LOCKFILE=os.path.join(work, "none")), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
check("클라이언트 꺼짐 안내", r.returncode == 2 and "CLIENT_NOT_FOUND" in r.stdout, r.stdout + r.stderr)
s, body = req("/api/refresh", "POST", {"X-RollQuest": "1"})
check("화면에서도 꺼짐 안내 (멈추지 않음)", s == 200 and not json.loads(body)["ok"], body)
srv.terminate(); srv.wait()

# 5) 데모 모드
d2 = tempfile.mkdtemp(prefix="rq_demo_")
p = subprocess.Popen(CMD + ["--demo", "--no-browser", "--port", str(free_port())], env=dict(os.environ, ROLLQUEST_DATA_DIR=d2), stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
p.stdout.readline(); time.sleep(0.5)
demo_files = os.listdir(os.path.join(d2, "demo", "accounts")) if os.path.isdir(os.path.join(d2, "demo", "accounts")) else []
check("데모 모드 (계정 2개 예시)", len(demo_files) == 2, demo_files)
p.terminate(); p.wait()

ok = sum(1 for _, c in results if c)
print("\n결과: %d/%d 통과" % (ok, len(results)))
sys.exit(0 if ok == len(results) else 1)
