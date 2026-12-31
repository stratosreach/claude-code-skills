---
name: correction-sweep
description: Use once a week (Fridays work well), or when the user says "correction sweep", "friday sweep", "what did I correct you on this week", or "check my corrections". Reads the last 7 days of Claude Code sessions across all projects, finds every time the user corrected Claude or had work redone, groups repeats, checks each against the existing rules, and drafts the exact fix wording and where it goes. Proposes only; applies what the user approves.
---

# Correction sweep (weekly)

Per-session habits (a wrap-up review, asking "one-time fix or forever?" after a correction) only see one session. This one reads the whole week, so a correction made in three different sessions shows up as one pattern, and a rule that already existed but still failed gets caught.

Source: Dylan Davis, habit 4 (`pEUn-a3Swks`), citing an Anthropic report that staff went from 1 in 10 sessions improving their setup to 1 in 5.

## Steps

1. **Pull the week's messages.**
   ```bash
   python ~/.claude/skills/correction-sweep/extract_turns.py --days 7
   ```
   It prints `RESULT: sessions=.. human_turns=.. kept=.. path=..`. Sessions with only one typed message (automated runs), compaction summaries, and loop prompts repeated 3+ times are dropped. "kept" = messages with a correction cue in their first 600 characters, each shown with the tail of Claude's message before it. Use `--all` to drop the cue filter if the kept count looks too low, `--days N` for a different window, `--projects-dir PATH` (or the `CLAUDE_PROJECTS_DIR` env var) if your transcripts aren't in `~/.claude/projects`, and `--out PATH` to choose where the digest goes (default: your OS temp folder).

2. **Read the whole digest** (in parts if it's over the read limit; don't judge from page one).

3. **Mark each kept message** as one of:
   - **Correction:** Claude did something wrong, below the bar, not asked for, or skipped a step it was supposed to run ("I said a PDF, not an email", "you're shortchanging me", "I told you 1 is done").
   - **Ruling:** a new durable fact or decision stated in chat ("the staging server is retired, deploy straight to prod"). Check that it got saved; list only the unsaved ones.
   - **Neither:** ordinary instructions, answers, questions. Drop.

4. **Check each correction against what already exists.** Grep the memory folder (`MEMORY.md`, any index files, and the memory files themselves), the global and project `CLAUDE.md` files, `.claude/rules/`, and the skill that produced the work. One of three outcomes:
   - **Saved the same day:** a memory or rule was written in that session. Mark it covered, no action.
   - **No rule anywhere:** draft one.
   - **A rule existed BEFORE the correction and still failed.** This is the most important finding. Another prose rule will fail the same way. Propose a stronger fix: edit the skill that produced the output so the step can't be skipped, or add a machine check (a test, a hook, a lint pattern) if the failure is mechanical.

5. **Group repeats.** The same theme corrected in 2+ sessions, or 2+ times in one session, goes at the top of the list.

6. **Pick the destination for each fix:**
   | Kind of fix | Goes in |
   |---|---|
   | applies in every project | global `~/.claude/CLAUDE.md` |
   | one project, always on | that project's `CLAUDE.md` or `.claude/rules/*.md` |
   | how a specific output gets made | the skill that makes it (name the file) |
   | a fact or preference | a memory file (plus its index line) |
   | mechanical (format, banned phrase, missing field) | a machine check |
   | won't recur | nowhere (one-off) |

7. **Report.** Open with three lines: how many corrections and how many repeats; what needs the user's yes; anything you're unsure of. Then a table, repeats first: date(s) and session, what the user said (short quote), existing rule (file or "none"), outcome, destination, and the **exact wording** to add. Then the unsaved rulings. Then the stats line from step 1.

8. **Wait for the user's picks**, then apply only those. Verify each write with Grep. Commit repo changes by file name; never push. If you keep your skills folder in git, commit skill edits there too.
   - Tip: if your Write/Edit tools are blocked inside `~/.claude`, a small Python `pathlib` read-replace-write works, with `assert s.count(anchor) == 1` before replacing so a missed anchor fails loudly instead of silently doing nothing.

## Notes

- The cue filter misses quiet corrections ("make it a text doc"). If a session in the digest looks like it went badly but has few kept lines, rerun with `--all` and read that session.
- Automated sessions (one long prompt, no human typing) are skipped on purpose.
- Don't re-raise something the user already ruled on. Check wherever your project records rulings and decisions first.
