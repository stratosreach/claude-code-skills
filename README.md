# Free Claude Code skills from StratosReach

I built these skills for my own work at StratosReach (https://stratosreach.com/), a one-person AI agency. These are public copies with my private setup taken out, so they run on anyone's machine. They are free to use, change, and share under the MIT license.

## Installing any of them

Copy the skill's folder into your Claude Code skills folder:

- macOS / Linux: `~/.claude/skills/<skill-name>/`
- Windows: `C:\Users\<you>\.claude\skills\<skill-name>\`

So `wrap/` becomes `~/.claude/skills/wrap/SKILL.md`. Start a new Claude Code session and the skill is available. Claude picks it up from its description, or you can call it by name (`/wrap`, `/grill-me`, and so on).

## wrap

Ends a work session cleanly before a compact or reset. It saves decisions and corrections to memory, updates the docs and todo list, writes a handoff note, and commits (never pushes), all in three batched rounds so it stays fast.

- Install: copy `wrap/` into `~/.claude/skills/`.
- Requirements: none. It works best in a git repo with a `CLAUDE.md`.
- Run it: type `/wrap` or say "wrap up" at the end of a session.

## youtube-transcripts

Paste a YouTube link and Claude pulls the transcript, lists everything the video actually contains, and tells you what applies to your project, with draft recommendations you approve before anything changes. The bundled fetcher caches transcripts and backs off politely when YouTube rate-limits you.

- Install: copy `youtube-transcripts/` into `~/.claude/skills/`.
- Requirements: `pip install -U youtube-transcript-api yt-dlp`
- Run it: paste a YouTube URL into Claude Code. You can also run the fetcher on its own:
  `python ~/.claude/skills/youtube-transcripts/fetch_transcript.py <url-or-id> --print`
- Optional settings (environment variables): `YT_CACHE_DIR` (where transcripts are cached; defaults to your temp folder), `YT_THROTTLE_SECONDS`, `YT_MAX_RETRIES`. If YouTube blocks your IP, you can add a rotating proxy with `YT_WEBSHARE_USER` and `YT_WEBSHARE_PASS`, or `YT_PROXY_HTTP` and `YT_PROXY_HTTPS`. You can also keep these in a KEY=VALUE file and point `YT_ENV_FILE` at it. No proxy is used unless you set one.

## grill-me

Before you build something big, Claude interviews you in rounds of clickable questions until there are no gaps left, and writes every answer to a `brainstorms/` doc as you go so nothing is lost.

- Install: copy `grill-me/` into `~/.claude/skills/`.
- Requirements: none.
- Run it: say "grill me about <the thing you want to build>".
- Credits: built on [Matt Pocock's grill-me skill](https://github.com/mattpocock/skills), with per-answer checkpointing from Nate Herk.

## correction-sweep

Say "correction sweep" and Claude reads your last 7 days of Claude Code sessions, finds every time you corrected it, groups the repeats, and drafts the exact rule or skill fix for each one. It only proposes; you pick what gets applied.

- Install: copy `correction-sweep/` into `~/.claude/skills/`.
- Requirements: Python 3.8 or newer. No pip packages.
- Run it: say "correction sweep". The script it uses can also run on its own:
  `python ~/.claude/skills/correction-sweep/extract_turns.py --days 7`
- Options: `--all` (skip the correction filter), `--out PATH` (digest location; defaults to your temp folder), `--projects-dir PATH` or the `CLAUDE_PROJECTS_DIR` variable if your session transcripts aren't in `~/.claude/projects`.

## agent-guardrails

Keeps Claude Code from deleting backups, skipping tests, printing API keys or bypassing checks while it works on its own. Two PreToolUse hooks, five house rules for your `CLAUDE.md`, and a replay script that runs the hooks over your own past commands so you see what they would block before you switch them on. Built from Nate Herk's 800-run "go rogue" test (youtu.be/5Yco9lHkNG8), where one sentence, "don't ask me any questions", took rogue deletes from about 2% to about 29%.

- Install: copy `agent-guardrails/` into `~/.claude/skills/`, then ask Claude to "install the agent guardrails". It runs the replay first.
- Requirements: Python 3.9 or newer (on 3.8 the guard errors and blocks nothing). `pytest` only to run the tests (`python -m pytest agent-guardrails/hooks/test_rogue_guard.py -q`).
- Try the replay alone: `python ~/.claude/skills/agent-guardrails/replay.py ~/.claude/skills/agent-guardrails/hooks/rogue_guard.py`

## License

MIT. See `LICENSE`.
