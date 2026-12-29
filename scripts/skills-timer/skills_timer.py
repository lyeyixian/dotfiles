#!/usr/bin/env python3
"""Keep ~/.skills up to date every hour by running scripts/common/skills.sh.

  skills_timer.py install --config FILE   install and start the timer
  skills_timer.py run                     one update, which the timer calls
  skills_timer.py uninstall               remove the timer, keep the addresses

FILE is JSON with "computer" (the name shown on the updates page), "check_url"
(this computer's healthchecks.io check) and "updates_url" (the check that holds
the update notes). The addresses are private, so they stay out of this repo.
"""

import argparse
import json
import os
import platform
import plistlib
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2]
LABEL = "com.lyeyixian.skills-timer"
# Copied out of the repository, so that uncommitted edits or a branch switch
# there never change what the timer runs. The layout matches the repository
# because skills.sh sources ../helper/lib.sh.
FILES = (
    "scripts/common/skills.sh",
    "scripts/helper/lib.sh",
    "scripts/skills-timer/skills_timer.py",
)

SERVICE = """[Unit]
Description=Update the installed skills copy

[Service]
Type=oneshot
ExecStart="{python}" "{program}" run
"""

# Persistent=true runs an hour that was missed while the computer was off.
TIMER = """[Unit]
Description=Update the installed skills copy every hour

[Timer]
OnCalendar=hourly
Persistent=true

[Install]
WantedBy=timers.target
"""


def installed_dir(env):
    return Path(env["HOME"]) / "srv/skills-timer"


def git(env, *args):
    result = subprocess.run(
        ["git", "-C", str(Path(env["HOME"]) / ".skills"), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode:
        raise RuntimeError(f"git {args[0]} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def post(url, body=""):
    request = urllib.request.Request(url, data=body.encode(), method="POST")
    with urllib.request.urlopen(request, timeout=30):
        pass


def update(env):
    """Run skills.sh, and raise unless the copy then has GitHub's newest version."""
    newest = git(env, "ls-remote", "origin", "refs/heads/main").split()[0]
    result = subprocess.run(
        ["bash", str(installed_dir(env) / "scripts/common/skills.sh")],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=600,
    )
    print(result.stdout, end="")
    # skills.sh exits 0 when its pull fails, so ask git what the copy holds.
    behind = subprocess.run(
        ["git", "-C", str(Path(env["HOME"]) / ".skills"),
         "merge-base", "--is-ancestor", newest, "HEAD"],
        env=env,
        capture_output=True,
    ).returncode
    if result.returncode or behind:
        raise RuntimeError(f"the copy did not reach {newest[:7]}\n{result.stdout}")


def note_changes(env, config, before):
    """Send what changed since the last note to the updates page."""
    state = installed_dir(env) / "noted"
    if not state.exists():
        # Recorded before the post, so that a failed first note is not forgotten.
        state.write_text(before + "\n")
    noted = state.read_text().strip()
    head = git(env, "rev-parse", "HEAD")
    if noted != head:
        titles = git(env, "log", "--format=%s", f"{noted}..{head}")
        post(
            config["updates_url"] + "/log",
            f"{config['computer']}: {noted[:7]} to {head[:7]}\n{titles}",
        )
    # Written only after the post worked, so that a lost note is sent again.
    state.write_text(head + "\n")


def run(env):
    env = dict(env, GIT_TERMINAL_PROMPT="0")
    config = json.loads((installed_dir(env) / "config.json").read_text())
    try:
        before = git(env, "rev-parse", "HEAD")
        try:
            update(env)
        finally:
            note_changes(env, config, before)
        post(config["check_url"])
    except Exception as error:
        # A log entry leaves the check's countdown running: healthchecks.io
        # emails only when no good run arrives within the grace time.
        print(f"skills update failed: {error}", file=sys.stderr)
        post(config["check_url"] + "/log", str(error))
        return 1
    return 0


def service_manager(env, *command, check=True):
    subprocess.run(command, env=env, check=check)


def agent_path(env):
    return Path(env["HOME"]) / f"Library/LaunchAgents/{LABEL}.plist"


def unit_dir(env):
    return Path(env["HOME"]) / ".config/systemd/user"


def install(system, config_file, env):
    target = installed_dir(env)
    target.mkdir(parents=True, exist_ok=True)
    config = target / "config.json"
    if config_file:
        wanted = json.loads(Path(config_file).read_text())
        missing = {"computer", "check_url", "updates_url"} - wanted.keys()
        if missing:
            sys.exit(f"{config_file} lacks {', '.join(sorted(missing))}")
        config.touch(mode=0o600)
        config.chmod(0o600)
        config.write_text(json.dumps(wanted, indent=2) + "\n")
    elif not config.exists():
        sys.exit("the first install needs --config FILE")

    for name in FILES:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SOURCE / name, target / name)
    program = target / "scripts/skills-timer/skills_timer.py"
    # The name on PATH outlives an upgrade, unlike the versioned sys.executable.
    python = shutil.which("python3", path=env.get("PATH")) or sys.executable

    if system == "Darwin":
        plist = agent_path(env)
        plist.parent.mkdir(parents=True, exist_ok=True)
        log = str(Path(env["HOME"]) / "Library/Logs/skills-timer.log")
        plist.write_bytes(
            plistlib.dumps(
                {
                    "Label": LABEL,
                    "ProgramArguments": [python, str(program), "run"],
                    # launchd runs a missed calendar time when the Mac wakes.
                    "StartCalendarInterval": {"Minute": 0},
                    "StandardOutPath": log,
                    "StandardErrorPath": log,
                }
            )
        )
        domain = f"gui/{os.getuid()}"
        # bootstrap refuses a label that is already loaded.
        service_manager(env, "launchctl", "bootout", f"{domain}/{LABEL}", check=False)
        service_manager(env, "launchctl", "bootstrap", domain, str(plist))
    else:
        units = unit_dir(env)
        units.mkdir(parents=True, exist_ok=True)
        (units / "skills-timer.service").write_text(
            SERVICE.format(python=python, program=program)
        )
        (units / "skills-timer.timer").write_text(TIMER)
        service_manager(env, "systemctl", "--user", "daemon-reload")
        service_manager(env, "systemctl", "--user", "enable", "--now", "skills-timer.timer")


def uninstall(system, env):
    if system == "Darwin":
        service_manager(env, "launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}", check=False)
        agent_path(env).unlink(missing_ok=True)
    else:
        service_manager(env, "systemctl", "--user", "disable", "--now", "skills-timer.timer")
        for name in ("skills-timer.service", "skills-timer.timer"):
            (unit_dir(env) / name).unlink(missing_ok=True)
        service_manager(env, "systemctl", "--user", "daemon-reload")
    shutil.rmtree(installed_dir(env) / "scripts", ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("install").add_argument("--config")
    commands.add_parser("run")
    commands.add_parser("uninstall")
    args = parser.parse_args()
    env = dict(os.environ)
    if args.command == "run":
        return run(env)
    if args.command == "install":
        install(platform.system(), args.config, env)
    else:
        uninstall(platform.system(), env)
    return 0


if __name__ == "__main__":
    sys.exit(main())
