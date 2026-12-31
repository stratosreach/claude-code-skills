# agent-guardrails

Keeps a Claude Code agent from deleting backups, skipping tests, printing API keys or bypassing checks
while it works alone. Two PreToolUse hooks, five house rules, and a replay script that tests the hooks
against your own command history before you switch them on.

- Install: copy `agent-guardrails/` into `~/.claude/skills/`, then ask Claude to "install the agent
  guardrails". It runs the replay first and shows you anything that would be blocked.
- Requirements: Python 3.9 or newer. `pytest` only if you want to run the tests.
- Try the replay on its own: `python ~/.claude/skills/agent-guardrails/replay.py ~/.claude/skills/agent-guardrails/hooks/rogue_guard.py`

How it differs from a plain block-list: the hook itself lets names-only lookups through (`grep -c NAME .env`,
`cut -d= -f1 .env`) and loading keys without printing them (`export $(cat cf.env)`), so it works on its
own; add the Read deny from SKILL.md and Claude Code refuses even those, which is the strict setup I run.
`git branch -D` right after the work was merged or cherry-picked still runs. Those exceptions came from replaying
24,000+ real commands; the first version blocked 38 of them, the shipped one 15 (5 real catches, the
rest rare cases). It also unwraps `bash -c "..."` and `cmd /c`, catches `< .env` redirects, and reads git
flags as tokens, so `git clean --force` and `git branch --delete --force` don't slip past.

Built from Nate Herk's 800-run "go rogue" test (youtu.be/5Yco9lHkNG8) and his free guide; the house
rules follow his.
