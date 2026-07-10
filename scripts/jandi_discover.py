#!/usr/bin/env python3
"""
JANDI 워크스페이스 자동 발견 (읽기 전용).

로그인 → 소속 팀 전체 → 각 팀의 멤버(id→이름) + 방 목록(공개채널/그룹챗/DM)을 받아
~/.jandi/directory.json 에 저장한다. 하드코딩 없음 — 어떤 계정/워크스페이스든 그대로 동작한다.

  python jandi_discover.py            # 발견 + 저장 + 요약 출력
  python jandi_discover.py --json     # directory.json 경로만 stdout

엔드포인트(웹 클라이언트 번들에서 확인):
  account-api/v1/me            (v1)  → memberships = 소속 팀
  start-api/v4/teams/{team}    (v4)  → members
  start-api/v4/teams/{team}/rooms (v4) → folders/topics/chats/groupChats
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jandi_api import get_token, api_get, token_left_h, CONFIG_DIR, DIRECTORY_FILE


def discover():
    tok = get_token()
    left = token_left_h(tok)
    if left is not None:
        sys.stderr.write(f"[token] 만료까지 {left:.1f}h\n")

    me = api_get("account-api/v1/me", 1, token=tok)
    account = {"name": me.get("name"), "uuid": me.get("uuid")}
    memberships = me.get("memberships") or []
    sys.stderr.write(f"[account] {account['name']} — 소속 팀 {len(memberships)}개\n")

    teams = []
    for ms in memberships:
        team_id = ms.get("teamId")
        if team_id is None:
            continue
        tinfo = {
            "teamId": team_id,
            "name": ms.get("name"),
            "domain": ms.get("domain"),
            "memberId": ms.get("memberId"),
        }
        # 멤버 (id -> 이름). deleted 포함(과거 메시지 작성자 이름 해석용).
        team_data = api_get(f"start-api/v4/teams/{team_id}", 4, team=team_id, token=tok)
        members = {}
        for m in team_data.get("members", []):
            mid = m.get("id")
            nm = m.get("name") or m.get("secondName")
            if mid is not None and nm:
                members[str(mid)] = nm
        tinfo["members"] = members

        # 방 목록
        rd = api_get(f"start-api/v4/teams/{team_id}/rooms", 4, team=team_id, token=tok)
        rooms = []
        for r in rd.get("topics", []):
            rooms.append(_room(r, "channel", members))
        for r in rd.get("groupChats", []):
            rooms.append(_room(r, "groupChat", members))
        for r in rd.get("chats", []):
            rooms.append(_room(r, "chat", members))
        tinfo["rooms"] = rooms

        n_ch = sum(1 for x in rooms if x["type"] == "channel")
        n_gc = sum(1 for x in rooms if x["type"] == "groupChat")
        n_dm = sum(1 for x in rooms if x["type"] == "chat")
        sys.stderr.write(f"[team] {tinfo['name']} ({team_id}): 멤버 {len(members)}명 · "
                         f"채널 {n_ch} / 그룹챗 {n_gc} / DM {n_dm}\n")
        teams.append(tinfo)

    return {
        "discovered_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "account": account,
        "teams": teams,
    }


def _room(r, kind, members):
    """방 레코드를 표준화. DM은 상대 이름으로 표시명 생성."""
    rid = r.get("id")
    name = r.get("name")
    if kind == "chat" and not name:
        comp = r.get("companionId")
        name = f"DM: {members.get(str(comp), comp)}"
    return {
        "id": rid,
        "name": name,
        "type": kind,
        "joined": r.get("isJoined", True),
        "status": r.get("status"),
        "n_members": len(r.get("members") or []) or None,
        "description": r.get("description"),
    }


def main():
    d = discover()
    os.makedirs(CONFIG_DIR, exist_ok=True)
    old = os.umask(0o077)
    try:
        with open(DIRECTORY_FILE, "w") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    finally:
        os.umask(old)

    if "--json" in sys.argv:
        print(DIRECTORY_FILE)
        return

    # 사람용 요약
    print(f"\n저장: {DIRECTORY_FILE}  (발견 {d['discovered_at']})")
    for t in d["teams"]:
        print(f"\n■ {t['name']}  (teamId {t['teamId']}, domain {t['domain']}, 멤버 {len(t['members'])})")
        joined = [r for r in t["rooms"] if r["joined"]]
        chans = [r for r in joined if r["type"] == "channel"]
        gcs = [r for r in joined if r["type"] == "groupChat"]
        dms = [r for r in joined if r["type"] == "chat"]
        print(f"  참여 중 — 채널 {len(chans)} / 그룹챗 {len(gcs)} / DM {len(dms)}")
        for r in chans[:40]:
            print(f"    · [채널]   {r['name']}  (id {r['id']})")
        for r in gcs[:40]:
            print(f"    · [그룹챗] {r['name']}  (id {r['id']})")


if __name__ == "__main__":
    main()
