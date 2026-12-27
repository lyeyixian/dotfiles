#!/usr/bin/env -S python3 -I
# PreToolUse hook: asks before a call that names ~/srv/journal or journal.db, or
# pictures the Journal panel. It reads the words of a call, not what the call
# does, so a name built at run time gets through. It only ever asks.
# One file on purpose: Infinitary runs a kept copy of the script the hook names.
import fnmatch
import json
import os
import re
import sys

HOME = os.path.expanduser("~")
JOURNAL = HOME + "/srv/journal"
# Both spellings, for a home folder behind a symlink.
TARGETS = {JOURNAL, os.path.realpath(JOURNAL)}
NAMED = re.compile(r"srv/+journal(?![\w-])|(?<![\w-])journal\.db(?!\w)")


def braces(word):
    found = re.search(r"\{([^{}]*,[^{}]*)\}", word)
    if not found:
        return [word]
    head, tail = word[:found.start()], word[found.end():]
    return [out for part in found[1].split(",") for out in braces(head + part + tail)]


def full(word, base):
    word = re.sub(r"\$\{HOME\}|\$HOME\b", lambda _: HOME, word)
    return os.path.normpath(os.path.join(base, os.path.expanduser(word)))


def reaches(path, target):
    """Whether a path, which may hold a star, can name the folder or a file in it."""
    parts, wanted = path.split("/"), target.split("/")
    for i, name in enumerate(wanted):
        if i >= len(parts):
            return False
        if parts[i] == "**":
            # Only from ~/srv down: a star pair from the home folder is an everyday search.
            return i >= len(wanted) - 1
        if not fnmatch.fnmatchcase(name, parts[i]):
            return False
    return True


def inside(word, base):
    for each in braces(word):
        path = full(each, base)
        spellings = [path] if re.search(r"[*?\[]", path) else [path, os.path.realpath(path)]
        if any(reaches(p, t) for p in spellings for t in TARGETS):
            return True
    return False


def command_names_it(command, cwd):
    words = [re.sub(r"[\"'\\]", "", w) for w in re.split(r"[\s;&|<>()=`]+", command)]
    words = [w for w in words if w and "\0" not in w]
    bases = [cwd] + [full(words[i + 1], cwd) for i, w in enumerate(words[:-1]) if w in ("cd", "pushd", "-C")]
    if any(inside(w, b) for w in words for b in bases):
        return True
    # A command that reads a whole tree takes the journal along with ~/srv.
    reads_tree = (
        {"cp", "rsync", "scp", "tar", "zip", "rg"} & set(words)
        or ("grep" in words and any(re.fullmatch(r"-\w*[rR]\w*|--recursive", w) for w in words))
        or ("find" in words and "-exec" in words)
    )
    parents = {os.path.dirname(t) for t in TARGETS}
    return bool(reads_tree) and any(full(w, b) in parents for w in words for b in bases)


def pictures_panel(command):
    for part in re.split(r"[;&|\n]", command):
        if re.search(r"infinitary-panel-axi\b.*\bcapture\b", part) and "--help" not in part:
            ids = re.findall(r"--id[=\s]+[\"']?([\w-]+)", part)
            # No readable id, such as a variable, could be any panel.
            if not ids or "journal" in ids:
                return True
    return False


def reason(call):
    tool, given, cwd = call.get("tool_name", ""), call.get("tool_input") or {}, call.get("cwd") or HOME
    picture = "This call takes a picture of your Journal panel."
    named = "This call names your journal folder."
    if tool.endswith("capture_panel") and given.get("id", "journal") == "journal":
        return picture
    command = given.get("command")
    if isinstance(command, str):
        if pictures_panel(command):
            return picture
        if NAMED.search(command) or command_names_it(command, cwd):
            return named
    # Never file content: notes that mention the journal are not a call on it.
    fields = [given.get(k) for k in ("file_path", "path", "notebook_path")]
    base = cwd
    if isinstance(given.get("path"), str):
        base = full(given["path"], cwd)
    if tool == "Glob":
        fields.append(given.get("pattern"))
    if tool == "Grep":
        fields.append(given.get("glob"))
        # A content search of ~/srv reads the journal too.
        if base in {os.path.dirname(t) for t in TARGETS}:
            return named
    for value in fields:
        if isinstance(value, str) and "\0" not in value and (NAMED.search(value) or inside(value, base)):
            return named


why = reason(json.load(sys.stdin))
if why:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
        "permissionDecision": "ask", "permissionDecisionReason": why}}))
