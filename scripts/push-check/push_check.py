#!/usr/bin/env python3
"""Stop a push to a public GitHub repo that adds a key or a private word.

hooks/pre-push starts this. It reads the commits that the remote does not have
yet and prints the commit, place and rule of each hit, never what matched. A
check that cannot finish stops the push, because a published word cannot be
taken back.

Nothing here may send a found key anywhere: no -v or -a, and no BETTERLEAKS_
variable, which can turn both on.
"""

import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path.home()
# config.json says where this computer keeps the work names and server folders,
# and which names may be public. Those names are private too, so neither file is
# ever part of a repo.
OWN = HOME / ".config" / "push-check"


def run(*command, **options):
    options.setdefault("check", True)
    return subprocess.run(
        command, capture_output=True, encoding="utf-8", errors="replace", timeout=60, **options
    ).stdout


def github_repo(url):
    """The owner/name that a push address has on GitHub, or None."""
    if "://" in url:
        parts = urllib.parse.urlsplit(url)
        host, path = parts.hostname, parts.path
    else:
        # git's short form, user@host:path. A local path does not match.
        match = re.match(r"(?:[^/@]+@)?([^/:]+):(.*)", url)
        host, path = match.groups() if match else (None, "")
    if (host or "").lower() not in ("github.com", "www.github.com", "ssh.github.com"):
        return None
    # A wiki is as public as its repo, but GitHub answers "not found" for its address.
    return path.strip("/").removesuffix(".git").removesuffix(".wiki")


def is_public(remote, url):
    """Whether the push may reach a public place."""
    if github_repo(url):
        return repo_is_public(url)
    # git passes the address after url.<base>.insteadOf has rewritten it, which can
    # hide GitHub behind a local proxy. Ask about what was configured or typed.
    # A typed address has no setting and arrives here as the remote's name.
    for setting in ("pushurl", "url"):
        written = run("git", "config", "--get-all", f"remote.{remote}.{setting}", check=False).split()
        if written:
            break
    return any(map(repo_is_public, written or [remote]))


def repo_is_public(address):
    """Only GitHub's "not found" proves a repo private. Anything else counts as public."""
    repo = github_repo(address)
    if repo is None:
        return True
    try:
        request = urllib.request.Request(f"https://github.com/{repo}", method="HEAD")
        urllib.request.urlopen(request, timeout=5)
    except urllib.error.HTTPError as error:
        return error.code != 404
    except OSError:
        pass
    return True


def known_commits(shas):
    """Those of the object names that are commits in this clone."""
    found = run("git", "cat-file", "--batch-check=%(objecttype) %(objectname)", input="".join(f"{s}\n" for s in shas))
    return [line.split()[1] for line in found.splitlines() if line.startswith("commit ")]


def new_commits(remote, url, refs):
    empty = lambda sha: set(sha) == {"0"}
    tips = [local for _, local, _, _ in refs if not empty(local)]
    if not tips:
        return []
    # Tracking refs can describe another repo, after set-url or after a repo is made
    # again under its name. Trust them only once the remote shows a commit we have.
    has = known_commits(theirs for _, _, _, theirs in refs if not empty(theirs))
    if not has:
        # A failed request lists nothing, so the whole history is then read.
        has = known_commits(line.split()[0] for line in run("git", "ls-remote", url, check=False).splitlines())
    tracking = [f"--remotes={remote}"] if has else []
    return run("git", "rev-list", *tips, "--not", *has, *tracking).split()


def tailscale():
    program = shutil.which("tailscale") or "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    status = json.loads(run(program, "status", "--json"))
    computers = [status["Self"], *(status.get("Peer") or {}).values()]
    return [c["DNSName"].split(".")[0] for c in computers] + [status["MagicDNSSuffix"].split(".")[0]]


def read_json(file):
    try:
        return json.loads(file.read_text())
    except (OSError, ValueError):
        sys.exit(f"push check: cannot read ~/.config/push-check/{file.name}, so the push stops")


def words(config):
    """Read each list from this computer, or from the saved copy of the last good read."""

    def folders():
        return [p.name for p in Path(config["server_folders"]).expanduser().iterdir() if p.is_dir()]

    def keys():
        answer = run("infinitary-task-axi", "sql", "--query", "select 'key='||key k from v_projects_v1")
        return re.findall(r"key=([A-Z]{2,6})\b", answer)

    def work():
        text = Path(config["work_names"]).expanduser().read_text(encoding="utf-8")
        if text.startswith("---"):
            text = text.split("---", 2)[2]
        return [re.sub(r"[`*]", "", line[2:]).strip() for line in text.splitlines() if line.startswith("- ")]

    file = OWN / "saved.json"
    saved = read_json(file) if file.exists() else {}
    for name, read in (("devices", tailscale), ("folders", folders), ("keys", keys), ("work", work)):
        try:
            found = sorted(set(filter(None, read())))
        except Exception:
            found = []
        if found:
            saved[name] = found
        elif name in saved:
            print(f"push check: {name} come from the saved copy", file=sys.stderr)
        else:
            sys.exit(f"push check: cannot read {name}, and there is no saved copy, so the push stops")
    # mkstemp makes the file for its owner only, and the rename keeps two pushes
    # from leaving half a file.
    OWN.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle, draft = tempfile.mkstemp(dir=OWN)
    with os.fdopen(handle, "w") as out:
        json.dump(saved, out)
    os.replace(draft, file)
    return saved


def rules(saved, public):
    """The Betterleaks config: its built-in rules, and one rule per kind of private word."""
    public = {name.casefold() for name in public}
    found = {
        # Only the login is captured: Betterleaks drops a value that starts with a home path.
        "home-folder": rf"/(?:home|Users)/({re.escape(getpass.getuser())})\b",
        "private-address": r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])"
        r"|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}\b",
        "ping-address": r"\bhc-ping\.com/([0-9a-fA-F-]{36})",
    }
    for rule, kind, shape in (
        ("computer-name", "devices", r"(?i)\b({})\b"),
        ("server-folder", "folders", r"\bsrv/({})\b"),
        ("task-number", "keys", r"\b(?:{})-\d+\b"),
        ("work-name", "work", r"(?i)\b({})\b"),
    ):
        names = [re.escape(word) for word in saved[kind] if word.casefold() not in public]
        # An empty list would make a rule that matches everywhere.
        if names:
            found[rule] = shape.format("|".join(names))
    return "[extend]\nuseDefault = true\n" + "".join(
        f"[[rules]]\nid = \"{rule}\"\ndescription = \"{rule}\"\nregex = '''{regex}'''\n"
        for rule, regex in found.items()
    )


def names_and_merged_lines(commits):
    """Text that `betterleaks git` does not read, as (commit, file, line, text).

    That is the name of each new file, and each line that a merge adds beyond
    what its parents hold. The line is None for a file name.
    """
    git = ("git", "-c", "core.quotePath=false", "diff-tree", "--no-commit-id", "--no-renames", "--root", "-r", "-c")
    merges = set(run("git", "rev-list", "--no-walk", "--merges", "--stdin", input="\n".join(commits)).split())
    for sha in commits:
        for name in run(*git, "--name-only", "--diff-filter=A", "-z", sha).split("\0"):
            if name:
                yield sha, name, None, name.replace("\n", " ")
        if sha not in merges:
            continue
        path, parents, number = None, 0, 0
        for line in run(*git, "-p", "--no-color", "--no-ext-diff", sha).split("\n"):
            if line.startswith("diff --combined "):
                path, parents = line[len("diff --combined ") :], 0
            elif line.startswith("@@@"):
                parents = len(line) - len(line.lstrip("@")) - 1
                number = int(re.search(r"\+(\d+)", line)[1])
            elif parents and "-" not in line[:parents]:
                if line[:parents] == "+" * parents:
                    yield sha, path, number, line[parents:]
                number += 1


def betterleaks(source, text, config):
    """Run one scan, and return its findings and whether it finished."""
    # An editor starts git with a short PATH.
    mise = shutil.which("mise") or next(
        (p for p in (str(HOME / ".local/bin/mise"), "/opt/homebrew/bin/mise", "/usr/local/bin/mise") if os.path.exists(p)),
        None,
    )
    if not mise:
        return [], False
    env = {k: v for k, v in os.environ.items() if not k.startswith(("BETTERLEAKS_", "GIT_", "MISE_"))}
    # The rules hold the private words, so they go through a pipe, not a file.
    read, write = os.pipe()
    scan = subprocess.Popen(
        # -C keeps the mise file of the pushed project from picking the version.
        [mise, "-C", str(HOME / ".config/mise"), "exec", "--", "betterleaks", *source,
         "--config", f"/dev/fd/{read}", "--redact", "--silent", "--validate=false", "--analyze=false",
         "--jsonl", "-o", "-"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        encoding="utf-8", errors="replace", env=env, pass_fds=[read],
    )
    os.close(read)
    try:
        with os.fdopen(write, "w") as pipe:
            pipe.write(config)
        output = scan.communicate(text, timeout=120)[0]
    except BrokenPipeError:
        return [], False
    finally:
        scan.kill()
    rows = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
    done = any(row.get("scan", {}).get("state") == "complete" for row in rows)
    return [row["finding"] for row in rows if "finding" in row], done


def masked(name, spans):
    """A file name with its hits blanked. Betterleaks counts columns in bytes, from 1."""
    raw = name.encode("utf-8", "replace")
    shown, done = b"", 0
    # Spans repeat and overlap: two commits add one name, or two rules hit one part.
    for start, end in sorted(spans):
        if start > done:
            shown += raw[done : start - 1] + b"***"
        done = max(done, end)
    return (shown + raw[done:]).decode("utf-8", "replace")


def scan(commits, config):
    """Return each hit as (commit, place, rule), and whether every scan finished."""
    in_commits, done = betterleaks(
        ["git", os.getcwd(), "--commit-list-file=-", "--include=commit-messages"],
        "\n".join(commits),
        config,
    )
    extra = list(names_and_merged_lines(commits))
    in_extra = []
    if extra:
        in_extra, extra_done = betterleaks(["stdin"], "".join(f"{text}\n" for *_, text in extra), config)
        done = done and extra_done

    # A file name can itself be the private word, so blank it wherever it is printed.
    spans = {}
    hits = []
    for finding in in_extra:
        where = finding["location"]
        sha, path, line, _ = extra[where["start_line"] - 1]
        if line is None:
            spans.setdefault(path, []).append((where["start_column"], where["end_column"]))
        hits.append((sha, line, path, finding["rule_id"]))
    for finding in in_commits:
        where = finding["location"]
        line = where.get("start_line")
        hits.append((finding["attributes"]["git.sha"], line, where.get("path"), finding["rule_id"]))

    def place(line, path):
        if path is None:
            return "commit message"
        shown = masked(path, spans.get(path, []))
        return f"file name {shown}" if line is None else f"{shown}:{line}"

    return sorted({(sha[:7], place(line, path), rule) for sha, line, path, rule in hits}), done


def main():
    started = time.time()
    remote, url = sys.argv[1:3]
    refs = [line.split() for line in sys.stdin if line.strip()]
    commits = new_commits(remote, url, refs)
    if not commits or not is_public(remote, url):
        return
    config = read_json(OWN / "config.json")
    hits, done = scan(commits, rules(words(config), config.get("public_names", [])))
    for hit in hits:
        print("  " + "  ".join(hit), file=sys.stderr)
    print(f"push check: {len(commits)} commits, {len(hits)} hits, {time.time() - started:.1f} s", file=sys.stderr)
    if not done:
        sys.exit(
            "push check: the scan did not finish, so the push stops. Check that this works:\n"
            "  mise -C ~/.config/mise exec -- betterleaks version"
        )
    if hits:
        sys.exit(
            "push check: push stopped. Change these commits, or ask the owner. Do not skip the\n"
            "check with --no-verify. If a hit is false, the owner can allow that line with a\n"
            "betterleaks:allow comment."
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # The message of an error can hold a private word, so print its kind only.
        sys.exit(f"push check: broke ({type(error).__name__}), so the push stops")
