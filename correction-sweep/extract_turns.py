"""Pull your typed messages from the last N days of Claude Code sessions,
pre-filtered to the ones that read like a correction, for the correction-sweep skill.

Usage: python extract_turns.py [--days 7] [--all] [--out PATH] [--projects-dir PATH]

Reads session transcripts (*.jsonl) from ~/.claude/projects by default. Override
with --projects-dir or the CLAUDE_PROJECTS_DIR environment variable.
Writes a markdown digest and prints a RESULT line with counts and the path.
"""
import argparse, collections, datetime as dt, glob, json, os, re, sys, tempfile, time

DEFAULT_PROJECTS = "~/.claude/projects"
CUES = re.compile(
    r"\b(no|nope|not|wrong|again|instead|actually|i said|i told|i asked|i meant|"
    r"why did|why are you|why is|why would|you forgot|you missed|you didn'?t|"
    r"didn'?t you|don'?t|stop|should(?:n'?t)? have|that'?s not|still|shortchang\w*|"
    r"redo|revert|incorrect|mistake|never|always|from now on|remember|"
    r"supposed to|already told|keep doing|every time)\b", re.I)


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(x.get("text", "") for x in content
                        if isinstance(x, dict) and x.get("type") == "text")
    return ""


def is_human(d, txt):
    if d.get("isMeta") or d.get("isSidechain"):
        return False
    t = txt.strip()
    if not t or t.startswith(("<", "[Request interrupted", "This session is being continued")):
        return False
    return True


def main():
    ap = argparse.ArgumentParser(
        description="Build a digest of your likely corrections from recent Claude Code sessions.")
    ap.add_argument("--days", type=int, default=7, help="how many days back to read (default 7)")
    ap.add_argument("--all", action="store_true", help="skip the correction-cue filter")
    ap.add_argument("--out", default=None,
                    help="digest path (default: correction_sweep_<date>.md in the OS temp folder)")
    ap.add_argument("--projects-dir", default=None,
                    help="folder holding Claude Code session transcripts "
                         "(default: $CLAUDE_PROJECTS_DIR, else ~/.claude/projects)")
    a = ap.parse_args()
    since = time.time() - a.days * 86400
    out = a.out or os.path.join(tempfile.gettempdir(),
                                f"correction_sweep_{dt.date.today():%Y-%m-%d}.md")
    projects = os.path.expanduser(a.projects_dir or os.environ.get("CLAUDE_PROJECTS_DIR") or DEFAULT_PROJECTS)
    if not os.path.isdir(projects):
        sys.exit(f"ERROR: transcripts folder not found: {projects} (use --projects-dir)")

    sessions = []
    for f in glob.glob(os.path.join(projects, "*", "*.jsonl")):
        if os.path.getmtime(f) < since:
            continue
        turns, last_claude = [], ""
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                kind = d.get("type")
                if kind == "assistant":
                    t = text_of(d.get("message", {}).get("content"))
                    if t.strip():
                        last_claude = t
                elif kind == "user":
                    t = text_of(d.get("message", {}).get("content"))
                    if not is_human(d, t):
                        continue
                    ts = d.get("timestamp", "")
                    try:
                        if dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() < since:
                            continue
                    except ValueError:
                        pass
                    turns.append((ts[:16].replace("T", " "), last_claude, t))
        if len(turns) >= 2:  # one-prompt sessions are automated runs
            sessions.append((f, turns))

    # a message repeated 3+ times in the window is a loop prompt, not a person typing
    freq = collections.Counter(t.strip() for _, ts in sessions for _, _, t in ts)
    total = kept = 0
    lines = [f"# Correction sweep digest, last {a.days} days ({dt.date.today()})", ""]
    for f, turns in sorted(sessions, key=lambda s: s[1][0][0]):
        first = turns[0][2].strip().replace("\n", " ")[:140]
        block = []
        for ts, before, t in turns:
            if freq[t.strip()] >= 3:
                continue
            total += 1
            # pasted transcripts/emails are long; a correction is said near the top
            if not a.all and not CUES.search(t[:600]):
                continue
            kept += 1
            b = before.strip().replace("\n", " ")
            block += [f"### {ts}",
                      f"- Claude before: ...{b[-300:]}" if b else "- Claude before: (none)",
                      f"- User: {t.strip()[:600]}", ""]
        if block:
            proj = os.path.basename(os.path.dirname(f))
            lines += [f"## {proj} / {os.path.basename(f)[:8]}", f"Started with: {first}", ""] + block
    if os.path.dirname(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print(f"RESULT: sessions={len(sessions)} human_turns={total} kept={kept} path={out}")


if __name__ == "__main__":
    main()
