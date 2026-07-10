# jandi-reader

Read your own [JANDI (잔디)](https://www.jandi.com/) chat history from the command line —
or let an AI coding agent (Claude Code, etc.) do it for you. **Read-only**: it never sends
messages.

JANDI has no official read API, so this replicates the internal endpoints the web client
uses. Nothing is hardcoded to any workspace: you provide your login, and the tool
**discovers your teams, rooms, and members automatically**.

> ⚠️ Unofficial. Uses JANDI's internal web API, which can change without notice. Use with
> your own account, at your own risk. Not affiliated with Toss Lab / JANDI.

## What it does

1. **Login** — email + password → short-lived token (cached, auto-refreshed).
2. **Discover** — lists every team you belong to, and each team's channels, group chats,
   DMs, and members (id → name). Saved to `~/.jandi/directory.json`.
3. **Fetch** — pull a room's recent messages by name (exact or substring) or by id, over a
   date range, rendered as readable text with real author names.

## Install

Drop the folder anywhere. As a Claude Code skill, place it at
`~/.claude/skills/jandi-messages/` and the agent picks it up via `SKILL.md`. For plain CLI
use, just run the scripts in `scripts/`. Requires Python 3.8+ (standard library only).

## Setup (once)

Provide **only your JANDI login** — no workspace/team/room configuration needed:

```bash
mkdir -p ~/.jandi && chmod 700 ~/.jandi
printf '{"username":"%s","password":"%s"}' 'you@example.com' 'YOUR_PASSWORD' > ~/.jandi/creds.json
chmod 600 ~/.jandi/creds.json
```

- Accounts that sign in **only via SSO** (Google, etc.) may have password login disabled —
  this tool needs a native JANDI password login.
- Paths are configurable via `JANDI_HOME` (default `~/.jandi`) and `JANDI_CREDS`.

### Security

Your password is stored in **plaintext** at `~/.jandi/creds.json` (mode 600). On a shared
machine, prefer a dedicated password. The cached token lives at `~/.jandi/token`. Neither
file is part of this repo (see `.gitignore`).

## Usage

```bash
# 1) discover your workspace (run once, or again when rooms change)
python3 scripts/jandi_discover.py

# 2) read a room's recent messages
python3 scripts/jandi_fetch.py --room "잡담" --days 3
python3 scripts/jandi_fetch.py --room-id <ROOM_ID> --team-id <TEAM_ID> --since 2026-07-01
```

`jandi_discover.py` prints a per-team summary of your channels/group chats. `jandi_fetch.py`
resolves the room name (exact match wins; otherwise substring — ambiguous keywords list
candidates so you can pick a `--room-id`) and writes
`~/.jandi/messages/<label>_<YYYYMMDD>.txt`.

## Files

| File | Role |
|---|---|
| `scripts/jandi_api.py` | login, token cache/refresh, authenticated GET |
| `scripts/jandi_discover.py` | discover teams / rooms / members → `directory.json` |
| `scripts/jandi_fetch.py` | fetch a room's messages by name/id + date range |
| `SKILL.md` | instructions for an AI agent (Claude Code skill) |

## Internal endpoints (for reference)

Reverse-engineered from the JANDI web client bundle, all on `https://i1.jandi.com/`:

| Purpose | Endpoint (Accept version) |
|---|---|
| Login | `POST inner-api/token` |
| Teams you belong to | `GET account-api/v1/me` (v1) → `memberships` |
| Team members | `GET start-api/v4/teams/{team}` (v4) → `members` |
| Rooms | `GET start-api/v4/teams/{team}/rooms` (v4) → `topics`/`groupChats`/`chats` |
| Messages | `GET message-api/v2/teams/{team}/rooms/{room}/messages?count=&linkId=` (v2) |

## License

MIT
