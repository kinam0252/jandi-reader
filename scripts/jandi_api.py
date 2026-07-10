#!/usr/bin/env python3
"""
JANDI 내부 웹 API 공통 모듈 (읽기 전용).

공식 읽기 API가 없어 웹 클라이언트가 쓰는 내부 엔드포인트를 재현한다. 어떤 워크스페이스에도
쓸 수 있도록 팀/방/멤버를 하드코딩하지 않는다. 사용자는 ~/.jandi/creds.json 에 자기 JANDI
로그인(이메일+비번)만 넣으면 된다.

  from jandi_api import get_token, api_get, CONFIG_DIR
  tok = get_token()                       # 캐시 재사용, 만료 임박/없음이면 자동 재로그인
  me  = api_get("account-api/v1/me", 1)   # 팀 목록(memberships) 등

설정/캐시 위치 (환경변수로 재정의 가능):
  JANDI_HOME      기본 ~/.jandi
  creds.json      {"username": "...", "password": "..."}   (플랫폼/grant_type은 자동 추가)
  token           캐시된 access_token (JWT, 12h)
"""
import base64
import json
import os
import sys
import time
import urllib.request
import urllib.error

HOST = "https://i1.jandi.com/"
LOGIN_URL = HOST + "inner-api/token"
REFRESH_MARGIN = 600          # 만료 10분 전이면 미리 갱신
UA = "Jandi/26.12 (web; Mac OS; 10.15; Browser; Chrome;)"

CONFIG_DIR = os.environ.get("JANDI_HOME", os.path.expanduser("~/.jandi"))
CREDS_FILE = os.environ.get("JANDI_CREDS", os.path.join(CONFIG_DIR, "creds.json"))
TOKEN_FILE = os.path.join(CONFIG_DIR, "token")
DIRECTORY_FILE = os.path.join(CONFIG_DIR, "directory.json")


def _jwt_exp(tok):
    try:
        p = tok.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p)).get("exp")
    except Exception:
        return None


def _login():
    path = CREDS_FILE
    if not os.path.exists(path):
        sys.exit(
            f"[error] 자격증명 없음: {CREDS_FILE}\n"
            '        아래처럼 만드세요 (JANDI 로그인 이메일/비번):\n'
            f'        mkdir -p {CONFIG_DIR} && chmod 700 {CONFIG_DIR}\n'
            f'        echo \'{{"username":"you@example.com","password":"..."}}\' > {CREDS_FILE}\n'
            f'        chmod 600 {CREDS_FILE}')
    with open(path) as f:
        creds = json.load(f)
    if not creds.get("username") or not creds.get("password"):
        sys.exit(f"[error] {path} 에 username/password 필요.")
    # 웹 클라이언트가 보내는 payload를 재현 (username/password 외는 상수)
    payload = {
        "username": creds["username"],
        "password": creds["password"],
        "platform": creds.get("platform", "web"),
        "grant_type": creds.get("grant_type", "password"),
        "maintainLogin": creds.get("maintainLogin", False),
        "rememberEmail": creds.get("rememberEmail", False),
    }
    req = urllib.request.Request(
        LOGIN_URL, data=json.dumps(payload).encode(), headers={
            "Accept": "application/vnd.tosslab.jandi-v4+json",
            "Content-Type": "application/json;charset=UTF-8",
            "Referer": "https://www.jandi.com/",
            "X-User-Agent": UA,
        })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        detail = e.read()[:200]
        if e.code in (400, 401, 403):
            sys.exit(f"[error] 로그인 실패 HTTP {e.code} — 이메일/비번 확인 ({CREDS_FILE}). 서버: {detail}")
        sys.exit(f"[error] 로그인 HTTP {e.code}: {detail}")
    tok = d.get("access_token")
    if not tok:
        sys.exit(f"[error] 응답에 access_token 없음: {list(d.keys())}")
    os.makedirs(CONFIG_DIR, exist_ok=True)
    old = os.umask(0o077)
    try:
        with open(TOKEN_FILE, "w") as f:
            f.write(tok)
    finally:
        os.umask(old)
    return tok


def get_token(force=False):
    """캐시 토큰이 살아있으면 재사용, 아니면 재로그인."""
    if not force and os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE) as f:
            tok = f.read().strip()
        exp = _jwt_exp(tok)
        if exp and exp - time.time() > REFRESH_MARGIN:
            return tok
    return _login()


def token_left_h(tok):
    exp = _jwt_exp(tok)
    return (exp - time.time()) / 3600 if exp else None


def api_get(path, ver, team=None, token=None, timeout=30):
    """GET https://i1.jandi.com/<path>, Accept vN. team이 있으면 x-team-id 부여."""
    token = token or get_token()
    headers = {
        "accept": f"application/vnd.tosslab.jandi-v{ver}+json",
        "authorization": f"bearer {token}",
        "x-user-agent": UA,
    }
    if team is not None:
        headers["x-team-id"] = str(team)
    req = urllib.request.Request(HOST + path, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 401:
            sys.exit("[error] 401 — 토큰 만료/무효. jandi_discover.py 를 다시 실행하면 재로그인합니다.")
        sys.exit(f"[error] HTTP {e.code} on {path}: {e.read()[:200]}")


def load_directory():
    if os.path.exists(DIRECTORY_FILE):
        with open(DIRECTORY_FILE) as f:
            return json.load(f)
    return None
