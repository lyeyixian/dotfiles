#!/usr/bin/env python3
# Intent: the hook asks before a call that names ~/srv/journal or journal.db, or
# pictures the Journal panel, and stays quiet otherwise. It runs against a
# made-up HOME so no check goes near a real journal.
# Run: python3 claude/.claude/journal-guard.test.py
import json
import os
import subprocess
import sys
import tempfile

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "journal-guard.py")


def cases(HOME):
    def shell(want, command, cwd=HOME):
        return (want, command, "Bash", cwd, {"command": command})

    return [
        ('asks', 'read the file', 'Read', '/tmp', {'file_path': f"{HOME}/srv/journal/journal.db"}),
        ('asks', 'path through another folder', 'Read', f"{HOME}/srv/actual", {'file_path': '../journal/journal.db'}),
        ('asks', 'read through a symlink', 'Read', '/tmp', {'file_path': f"{HOME}/shortcut/notes"}),
        ('asks', 'write into the folder', 'Write', '/tmp', {'file_path': f"{HOME}/srv/journal/x", 'content': 'made up'}),
        ('asks', 'search the folder', 'Grep', '/tmp', {'pattern': 'made', 'path': f"{HOME}/srv/journal"}),
        ('asks', 'search all of ~/srv', 'Grep', '/tmp', {'pattern': 'made', 'path': f"{HOME}/srv"}),
        ('asks', 'glob under ~/srv', 'Glob', '/tmp', {'pattern': '**/*', 'path': f"{HOME}/srv"}),
        ('asks', 'glob for the file name', 'Glob', HOME, {'pattern': '**/journal.db'}),
        shell('asks', 'sqlite3 ~/srv/journal/journal.db .dump', '/tmp'),
        shell('asks', 'ls "$HOME/srv/journal"', '/tmp'),
        shell('asks', 'cat ${HOME}/srv//journal/*', '/tmp'),
        shell('asks', "ssh server 'ls srv/journal'", '/tmp'),
        shell('asks', 'cp -r ~/srv /tmp/x', '/tmp'),
        shell('asks', 'rsync -a ~/srv/ backup:/x', '/tmp'),
        shell('asks', 'tar czf /tmp/a.tgz .', f"{HOME}/srv"),
        shell('asks', 'grep -r made ~/srv', '/tmp'),
        shell('asks', 'cd ~/srv && sqlite3 journal/journal.db .dump', '/tmp'),
        shell('asks', 'cd ~/srv && cat journal/*', '/tmp'),
        shell('asks', 'find ~ -name journal.db -exec cat {} +', '/tmp'),
        shell('asks', 'cat ~/srv/j*/*', '/tmp'),
        shell('asks', 'cat ~/s??/*/*', '/tmp'),
        shell('asks', 'cat ~/srv/{actual,journal}/*', '/tmp'),
        shell('asks', 'cd ~/srv; head j*/*', '/tmp'),
        shell('asks', 'cat *', f"{HOME}/srv/journal"),
        shell('asks', 'infinitary-panel-axi capture --id journal'),
        shell('asks', 'infinitary-panel-axi capture --id="journal"'),
        shell('asks', 'for p in journal; do infinitary-panel-axi capture --id "$p"; done'),
        shell('asks', 'infinitary-panel-axi capture --id usage; infinitary-panel-axi capture --id journal'),
        ('asks', 'panel picture as a tool call', 'mcp__infinitary__capture_panel', '/tmp', {'id': 'journal'}),

        shell('lets', 'ls ~/srv'),
        shell('lets', 'ls ~/srv/actual'),
        shell('lets', 'ls ~/srv/actual/*'),
        shell('lets', 'cp -r ~/srv/actual /tmp/y'),
        shell('lets', 'ls ~/repo/journal-inbox/src'),
        shell('lets', 'cat ~/repo/journal*/README.md'),
        shell('lets', 'journalctl -n 5'),
        shell('lets', 'infinitary-panel-axi capture --id usage'),
        shell('lets', 'infinitary-panel-axi capture --help'),
        shell('lets', 'infinitary-panel-axi lint'),
        ('lets', 'picture tool, another panel', 'mcp__infinitary__capture_panel', '/tmp', {'id': 'usage'}),
        ('lets', 'edit a file that mentions the journal', 'Write', f"{HOME}/repo", {'file_path': 'notes.md', 'content': 'entries live in ~/srv/journal/journal.db'}),
        ('lets', 'glob for sources from home', 'Glob', HOME, {'pattern': '**/*.ts'}),
    ]


def answer(home, tool, cwd, given):
    """What the hook says to one call: asks, lets, or what went wrong."""
    call = {"hook_event_name": "PreToolUse", "tool_name": tool, "cwd": cwd, "tool_input": given}
    try:
        run = subprocess.run([GUARD], input=json.dumps(call), capture_output=True,
                             text=True, env={**os.environ, "HOME": home})
    except OSError as error:
        return f"did not start: {error}"
    if run.returncode != 0:
        return f"exit {run.returncode}"
    if not run.stdout:
        return "lets"
    decision = json.loads(run.stdout)["hookSpecificOutput"]["permissionDecision"]
    return "asks" if decision == "ask" else decision


def main():
    failed = 0
    with tempfile.TemporaryDirectory() as home:
        for folder in ("srv/journal", "srv/actual", "repo/journal-inbox/src"):
            os.makedirs(os.path.join(home, folder))
        with open(os.path.join(home, "srv/journal/journal.db"), "w") as made_up:
            made_up.write("made-up entry\n")
        os.symlink(os.path.join(home, "srv/journal"), os.path.join(home, "shortcut"))
        for want, label, tool, cwd, given in cases(home):
            got = answer(home, tool, cwd, given)
            if got == want:
                print(f"ok   {want}  {label}")
            else:
                print(f"FAIL {want}  {label} (got {got})")
                failed += 1
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
