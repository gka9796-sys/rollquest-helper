# -*- coding: utf-8 -*-
"""시험용 가짜 롤 클라이언트(LCU). 실제 클라이언트와 같은 모양의 응답을 HTTPS로 돌려줍니다.
사용: python mock_lcu.py <작업폴더>  → 작업폴더/lockfile 생성, GET만 허용, 다른 메서드는 405 + 기록.
"""
import json, os, ssl, subprocess, sys, time, base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WORK = sys.argv[1]
TOKEN = "mocktoken123"
NOW = int(time.time() * 1000)
H = 3600_000

def mission(i, line, status, start, end, cur, tot, reward, loc=("LOL_WEEKLY",)):
    return {"id": "m%d" % i, "internalName": "MOCK_%d" % i, "title": "", "missionLineText": line,
            "description": "설명 <br> 대전 검색된 게임만 가능", "status": status, "startTime": start, "endTime": end,
            "display": {"attributes": [], "locations": list(loc)}, "seriesName": "Mock_series",
            "objectives": [{"description": line, "progress": {"currentProgress": cur, "lastViewedProgress": cur, "totalCount": tot}, "status": "ELIGIBLE", "type": "EOGDATA"}],
            "rewards": [{"description": reward, "quantity": 1, "rewardType": "REWARD_GROUP", "rewardFulfilled": status == "COMPLETED"}]}

DATA = {
  "/lol-summoner/v1/current-summoner": {"accountId": 1, "puuid": "SECRET-PUUID", "summonerId": 2, "gameName": "테스트계정", "tagLine": "KR1", "summonerLevel": 281, "profileIconId": 5418},
  "/lol-missions/v1/missions": [
      {"id": "old", "title": "나만의 가사 쓰기", "status": "COMPLETED", "startTime": 1638392400000, "endTime": 1756404000000,
       "objectives": [], "rewards": [{"description": "아이콘", "quantity": 1}], "display": {"locations": []}},
      mission(1, "주간: 구조물로 2,500 획득", "PENDING", NOW - 48*H, NOW + 30*H, 1300, 2500, "300 BXP"),
      mission(2, "일일: 첫 승리", "COMPLETED", NOW - 5*H, NOW + 10*H, 1, 1, "400 BXP", ("LOL_DAILY",)),
      mission(3, "다음 주 미션", "PENDING", NOW + 72*H, NOW + 200*H, 0, 5, "토큰"),
      {"id": "nt", "title": "튜토리얼 완료", "status": "COMPLETED", "startTime": 0, "endTime": 0, "objectives": [], "rewards": []},
  ],
  "/lol-missions/v1/series": [{"id": "s1", "name": "Mock_series", "status": "ACTIVE"}],
  "/lol-objectives/v1/objectives/tft": [{"gameType": "tft", "objectivesCategories": [{"categoryName": "롤체 주간", "objectives": [{"missions": [
      mission(10, "롤체 4판 하기", "PENDING", NOW - 24*H, NOW + 20*H, 1, 4, "패스 경험치 500", ("TFT",))]}]}]}],
  "/lol-event-hub/v1/events": [{"eventId": "ev1", "eventInfo": {"eventId": "ev1", "eventName": "시즌 패스", "eventType": "kSeasonPass",
      "isPassPurchased": False, "progressEndDate": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((NOW + 10*24*H)/1000)), "unclaimedRewardCount": 1}},
      {"eventId": "ev_old", "eventInfo": {"eventName": "끝난 이벤트", "progressEndDate": "2025-01-01T00:00:00Z"}}],
  "/lol-event-hub/v1/events/ev1/reward-track/xp": {"currentLevel": 12, "currentLevelXP": 200, "totalLevelXP": 500, "isBonusPhase": False, "iteration": 0},
  "/lol-event-hub/v1/events/ev1/reward-track/items": [
      {"threshold": "12", "state": "Unlocked", "rewardOptions": [{"headerType": "FREE", "state": "Unlocked", "rewardName": "아이콘"}]},
      {"threshold": "13", "state": "Locked", "rewardOptions": [{"headerType": "PREMIUM", "state": "Locked", "rewardName": "유료 스킨"}]},
      {"threshold": "14", "state": "Locked", "rewardOptions": [{"headerType": "FREE", "state": "Locked", "rewardName": "무료 감정표현"}]}],
  "/lol-event-hub/v1/events/ev_old/reward-track/xp": {"currentLevel": 1, "currentLevelXP": 0, "totalLevelXP": 500},
  "/lol-tft-pass/v1/active-passes": [{"currentLevel": 7, "totalPointsEarned": 3400, "info": {"title": "롤체 시즌 패스", "endDate": NOW + 40*24*H},
      "activeMilestone": {"level": 8, "title": "8단계", "pointsNeededForMilestone": 600, "pointsEarnedForMilestone": 200, "rewards": [{"name": "작은 전설이 알"}]}}],
}

class H_(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _auth_ok(self):
        return self.headers.get("Authorization") == "Basic " + base64.b64encode(("riot:" + TOKEN).encode()).decode()
    def do_GET(self):
        if not self._auth_ok():
            self.send_response(401); self.end_headers(); return
        # 시험 중에 바뀌는 값(state.json): 최근 경기 번호, 패스 경험치, 완료된 미션
        st = {}
        try:
            st = json.load(open(os.path.join(WORK, "state.json")))
        except Exception:
            pass
        path = self.path
        body = None
        if path.startswith("/lol-match-history/v1/products/lol/current-summoner/matches"):
            body = {"games": {"games": [{"gameId": int(i), "gameType": "MATCHED_GAME", "gameDuration": 1500} for i in st.get("lol_games", [101, 102, 103])]
                              + [{"gameId": 9, "gameType": "CUSTOM_GAME", "gameDuration": 1500}]}}
        elif path.startswith("/lol-match-history/v1/products/tft/SECRET-PUUID/matches"):
            body = {"games": [{"metadata": {"match_id": "KR_%s" % i}} for i in st.get("tft_games", [1, 2])]}
        elif path == "/lol-event-hub/v1/events/ev1/reward-track/xp" and "xp" in st:
            body = st["xp"]
        elif path == "/lol-missions/v1/missions" and st.get("m1_done"):
            body = json.loads(json.dumps(DATA[path]))
            for m in body:
                if m.get("id") == "m1": m["status"] = "COMPLETED"
        else:
            body = DATA.get(path)
        with open(os.path.join(WORK, "requests.log"), "a") as f: f.write("GET %s\n" % self.path)
        if body is None:
            self.send_response(404); self.end_headers(); return
        b = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _bad(self):
        with open(os.path.join(WORK, "requests.log"), "a") as f: f.write("%s %s\n" % (self.command, self.path))
        self.send_response(405); self.end_headers()
    do_POST = do_PUT = do_PATCH = do_DELETE = _bad

cert, key = os.path.join(WORK, "c.pem"), os.path.join(WORK, "k.pem")
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", cert, "-days", "1", "-subj", "/CN=127.0.0.1"], check=True, capture_output=True)
srv = ThreadingHTTPServer(("127.0.0.1", 0), H_)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(cert, key)
srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
with open(os.path.join(WORK, "lockfile"), "w") as f:
    f.write("LeagueClient:12345:%d:%s:https" % (srv.server_address[1], TOKEN))
print("MOCK_READY", srv.server_address[1], flush=True)
srv.serve_forever()
