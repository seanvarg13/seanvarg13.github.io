"""The daily update, run by GitHub Actions (.github/workflows/daily.yml) so the site refreshes whether or not the Mac
is on. The same steps as daily_update.py, in the same order, with the same scripts from tools/:

    build_data.py --end <yesterday>  -> publish (the day's MLB numbers, early)
    build_milb.py aaa / aa ap a, build_fantasy.py, build_history.py index, build_career.py -> publish again

The scripts write next to themselves, so they are copied to the repo root first and run there; the models they
load live in ../model-workspace (downloaded from the "models" release by the workflow). Publishing here is a plain
commit on top of whatever main is by then — never a force-push — so an edit merged while the build ran survives:
the build's outputs are set aside, main is fetched fresh, the outputs are put back, the page is re-stamped, and
the commit is pushed (retried if main moved again).

    python3 tools/cloud_daily.py --steps auto         # the morning run: only what has new games (tools/whats_new.py)
    python3 tools/cloud_daily.py                      # every step, new games or not (a manual run)
    python3 tools/cloud_daily.py --steps mlb          # just the MLB build + publish
    python3 tools/cloud_daily.py --end 2026-04-01 --dry   # build a short season, don't publish (testing)
    python3 tools/cloud_daily.py --rescore 2025 2024  # rebuild past seasons (directional xBA / xSLG), then publish
"""
import argparse, datetime as dt, glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
os.chdir(ROOT)
SCRIPTS = ["season.py", "build_data.py", "build_history.py", "build_milb.py", "build_fantasy.py", "build_career.py", "build_similar.py"]
sys.path.insert(0, TOOLS)
import season
# what the site serves: the same list publish.py stamps, plus every hist/ file
TOP = ["index.html", "app.js", "styles.css", "themes.js", "defaults.js", "data.js", "days-h.js", "days-p.js", "fantasy.js", "manifest.json", "sw.js",
       "icons/icon-32.png", "icons/icon-180.png", "icons/icon-192.png", "icons/icon-512.png",
       "icons/logo-fg.png"]   # the header's logo: stamped, so sw.js keeps it for an app opened offline (23 Dec 2026)
OUTPUTS = ["data.js", "days-h.js", "days-p.js", "fantasy.js"]   # plus hist/*.js — what a build writes (the day rows one file a side since 20 Oct 2026)


def say(msg):
    print(msg, flush=True)


# The stale-checkout guard (Sean, 8 Oct 2026: "add the guard to the cloud build"). A run's checkout is main as it was when the run
# began, and a run can take hours (a rescore, the minors), so a script merged to main meanwhile used to be ignored: the run built with
# the old copy and published files the new code had changed (4 Oct: data.js with the old card layout; 7-8 Oct: career.js without the
# positions or FanGraphs' numbers). Now every step first adopts tools/ as main carries it, and a publish re-runs any step of this run
# whose script (or a script it imports) changed on main after the step ran, before it pushes.
DEPS = {"build_data.py": ["season.py"], "build_history.py": ["build_data.py", "season.py"], "build_milb.py": ["build_data.py", "build_history.py", "season.py"], "build_similar.py": ["build_career.py", "season.py"]}
RAN = []                                                 # [[script, args, {script: sha1 of the copy it ran with}, did all of it hold up]] since the last publish


def text_sha(b):
    return hashlib.sha1(b).hexdigest()


def adopt_main_tools():
    """Bring the build scripts up to main's copies. Returns the ones that changed. A script that doesn't compile is left alone."""
    if subprocess.run(["git", "fetch", "-q", "origin", "main"], capture_output=True).returncode:
        say("    (guard: couldn't fetch main — running with the scripts this run has)")
        return []
    changed = []
    for s in SCRIPTS:
        r = subprocess.run(["git", "show", f"origin/main:tools/{s}"], capture_output=True)
        if r.returncode or not r.stdout:
            continue
        here = os.path.join(ROOT, s)
        if os.path.exists(here) and open(here, "rb").read() == r.stdout:
            continue
        try:
            compile(r.stdout, s, "exec")
        except SyntaxError as e:
            say(f"!! guard: main's {s} doesn't compile ({e}) — keeping this run's copy")
            continue
        for dst in (here, os.path.join(TOOLS, s)):
            with open(dst, "wb") as f:
                f.write(r.stdout)
        changed.append(s)
    if changed:
        say("    guard: main moved on — now using its " + ", ".join(changed))
    return changed


def script_shas(script):
    return {s: text_sha(open(os.path.join(ROOT, s), "rb").read()) for s in [script, *DEPS.get(script, [])] if os.path.exists(os.path.join(ROOT, s))}


def run(*args):
    if not (args and args[0] in SCRIPTS):
        return _run(*args)
    adopt_main_tools()
    step = [args[0], args, script_shas(args[0]), False]; RAN.append(step)
    step[3] = _run(*args)
    if args[0] in ("build_history.py", "build_milb.py"):
        step[3] = vet() and step[3]
    return step[3]


def _run(*args):
    say("$ " + " ".join(args))
    p = subprocess.Popen([sys.executable, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in p.stdout:
        if "it/s]" not in line and "s/it]" not in line:     # skip pybaseball progress bars
            print(line, end="", flush=True)
    code = p.wait()
    if code:
        say(f"!! {args[0]} exited with code {code}")
    return code == 0


def node(*args):
    """A Node script from tools/ that drives headless Chrome (build_home.cjs). False when Node or playwright isn't here."""
    if not shutil.which("node"):
        say(f"    (no Node here — skipping {args[0]})")
        return False
    say("$ node " + " ".join(args))
    code = subprocess.run(["node", *args]).returncode
    if code:
        say(f"!! {args[0]} exited with code {code}")
    return code == 0


def page_check():
    """The page check (tools/check_site.cjs --quick) on the tree about to be pushed: True when every page drew without an error, False when one
    broke, None when the check couldn't run here (no Node, no browser) — that publishes, and says so."""
    if not shutil.which("node"):
        say("    (page check: no Node here — publishing unchecked)")
        return None
    say("$ node tools/check_site.cjs --quick")
    code = subprocess.run(["node", "tools/check_site.cjs", "--quick"]).returncode
    return code == 0   # a crash (any code but 0) stops the publish too (18 Nov 2026 audit); only a missing Node publishes unchecked


def numbers_check():
    """The numbers check (tools/check_numbers.py; Sean, 22 Dec 2026, item 25 of the review) on the data.js about to be pushed against the one main has:
    True when they hold together, False when something is off (nothing is published, and the run fails so GitHub writes to him)."""
    say("$ python tools/check_numbers.py")
    return subprocess.run([sys.executable, "tools/check_numbers.py"]).returncode == 0


VETTED = {}                                              # {season file: its time} of those vet() has seen


def vet():
    """Every season file just built, against MLB's own lines and the copy main has (check_numbers.py --built), before the search index and the career files read it. One that has
    lost games or a column, or counts them twice, goes back to main's copy (or away, where main has none): False, and the run ends FAILED, but everything else still goes out. One
    bad file used to hold back all the others, a morning's or a whole rescore's (25 Dec 2026)"""
    good, mine = True, outputs()
    for key in re.findall(r"hist/((?:mlb|aaa|aa|ap|a)-\d{4})\.js$", git("status", "--porcelain", "--", "hist", capture=True), re.M):   # the ones that differ from main's copy
        f = f"hist/{key}.js"
        if f not in mine or VETTED.get(f) == os.path.getmtime(f):
            continue
        VETTED[f] = os.path.getmtime(f)
        if _run("tools/check_numbers.py", "--built", key):
            continue
        good = False; stem = key.removeprefix("mlb-")
        for part in (f, f"hist/days-{stem}.js", f"hist/ars-{stem}.js"):
            if os.path.exists(part):
                os.remove(part)
            for rel in (part, part + ".gz"):                 # main keeps a finished season's day files packed
                if subprocess.run(["git", "checkout", "-q", "HEAD", "--", rel], capture_output=True).returncode == 0:
                    os.utime(rel, (0, 0))                    # not this run's: outputs() leaves it out
        say(f"!! {key}: this build isn't used" + ("; the site keeps the copy it has" if os.path.exists(f) else ""))
    return good


def finish(y):
    """A finished season's own files, so data.js can move on to the next and every card still opens on this one: hist/mlb-<y>.js with its day rows and
    arsenals, its official lines and game logs (fantasy.js as it stands), its lineups. Built once, in October while the caches are warm (or at the
    move, if they're still missing). False when the season's file or its lines can't be had."""
    if not os.path.exists(f"hist/mlb-{y}.js") and not (run("build_history.py", str(y)) and os.path.exists(f"hist/mlb-{y}.js")):
        say(f"!! season {y}: hist/mlb-{y}.js wasn't built"); return False
    f = f"hist/fantasy-{y}.js"
    if not os.path.exists(f):
        with open("fantasy.js", encoding="utf-8") as src:
            here = f'window.DRAFT_FANTASY["{y}"]' in src.read(400)
        if here:
            shutil.copyfile("fantasy.js", f)
        elif not run("build_fantasy.py", str(y)):
            say(f"!! season {y}: {f} wasn't built"); return False
    if not os.path.exists(f"hist/lineups-{y}.js"):
        _run("tools/build_lineups.py", str(y))
    say(f"--- season {y}'s own files are in")
    return True


def official(fantasy=False, index=False, career=False, last=None):
    """The official lines and game logs, the search index and the career files, in the order they read each other. last: the season just finished, which
    joins the card's by-season lines."""
    return ((not fantasy or run("build_fantasy.py"))
            and (not last or run("build_fantasy.py", "lines", str(last)) or True)
            and (not index or run("build_history.py", "index"))
            and (not career or run("build_career.py"))
            # the season table's league files, from the career files just built (28 Oct 2026)
            and (not career or node("tools/build_lg.cjs") or True) and (not career or node("tools/build_topxw.cjs") or True))


def git(*args, check=True, capture=False):
    r = subprocess.run(["git", *args], check=check, text=True, capture_output=capture)
    return r.stdout.strip() if capture else r.returncode


def sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def restamp():
    """publish.stamp(), on the repo root: strip the last publish's stamps back to the template, then version every
    file reference with ?v=<sha1> and write the DRAFT_BUILD map and build.json exactly as the Mac's publisher does.
    Finished seasons' day / arsenal files are packed first (tools/pack_hist.py), so the map lists one form of each."""
    try:
        if TOOLS not in sys.path:
            sys.path.insert(0, TOOLS)
        import pack_hist
        pack_hist.pack(ROOT, log=say)
    except Exception as e:                                 # noqa: BLE001 — unpacked files still publish (and still load)
        say(f"!! pack_hist: {type(e).__name__}: {e}")
    html = open("index.html").read()
    html = re.sub(r'<script>window\.DRAFT_BUILD=.*?</script>\n?', "", html)
    html = re.sub(r'\?v=[0-9a-f]{10}"', '"', html)
    with open("index.html", "w") as f:
        f.write(html)
    fonts = sorted(f"fonts/{n}" for n in os.listdir("fonts") if n.endswith(".woff2")) if os.path.isdir("fonts") else []
    wanted = [r for r in TOP if os.path.exists(r)] + fonts + sorted(f"hist/{n}" for n in os.listdir("hist") if n.endswith((".js", ".js.gz")))
    ver = {rel: sha1(rel)[:10] for rel in wanted}
    # the career files' buckets (hist/c/, hist/m/ — 128 files each; 28 Oct 2026) take one version a folder, the hash of every bucket's hash,
    # which app.js's vsrc reads for a bucket; an entry apiece would weigh the page down. The league files (hist/lg/<season>.js) are few and
    # only this season's moves day to day, so each has its own
    for sub in ("c", "m", "ps", "pn"):
        names = sorted(n for n in os.listdir(f"hist/{sub}") if n.endswith(".js")) if os.path.isdir(f"hist/{sub}") else []
        if names:
            ver[f"hist/{sub}/"] = hashlib.sha1("".join(sha1(f"hist/{sub}/{n}") for n in names).encode()).hexdigest()[:10]
    if os.path.isdir("hist/lg"):
        for n in sorted(os.listdir("hist/lg")):
            if n.endswith(".js"):
                ver[f"hist/lg/{n}"] = sha1(f"hist/lg/{n}")[:10]
    sizes = {f: os.path.getsize(f) for f in ("days-h.js", "days-p.js") if os.path.exists(f)}   # the day files' sizes, for the page's progress line
    build = hashlib.sha1("".join(f"{k}:{v}" for k, v in sorted(ver.items())).encode()).hexdigest()[:10]
    for rel, v in ver.items():
        for attr in ('src="', 'href="'):
            html = html.replace(f'{attr}{rel}"', f'{attr}{rel}?v={v}"')
    tag = ("<script>window.DRAFT_BUILD=" + json.dumps(ver, separators=(",", ":"))
           + ';window.DRAFT_BUILD_ID="' + build + '";window.DRAFT_SIZES=' + json.dumps(sizes, separators=(",", ":")) + ";</script>\n")
    html = html.replace('<script src="defaults.js', tag + '<script src="defaults.js', 1)
    with open("index.html", "w") as f:
        f.write(html)
    with open("build.json", "w") as f:
        json.dump({"build": build, "at": dt.datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M")}, f)
    return build


START = time.time()


def outputs():
    # only what this run wrote (30 Sep 2026): every other file is the checkout's copy from when the run began, and putting it
    # back on top of main would undo another run that rebuilt it meanwhile (a retrain's rescore beside a minors rebuild)
    return [p for p in OUTPUTS + sorted(glob.glob("hist/*.js")) + sorted(glob.glob("hist/c/*.js")) + sorted(glob.glob("hist/m/*.js")) + sorted(glob.glob("hist/ps/*.js")) + sorted(glob.glob("hist/pn/*.js")) + sorted(glob.glob("hist/lg/*.js"))
            if os.path.exists(p) and os.path.getmtime(p) >= START - 1]   # the buckets and league files a build_career run wrote (28 Oct 2026)


def publish(label, end, dry):
    """Commit the build's outputs on top of main as it is now, and push. Returns True when main has them."""
    if dry:
        say(f"--- (dry run) would publish: {label}; build id {restamp()}")
        if not numbers_check() or page_check() is False:
            say("!! the page check failed — a real run would not publish this")
        return True
    # the guard: re-run, with main's scripts, every step of this run built with a copy main has since replaced (twice at most —
    # a merge landing during the re-run gets one more pass; the third publishes what it has and says so)
    for rnd in range(3):
        adopt_main_tools()
        stale = [r for r in RAN if script_shas(r[0]) != r[2]]
        if not stale:
            break
        if rnd == 2:
            say("!! guard: the scripts keep changing on main — publishing this build; the next run catches up")
            break
        say(f"--- guard: {len(stale)} step(s) built with scripts main has replaced — re-running them before publishing")
        first = RAN.index(stale[0])                          # everything after the first stale step read its output, so redo from there
        redo = RAN[first:]
        del RAN[first:]
        for script, args, _, before in redo:
            if not run(*args) and before:                    # a step that lost a season the first time may lose it again
                say("!! guard: a re-run failed — not publishing")
                return False
    RAN.clear()
    keep = tempfile.mkdtemp()
    for rel in outputs():
        os.makedirs(os.path.join(keep, os.path.dirname(rel)), exist_ok=True)
        shutil.copy2(rel, os.path.join(keep, rel))
    for attempt in range(5):
        git("fetch", "-q", "origin", "main")
        git("reset", "-q", "--hard", "origin/main")            # untracked files (the staged scripts, .cache) stay
        for root, _, files in os.walk(keep):
            for n in files:
                src = os.path.join(root, n)
                dst = os.path.relpath(src, keep)
                os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
                shutil.copy2(src, dst)
        build = restamp()
        git("add", "index.html", "build.json", *[r for r in OUTPUTS if os.path.exists(r)], "hist")
        if not git("status", "--porcelain", "--untracked-files=no", capture=True):
            say("--- nothing changed since the last publish")
            return True
        # the page check (Sean, 20 Oct 2026: "blocks anything that errors"): the site exactly as it's about to be pushed, at a phone's size and a
        # desktop's — a page that throws, draws nothing or misses a file of ours stops the publish, and main keeps what it has. Once per publish
        if attempt == 0:
            # with this season's files, or any other season's: a run that built only the minors, or a rescore, went out unchecked (25 Dec 2026)
            kept = [os.path.relpath(os.path.join(r, n), keep) for r, _, files in os.walk(keep) for n in files]
            if any(re.fullmatch(r"(data|days-[hp])\.js|hist/(mlb|aaa|aa|ap|a)-\d{4}\.js", f) for f in kept) and not numbers_check():
                say("!! the numbers check failed — not publishing; main keeps what it has")
                git("reset", "-q", "--hard", "origin/main")
                return False
            chk = page_check()
            if chk is False:
                say("!! the page check failed — not publishing; main keeps what it has")
                git("reset", "-q", "--hard", "origin/main")
                return False
            if chk is None:
                say("    (the page check couldn't run here — publishing unchecked)")
        n = len(git("diff", "--cached", "--name-only", capture=True).splitlines())
        git("commit", "-q", "-m", f"site through {end} ({n} files changed) — {label}, GitHub Actions")
        if git("push", "-q", "origin", "HEAD:main", check=False) == 0:
            say(f"--- published {label} (build {build})")
            pages_build()
            return True
        say(f"    push rejected (main moved on) — retrying ({attempt + 1}/5)")
        time.sleep(5 + 10 * attempt)
    say("!! could not push after 5 tries")
    return False


def pages_build():
    """Ask Pages to build now: a push made with the workflow's own token may not start one by itself."""
    tok, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not tok or not repo:
        return
    try:
        import urllib.request
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/pages/builds", method="POST",
                                     headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json"})
        urllib.request.urlopen(req, timeout=30).read()
        say("    Pages build requested")
    except Exception as e:                                 # noqa: BLE001 — Pages usually builds on the push anyway
        say(f"    (Pages build request: {type(e).__name__}: {e})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", help="last day to build (default: yesterday, New York time)")
    ap.add_argument("--steps", default="mlb,minors", help="mlb, minors, post, spring (comma-separated), or auto: what has new games")
    ap.add_argument("--rescore", nargs="*", help="rebuild these past seasons instead of the daily steps")
    ap.add_argument("--dry", action="store_true", help="build but don't publish")
    a = ap.parse_args()
    end = a.end or str(dt.datetime.now(ZoneInfo("America/New_York")).date() - dt.timedelta(days=1))
    year = end[:4]
    for s in SCRIPTS:                                        # the scripts write next to themselves: run them from the root
        shutil.copy2(os.path.join(TOOLS, s), os.path.join(ROOT, s))
    say(f"=== {dt.datetime.now(ZoneInfo('America/New_York')):%F %T} start (through {end})")
    if a.rescore is not None:
        # plain years rebuild MLB seasons; "aaa-2025" / "a-2024" tokens rebuild a minor-league season (27 Sep 2026: Stuff+ there)
        toks = a.rescore or [str(y) for y in range(2015, int(year))]
        years = [t for t in toks if t.isdigit()]
        milb, other = {}, {}
        for t in toks:
            if "-" in t and t.split("-", 1)[1].isdigit():
                k0, y0 = t.split("-", 1)
                (other if k0 in ("spring", "post") else milb).setdefault(k0, []).append(y0)   # "spring-2026": that spring training
        # a season that fails, or that vet() turns down, costs its own file: the others are built and go out, and the run ends FAILED so GitHub writes to him. It had ended "success" (25 Dec 2026)
        built = [run("build_history.py", *years)] if years else []
        built += [run("build_history.py", kind, *ys) for kind, ys in other.items()] + [run("build_milb.py", lvl, *ys) for lvl, ys in milb.items()]
        # the search index too, so a newly built spring / postseason shows in the cards' MLB dropdown
        ok = run("build_history.py", "index") and run("build_career.py") and (node("tools/build_lg.cjs") or True) and (node("tools/build_topxw.cjs") or True) and (run("build_similar.py") or True) and (_run("tools/build_pitchsim.py") or True) and (_run("tools/build_pitches.py", "--past") or True) and (node("tools/build_hand.cjs", "--past") or True) and publish(f"rescored {' '.join(toks)}" + ("" if all(built) else ", not all built"), end, a.dry)
        say(f"=== {dt.datetime.now(ZoneInfo('America/New_York')):%F %T} {'done' if ok and all(built) else 'FAILED'}")
        sys.exit(0 if ok and all(built) else 1)
    steps = set(a.steps.split(","))
    new = None
    if "auto" in steps:
        # the morning run (Sean, 20 Oct 2026): only the steps with a game finished since their file's last build. Through the
        # postseason every morning had rebuilt the regular season and the minors, twice some days, with nothing new in either,
        # and every publish reloads his phone. MLB's schedule not answering builds the whole day, as before
        sys.path.insert(0, TOOLS)
        import whats_new
        try:
            res = whats_new.check(end)
            new = res["new"]
            say("--- " + whats_new.describe(res))
        except Exception as e:                           # noqa: BLE001
            say(f"--- MLB's schedule didn't answer ({type(e).__name__}: {e}) — building the whole day")
            steps = {"mlb", "minors"}
    if new is not None:
        mlb, spring, post = bool(new["mlb"]), bool(new["spring"]), bool(new["post"])
        levels = [lv for lv in ("aaa", "aa", "ap", "a") if lv in new["minors"]]
        fantasy = mlb                                    # the official lines and game logs move only with MLB games
        career = mlb or bool(levels)                     # career.js and career-bb.js read the season files
        index = mlb or spring or post or bool(levels)    # the search index lists every season, kind and level he has
    else:
        # a manual run: what the named steps always built (mlb brings spring in Feb / Mar and the postseason Sep-Nov)
        mlb = "mlb" in steps
        spring = "spring" in steps or (mlb and end[5:7] in ("02", "03"))
        post = "post" in steps or (mlb and end[5:7] in ("09", "10", "11"))
        levels = ["aaa", "aa", "ap", "a"] if "minors" in steps else []
        fantasy = career = "minors" in steps
        index = fantasy or spring or post
    if not (mlb or spring or post or levels):
        say("=== nothing new since the last build — no build, no publish")
        sys.exit(0)
    ok = True
    # the season data.js holds, and the one it should after this run (tools/season.py). Moving on finishes the old one first; a season whose last day has
    # passed gets its own files on the next run after it. If they can't be built the site stays where it is, whole
    had, want = season.data_season(ROOT), season.season_for(end)
    moving = bool(had and want > had and mlb)
    if had and (moving or end > str(dt.date.fromisoformat(season.dates(had)["end"]) + dt.timedelta(days=3))):
        ready = finish(had)
        if moving:
            if not ready:
                say(f"!! staying on {had}: its own files aren't all built"); sys.exit(1)
            say(f"=== the {want} season: data.js moves on from {had}")
    early = False
    if mlb:
        # hist/home.js (20 Oct 2026): home's
        # day-file lists, computed by the site's own code on the new files — without it home loads the day rows and computes them itself
        # the season table's numbers and home's best seasons, off the data.js just built: with yesterday's beside it the page check finds two Stuff xK%s and
        # two xwOBAs for one man and stops the publish (31 Dec 2026, a retrain; every morning in season would have been the same)
        ok = (run("build_data.py", "--end", end) and (run("build_career.py", "bb") or True) and (node("tools/build_topxw.cjs") or True) and (run("build_similar.py") or True) and (_run("tools/build_pitchsim.py") or True) and (_run("tools/build_pitches.py") or True)
              and (node("tools/build_home.cjs") or True) and (node("tools/build_hand.cjs") or True) and (_run("tools/build_injuries.py") or True) and (_run("tools/build_lineups.py") or True) and (_run("tools/build_alerts.py") or True))
        # a new season's first morning: Bullpens, the Fantasy tab and the search list read these two, which would hold the old season until the second publish. The
        # career files can wait for it (half an hour of old box scores when GitHub has dropped the cache). If they can't be had the numbers go out all the same
        early = ok and moving and official(fantasy=True, index=True)
        ok = ok and publish("MLB", end, a.dry)
    parts = []
    # spring training (Sean, 29 Sep 2026: track a pitcher's stuff in spring) — Stuff+ graded against MLB pitch types — and the
    # postseason (30 Sep 2026: MLB PS on the cards); a failure in either costs only its own file
    if ok and spring and run("build_history.py", "spring", year):
        parts.append("spring training")
    if ok and post and run("build_history.py", "post", year):
        parts.append("postseason")
    mok = True                                               # a minors build that fails, or that vet() turns down, costs its own files and marks the run failed; the rest still goes out (22 Dec 2026)
    if ok and levels:
        low = [lv for lv in levels if lv != "aaa"]
        mok = ("aaa" not in levels or run("build_milb.py", "aaa", year)) & (not low or run("build_milb.py", *low, year))
        parts.append(("minors" if len(levels) == 4 else "minors (" + ", ".join(levels) + ")") + ("" if mok else ", not all built"))
    if ok and ("aaa" in levels or "a" in levels):            # their pitches go in with the pitchers' Pitches tab
        _run("tools/build_pitches.py")
    fantasy = fantasy and not early                          # already out with the first publish
    if ok and (fantasy or index or career or parts):
        if not mlb:   # the injured list (hist/injuries.js, 20 Oct 2026) rides with the MLB build, else with whatever this run builds
            _run("tools/build_injuries.py")
        ok = (official(fantasy, index, career, last=had if moving else None)
              and publish(", ".join(parts + ["fantasy"] * fantasy + ["index"] * index + ["career"] * career), end, a.dry))
    say(f"=== {dt.datetime.now(ZoneInfo('America/New_York')):%F %T} {'done' if ok and mok else 'FAILED'}")
    sys.exit(0 if ok and mok else 1)


if __name__ == "__main__":
    main()
