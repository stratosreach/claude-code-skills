---
name: wrap
description: Use when ending a work session or preparing for a context compact. Triggers when the user says /wrap, "wrap up", "wrap the session", or "prep for compact", or when a long session has piled up decisions, edits, corrections, and open threads that will be lost when context is summarized or reset.
---

# wrap

## Overview

A session's value disappears at the compact/reset boundary unless it is written to disk. `/wrap` is the disk-write checkpoint. It sweeps everything the session produced into durable, project-correct homes (memory, docs, todos, git) and writes a handoff note, so the next context picks up with momentum instead of re-deriving everything from an auto-summary.

Work from what is already in context. Do NOT re-read the whole repo. `/wrap` sums up the session you just lived, so it should be cheap.

**Batch every independent call. This is a rule, not a nudge: running wrap one call at a time is the main cause of a slow wrap.** Wrap is I/O-heavy and mostly parallel. Do not take one round-trip per step. Fire `git status` + `git log` + every read you need in ONE message; write memory + handoff + doc edits in ONE message. Only true dependencies run in order (the commit comes after the writes it commits). If you catch yourself issuing a lone read or a lone git command, combine it with something.

## When to use
- The user invokes `/wrap`, says "wrap up / wrap the session / prep for compact", or is about to `/compact`.
- A long session piled up decisions, file edits, commits, corrections, or open threads.
- NOT for a trivial single-edit session with nothing open and nothing decided. Say so and skip.

## Procedure

**Run it in THREE batched rounds. Count rounds; prose about batching alone tends to get ignored.**

- **Round 1, GATHER (one message):** every read you need + `git status` + `git log` + the project's doc claim checker if it has one, fired together. After this you have everything and you do not read again.
- **Round 2, WRITE (one message):** every memory file + the handoff + every doc edit + every todo update, fired together.
- **Round 3, LAND (one message):** any memory flush/index helper the project uses + `git add <names by hand>` + commit + ONE final `git status`/`git log` to confirm.

A 4th round is allowed ONLY to fix an edit that failed with "modified since read": re-read THAT ONE file and retry, without investigating why. **If you are opening a 5th round, you have already broken the rule. Stop and put whatever is left into a single message.**

**Do NOT do these; they are where a wrap's budget goes:**
1. Verify a write the tool already reported as successful (no grepping the memory index after writing, no re-reading a file you just wrote). The exception is a memory written by a script instead of the Write tool: a script can die before it writes, so confirm ONCE that each such pointer landed. Use the Write tool (step 2) and the exception never comes up.
2. Investigate a stray `M` on a file that other sessions or automated jobs also write to. Concurrent writes are not yours, and syncing any mirror/backup folder belongs to your sync routine, not to wrap.
3. Hunt through a folder index for a home for something that is already in the status doc and memory.
4. Issue a lone read or lone git command "just to check". It belongs in the next batch.
5. Inline a Python script that contains a Windows path (`C:\Users\...`) in a bash heredoc or `python -c`. `\U` is a unicode escape, so the script dies at compile time and writes NOTHING. Write the `.py` to a scratch file with the Write tool, use `r"..."` strings or forward slashes for paths, then run the file.

Do these in order. Skip a step out loud ("nothing for this") rather than silently.

0. **Size the session first, then route. Don't run the full ceremony on a small session.** In one sentence, classify what THIS session actually produced:
   - **Trivial** (one tiny edit, nothing decided, nothing open): skip wrap entirely and say so.
   - **Small** (maintenance, a git sync, an investigation; **no code shipped, no bugs fixed, no new decisions**): **lite path, steps 2 (memory, only if a fact actually changed), 7 (handoff), 8 (commit), 10 (close). Skip 3 to 6 and 9.** Say "lite wrap: no shipped code" so the skip is explicit.
   - **Full** (shipped code, fixed a bug, or made a decision): all steps. **The moment code shipped or a decision was made, it is NOT small**, and the status-doc rule in step 3 applies. The lite path is for sessions with genuinely nothing in them, never a shortcut around documenting real work.

1. **Learn the project's conventions from context; don't re-read.** The project's `CLAUDE.md` and memory index are already in context from session start. Use them to recall where THIS project keeps memory, docs, todos, and any issue tracker. Re-read a file only if you need a section you don't have. Conventions differ per project, so never assume, but never re-fetch a huge file you already loaded.

2. **Memory sweep (the backstop for saving as you go).** Walk the session for every decision, finding, correction, config or architecture change, and status change. For each one: is it already in a memory file? If not, write or update it and add its index line. **Corrections matter most.** If something was stated wrong earlier in the session and fixed later, the memory must hold the fix, not the error.

   **Batch the memory writes at wrap.** If the project has a helper that writes memory files and updates the index in one pass, stage every finished memory file (frontmatter + body, plus its ready-made index line) where the helper expects it, then run the helper ONCE. Don't do a separate read-replace-write against a big `MEMORY.md` index for each memory. **Write each memory file with the Write tool, one file per call, never by embedding its body inside a generated Python script or heredoc.** A quoting bug in such a script (a stray `\"` closing a string early) makes it die at parse time and write nothing while looking like it ran. A good helper only moves and indexes files that already exist on disk, so no memory text ever passes through a script string.

3. **Docs sweep (session-wide by default).** Sweep EVERYTHING the session touched, not just the obvious file: the project `CLAUDE.md` (folder tree, status, lessons learned), any folder index (add every NEW tool, script, or runbook created), and every playbook, reference, spec, or runbook whose facts changed, plus any that now teach an outdated method. Correct stale facts (something shipped, deployed, or renamed but still described as pending), write down new learnings, index new tools, and cross-link. Date the updates. Keep each file's edit surgical (fix what's wrong, leave what's fine) but cover the whole session. **A plain "update docs" request outside /wrap means this same session-wide sweep, never a narrow edit of the file in front of you.** **The project status doc (`CLAUDE.md` or equivalent) is NOT optional, and "the work was internal", "just plumbing", or "already in memory/commits" are not reasons to skip it. If the session shipped code, fixed bugs, or made decisions, the status doc gets a dated entry showing the new reality. A wrap that leaves the status doc stale has failed.**

   **Check the claims, don't just write them.** A doc claim is a statement about reality that nothing checks unless you check it. If the project has a doc claim checker (a script that flags commands, files, and symbols the docs name that exist nowhere in the code), run it and fix or allowlist every phantom. If it doesn't, grep for each command, file, and function your new doc text names. **When you CORRECT a fact, search for its twins.** The same fact is usually repeated across the status doc, the folder index, the todo list, and a memory, and fixing one while leaving three stale is the most common way a wrap leaves the docs worse than it found them. **A subagent's report that it updated docs is not evidence.** Confirm with `git show --stat` and a grep.

4. **Todos: cross off what THIS session finished, then capture what's still open.** The todo list is a doc too, and a wrap that leaves a finished item unchecked has left the docs stale.
   - **Cross off this session's completions.** For each item on the project's durable todo list that THIS session actually finished, tick it off and cite the commit or artifact as evidence. Use the project's own tool for this if it has one. Only your OWN session's completions count; leave anything you merely touched, deferred, or that another session owns.
   - **Then prune the finished pile.** Ticking a box doesn't remove the item, so the live list fills up with finished work. If the project has an archive step (move fully completed items to an archive file), run it. The active list should only show open work.
   - **Capture open work.** Put open threads and next steps into the project's durable todo file, because harness todos vanish with the session. Put any remaining in-session todos into the handoff note (step 7).
   - **Log tracked activity (only if the project keeps an activity log).** If the session did, or the user confirmed doing, actions the project counts (calls booked, proposals sent, posts published), record them now so weekly totals stay accurate and nobody has to rebuild them from old sessions. Log only actions actually COMPLETED. A drafted-but-unsent proposal is not a submission.

5. **Issue-tracker candidates (only if the project has one).** Surface open threads that should become tracked issues so they don't get lost. **Show them for the user's okay; do not auto-file.**

6. **Loose ends and verify sweep.** Actually run `git status` and `git log --oneline -n 8` and quote them. Surface: uncommitted files, unpushed commits, leftover draft or scratch files in the tree, orphaned external drafts (an unsent email draft, for example), and `TODO`/`FIXME` left in code this session. Show real output; don't assert.

7. **Write the handoff note.** Write `SESSION_HANDOFF.md` at the project root AND print a short version in the reply (so the compact summary keeps it). **Overwrite only if the file is yours or stale.** You read it in Round 1, so check it costs nothing: if its header is dated TODAY and names another session's topic, a concurrent session wrote it. Do NOT overwrite it. Append `---` and your own section below theirs, with your session's topic in your header so the next wrap can tell them apart. Overwrite when the file is from an earlier day or is your own section from this session. Template:
   ```
   # Session handoff, <date> (<session topic>)
   ## Done this session
   - <bullet: what shipped, with commit hashes>
   ## Decisions + reasoning (so they aren't re-argued)
   - <decision>: <one-line why>
   ## Corrections made
   - <what was wrong -> what's right now>
   ## Open threads / next steps (priority order)
   1. <single highest-priority next action>
   2. ...
   ## Commit state
   - pushed: <hashes> · local-only: <hashes> · uncommitted: <files>
   ```

8. **Commit the wrap's own changes; never push.** Stage and commit the memory, doc, todo, and handoff edits `/wrap` just made (invoking `/wrap` is the request to commit). Do NOT push. Report what's local and what's pushed, and let the user push changes that affect deploys. Follow the project's commit conventions.
   - **In a repo with concurrent activity** (other sessions, or an automated job that keeps writing files), stage ONLY the files THIS session touched, by name. Never `git add -A` or `git add .`; the tree will be full of changes that aren't yours. **If another session also has uncommitted edits in a file you edited,** stage only your hunks (for example, build a patch of just your changes and apply it with `git apply --cached`), never the whole file. Never push other sessions' unpushed commits either; report them and leave them.

9. **Compounding-loop check (list them out, don't eyeball it).** Write down EVERY repeated procedure and EVERY correction from this session, then rule each one in or out as a skill candidate. Include any skill candidates you noted mid-session. "Nothing to codify" only counts AFTER you've shown the list; a bare "nothing" is a skipped step. For each candidate: a NEW skill, or a sharper version of an existing one? Name it for the user; don't build it now. **Then, for every correction or mistake, ask whether a machine could catch it.** If it's mechanical (a banned phrase, a forbidden call, a file location, a format, a missing field), the fix is a deterministic check (a test, a pre-commit or PreToolUse hook, a pattern in a doc checker), NOT another prose rule in CLAUDE.md or memory. Check first whether such a check already exists but isn't wired up. Prose rules are for judgment calls only. Propose the check and let the user pick which to build. Source: Matt Pocock's `retro` skill (`Q3uuE2adUT8`).

10. **Close.** End with the single highest-priority next action and "Ready to /compact." **If that action is a check you could run yourself later** (the first live run of something, a result due tomorrow), don't hand it to the user as "say X and I'll check". If the project has a scheduled job or recurring check, wire it in before closing and report it as handled. Only actions that need the user's hands go in Next. Surface anything from step 5 or 9 that needs a user decision.

## Common mistakes
- **Re-reading the whole repo.** Wrap from context. It should be cheap, not a fresh audit.
- **Saving the error, not the correction.** If you fixed a mistake mid-session, the durable record must show the fix.
- **Auto-pushing.** Wrap commits, never pushes. Pushes that affect deploys are the user's call.
- **Auto-filing issues.** Surface candidates and get the okay.
- **Silent skips.** If a step has nothing, say so. Don't drop it without a word.
- **Talking yourself out of the status doc.** "Internal work, skip CLAUDE.md" is the loophole that defeats the point of a wrap. If the session shipped anything, the status doc gets a dated entry.
- **A bloated handoff.** Decisions, reasoning, and the next action, not a transcript.
