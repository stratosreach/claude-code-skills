"""Replay a guard over every Bash/PowerShell command in your own Claude Code history, before you turn
it on. Tests show a rule catches what you thought of; a replay shows what it would block in your real
work. On my history the replay found 11 false blocks that a 47-test suite had passed.

    python replay.py hooks/rogue_guard.py            # what rogue_guard would block
    python replay.py hooks/rogue_guard.py --limit 40 # show more examples

The guard file must define check(command) -> message or None (rogue_guard.py does), or
check(command) -> (kind, message) (inline_python_guard.py does). Nothing is run; commands are only
read from the transcripts in ~/.claude/projects/*/*.jsonl.
"""
import importlib.util
import json
import sys
from pathlib import Path


def load(path: str):
    spec = importlib.util.spec_from_file_location("guard_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def commands():
    for f in sorted((Path.home() / ".claude" / "projects").glob("*/*.jsonl")):
        with f.open(encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if '"tool_use"' not in line:
                    continue
                try:
                    content = json.loads(line).get("message", {}).get("content", [])
                except Exception:
                    continue
                for c in content if isinstance(content, list) else []:
                    if c.get("type") == "tool_use" and c.get("name") in ("Bash", "PowerShell"):
                        cmd = (c.get("input") or {}).get("command", "")
                        if cmd:
                            yield c["name"], cmd


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    guard = load(argv[0])
    limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else 15
    seen, hits = 0, []
    for shell, cmd in commands():
        seen += 1
        try:
            out = guard.check(cmd, shell) if "shell" in guard.check.__code__.co_varnames else guard.check(cmd)
        except Exception as exc:  # a crash here is a bug in the guard: show it
            hits.append((f"CRASH {type(exc).__name__}: {exc}", cmd))
            continue
        msg = out[1] if isinstance(out, tuple) and out[0] else (out if isinstance(out, str) else None)
        if msg:
            hits.append((msg, cmd))
    print(f"replayed {seen} commands; the guard would act on {len(hits)}")
    for msg, cmd in hits[:limit]:
        one = cmd.replace("\n", " / ")[:200].encode("ascii", "replace").decode()
        print(f"- {msg[:90]}\n    {one}")
    print("\nEach hit is either a real catch or a false block. Fix false blocks before turning the guard on.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
