r"""PreToolUse guard for Python source typed into a Bash / PowerShell command.

Why (2026-11-28): Python escapes in inline scripts broke 5 times in one session: a C:\Users path died
as a \U unicode escape, a \f in a path became a form feed, \r\n\t in a JS regex became real control
characters inside the file being written, a \n landed as a literal. Root cause found the same day:
the Bash tool HALVES every \\ to \ before bash runs the command, even inside single quotes and a
quoted <<'EOF' heredoc, so "double the backslash" never works there. PowerShell keeps backslashes
as typed. The fix is always the same: write the script to a .py file with the Write tool (it keeps
every character) and use forward slashes or r'' strings, then run the file.

Rules (deterministic, fail-open on any error):
  BLOCK (exit 2): a single-backslash Windows path inside a non-raw string, in the text Python will
                  actually see, when a backslash in it starts a real escape: C:\Users fails to compile
                  (\U \N \x \u), C:\wt\freebie-follows silently changes (\t \f \r \n \v \a \b \0).
                  C:\wt\site-rebuild is left alone (\w \s stay as typed).
  WARN  (allowed, Claude gets a note): the script writes a file AND has \r \t \f \v \a \b \U \u \x \N \0
                  escapes in non-raw strings, so those reach the file as control characters.
Scanned: python -c "...", python - <<EOF, cat > x.py <<EOF / any heredoc whose line names python or .py,
and PowerShell here-strings piped into python -.
Override either rule: put  # raw-ok  in the command.
"""
import json
import re
import sys

OVERRIDE = re.compile(r"#\s*raw-ok\b")
PY = r"(?<![\w/.\\-])(?:python3?|py)(?:\.exe)?"
C_FLAG = re.compile(PY + r"\b[^\n|;&]*?\s-c\s")
HEREDOC = re.compile(r"^([^\n]*?)<<-?\s*(['\"]?)(\w+)\2([^\n]*)\n(.*?)\n[ \t]*\3[ \t]*(?:\n|$)", re.S | re.M)
NAMES_PY = re.compile(PY + r"\b|\.py\b")
PIPE_IN = re.compile(r"\|\s*" + PY + r"\b(?:\s+-[A-Za-z]*)*\s+-(?:\s|$)")
# a real path: C:\Users, C:\tmp ... or a drive with 2+ backslash segments; never Python like "as p:\n"
DRIVE = re.compile(r"(?<![\w])[A-Za-z]:\\(?:(?:Users|Program Files|ProgramData|Windows|tmp|wt)\b|[\w.$-]+\\(?![\\/]))")
# \n alone is almost always meant; these are the ones that broke written files (a JS regex \r\t, \f in a path)
ESCAPE = re.compile(r"(?<!\\)\\[rtfvabUuxN0]")
PATH_TEXT = re.compile(r"[A-Za-z]:\\[^\s'\"`,;()]*")
# escapes Python acts on: \U \u \N \x fail to compile, the rest silently become other characters.
# Others (\w \s \l in C:\wt\site-rebuild) stay as typed, so a path made only of those is left alone.
REAL_ESC = re.compile(r"\\[UuNxtfrnvab0-7]")
WRITES = re.compile(r"write_text\(|\.write\(|open\([^)]*['\"][wa]")


def _quoted_arg(cmd: str, i: int) -> str:
    """The -c script: up to its closing quote, so shell text after it (a PowerShell path) is not scanned."""
    while i < len(cmd) and cmd[i] in " \t":
        i += 1
    if i >= len(cmd) or cmd[i] not in "'\"":
        return cmd[i:].split("\n")[0]
    q, j = cmd[i], i + 1
    while j < len(cmd):
        if cmd[j] == q and cmd[j - 1] not in "\\`":
            break
        j += 1
    return cmd[i + 1:j]


def regions(cmd: str) -> list[str]:
    """The text Python will see as source, as best a regex can tell."""
    out = []
    for m in HEREDOC.finditer(cmd):
        if NAMES_PY.search(m.group(1) + m.group(4)):
            out.append(m.group(5))
    m = C_FLAG.search(cmd)
    if m:
        out.append(_quoted_arg(cmd, m.end()))
    m = PIPE_IN.search(cmd)
    if m and not out:
        out.append(cmd[:m.start()])  # PowerShell here-string or echo piped into python -
    return [re.sub(r"\\\r?\n", " ", r) for r in out]  # drop shell line continuations


def is_raw(text: str, pos: int) -> bool:
    """True when the string literal holding pos is an r'' / rb'' / fr'' string."""
    line_start = text.rfind("\n", 0, pos) + 1
    i = max(text.rfind("'", line_start, pos), text.rfind('"', line_start, pos))
    if i < 0:
        i = max(text.rfind("'''", 0, pos), text.rfind('"""', 0, pos))  # triple-quoted block opened earlier
        if i < 0:
            return False
    while i > 0 and text[i - 1] in "'\"":
        i -= 1
    prefix = text[max(0, i - 2):i].lower()
    return "r" in prefix and not prefix[-1:].isspace()


def check(cmd: str, shell: str = "Bash"):
    """Returns ("block"|"warn"|None, message)."""
    if not cmd or OVERRIDE.search(cmd):
        return None, ""
    if shell == "Bash":
        cmd = cmd.replace("\\\\", "\\")  # what bash actually receives: the Bash tool halves every \\
    regs = regions(cmd)
    for r in regs:
        for m in DRIVE.finditer(r):
            path = PATH_TEXT.match(r, m.start()).group(0)
            bad = sorted(set(REAL_ESC.findall(path)))
            if bad and not is_raw(r, m.start()):
                return "block", (
                    f"Python in this command will see a Windows path with single backslashes ({path[:40]!r}); "
                    f"{bad} in it are escapes. "
                    r"Python reads \U \N \x as escapes (compile error, nothing runs) and \t \f \r as control "
                    r"characters (silently wrong). In the Bash tool, typing \\ does not help: the tool turns every "
                    r"\\ into \ before bash runs, even inside a quoted heredoc. Write the script to a .py file in "
                    "the scratchpad with the Write tool, use forward slashes (C:/Users/...) or r'' strings, then "
                    "run the file. If the path is already safe, add a  # raw-ok  comment to the command.")
    for r in regs:
        if WRITES.search(r):
            hits = sorted({m.group(0) for m in ESCAPE.finditer(r) if not is_raw(r, m.start())})
            if hits:
                return "warn", (
                    f"Heads up: this inline Python writes a file and has backslash escapes {hits} in non-raw "
                    "strings (as Python will see them). Python turns them into real control characters before "
                    "the text reaches the file. If the file should hold the literal backslash (a JS regex, a "
                    "Windows path), check the written file now; next time write the script with the Write tool "
                    "and use r'' strings.")
    return None, ""


def main() -> int:
    try:
        data = json.load(sys.stdin)
        tool = data.get("tool_name")
        if tool not in ("Bash", "PowerShell"):
            return 0
        kind, msg = check((data.get("tool_input") or {}).get("command", ""), tool)
    except Exception:
        return 0  # fail-open: never brick every shell call
    if kind == "block":
        sys.stderr.write(msg)
        return 2
    if kind == "warn":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": msg}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
