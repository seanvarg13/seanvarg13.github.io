#!/usr/bin/env python3
"""Start a Daily update run that rebuilds these seasons, wait for it, and end the way it ended (25 Dec 2026).

    python3 tools/start_rescore.py aaa-2026 a-2026 …            needs gh, signed in, allowed to start runs

For the two retrain workflows: the minor-league seasons the pitch models grade are rebuilt in a run of their own, since together with the majors they could pass GitHub's time
limit. A run a workflow starts belongs to GitHub's own bot, and nobody is written to when one of those fails. The job that waits here belongs to Sean, so he is.

Daily update runs stand in one line, one going and one waiting, and a newer one throws the waiting one out (the outside timer's, in season). So this starts one when nothing is
going, and again if it was thrown out all the same, three times in all. One stopped by hand stays stopped. Standard library only; repo only."""
import json
import os
import subprocess
import sys
import time

REPO = os.environ.get("GITHUB_REPOSITORY") or "seanvarg13/seanvarg13.github.io"
DAILY = f"repos/{REPO}/actions/workflows/daily.yml"
EVERY = int(os.environ.get("EVERY", "60"))                 # seconds between two looks


def say(msg):
    print(time.strftime("%H:%M:%S "), msg, flush=True)


def api(path, *args):
    """gh api, read as JSON. None when GitHub didn't answer"""
    r = subprocess.run(["gh", "api", path, *args], capture_output=True, text=True)
    if r.returncode:
        say(f"GitHub didn't answer: {(r.stderr or r.stdout).strip()[:200]}"); return None
    return json.loads(r.stdout) if r.stdout.strip() else {}


def runs():
    """the last twenty, newest first. Not asked for by their status: GitHub's counts by status can be hours old"""
    got = api(f"{DAILY}/runs?per_page=20")
    return None if got is None else got["workflow_runs"]


def start(seasons):
    """the new run's number, or None"""
    title = f"Rebuild {seasons}"                           # what daily.yml calls a run that rebuilds seasons (run-name)
    for i in range(120):                                   # two hours at most: a morning's own update can take that long
        now = runs()
        if now is not None and not any(r["status"] != "completed" for r in now):
            break
        if now and not i:
            say("a daily run is going: waiting for it")
        time.sleep(EVERY)
    if now is None:
        return None
    had = {r["id"] for r in now}
    if api(f"{DAILY}/dispatches", "-X", "POST", "-f", "ref=main", "-f", f"inputs[rescore]={seasons}") is None:
        return None
    for _ in range(20):
        time.sleep(min(EVERY, 15))
        new = [r["id"] for r in runs() or [] if r["id"] not in had and r["display_title"][:60] == title[:60]]
        if new:
            return new[0]
    return None


def begun(run):
    """whether a cancelled run had got going: then someone stopped it. One thrown out of the line never had a job"""
    for _ in range(5):
        jobs = api(f"repos/{REPO}/actions/runs/{run}/jobs")
        if jobs is not None:
            return jobs["total_count"] > 0
        time.sleep(EVERY)
    return True


def main():
    seasons = " ".join(sys.argv[1:])
    if not seasons:
        sys.exit(__doc__)
    for _ in range(3):
        run = start(seasons)
        if not run:
            print(f"::error::the rebuild of {seasons} couldn't be started"); sys.exit(1)
        link = f"https://github.com/{REPO}/actions/runs/{run}"; say(f"{link}: rebuilding {seasons}")
        while (now := api(f"repos/{REPO}/actions/runs/{run}")) is None or now["status"] != "completed":
            time.sleep(EVERY)
        say(f"{link}: {now['conclusion']}")
        if now["conclusion"] != "cancelled" or begun(run):
            break
    if now["conclusion"] != "success":
        print(f"::error::the minors' rebuild with the new models ended \"{now['conclusion']}\": {link}"); sys.exit(1)


if __name__ == "__main__":
    main()
