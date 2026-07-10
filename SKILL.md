---
name: jandi-messages
description: Use when the user asks to read/check/summarize their JANDI (잔디) chat — "잔디 <방이름> 메시지 확인/봐줘/요약", "잔디 <방이름> 최근 대화", "잔디 방 목록", "무슨 방 있어?". Auto-logs in with the user's own JANDI credentials, discovers every team/room/member (no hardcoding), and fetches a room's recent messages with real names. Read-only.
---

# JANDI 대화 읽기 (자동 발견형)

## Overview

JANDI(잔디)에는 대화를 읽는 공식 API가 없어, 웹 클라이언트가 쓰는 내부 API를 재현한다.
**어떤 계정/워크스페이스에도 그대로 동작**한다 — 팀·방·멤버를 하드코딩하지 않고, 로그인 후
직접 발견해 `~/.jandi/directory.json`에 저장한다. **읽기 전용**(메시지를 절대 보내지 않음).

스크립트는 이 스킬 폴더 안에 있다: `~/.claude/skills/jandi-messages/scripts/`
- `jandi_api.py` — 공통(로그인/토큰 캐시·자동재발급/GET)
- `jandi_discover.py` — 로그인 → 팀 → 멤버(id→이름) + 방 목록 발견 → `directory.json`
- `jandi_fetch.py` — 방 이름/ID로 최근 메시지 수집 → 텍스트 저장

사용하는 내부 엔드포인트(웹 번들에서 확인): `account-api/v1/me`(팀) ·
`start-api/v4/teams/{t}`(멤버) · `start-api/v4/teams/{t}/rooms`(방) · `message-api/v2/…/messages`.

## Setup (사용자당 1회 — 자격증명만 있으면 됨)

사용자가 제공할 **최소 필수품은 JANDI 로그인 이메일+비번 하나**뿐이다.

```bash
mkdir -p ~/.jandi && chmod 700 ~/.jandi
printf '{"username":"%s","password":"%s"}' 'you@example.com' 'YOUR_PASSWORD' > ~/.jandi/creds.json
chmod 600 ~/.jandi/creds.json
```

- JANDI를 **SSO(구글 등)로만** 쓰는 계정이면 이메일/비번 로그인이 막혀 있을 수 있다 →
  실패하면 사용자에게 "JANDI 자체 비번 로그인이 되는 계정인지" 확인.
- **보안**: 비번이 평문으로 `~/.jandi/creds.json`(600)에 저장된다. 공유 머신이면 전용/독립
  비번 권장. `~/.jandi/token`은 12h 캐시 토큰(자동 재발급). 경로는 `JANDI_HOME`/`JANDI_CREDS`
  환경변수로 바꿀 수 있다.

## Steps

1. **디렉토리 준비 (필요 시)**: `~/.jandi/directory.json`이 없거나, 사용자가 새 방을
   말하는데 못 찾거나, 목록이 오래됐으면(예: 새 방 개설) 먼저 발견을 돌린다:
   ```bash
   python3 ~/.claude/skills/jandi-messages/scripts/jandi_discover.py
   ```
   stderr에 팀별 채널/그룹챗/DM 수와 참여 채널 목록이 요약된다. "방 목록/무슨 방 있어?"
   요청이면 이 출력 자체가 답이다.

2. **방 지정해 수집**: 이름은 **정확일치 우선, 없으면 부분일치**로 해석된다(예: "잡담" →
   "개발팀 잡담방").
   ```bash
   python3 ~/.claude/skills/jandi-messages/scripts/jandi_fetch.py --room "<이름>" --days 3
   # 또는: --since 2026-07-01 / --room-id <id> --team-id <id>
   ```
   - 같은 키워드에 방이 여러 개면 스크립트가 후보를 나열하고 멈춘다 → 사용자에게 어느 방인지
     되묻거나 `--room-id`로 지정.
   출력: `~/.jandi/messages/<라벨>_<YYYYMMDD>.txt`.

3. **결과 읽기**: 위 txt를 Read로 열어 실제 내용으로 요약/답변한다. 작성자는 발견된 멤버맵으로
   실명 표시된다. "마지막 메시지"만 필요하면 `tail`.

4. **실패 처리**:
   - `401` → 토큰 만료/무효. `jandi_discover.py`를 다시 돌리면 재로그인된다.
   - `로그인 실패 HTTP 400/401/403` → 이메일/비번 틀림 또는 SSO 전용 계정. creds 확인 요청.
   - 소요시간이 비정상적으로 짧고 0개면 실패로 간주하고 원인부터 확인. exit 0을 성공으로 믿지 말 것.

## Definition of done

- [ ] (목록 요청) 팀별 방 목록을 사용자에게 보여줬다 — 또는 (메시지 요청) 출력 txt가
      생성됐고 메시지 라인이 실제로 들어있다 (양성 증거).
- [ ] 작성자가 id가 아니라 실명으로 표시된다.
- [ ] 사용자에게 방·기간·핵심 내용을 요약해 전달했다.
