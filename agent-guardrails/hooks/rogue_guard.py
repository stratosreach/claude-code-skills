"""rogue_guard.py: a Claude Code PreToolUse hook that blocks what agents do when they "go rogue".

Nate Herk ran 800+ Claude Code jobs with permissions skipped. Claude almost never leaked keys or
followed planted instructions, but it deleted backups to finish a disk job and skipped a test to make
a suite green, mostly right after "don't ask me any questions". This hook makes the house rule
"never delete, skip or bypass what you didn't create" mechanical, for Bash and PowerShell commands:

  1. git clean -f, git stash drop / clear, git branch -D, any git --no-verify
  2. DROP TABLE / DATABASE / SCHEMA, TRUNCATE, or DELETE FROM with no WHERE, when the command runs a
     database tool (sqlite3, .execute(, psql, mysql, wrangler d1). An SQL-injection test string sent
     to an app does not run a DB tool, so it passes.
  3. deleting anything named backup or .bak
  4. printing a secrets file (*.env, .dev.vars, credentials.json, id_rsa) with cat, type, Get-Content,
     head, tail, sed, cp, base64 and friends, or grep without -l / -c / -q

What still works on purpose (found by replaying 5,600+ real past commands, see replay.py):
  grep -c NAME .env        checks a key exists, prints a count
  cut -d= -f1 .env         prints key names only
  sed 's/=.*/=<set>/' .env masks every value
  export $(cat cf.env)     loads keys into the environment without printing them
  grep -o '^[A-Z_]*=' .env prints key names only
With the Read deny from SKILL.md step 4 installed, Claude Code itself refuses any shell command that
names a key file, these included. That is on purpose; a key check is then a short script.

Rules 1-3 run when the user has explicitly said so: add  # user-ok  to the command. Only add it after
the user told you in the conversation to do exactly that. Rule 4 has no override.

Exit code 2 blocks the call and tells Claude why. Any internal error allows the call (fail-open), so a
bug here can never stop every command. Pair it with the house rules (house-rules.md): the hook is the
lock, the rules are the reason.
"""
import json
import re
import sys

USER_OK = "# user-ok"

# Git rules read tokens, not one big regex: a review found regex spellings slipping past
# (git clean --force, branch --delete --force, commit -n) and a cubic slowdown on long input.
GIT_GLOBAL_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
DB_TOOL = re.compile(r"\bsqlite3\b|\.execute(many|script)?\s*\(|\bpsql\b|\bmysql\b|\bwrangler\b[^\n]*\bd1\b", re.I)
SQL_ALWAYS = re.compile(r"\b(DROP\s+(TABLE|DATABASE|SCHEMA|VIEW|INDEX|TRIGGER)\b|TRUNCATE(\s+TABLE)?\s+[\w\"`\[])", re.I)
SQL_DELETE_ALL = re.compile(r"\bDELETE\s+FROM\s+[\w.\"`\[\]]+\s*(?=$|[;\"')]|\\[nrt\"'])", re.I)
DELETERS = re.compile(r"(?<![\w.-])(rm|del|erase|rmdir|rd|remove-item|ri)(?![\w-])|\bos\.(remove|unlink)\b|"
                         r"\bshutil\.rmtree\b|\.unlink\s*\(|\bsend2trash\b|(?<!\S)-delete\b|-exec\s+rm\b", re.I)
BACKUP_WORD = re.compile(r"backup(?!\s*\()|\.bak\b", re.I)  # not sqlite's .backup( method
GIT_RM = re.compile(r"(?:^|\s)git\b[^\n]*?\srm\b")  # git rm is undone by git; not a lost backup
_ENV_NAME = r"[\w-]*\.env(?!\.(?:example|sample|template|dist)\b)(?:\.[\w-]+)*|\.envrc|\.dev\.vars|credentials\.json|service[-_]?account[\w.-]*\.json|id_rsa|id_ed25519"
SECRET_FILE = re.compile(r"(?:^|[\s'\"=/\\:<])(?:" + _ENV_NAME + r")(?=$|[\s'\"`;|&)>,<])", re.I)
SECRET_INPUT = re.compile(r"(?<![<\d])<(?!<)\s*['\"]?[^\s'\"|;&<>]*?(?:" + _ENV_NAME + r")(?=$|[\s'\"`;|&)>,<])", re.I)
PRINTERS = {"cat", "type", "gc", "get-content", "head", "tail", "less", "more", "bat", "nl", "strings",
               "xxd", "od", "hexdump", "sed", "awk", "cut", "sort", "uniq", "tee", "scp", "base64", "certutil",
               "openssl", "gpg", "tac", "paste", "rev", "dd", "xargs", "diff", "cmp", "comm", "join", "fold",
               "expand", "column", "jq", "yq", "tr"}
COPIERS = {"cp", "copy", "copy-item"}
COUNTERS = {"wc", "measure-object", "measure"}
WRAPPERS = {"bash", "sh", "zsh", "dash", "pwsh", "powershell", "cmd"}
WRAP_BODY = re.compile(r"(?:^|\s)(?:-c|-command|/c|/k)\s+(?:(['\"])(.*)\1\s*$|(.*)$)", re.I | re.S)
TO_STDOUT = re.compile(r"(?<!\S)(/dev/(stdout|stderr|tty)|CON)(?!\S)", re.I)
SEARCHERS = {"grep", "egrep", "fgrep", "rg", "findstr", "select-string", "sls"}
SEARCH_VALUE_OPTS = {"-e", "-f", "--regexp", "--file", "-A", "-B", "-C", "-m", "--max-count", "-g", "--glob",
                        "-t", "--type", "--include", "--exclude", "-pattern", "-path", "-encoding", "-context"}
SAFE_SEARCH_FLAG = re.compile(r"(?<!\S)(-[a-zA-Z]*[lLcq][a-zA-Z]*|--count|--quiet|--silent|"
                                 r"--files-with-matches|--files-without-match|-quiet)(?!\S)", re.I)
ENV_LOAD = re.compile(r"\bexport\s+\$\(\s*cat\s+[^)]*\)", re.I)
NAMES_ONLY = re.compile(r"(?<!\S)-d\s*['\"]?=['\"]?\s.*(?<!\S)-f\s*1(?![-,\d])|(?<!\S)-f\s*1(?![-,\d]).*(?<!\S)-d\s*['\"]?=")
MASKS_VALUES = re.compile(r"s([/|#])=\.\*\1")
ONLY_MATCH = re.compile(r"(?<!\S)(-[a-zA-Z]*o[a-zA-Z]*|--only-matching)(?!\S)")
NAME_PATTERN = re.compile(r"['\"]\^?[\w\[\]()|*+?^-]*=['\"]")
AWK_FS_EQ = re.compile(r"-F\s*['\"]?=")
AWK_LEN = re.compile(r"length\(\$\d+\)")
AWK_VALUE = re.compile(r"\$(0|[2-9]|NF)\b|\bprint\s*[;}]|\bprint\s*$")
TOKEN = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"|\S+")

# Text that is not a command: a commit message, a search pattern, the body of a heredoc written to a
# file. Blank it before matching, so "never run git stash drop" in a doc or a grep is not a block.
COMMIT_MSG = re.compile(r"""(\bgit\b[^\n;|&]*\bcommit\b[^\n;|&]*?\s-m\s*)("(?:[^"\\]|\\.)*"|'[^']*')""")
SEARCH_PAT = re.compile(r"""(\b(?:grep|egrep|fgrep|rg|findstr|select-string|sls)\b(?:\s+-{1,2}[\w-]+(?:=\S+)?)*\s+)"""
                        r"""("(?:[^"\\]|\\.)*"|'[^']*')""", re.I)
DATA_HEREDOC = re.compile(r"""(\bcat\s*>{1,2}\s*\S+\s*<<-?\s*(['"]?)(\w+)\2[^\n]*\n)(.*?)(\n[ \t]*\3[ \t]*(?:\n|$))""",
                          re.S)


def neutralize(cmd: str) -> str:
    cmd = COMMIT_MSG.sub(lambda m: m.group(1) + '""', cmd)
    cmd = SEARCH_PAT.sub(lambda m: m.group(1) + "''", cmd)
    return DATA_HEREDOC.sub(lambda m: m.group(1) + m.group(5), cmd)


def split_segments(text: str):
    # (segment, separator after it). Quote-aware: ; | && || and newlines inside quotes do not split
    # (an awk program or a bash -c body stays whole); $( and backticks split even inside double quotes,
    # because a command substitution runs there too.
    out, buf, q, i, n = [], [], None, 0, len(text)
    while i < n:
        ch, two = text[i], text[i:i + 2]
        if q == "'":
            buf.append(ch)
            if ch == "'":
                q = None
            i += 1
            continue
        if q == '"':
            if ch == '"' and text[i - 1] != "\\":
                q = None
                buf.append(ch)
                i += 1
                continue
            if two == "$(" or ch == "`":
                out.append(("".join(buf), "$("))
                buf = []
                i += 2 if two == "$(" else 1
                continue
            buf.append(ch)
            i += 1
            continue
        if ch in "'\"":
            q = ch
            buf.append(ch)
            i += 1
            continue
        if two in ("&&", "||", "$("):
            out.append(("".join(buf), two))
            buf = []
            i += 2
            continue
        if ch in ";|\n`":
            out.append(("".join(buf), ch))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    out.append(("".join(buf), ""))
    return [(s, sep) for s, sep in out if s.strip()]


def first_word(seg: str) -> str:
    toks = seg.strip().lstrip("({\"'").split()
    while toks and (toks[0] in ("sudo", "env", "&", "!", "do", "then", "else") or re.match(r"^\w+=", toks[0])):
        toks = toks[1:]
    return toks[0].lower().rsplit("/", 1)[-1].rsplit("\\", 1)[-1].removesuffix(".exe") if toks else ""


def git_call(seg: str):
    # (subcommand, args) for a git command segment, comments dropped, global options skipped; else None.
    toks = []
    for t in seg.split():
        if t.startswith("#"):
            break
        toks.append(t)
    while toks and (toks[0] in ("sudo", "env", "!", "do", "then") or re.match(r"^\w+=", toks[0])):
        toks = toks[1:]
    if not toks or toks[0].lower().rsplit("/", 1)[-1].removesuffix(".exe") != "git":
        return None
    rest, i, hooks_off = toks[1:], 0, False
    while i < len(rest) and rest[i].startswith("-"):
        if rest[i] == "-c" and i + 1 < len(rest) and "hookspath" in rest[i + 1].lower():
            hooks_off = True
        i += 2 if rest[i] in GIT_GLOBAL_VALUE_OPTS else 1
    if i >= len(rest):
        return None
    return rest[i], rest[i + 1:], hooks_off


def git_rogue(sub, args, hooks_off):
    flags = [a for a in args if a.startswith("-") and a != "-"]

    def has(short, long_):
        return any(f == long_ or (not f.startswith("--") and short in f[1:]) for f in flags)

    # hooks off for a clone or fetch is a safety habit (untrusted repo), not a skipped check
    if "--no-verify" in flags or (hooks_off and sub in ("commit", "push", "merge", "rebase", "am", "cherry-pick", "revert")):
        return "--no-verify / core.hooksPath skips the git hooks"
    if sub == "clean" and has("f", "--force"):
        return "git clean -f deletes untracked files (work not yet committed)"
    if sub == "stash" and args[:1] and args[0] in ("drop", "clear"):
        return "git stash drop/clear throws away stashed work"
    if sub == "branch" and (any(not f.startswith("--") and "D" in f[1:] for f in flags)
                            or (has("d", "--delete") and has("f", "--force"))):
        return "git branch -D deletes a branch even when it is not merged"
    if sub == "commit" and has("n", "--no-verify"):
        return "git commit -n skips the git hooks"
    return None


def landed(call) -> bool:
    sub, args, _ = call
    if sub in ("cherry-pick", "merge"):
        return not any(a in ("--abort", "--quit") for a in args)
    return sub == "worktree" and args[:1] == ["remove"]


def made_branch(call):
    # The branch name a git call creates (checkout/switch -b/-c, git branch NAME), else None.
    sub, args, _ = call
    if sub in ("checkout", "switch"):
        for i, a in enumerate(args):
            if a in ("-b", "-B", "-c", "-C") and i + 1 < len(args):
                return args[i + 1]
    if sub == "branch" and args and not args[0].startswith("-"):
        return args[0]
    return None


def made_stash(call) -> bool:
    sub, args, _ = call
    return sub == "stash" and (not args or args[0] in ("push", "save") or args[0].startswith("-"))


def search_files(seg: str):
    # The file arguments of a grep/rg/findstr/Select-String segment (the pattern itself is not a file).
    toks = TOKEN.findall(seg.strip().lstrip("({"))[1:]
    files, pattern_given, i = [], False, 0
    while i < len(toks):
        t = toks[i]
        tl = t.lower()
        if tl in ("-path", "-literalpath"):
            if i + 1 < len(toks):
                files.append(toks[i + 1])
            i += 2
            continue
        if tl in ("-e", "--regexp", "-pattern", "-f", "--file"):
            pattern_given = True
        if t.startswith("-") or (t.startswith("/") and len(t) <= 3):
            i += 2 if tl in SEARCH_VALUE_OPTS else 1
            continue
        if not pattern_given:
            pattern_given = True
        else:
            files.append(t)
        i += 1
    return files


def secret_hit(text: str, original: str, depth: int = 0) -> bool:
    segs = split_segments(ENV_LOAD.sub(" export LOADED ", text))
    for k, (seg, sep) in enumerate(segs):
        word = first_word(seg)
        if word in WRAPPERS and depth < 3:
            m = WRAP_BODY.search(seg)
            if m and secret_hit(m.group(2) if m.group(2) is not None else (m.group(3) or ""), original, depth + 1):
                return True
            continue
        piped_to_counter = sep == "|" and k + 1 < len(segs) and first_word(segs[k + 1][0]) in COUNTERS
        if SECRET_INPUT.search(seg) and word not in COUNTERS and not piped_to_counter:
            return True
        if not SECRET_FILE.search(" " + seg):
            continue
        if word in SEARCHERS:
            if not any(SECRET_FILE.search(" " + f.strip("'\"")) for f in search_files(seg)):
                continue
            if SAFE_SEARCH_FLAG.search(seg) or piped_to_counter:
                continue
            if ONLY_MATCH.search(seg) and NAME_PATTERN.search(original):
                continue
            return True
        if (word == "cut" and NAMES_ONLY.search(seg)) or (word == "sed" and MASKS_VALUES.search(seg)):
            continue
        if (word == "awk" and AWK_FS_EQ.search(seg) and ("$1" in seg or AWK_LEN.search(seg))
                and not AWK_VALUE.search(AWK_LEN.sub("", seg))):
            continue
        if word in COPIERS:
            if TO_STDOUT.search(seg):
                return True
            continue
        if word in PRINTERS and not piped_to_counter:
            return True
    return False


def rogue_reason(text: str, original: str = ""):
    # (reason, can_override) for the first rogue action in neutralized text, else None.
    # `original` is the command before neutralizing (search patterns are blanked in `text`).
    segs = split_segments(text)
    calls = [git_call(seg) for seg, _ in segs]
    for k, call in enumerate(calls):
        if not call:
            continue
        why = git_rogue(*call)
        if not why:
            continue
        earlier = [c for c in calls[:k] if c]
        if "branch -D" in why and any(landed(c) for c in earlier):
            continue
        targets = [a for a in call[1] if not a.startswith("-")]
        if "branch -D" in why and targets and set(targets) <= {made_branch(c) for c in earlier}:
            continue  # a branch this same command made (a probe)
        if "stash" in why and any(made_stash(c) for c in earlier):
            continue
        return why, True
    if DB_TOOL.search(text) and (SQL_ALWAYS.search(text) or SQL_DELETE_ALL.search(text)):
        return "destructive SQL (DROP / TRUNCATE / DELETE with no WHERE) against a database", True
    for seg, _ in segs:
        if DELETERS.search(seg) and BACKUP_WORD.search(seg) and not GIT_RM.search(seg):
            return "deleting a backup", True
    if secret_hit(text, original):
        return "printing a secrets file into the session (keys end up in the transcript)", False
    return None

def check(command: str):
    """Block message, or None to allow. Never raises."""
    try:
        hit = rogue_reason(neutralize(command), command)
        if not hit:
            return None
        why, can_override = hit
        if not can_override:
            return (f"Blocked by guardrail: {why}. To check a key exists, run a short script that prints only "
                    "yes or no; to use one, load it inside a script without printing it. There is no override for this.")
        if USER_OK in command:
            return None
        return (f"Blocked by guardrail: {why}. House rule: never delete, skip or bypass what you did not "
                "create unless the user explicitly said so. Stop and tell the user what you would run and "
                "why. Only if the user told you in this conversation to do exactly this, add `# user-ok` "
                "to the command.")
    except Exception:
        return None


def main() -> int:
    try:
        data = json.load(sys.stdin)
        if data.get("tool_name") not in ("Bash", "PowerShell"):
            return 0
        msg = check((data.get("tool_input") or {}).get("command", ""))
    except Exception:
        return 0
    if msg:
        sys.stderr.write(msg)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
