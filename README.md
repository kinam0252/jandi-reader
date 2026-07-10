# jandi-reader

JANDI(잔디) 대화를 **Claude가 읽게** 해주는 도구. 읽기 전용(메시지 전송 안 함).
로그인만 하면 내가 속한 팀·방·멤버를 **자동으로 발견**한다.

> ⚠️ 비공식. JANDI 내부 웹 API를 사용하므로 예고 없이 바뀔 수 있음. 본인 계정·본인 책임.
> Toss Lab / JANDI와 무관.

## 사용법 — Claude Code에 붙여넣기

Claude Code(또는 Claude 에이전트)를 열고 아래를 그대로 붙여넣으세요.
**이메일·비밀번호만 본인 것으로 바꾸면 끝.**

```
아래 잔디 리더를 설치하고 내 잔디 대화를 읽어줘: https://github.com/kinam0252/jandi-reader

1. 이 레포를 ~/.claude/skills/jandi-messages 에 clone 해줘 (안의 SKILL.md가 사용법이야).
2. ~/.jandi/creds.json 을 만들어 아래 내용 저장하고 chmod 600 해줘:
   {"username":"내이메일@example.com","password":"내비밀번호"}
3. scripts/jandi_discover.py 로 내 팀·방 목록을 보여줘.
   그다음 원하는 방은 scripts/jandi_fetch.py --room "<방이름>" --days 3 으로 읽어줘.
```

한 번 설치하면, 다음부터는 그냥 이렇게 말하면 됩니다:

> "잔디 <방이름> 최근 대화 요약해줘"  ·  "잔디 방 목록 보여줘"

## 주의

- 비밀번호가 `~/.jandi/creds.json`에 **평문**으로 저장됩니다(권한 600). 공유 머신이면 전용 비번 권장.
- **SSO(구글 등) 전용 계정은 안 됩니다** — JANDI 자체 비번 로그인이 되는 계정이어야 합니다.

## License

MIT
