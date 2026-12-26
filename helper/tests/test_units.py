# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rollquest_helper as h
win = r'"C:/Riot Games/League of Legends/LeagueClientUx.exe" "--riotclient-auth-token=x" "--app-port=51234" "--remoting-auth-token=AbC-12_x" "--install-directory=C:\Riot Games\League of Legends" --locale=ko_KR'
mac = '/Applications/League of Legends.app/Contents/LoL/League of Legends.app/Contents/MacOS/LeagueClientUx --app-port=60001 --remoting-auth-token=zzTOKEN --install-directory=/Applications/League of Legends.app/Contents/LoL'
assert h._parse_cmdline_args(win) == {"port": 51234, "token": "AbC-12_x", "protocol": "https"}, h._parse_cmdline_args(win)
assert h._parse_cmdline_args(mac)["port"] == 60001 and h._parse_cmdline_args(mac)["token"] == "zzTOKEN"
assert h._install_dir_from_cmdline(win) == r"C:\Riot Games\League of Legends", h._install_dir_from_cmdline(win)
assert h._parse_lockfile_text("LeagueClient:123:5555:pw:https") == {"port": 5555, "token": "pw", "protocol": "https"}
assert h.clean_text("''골드 <br />45점 <a href='x'>공지</a>") == "골드 45점 공지"
assert h.reward_xp(["300 BXP", "패스 경험치 500", "이벤트 토큰 ×50", "1,200 XP"]) == 2000, h.reward_xp(["300 BXP", "패스 경험치 500", "이벤트 토큰 ×50", "1,200 XP"])
print("units OK")
