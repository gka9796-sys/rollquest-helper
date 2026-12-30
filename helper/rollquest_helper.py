# -*- coding: utf-8 -*-
"""롤퀘스트 체험판 도우미 (RollQuest Helper) — 윈도우·맥 공용.

내 PC에서 롤(LoL)/롤체(TFT) 클라이언트가 켜져 있을 때, 로컬 League Client API(LCU)에
읽기 전용 GET 요청만 보내 '내 미션·진행률·보상·남은 시간'을 읽고 브라우저 화면에 보여 줍니다.

지키는 원칙
- 읽기 전용: GET 요청만 보냅니다. 클라이언트 조작·자동 플레이·게임 내 오버레이 없음.
- 비밀 정보 저장 안 함: lockfile 비밀번호(LCU 토큰)는 메모리에서만 쓰고 파일에 남기지 않습니다.
  puuid·accountId·summonerId 같은 계정 식별값도 저장하지 않습니다.
- 내 PC에만 저장: 계정별 미션 스냅샷은 내 PC의 사용자 폴더에만 저장합니다.
- 휴대폰으로 보기(선택): 켜면 같은 와이파이 안에서만, 무작위 접속 키가 있는 주소로 '보기 전용' 화면을 엽니다.

표준 라이브러리만 사용합니다(설치할 추가 패키지 없음). Python 3.9+.
"""
import base64
import datetime as _dt
import html
import json
import os
import re
import secrets
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_NAME = "RollQuestHelper"
APP_TITLE = "롤퀘스트 체험판 도우미"
VERSION = "0.3.0"
DEFAULT_PORT = 47823
KST = _dt.timezone(_dt.timedelta(hours=9))

# 읽는 LCU 주소 (모두 GET). 바꾸면 라이엇 개인용 등록 신청서의 엔드포인트 목록도 같이 바꿔야 합니다.
LCU_ENDPOINTS = {
    "summoner": "/lol-summoner/v1/current-summoner",
    "missions": "/lol-missions/v1/missions",
    "series": "/lol-missions/v1/series",
    "tft_objectives": "/lol-objectives/v1/objectives/tft",
    "tft_passes": "/lol-tft-pass/v1/active-passes",
    "events": "/lol-event-hub/v1/events",
}
# 이벤트(롤 패스)별로 추가로 읽는 주소 (eventId 자리에 이벤트 ID). 2026-12 클라이언트(26.20) 스키마 기준.
EVENT_ENDPOINTS = {
    "xp": "/lol-event-hub/v1/events/{id}/reward-track/xp",
    "items": "/lol-event-hub/v1/events/{id}/reward-track/items",
}
MAX_EVENTS = 4
# 판 수 세기용: 내 최근 경기의 '경기 번호'만 읽습니다(내용 분석·저장 안 함). 판당 경험치를 내 기록으로 계산하는 데 씁니다.
MATCH_ENDPOINTS = {
    "LoL": "/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=19",
    "TFT": "/lol-match-history/v1/products/tft/{puuid}/matches?begin=0&count=20",
}
DEFAULT_PER_GAME = {"LoL": 45.5, "TFT": None}  # 내 기록이 모이기 전 기본값: 분당 1.3점 × 35분 (롤퀘스트 BXP 계산기와 같은 값 · 롤체는 사용자가 입력)
MIN_GAMES_FOR_AVG = 3


# ---------------------------------------------------------------------------
# 경로
# ---------------------------------------------------------------------------
def resource_dir():
    """web/ 폴더 위치 (PyInstaller로 묶였을 때는 임시 해제 폴더)."""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "web")


def data_dir():
    override = os.environ.get("ROLLQUEST_DATA_DIR")
    if override:
        d = override
    elif sys.platform.startswith("win"):
        d = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP_NAME)
    elif sys.platform == "darwin":
        d = os.path.expanduser("~/Library/Application Support/" + APP_NAME)
    else:
        d = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), APP_NAME)
    os.makedirs(os.path.join(d, "accounts"), exist_ok=True)
    return d


# ---------------------------------------------------------------------------
# 1) 롤 클라이언트 찾기 (포트·토큰)
# ---------------------------------------------------------------------------
class ClientNotFound(Exception):
    pass


def _parse_lockfile_text(text):
    # 형식: 이름:PID:포트:비밀번호:프로토콜
    parts = text.strip().split(":")
    if len(parts) < 5:
        raise ValueError("lockfile 형식이 다릅니다")
    return {"port": int(parts[2]), "token": parts[3], "protocol": parts[4] or "https"}


def _parse_cmdline_args(cmdline):
    port = re.search(r"--app-port=\"?(\d+)", cmdline)
    token = re.search(r"--remoting-auth-token=\"?([\w\-]+)", cmdline)
    if port and token:
        return {"port": int(port.group(1)), "token": token.group(1), "protocol": "https"}
    return None


def _install_dir_from_cmdline(cmdline):
    m = re.search(r"--install-directory=\"?([^\"]+?)\"?(?:\s--|\"|$)", cmdline)
    return m.group(1).strip() if m else None


def _process_cmdlines():
    """LeagueClientUx 프로세스의 실행 인자를 읽습니다 (읽기만 함)."""
    lines = []
    try:
        if sys.platform.startswith("win"):
            ps = ("Get-CimInstance Win32_Process -Filter \"name='LeagueClientUx.exe'\" | "
                  "Select-Object -ExpandProperty CommandLine")
            flags = 0x08000000  # CREATE_NO_WINDOW
            out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                                 capture_output=True, text=True, timeout=12, creationflags=flags)
            lines = [l for l in out.stdout.splitlines() if "LeagueClientUx" in l or "--app-port" in l]
        else:
            out = subprocess.run(["ps", "-A", "-o", "args="], capture_output=True, text=True, timeout=8)
            lines = [l for l in out.stdout.splitlines() if "LeagueClientUx" in l and "--app-port" in l]
    except Exception:
        pass
    return lines


def _candidate_lockfiles(extra_dirs=()):
    c = []
    env = os.environ.get("ROLLQUEST_LOCKFILE")
    if env:
        c.append(env)
    for d in extra_dirs:
        if d:
            c.append(os.path.join(d, "lockfile"))
    if sys.platform.startswith("win"):
        for drive in ("C", "D", "E", "F"):
            c.append(drive + r":\Riot Games\League of Legends\lockfile")
            c.append(drive + r":\Program Files\Riot Games\League of Legends\lockfile")
        # 라이엇 설치 정보 파일에서 설치 경로 읽기
        yaml_path = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), "Riot Games", "Metadata",
                                 "league_of_legends.live", "league_of_legends.live.product_settings.yaml")
        try:
            with open(yaml_path, encoding="utf-8", errors="ignore") as f:
                m = re.search(r"product_install_full_path:\s*\"?([^\"\r\n]+)", f.read())
                if m:
                    c.append(os.path.join(m.group(1).strip(), "lockfile"))
        except OSError:
            pass
    elif sys.platform == "darwin":
        c.append("/Applications/League of Legends.app/Contents/LoL/lockfile")
        c.append(os.path.expanduser("~/Applications/League of Legends.app/Contents/LoL/lockfile"))
    return c


def find_client():
    """{'port','token','protocol'} 반환. 못 찾으면 ClientNotFound."""
    env = os.environ.get("ROLLQUEST_LOCKFILE")
    if env and os.path.isfile(env):
        with open(env, encoding="utf-8") as f:
            return _parse_lockfile_text(f.read())
    install_dirs = []
    for line in _process_cmdlines():
        info = _parse_cmdline_args(line)
        if info:
            return info
        install_dirs.append(_install_dir_from_cmdline(line))
    for path in _candidate_lockfiles(install_dirs):
        try:
            if os.path.isfile(path):
                with open(path, encoding="utf-8") as f:
                    return _parse_lockfile_text(f.read())
        except (OSError, ValueError):
            continue
    raise ClientNotFound("롤 클라이언트를 찾지 못했습니다. 롤/롤체 클라이언트에 로그인한 뒤 다시 눌러 주세요.")


# ---------------------------------------------------------------------------
# 2) LCU 읽기 (GET만)
# ---------------------------------------------------------------------------
class LcuReader:
    def __init__(self, info, timeout=15):
        self.base = "%s://127.0.0.1:%d" % (info.get("protocol", "https"), info["port"])
        self._auth = "Basic " + base64.b64encode(("riot:" + info["token"]).encode()).decode()
        # LCU는 자체 서명 인증서를 쓰므로 인증서 확인을 끕니다. 대상은 127.0.0.1(내 PC)뿐입니다.
        self._ctx = ssl.create_default_context()
        self._ctx.check_hostname = False
        self._ctx.verify_mode = ssl.CERT_NONE
        self.timeout = timeout

    def get(self, path):
        req = urllib.request.Request(self.base + path, method="GET",
                                     headers={"Authorization": self._auth, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, context=self._ctx, timeout=self.timeout) as r:
                body = r.read()
                return r.status, (json.loads(body.decode("utf-8", "replace")) if body else None)
        except urllib.error.HTTPError as e:
            return e.code, None
        except (urllib.error.URLError, OSError, ValueError) as e:
            return "ERR", str(e)[:200]


def read_snapshot_raw(reader):
    raw, status = {}, {}
    for key, path in LCU_ENDPOINTS.items():
        s, data = reader.get(path)
        status[key] = s
        if s == 200:
            raw[key] = data
        elif key == "summoner" and s == "ERR":
            raise ClientNotFound("롤 클라이언트에 연결하지 못했습니다: %s" % data)
    # 최근 경기 번호만 (판 수 세기용). puuid 는 이 요청에만 쓰고 저장하지 않습니다.
    puuid = (raw.get("summoner") or {}).get("puuid")
    ids = {}
    s2, d2 = reader.get(MATCH_ENDPOINTS["LoL"])
    status["matches_lol"] = s2
    if s2 == 200 and isinstance(d2, dict):
        games = ((d2.get("games") or {}).get("games")) or []
        ids["LoL"] = [str(g.get("gameId")) for g in games if isinstance(g, dict) and g.get("gameId")
                      and g.get("gameType") != "CUSTOM_GAME" and (g.get("gameDuration") or 0) >= 420]
    if puuid and re.match(r"^[\w\-]+$", str(puuid)):
        s2, d2 = reader.get(MATCH_ENDPOINTS["TFT"].replace("{puuid}", str(puuid)))
        status["matches_tft"] = s2
        if s2 == 200 and isinstance(d2, dict):
            ids["TFT"] = [str((g.get("metadata") or {}).get("match_id")) for g in (d2.get("games") or [])
                          if isinstance(g, dict) and (g.get("metadata") or {}).get("match_id")]
    raw["recent_game_ids"] = ids

    # 롤 이벤트 패스: 이벤트마다 경험치·보상 단계 읽기
    ev_out = []
    for ev in (raw.get("events") or [])[:MAX_EVENTS]:
        eid = (ev or {}).get("eventId") or ((ev or {}).get("eventInfo") or {}).get("eventId")
        if not eid or not re.match(r"^[\w\-:.]+$", str(eid)):
            continue
        one = {"eventId": eid, "eventInfo": (ev or {}).get("eventInfo") or {}}
        for key, tpl in EVENT_ENDPOINTS.items():
            s2, d2 = reader.get(tpl.replace("{id}", urllib.parse.quote(str(eid), safe="")))
            status["event_%s" % key] = s2
            if s2 == 200:
                one[key] = d2
        ev_out.append(one)
    raw["events"] = ev_out
    raw["_status"] = status
    return raw


# ---------------------------------------------------------------------------
# 3) 화면에 쓸 형태로 정리 (필요한 필드만)
# ---------------------------------------------------------------------------
_TAG = re.compile(r"<[^>]+>")


def clean_text(s, limit=300):
    if not isinstance(s, str):
        return ""
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = html.unescape(_TAG.sub("", s))
    s = re.sub(r"\s+", " ", s).strip().strip("'\"")
    return s[:limit]


def _ms(v):
    try:
        v = int(v)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def normalize_mission(m, game, group=""):
    if not isinstance(m, dict):
        return None
    objectives = []
    for o in m.get("objectives") or []:
        if not isinstance(o, dict):
            continue
        p = o.get("progress") if isinstance(o.get("progress"), dict) else {}
        cur, tot = p.get("currentProgress"), p.get("totalCount")
        objectives.append({
            "text": clean_text(o.get("description"), 160),
            "current": cur if isinstance(cur, (int, float)) else None,
            "total": tot if isinstance(tot, (int, float)) else None,
        })
    rewards = []
    for r in m.get("rewards") or []:
        if isinstance(r, dict):
            d = clean_text(r.get("description"), 80)
            if d:
                q = r.get("quantity")
                rewards.append(d if not q or q == 1 or str(q) in d else "%s ×%s" % (d, q))
    title = clean_text(m.get("missionLineText"), 120) or clean_text(m.get("title"), 120)
    status = str(m.get("status") or "").upper()
    loc = (m.get("display") or {}).get("locations") if isinstance(m.get("display"), dict) else []
    return {
        "id": str(m.get("id") or m.get("internalName") or title),
        "game": game,
        "group": group or clean_text(m.get("seriesName"), 60),
        "title": title or "(제목 없음)",
        "detail": clean_text(m.get("description"), 300),
        "status": status,
        "done": status == "COMPLETED",
        "start": _ms(m.get("startTime")),
        "end": _ms(m.get("endTime")),
        "objectives": objectives,
        "rewards": rewards[:6],
        "shown_in_client": bool(loc),
    }


_XP_RE = re.compile(r"([\d,]+)\s*(?:BXP|XP|경험치|점)|(?:BXP|XP|경험치|점수)\s*\+?\s*([\d,]+)", re.I)


def reward_xp(rewards):
    """보상 글에서 패스 경험치 숫자만 뽑습니다 (예: '300 BXP', '패스 경험치 500'). 못 찾으면 0."""
    total = 0
    for r in rewards or []:
        m = _XP_RE.search(r or "")
        if m:
            total += int((m.group(1) or m.group(2)).replace(",", ""))
    return total


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def normalize_event(e, now_ms):
    info = e.get("eventInfo") or {}
    xp = e.get("xp") if isinstance(e.get("xp"), dict) else {}
    cur_lv, cur_xp, lv_xp = _int(xp.get("currentLevel")), _int(xp.get("currentLevelXP")), _int(xp.get("totalLevelXP"))
    purchased = bool(info.get("isPassPurchased"))
    items = e.get("items") if isinstance(e.get("items"), list) else []
    next_reward = None
    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            continue
        opts = [o for o in (it.get("rewardOptions") or []) if isinstance(o, dict)]
        mine = [o for o in opts if purchased or str(o.get("headerType", "")).upper() != "PREMIUM"]
        if not mine:
            continue
        locked = [o for o in mine if str(o.get("state", it.get("state", ""))) == "Locked"]
        if not locked:
            continue
        lv = _int(it.get("threshold"))
        next_reward = {
            "name": clean_text(locked[0].get("rewardName"), 60) or clean_text(locked[0].get("rewardDescription"), 60) or "다음 보상",
            "level": lv,
            "step": idx + 1,
            "premium": str(locked[0].get("headerType", "")).upper() == "PREMIUM",
        }
        break
    xp_to_level = (lv_xp - cur_xp) if (lv_xp and cur_xp is not None) else None
    xp_to_reward = None
    if next_reward and next_reward["level"] and cur_lv is not None and lv_xp and xp_to_level is not None:
        xp_to_reward = max(0, (next_reward["level"] - cur_lv - 1)) * lv_xp + xp_to_level
    end = None
    for k in ("progressEndDate", "endDate"):
        try:
            if info.get(k):
                end = int(_dt.datetime.fromisoformat(str(info[k]).replace("Z", "+00:00")).timestamp() * 1000)
                break
        except ValueError:
            continue
    return {
        "name": clean_text(info.get("eventName"), 60) or clean_text(info.get("localizedShortName"), 60) or "롤 이벤트 패스",
        "type": clean_text(info.get("eventType"), 40),
        "level": cur_lv, "level_xp_have": cur_xp, "level_xp_total": lv_xp,
        "xp_to_level": xp_to_level, "xp_to_reward": xp_to_reward,
        "next_reward": next_reward, "purchased": purchased,
        "unclaimed": _int(info.get("unclaimedRewardCount")) or 0,
        "end": end,
        "has_track": bool(xp),
    }


def is_current(m, now_ms):
    """지금 기간 중인 미션만 (끝난 미션·아직 시작 안 한 미션 제외)."""
    if m["end"] and m["end"] < now_ms:
        return False
    if m["start"] and m["start"] > now_ms + 60_000:
        return False
    # 마감 없는 옛 완료 미션(튜토리얼 등)은 숨깁니다
    if m["done"] and not m["end"]:
        return False
    return True


def normalize_snapshot(raw, now_ms=None):
    now_ms = now_ms or int(time.time() * 1000)
    s = raw.get("summoner") or {}
    account = {
        "gameName": s.get("gameName") or s.get("displayName") or "알 수 없는 계정",
        "tagLine": s.get("tagLine") or "",
        "level": s.get("summonerLevel"),
        "iconId": s.get("profileIconId"),
    }
    missions = []
    for m in raw.get("missions") or []:
        n = normalize_mission(m, "LoL")
        if n:
            missions.append(n)
    # TFT 미션 (목표 그룹 안에 들어 있음)
    groups = raw.get("tft_objectives")
    groups = groups if isinstance(groups, list) else ([groups] if isinstance(groups, dict) else [])
    seen = {m["id"] for m in missions}
    for g in groups:
        for c in (g or {}).get("objectivesCategories") or []:
            cname = clean_text((c or {}).get("categoryName"), 60)
            for o in (c or {}).get("objectives") or []:
                for m in (o or {}).get("missions") or []:
                    n = normalize_mission(m, "TFT", cname)
                    if n and n["id"] not in seen:
                        seen.add(n["id"])
                        missions.append(n)
    current = [m for m in missions if is_current(m, now_ms)]
    current.sort(key=lambda m: (m["done"], m["end"] or 9e15, m["game"], m["title"]))
    passes = []
    tp = raw.get("tft_passes")
    for p in (tp if isinstance(tp, list) else ([tp] if isinstance(tp, dict) else [])):
        if not isinstance(p, dict):
            continue
        info = p.get("info") if isinstance(p.get("info"), dict) else {}
        am = p.get("activeMilestone") if isinstance(p.get("activeMilestone"), dict) else {}
        passes.append({
            "title": clean_text(info.get("title"), 80) or "롤체 패스",
            "level": p.get("currentLevel"),
            "points": p.get("totalPointsEarned"),
            "next_need": am.get("pointsNeededForMilestone"),
            "next_have": am.get("pointsEarnedForMilestone"),
            "end": _ms(info.get("endDate")),
            "points_to_next": (max(0, (am.get("pointsNeededForMilestone") or 0) - (am.get("pointsEarnedForMilestone") or 0))
                               if am.get("pointsNeededForMilestone") else None),
            "next_reward": clean_text(((am.get("rewards") or [{}])[0] or {}).get("name"), 60)
                           or clean_text(am.get("title"), 60) or None,
            "next_level": am.get("level"),
        })
    events = []
    for e in raw.get("events") or []:
        if isinstance(e, dict):
            n = normalize_event(e, now_ms)
            if n["has_track"] and (not n["end"] or n["end"] > now_ms):
                events.append(n)
    open_m = [m for m in current if not m["done"]]
    return {
        "app_version": VERSION,
        "fetched_at": now_ms,
        "account": account,
        "missions": current,
        "tft_passes": passes,
        "lol_events": events,
        "mission_xp_open": {"LoL": sum(reward_xp(m["rewards"]) for m in open_m if m["game"] == "LoL"),
                            "TFT": sum(reward_xp(m["rewards"]) for m in open_m if m["game"] == "TFT")},
        "counts": {
            "all_from_client": len(missions),
            "current": len(current),
            "open": sum(1 for m in current if not m["done"]),
        },
        "read_status": {k: v for k, v in (raw.get("_status") or {}).items()},
    }


# ---------------------------------------------------------------------------
# 4) 내 PC 저장 (계정별)
# ---------------------------------------------------------------------------
def _account_key(acc):
    name = "%s#%s" % (acc.get("gameName", ""), acc.get("tagLine", ""))
    return re.sub(r"[^\w#\-가-힣]", "_", name)[:80] or "account"


def save_snapshot(snap):
    path = os.path.join(data_dir(), "accounts", _account_key(snap["account"]) + ".json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False)
    os.replace(tmp, path)
    return path


def load_snapshots():
    out = []
    folder = os.path.join(data_dir(), "accounts")
    for name in sorted(os.listdir(folder)):
        if name.endswith(".json"):
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    snap = json.load(f)
                snap["key"] = name[:-5]
                out.append(snap)
            except (OSError, ValueError):
                continue
    out.sort(key=lambda s: -(s.get("fetched_at") or 0))
    return out


def delete_snapshot(key):
    key = re.sub(r"[\\/]", "_", key)
    path = os.path.join(data_dir(), "accounts", key + ".json")
    hist = os.path.join(data_dir(), "accounts", key + ".history")
    if os.path.isfile(hist):
        os.remove(hist)
    if os.path.isfile(path):
        os.remove(path)
        return True
    return False


def _history_path(snap):
    return os.path.join(data_dir(), "accounts", _account_key(snap["account"]) + ".history")


def _pass_totals(snap):
    """패스별 누적 진행값: 롤 = (레벨-1)×레벨당XP + 이번 레벨 XP, 롤체 = 누적 점수."""
    out = {}
    ev = next((e for e in snap.get("lol_events") or [] if e.get("level") is not None and e.get("level_xp_total")), None)
    if ev:
        out["LoL"] = {"key": ev["name"], "total": (ev["level"] - 1) * ev["level_xp_total"] + (ev["level_xp_have"] or 0)}
    tp = next((p for p in snap.get("tft_passes") or [] if p.get("points") is not None), None)
    if tp:
        out["TFT"] = {"key": tp["title"], "total": tp["points"]}
    return out


def update_history(snap, recent_ids):
    """두 번 읽은 사이에 끝난 판 수와 늘어난 패스 경험치로 '내 판당 평균'을 계산합니다.
    그 사이에 완료한 미션 보상 경험치는 빼서 계산합니다. 기록은 이 PC에만 저장합니다."""
    path = _history_path(snap)
    try:
        with open(path, encoding="utf-8") as f:
            h = json.load(f)
    except (OSError, ValueError):
        h = {}
    h.setdefault("seen", {}); h.setdefault("samples", {}); h.setdefault("last", {})
    totals = _pass_totals(snap)
    done_now = {g: sorted(m["id"] for m in snap["missions"] if m["done"] and m["game"] == g) for g in ("LoL", "TFT")}
    per_game = {}
    for g in ("LoL", "TFT"):
        ids = recent_ids.get(g)
        seen = h["seen"].get(g)
        last = h["last"].get(g)
        cur = totals.get(g)
        if ids is not None and seen is not None and cur and last and last.get("key") == cur["key"]:
            new_games = [i for i in ids if i not in set(seen)]
            if 0 < len(new_games) < len(ids):  # 목록이 꽉 찼으면 정확한 판 수를 모르니 건너뜀
                prev_done = set(last.get("done") or [])
                bonus = sum(reward_xp(m["rewards"]) for m in snap["missions"]
                            if m["game"] == g and m["done"] and m["id"] not in prev_done)
                gain = cur["total"] - last["total"] - bonus
                if gain >= 0 and gain / len(new_games) < 5000:
                    h["samples"].setdefault(g, []).append({"t": snap["fetched_at"], "games": len(new_games), "xp": gain})
                    h["samples"][g] = h["samples"][g][-30:]
        if ids is not None:
            h["seen"][g] = (list(ids) + [i for i in (seen or []) if i not in set(ids)])[:80]
        if cur:
            h["last"][g] = {"key": cur["key"], "total": cur["total"], "done": done_now[g]}
        # 최근 판부터 거꾸로 최대 20판까지 모아 평균
        games = xp = 0
        for smp in reversed(h["samples"].get(g, [])):
            games += smp["games"]; xp += smp["xp"]
            if games >= 20:
                break
        if games >= MIN_GAMES_FOR_AVG:
            per_game[g] = {"value": round(xp / games), "games": games, "basis": "recent"}
        else:
            per_game[g] = {"value": DEFAULT_PER_GAME[g], "games": games, "basis": "default"}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False)
    os.replace(tmp, path)
    return per_game


def refresh_from_client():
    info = find_client()
    raw = read_snapshot_raw(LcuReader(info))
    del info  # 토큰은 여기서 버립니다
    snap = normalize_snapshot(raw)
    snap["per_game"] = update_history(snap, raw.get("recent_game_ids") or {})
    save_snapshot(snap)
    return snap


# ---------------------------------------------------------------------------
# 5) 화면(로컬 웹서버)
# ---------------------------------------------------------------------------
class State:
    phone_enabled = False
    phone_server = None
    phone_port = None
    phone_key = secrets.token_urlsafe(9)
    port = DEFAULT_PORT
    lock = threading.Lock()
    last_error = ""


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # 실제로 패킷을 보내지 않습니다. 내 PC의 내부 IP만 확인
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "RollQuestHelper/" + VERSION

    def log_message(self, fmt, *args):  # 콘솔을 조용하게
        pass

    # -- 접근 규칙: 이 PC(127.0.0.1)는 모든 기능, 다른 기기는 '휴대폰 보기' 켰을 때 접속 키로 보기만 --
    def _is_local(self):
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def _phone_ok(self, qs):
        return State.phone_enabled and secrets.compare_digest(
            (qs.get("k") or [""])[0], State.phone_key)

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _static(self, name, ctype):
        with open(os.path.join(resource_dir(), name), "rb") as f:
            self._send(200, f.read(), ctype)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(u.query)
        local = self._is_local()
        phone = (not local) and self._phone_ok(qs)
        if not local and not phone:
            return self._send(403, "접속 키가 없거나 휴대폰 보기가 꺼져 있습니다.", "text/plain; charset=utf-8")
        if u.path in ("/", "/index.html"):
            return self._static("index.html", "text/html; charset=utf-8")
        if u.path == "/qrcode.js":
            return self._static("qrcode.js", "application/javascript; charset=utf-8")
        if u.path == "/api/accounts":
            return self._send(200, {"accounts": load_snapshots(), "viewer": "pc" if local else "phone",
                                    "version": VERSION})
        if not local:
            return self._send(403, {"error": "휴대폰에서는 보기만 할 수 있습니다."})
        if u.path == "/api/status":
            return self._send(200, {"version": VERSION, "data_dir": data_dir(),
                                    "phone_enabled": State.phone_enabled,
                                    "phone_url": self._phone_url() if State.phone_enabled else ""})
        return self._send(404, {"error": "not found"})

    def _phone_url(self):
        return "http://%s:%d/?k=%s" % (lan_ip(), State.phone_port or State.port, State.phone_key)

    def do_POST(self):
        if not self._is_local():
            return self._send(403, {"error": "이 PC에서만 할 수 있습니다."})
        # 다른 웹사이트가 몰래 요청하지 못하게: 같은 출처에서 온 요청만 받습니다
        origin = self.headers.get("Origin") or ""
        if origin and not re.match(r"^http://(127\.0\.0\.1|localhost):%d$" % State.port, origin):
            return self._send(403, {"error": "허용되지 않은 출처"})
        if self.headers.get("X-RollQuest") != "1":
            return self._send(403, {"error": "missing header"})
        u = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(u.query)
        if u.path == "/api/refresh":
            with State.lock:
                try:
                    snap = refresh_from_client()
                    return self._send(200, {"ok": True, "account": snap["account"], "counts": snap["counts"]})
                except ClientNotFound as e:
                    return self._send(200, {"ok": False, "error": str(e)})
                except Exception as e:  # 예상 못 한 오류도 화면에 보여 줌
                    return self._send(200, {"ok": False, "error": "읽기 실패: %s" % str(e)[:200]})
        if u.path == "/api/delete":
            return self._send(200, {"ok": delete_snapshot((qs.get("key") or [""])[0])})
        if u.path == "/api/phone":
            on = (qs.get("on") or ["0"])[0] == "1"
            try:
                set_phone(on)
            except OSError as e:
                return self._send(200, {"phone_enabled": False, "phone_url": "", "error": "휴대폰 보기를 켜지 못했습니다: %s" % e})
            return self._send(200, {"phone_enabled": on, "phone_url": self._phone_url() if on else ""})
        return self._send(404, {"error": "not found"})


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # 기본 HTTPServer 는 여기서 socket.getfqdn() 으로 이름 조회를 해서, 일부 PC(특히 맥)에서
        # 0.0.0.0 으로 열 때 수십 초씩 멈춥니다. 이름은 쓰지 않으므로 조회를 건너뜁니다.
        import socketserver
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name, self.server_port = host, port


def _bind(host, port):
    for p in [port] + list(range(port + 1, port + 20)):
        try:
            return _Server((host, p), Handler)
        except OSError:
            continue
    raise OSError("빈 포트를 찾지 못했습니다.")


def set_phone(on):
    """휴대폰 보기 켜기/끄기. 켤 때만 내부망(같은 와이파이)용 두 번째 창구를 엽니다.
    평소에는 127.0.0.1(이 PC)만 열려 있어서 방화벽 질문도 뜨지 않습니다."""
    if on:
        State.phone_key = secrets.token_urlsafe(9)  # 켤 때마다 새 키
        if State.phone_server is None:
            srv = _bind("0.0.0.0", State.port + 100)
            State.phone_server, State.phone_port = srv, srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
        State.phone_enabled = True
    else:
        State.phone_enabled = False
        srv, State.phone_server, State.phone_port = State.phone_server, None, None
        if srv is not None:
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()


def serve(port=DEFAULT_PORT, open_browser=True, host="127.0.0.1"):
    try:
        httpd = _bind(host, port)
    except OSError as e:
        raise SystemExit(str(e))
    State.port = httpd.server_address[1]
    url = "http://127.0.0.1:%d/" % State.port
    print("%s %s 실행 중: %s" % (APP_TITLE, VERSION, url))
    print("이 창을 닫으면 프로그램이 꺼집니다.", flush=True)
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


# ---------------------------------------------------------------------------
# 6) 명령줄
# ---------------------------------------------------------------------------
def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # 한글이 안 되는 콘솔에서도 멈추지 않게
        try:
            if stream.isatty():
                stream.reconfigure(errors="replace")
            else:  # 파이프·파일로 보낼 때는 UTF-8 로 통일
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv:
        print(VERSION)
        return 0
    if "--once" in argv:  # 창 없이 한 번 읽고 결과 요약만 출력 (점검용)
        try:
            snap = refresh_from_client()
        except ClientNotFound as e:
            print("CLIENT_NOT_FOUND", e)
            return 2
        a = snap["account"]
        print("OK %s#%s 현재 미션 %d개 (미완료 %d개)" % (a["gameName"], a["tagLine"],
                                                  snap["counts"]["current"], snap["counts"]["open"]))
        return 0
    if "--demo" in argv:  # 클라이언트 없이 예시 데이터로 화면 미리보기
        os.environ["ROLLQUEST_DATA_DIR"] = os.path.join(data_dir(), "demo")  # 실제 기록과 분리
        _write_demo()
    port = DEFAULT_PORT
    if "--port" in argv:
        port = int(argv[argv.index("--port") + 1])
    serve(port, open_browser="--no-browser" not in argv)
    return 0


def _write_demo():
    now = int(time.time() * 1000)
    h = 3600_000
    raw = {
        "summoner": {"gameName": "체험계정", "tagLine": "KR1", "summonerLevel": 123, "profileIconId": 29},
        "missions": [
            {"id": "d1", "missionLineText": "주간: 구조물로 2,500 획득", "status": "PENDING",
             "startTime": now - 48 * h, "endTime": now + 30 * h, "display": {"locations": ["LOL_WEEKLY"]},
             "objectives": [{"description": "구조물 파괴로 2,500골드 획득",
                             "progress": {"currentProgress": 1300, "totalCount": 2500}}],
             "rewards": [{"description": "300 BXP", "quantity": 1}]},
            {"id": "d2", "missionLineText": "일일: 첫 승리", "status": "COMPLETED",
             "startTime": now - 10 * h, "endTime": now + 14 * h, "display": {"locations": ["LOL_DAILY"]},
             "objectives": [{"description": "게임에서 승리", "progress": {"currentProgress": 1, "totalCount": 1}}],
             "rewards": [{"description": "400 BXP", "quantity": 1}]},
            {"id": "d3", "title": "이벤트: 챔피언 5명으로 플레이", "status": "PENDING",
             "startTime": now - 72 * h, "endTime": now + 6 * 24 * h, "display": {"locations": ["EVENT"]},
             "objectives": [{"description": "서로 다른 챔피언으로 게임 완료",
                             "progress": {"currentProgress": 2, "totalCount": 5}}],
             "rewards": [{"description": "이벤트 토큰", "quantity": 50}]},
        ],
        "tft_objectives": [{"gameType": "tft", "objectivesCategories": [{"categoryName": "롤체 주간", "objectives": [
            {"missions": [{"id": "t1", "title": "롤체 게임 4판 하기", "status": "PENDING",
                           "startTime": now - 24 * h, "endTime": now + 3 * 24 * h,
                           "objectives": [{"description": "게임 완료",
                                           "progress": {"currentProgress": 1, "totalCount": 4}}],
                           "rewards": [{"description": "패스 경험치 500", "quantity": 1}]}]}]}]}],
        "tft_passes": [{"currentLevel": 7, "totalPointsEarned": 3400,
                        "info": {"title": "롤체 시즌 패스", "endDate": now + 40 * 24 * h},
                        "activeMilestone": {"level": 8, "pointsNeededForMilestone": 600, "pointsEarnedForMilestone": 200,
                                            "rewards": [{"name": "작은 전설이 알"}]}}],
        "events": [{"eventId": "demo", "eventInfo": {"eventName": "시즌 패스 (예시)", "isPassPurchased": False,
                    "unclaimedRewardCount": 1,
                    "progressEndDate": _dt.datetime.fromtimestamp((now + 11 * 24 * h) / 1000, _dt.timezone.utc).isoformat()},
                    "xp": {"currentLevel": 12, "currentLevelXP": 200, "totalLevelXP": 500},
                    "items": [{"threshold": "13", "rewardOptions": [{"headerType": "PREMIUM", "state": "Locked", "rewardName": "유료 보상"}]},
                              {"threshold": "14", "rewardOptions": [{"headerType": "FREE", "state": "Locked", "rewardName": "무료 감정표현"}]}]}],
        "_status": {"demo": True},
    }
    main_snap = normalize_snapshot(raw, now)
    main_snap["per_game"] = {"LoL": {"value": 142, "games": 8, "basis": "recent"}, "TFT": {"value": None, "games": 0, "basis": "default"}}
    save_snapshot(main_snap)
    raw["summoner"] = {"gameName": "부계정", "tagLine": "KR2", "summonerLevel": 45, "profileIconId": 7}
    raw["missions"] = raw["missions"][:1]
    raw["tft_objectives"], raw["tft_passes"], raw["events"] = [], [], []
    snap = normalize_snapshot(raw, now)
    snap["fetched_at"] = now - 5 * h
    snap["per_game"] = {"LoL": {"value": 45.5, "games": 1, "basis": "default"}, "TFT": {"value": None, "games": 0, "basis": "default"}}
    save_snapshot(snap)


if __name__ == "__main__":
    sys.exit(main())
