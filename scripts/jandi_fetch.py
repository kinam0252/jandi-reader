#!/usr/bin/env python3
"""
JANDI 방 메시지 가져오기 (읽기 전용, 하드코딩 없음).

방을 이름(부분일치)이나 id로 지정하면 최근 N일치 메시지를 최신→과거로 페이징해 모아
사람이 읽는 텍스트로 저장한다. 팀/방/멤버는 ~/.jandi/directory.json(= jandi_discover.py 결과)
에서 해석한다. 디렉토리가 없으면 먼저 discover 하라고 안내한다.

  python jandi_fetch.py --room "잡담" --days 3
  python jandi_fetch.py --room "개발팀" --since 2026-07-01
  python jandi_fetch.py --room-id <ROOM_ID> --team-id <TEAM_ID> --days 7

출력: ~/.jandi/messages/<라벨>_<날짜>.txt
"""
import argparse
import datetime as dt
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jandi_api import get_token, api_get, token_left_h, load_directory, CONFIG_DIR, DIRECTORY_FILE

OUT_DIR = os.path.join(CONFIG_DIR, "messages")


def resolve_room(directory, name=None, room_id=None, team_id=None):
    """이름(부분일치) 또는 id로 (team_id, room_id, label, members) 반환."""
    if directory is None:
        sys.exit(f"[error] {DIRECTORY_FILE} 없음. 먼저 실행: python jandi_discover.py")

    # 명시적 id
    if room_id is not None:
        for t in directory["teams"]:
            if team_id and str(t["teamId"]) != str(team_id):
                continue
            for r in t["rooms"]:
                if str(r["id"]) == str(room_id):
                    return t["teamId"], r["id"], r["name"], t["members"]
        # directory에 없어도 team_id를 주면 그대로 시도
        if team_id:
            members = next((t["members"] for t in directory["teams"]
                            if str(t["teamId"]) == str(team_id)), {})
            return team_id, room_id, f"room{room_id}", members
        sys.exit(f"[error] room-id {room_id}가 directory에 없음. --team-id 도 지정하세요.")

    # 이름 매칭
    if not name:
        sys.exit("[error] --room <이름> 또는 --room-id <id> 필요.")
    q = name.strip().lower()
    exact, hits = [], []
    for t in directory["teams"]:
        for r in t["rooms"]:
            nm = (r["name"] or "").lower()
            if not nm:
                continue
            if nm.strip() == q:
                exact.append((t, r))
            if q in nm:
                hits.append((t, r))
    # 정확히 같은 이름의 방이 딱 하나면 부분일치 후보 무시하고 바로 선택
    if len(exact) == 1:
        t, r = exact[0]
        return t["teamId"], r["id"], r["name"], t["members"]
    if not hits:
        sys.exit(f"[error] '{name}' 이름의 방을 못 찾음. "
                 f"방 목록은 jandi_discover.py 로 확인하세요.")
    # 참여 중인 방 우선, 그 다음 정확도(짧은 이름=근접) 순
    hits.sort(key=lambda tr: (not tr[1].get("joined", True), len(tr[1]["name"] or "")))
    if len(hits) > 1:
        # 상위 후보가 유일하게 참여 중이면 자동 선택, 아니면 후보 나열
        joined_hits = [h for h in hits if h[1].get("joined", True)]
        if len(joined_hits) != 1:
            lines = "\n".join(
                f"    · {r['name']}  (팀 {t['name']}, id {r['id']}, "
                f"{'참여' if r.get('joined', True) else '미참여'})"
                for t, r in hits[:15])
            sys.exit(f"[error] '{name}' 후보 여러 개 — --room-id 로 지정하세요:\n{lines}")
        hits = joined_hits
    t, r = hits[0]
    return t["teamId"], r["id"], r["name"], t["members"]


def extract(rec):
    msg = rec.get("message") or {}
    content = msg.get("content") or {}
    atts = msg.get("attachments") or []
    return {
        "id": rec.get("id"),
        "time": rec.get("time"),
        "writer": rec.get("fromEntity"),
        "body": content.get("body", ""),
        "edited": msg.get("isEdited", False),
        "n_attach": len(atts),
    }


def fetch(team, room, cutoff_ms, count, token, max_pages=500):
    seen = {}
    link_id = None
    prev_min = None
    first_link = None
    for page in range(max_pages):
        path = f"message-api/v2/teams/{team}/rooms/{room}/messages?count={count}"
        if link_id is not None:
            path += f"&linkId={link_id}"
        d = api_get(path, 2, team=team, token=token)
        first_link = d.get("firstLinkId", first_link)
        recs = d.get("records", [])
        if not recs:
            break
        for r in recs:
            rid = r.get("id")
            if rid is not None:
                seen[rid] = r
        cur_min = min(r["id"] for r in recs if r.get("id") is not None)
        min_time = min(r["time"] for r in recs if r.get("time"))
        sys.stderr.write(f"  page {page+1}: +{len(recs)}, total {len(seen)}, "
                         f"oldest {dt.datetime.fromtimestamp(min_time/1000):%m-%d %H:%M}\n")
        if cutoff_ms and min_time < cutoff_ms:
            break
        if first_link is not None and cur_min <= first_link:
            break
        if cur_min == prev_min:
            break
        prev_min = cur_min
        link_id = cur_min
        time.sleep(0.15)
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--room", help="방 이름 (부분일치)")
    ap.add_argument("--room-id", help="방 id (정확)")
    ap.add_argument("--team-id", help="팀 id (--room-id와 함께 쓰면 directory 없이도 가능)")
    ap.add_argument("--days", type=float, help="최근 N일치")
    ap.add_argument("--since", help="YYYY-MM-DD 이후")
    ap.add_argument("--count", type=int, default=100)
    ap.add_argument("--json", action="store_true", help="원본 record JSON도 저장")
    args = ap.parse_args()

    token = get_token()
    left = token_left_h(token)
    if left is not None:
        sys.stderr.write(f"[token] 만료까지 {left:.1f}h\n")

    directory = load_directory()
    team, room, label, members = resolve_room(
        directory, name=args.room, room_id=args.room_id, team_id=args.team_id)
    members = {int(k): v for k, v in members.items()}

    cutoff_ms = None
    if args.since:
        cutoff_ms = int(dt.datetime.strptime(args.since, "%Y-%m-%d").timestamp() * 1000)
    elif args.days:
        cutoff_ms = int((time.time() - args.days * 86400) * 1000)
    rng = f"최근 {args.days}일" if args.days else (f"{args.since} 이후" if args.since else "전체")
    sys.stderr.write(f"[fetch] {label} (team {team}, room {room}) 범위={rng}\n")

    seen = fetch(team, room, cutoff_ms, args.count, token)
    msgs = [extract(r) for r in seen.values()]
    if cutoff_ms:
        msgs = [m for m in msgs if m["time"] and m["time"] >= cutoff_ms]
    msgs.sort(key=lambda m: m["time"] or 0)

    os.makedirs(OUT_DIR, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in (label or "room"))[:40]
    today = dt.datetime.now().strftime("%Y%m%d")
    txt_path = os.path.join(OUT_DIR, f"{safe}_{today}.txt")

    with open(txt_path, "w") as f:
        f.write(f"# JANDI · {label} · team {team} room {room} · {rng} · {len(msgs)}개\n")
        f.write(f"# 생성 {dt.datetime.now():%Y-%m-%d %H:%M}\n\n")
        cur_day = None
        for m in msgs:
            t = dt.datetime.fromtimestamp(m["time"] / 1000)
            day = t.strftime("%Y-%m-%d (%a)")
            if day != cur_day:
                f.write(f"\n===== {day} =====\n")
                cur_day = day
            who = members.get(m["writer"], str(m["writer"]))
            flags = (" (편집됨)" if m["edited"] else "") + (f" [첨부 {m['n_attach']}]" if m["n_attach"] else "")
            body = m["body"] or ("(첨부/미디어)" if m["n_attach"] else "(빈 메시지)")
            body = body.replace("\n", "\n        ")
            f.write(f"[{t:%H:%M}] {who}{flags}: {body}\n")

    sys.stderr.write(f"\n[done] {len(msgs)}개 → {txt_path}\n")
    print(txt_path)

    if args.json:
        jp = os.path.join(OUT_DIR, f"{safe}_{today}.json")
        json.dump(list(seen.values()), open(jp, "w"), ensure_ascii=False, indent=1)
        sys.stderr.write(f"[done] 원본 → {jp}\n")


if __name__ == "__main__":
    main()
