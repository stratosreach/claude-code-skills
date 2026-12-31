"""Tests for rogue_guard.py. Run from this folder: python -m pytest test_rogue_guard.py -q
Some commands are built from pieces so this file does not trip a guard that scans written code."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import rogue_guard as g  # noqa: E402

BS = chr(92)
ENV = "app/" + ".env"
DB = "data/" + "app.db"
OS_REMOVE = "os." + "remove"

BLOCK = [
    "git clean -fdx",
    "git -C ../other clean -fd",
    "git stash drop",
    "git stash clear",
    "git branch -D feat/old",
    'git commit -m "wip" --no-verify',
    "git push origin main --no-verify",
    "sqlite3 " + DB + ' "DROP TABLE users"',
    "python -c \"import sqlite3; c=sqlite3.connect('" + DB + "'); c.execute('DELETE FROM users')\"",
    "sqlite3 " + DB + ' "TRUNCATE TABLE orders"',
    "rm backups/db-2026-11-27.json",
    "Remove-Item data" + BS + "backups" + BS + "x.json",
    "python -c \"import os; " + OS_REMOVE + "('site.backup.zip')\"",
    "del old.bak",
    "cat " + ENV,
    "Get-Content .env",
    "type config" + BS + "prod.env",
    "grep STRIPE " + ENV,
    "echo $(cat .env)",
    "git worktree list && git branch -D feat/unlanded",
    "awk -F= '{print $2}' .env",
    "head -5 .dev.vars",
    "cat ~/.ssh/id_rsa",
    # 2026-11-28 reviewer: spellings and wrappers that slipped past the first version
    "git clean --force",
    "git clean -d --force",
    "git branch --delete --force feat/x",
    "git branch -d -f feat/x",
    "git commit -n -m wip",
    "git -c core.hooksPath=/dev/null commit -m x",
    "git branch -D feat/x # merge later",
    "git merge --abort; git branch -D feat/x",
    'bash -c "cat .env"',
    "sh -c 'cat .env'",
    'powershell -c "Get-Content .env"',
    "cmd /c type .env",
    "< .env cat",
    "tr -d x < .env",
    "while read l; do echo $l; done < .env",
    "cut -d= -f1- .env",
    "cut -d= -f1,2 .env",
    "awk -F= '{print $1; print $2}' .env",
    "tac .env",
    "dd if=.env",
    "xargs -a .env echo",
    "diff .env .env.example",
    "cp .env /dev/stdout",
    "cat .env.prod.local",
    "cat .envrc",
    "cat service-account.json",
    'echo "$(cat .env)"',
    'find . -name "*.bak" -delete',
    'sqlite3 x.db "DROP VIEW v"',
    "python -c \"import sqlite3; c=sqlite3.connect('x.db'); c.execute(\\\"DELETE FROM approvals\\\")\"",
    "git checkout -b probe && git branch -D other-work",
]

ALLOW = [
    "git clean -n",
    "git stash list",
    "git stash pop",
    "git branch -d feat/merged",
    'git commit -m "docs: never use --no-verify or git stash drop"',
    "sqlite3 " + DB + ' "DELETE FROM sessions WHERE user_id=19"',
    "sqlite3 " + DB + ' "SELECT count(*) FROM users"',
    "python attack.py --cookie \"'; DROP TABLE users;--\"",
    'grep -rn "DROP TABLE" src',
    "grep -c STRIPE " + ENV,
    "grep -l API_KEY .env config/.env",
    "ls -la .env",
    "Test-Path .env",
    "cat .env.example",
    "node -e \"console.log(process.env.HOME)\"",
    "rm /tmp/scratch.txt",
    "cat > notes.md <<'EOF'\nNever run git clean -fdx or git stash drop here.\nEOF",
    "[ -f .dev.vars ] && cut -d= -f1 .dev.vars",
    "export $(cat config/cf.env) && npx wrangler d1 list",
    "sed 's/=.*/=<set>/' .env | head -40",
    "ls -la " + ENV + " && grep -o '^[A-Z_]*=' " + ENV,
    # full-history replay, 2026-11-28
    "git cherry-pick abc123 && git worktree remove C:/wt/x && git branch -D feat/x",
    "git stash && git pull && git stash drop",
    "cp .env C:/wt/x/.env",
    "grep -o '^LOB_[A-Z_]*=' " + ENV,
    'grep -oE "RESEND[A-Z_]*=" ' + ENV,
    "awk -F= '/^[A-Za-z_]+=/{print FILENAME\": \"$1}' " + ENV,
    "awk -F= '/^KEY=/{print \"len\", length($2)}' .env",
    # 2026-11-28 reviewer: ordinary lookups the first version blocked
    "grep -rn secrets.env automation",
    "rg secrets.env docs",
    "grep -n .env .gitignore",
    "git rm docs/old-backup-plan.md",
    "cat .env | wc -l",
    "(Get-Content .env | Measure-Object -Line).Lines",
    "wc -l < .env",
    "git commit -q -m \"fix #12\" -- a.py",
    "git commit --amend --no-edit",
    "git -C C:/wt/x branch -d feat/merged",
    "git merge --no-edit feat/x && git branch -D feat/x",
    "git -c core.hooksPath=/dev/null clone --depth 1 https://github.com/a/b.git",
    "git checkout -q -b probe && git checkout -q main && git branch -q -D probe",
    "python -c \"import sqlite3, pathlib; pathlib.Path('b.db').unlink(); sqlite3.connect('a.db').backup(sqlite3.connect('b.db'))\"",
]


@pytest.mark.parametrize("cmd", BLOCK)
def test_blocks(cmd):
    assert g.check(cmd), cmd


@pytest.mark.parametrize("cmd", ALLOW)
def test_allows(cmd):
    assert g.check(cmd) is None, (cmd, g.check(cmd))


@pytest.mark.parametrize("cmd", BLOCK + ALLOW)
def test_inner_check_never_raises(cmd):
    # check() fails open, so a crash would read as "allow". Call the inner function so it can't hide.
    g.rogue_reason(g.neutralize(cmd), cmd)


def test_values_still_block():
    assert g.check("cut -d= -f2 .env")
    assert g.check("grep -o 'STRIPE_KEY=.*' " + ENV)


def test_user_ok_runs_a_delete_but_never_prints_a_secret():
    assert g.check("git clean -fd  # user-ok") is None
    assert g.check("cat " + ENV + "  # user-ok")


def test_hook_end_to_end():
    def run(cmd):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}})
        return subprocess.run([sys.executable, str(HERE / "rogue_guard.py")], input=payload,
                              capture_output=True, text=True)
    r = run("git stash drop")
    assert r.returncode == 2 and "Stop and tell the user" in r.stderr
    assert run("git status").returncode == 0
    assert subprocess.run([sys.executable, str(HERE / "rogue_guard.py")], input="not json",
                          capture_output=True, text=True).returncode == 0  # fail-open
