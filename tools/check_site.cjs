#!/usr/bin/env node
// The page check (Sean, 20 Oct 2026, item 4 of the recommendations: "an automatic page check, phone and desktop, that blocks anything that
// errors"): every page and card tab of the site as it stands in this folder, opened in headless Chrome at a phone's size and a desktop's. A step
// fails on a script error, on a file of ours that comes back missing (a 4xx / 5xx on the site's own address), or on a page that draws nothing.
// Run on every pull request (.github/workflows/check.yml) and by cloud_daily.py before each publish, which stops when a page breaks.
//
//   node tools/check_site.cjs [--quick]
//
// exit 0: every step passed · 1: a page broke · 2: the check itself couldn't run (no browser) — cloud_daily publishes on 2 and says so
const fs = require("fs"), path = require("path");
const { serve, launch, PHONE, DESK } = require("./headless.cjs");
const ROOT = path.resolve(__dirname, ".."), QUICK = process.argv.includes("--quick");
const OK_404 = /\/api\/status$/;   // serve.py's endpoint (the Mac's local server); a static host answers 404 and the page carries on

// a minor-league hitter with no MLB line this season, for a minors card
function minorsId() {
  try {
    const d = fs.readFileSync(path.join(ROOT, "data.js"), "utf8"), meta = JSON.parse(d.slice(d.indexOf("= {") + 2).trim().replace(/;$/, "")), y = meta.meta.season;
    const mlb = new Set(meta.players.filter((p) => p.type === "H").map((p) => p.id));
    const f = path.join(ROOT, "hist", `aaa-${y}.js`); if (!fs.existsSync(f)) return null;
    const t = fs.readFileSync(f, "utf8"), ds = JSON.parse(t.slice(t.indexOf("] = {") + 4).trim().replace(/;$/, ""));
    const p = ds.players.find((q) => q.type === "H" && !mlb.has(q.id) && (q.pa || 0) >= 300);
    return p ? p.id : null;
  } catch (e) { return null; }
}

(async () => {
  let browser, srv;
  try { ({ srv } = await serve(ROOT)); } catch (e) { console.error("check_site: no server: " + e.message); process.exit(2); }
  const base = `http://127.0.0.1:${srv.address().port}/`;
  try { browser = await launch(); } catch (e) { console.error("check_site: no browser: " + e.message.split("\n")[0]); srv.close(); process.exit(2); }
  const mid = QUICK ? null : minorsId();
  let failed = 0, steps = 0;
  for (const [name, vp] of [["phone", PHONE], ["desktop", DESK]]) {
    const ctx = await browser.newContext(vp), pg = await ctx.newPage(), errs = [];
    pg.on("dialog", (d) => d.accept());   // a confirm() (ending a mock draft) is answered yes
    // pictures and fonts from elsewhere aren't the site's to check, and they slow it down; MLB's API (a bio, a game log) stays
    await pg.route(/^https?:\/\//, (r) => { const q = r.request(); return !q.url().startsWith(base) && ["image", "font", "media"].includes(q.resourceType()) ? r.abort() : r.continue(); });
    pg.on("pageerror", (e) => errs.push("script error: " + e.message.split("\n")[0]));
    pg.on("response", (r) => { const u = r.url(); if (u.startsWith(base) && r.status() >= 400 && !OK_404.test(u.split("?")[0])) errs.push(`HTTP ${r.status()} ${u.slice(base.length).split("?")[0]}`); });
    const hash = async (h) => { await pg.evaluate((x) => { location.hash = x; }, h); await pg.waitForTimeout(300); };
    // poll for a page's content, giving up at once when the page has thrown (a broken page shouldn't cost a minute's wait)
    let stepAt = 0;   // errs' length when the step began
    const until = async (fn, arg, ms = 60000) => { const t0 = Date.now();
      for (;;) { if (await pg.evaluate(fn, arg).catch(() => false)) return;
        if (errs.slice(stepAt).some((e) => e.startsWith("script error"))) throw new Error("gave up waiting after the error");
        if (Date.now() - t0 > ms) throw new Error(`timed out after ${ms / 1000} s: ${String(fn).slice(0, 140)}`); await pg.waitForTimeout(250); } };
    const count = (sel, n, ms) => until(([s, k]) => document.querySelectorAll(s).length >= k, [sel, n], ms);
    const clickAll = async (sel) => { const n = await pg.$$eval(sel, (a) => a.length); for (let i = 0; i < n; i++) { await pg.evaluate(([s, k]) => { const b = document.querySelectorAll(s)[k]; if (b) b.click(); }, [sel, i]); await pg.waitForTimeout(500); } return n; };
    // a Similar name in the Leaderboard's popup opens him in the popup, the × still there (Sean, 21 Oct 2026: under a last-N-PA window it drew his
    // old-style card under the popup, out of sight; with no window it went to his full page, which has no ×)
    const simTap = async () => { await count("#xboard.xpop .simname", 1, 60000);
      const who = await pg.evaluate(() => { const b = document.querySelector("#xboard.xpop .simname"), w = b.textContent.replace(/ '\d\d$/, ""); b.click(); return w; });
      await until((w) => { const n = document.querySelector("#xboard.xpop .pgbname"); return !!(n && n.textContent.startsWith(w) && document.querySelector("#xboard.xpop .xpopx") && document.getElementById("modal").hidden && document.querySelector("#xboard.xpop table.sbt tbody tr")); }, who, 90000); };
    const prefs = async (patch) => { await pg.evaluate((p) => { let o = {}; try { o = JSON.parse(localStorage.getItem("draft2027.prefs") || "{}"); } catch (e) {} Object.assign(o, { v: 2 }, p); localStorage.setItem("draft2027.prefs", JSON.stringify(o)); }, patch); };
    const step = async (label, fn) => {
      if (process.env.ONLY && !new RegExp(process.env.ONLY).test(label)) return;
      steps++; const n0 = stepAt = errs.length, t0 = Date.now(); let thrown = null;
      try { await fn(); } catch (e) { thrown = e.message.split("\n")[0]; }
      const bad = errs.slice(n0).concat(thrown ? [thrown] : []);
      if (bad.length) failed++;
      console.log(`${bad.length ? "FAIL" : "ok  "} ${name.padEnd(7)} ${label.padEnd(28)} ${((Date.now() - t0) / 1000).toFixed(1)} s${bad.length ? "  — " + [...new Set(bad)].slice(0, 4).join(" | ") : ""}`);
    };
    await step("home", async () => {
      await pg.goto(base + "#home", { waitUntil: "load", timeout: 120000 });
      await count("#hub .hsec table", 6, 90000);
      await until(() => !/Loading game-by-game/.test(document.querySelector("#hub").innerText), null, 120000);
    });
    await step("leaderboard, hitters", async () => { await hash("#leaderboard"); await count("#rows > li.row", 20);
      // the filters are a row of buttons, one per page, each opening its own dropdown (25 Oct 2026)
      await count("#tbtns .sbviews .sbview", 5);
      for (const k of ["positions", "stats", "dates"]) { await pg.evaluate((p) => document.querySelector('#tbtns [data-panel="' + p + '"]').click(), k); await until(() => !document.getElementById("pop").hidden); }
      await pg.evaluate(() => document.querySelector('#tbtns [data-panel="dates"]').click()); await until(() => document.getElementById("pop").hidden);
      if (await pg.$("#pagerbot .pbtn[title='Next page']:not([disabled])")) { await pg.evaluate(() => document.querySelector("#pagerbot .pbtn[title='Next page']").click()); await until(() => { const c = document.querySelector("#pagerbot [aria-current]"); return c && c.textContent === "2"; }); } });
    await step("leaderboard, pitchers", async () => { await prefs({ pos: "SP" }); await pg.reload({ waitUntil: "load" }); await count("#rows > li.row", 20); });
    if (!QUICK) {
      await step("leaderboard, last 100 PA", async () => { await prefs({ pos: "ALL" }); await pg.reload({ waitUntil: "load" }); await hash("#home"); await count("#hub .hsec .hmore", 2);
        await pg.evaluate(() => { const a = [...document.querySelectorAll("#hub .hsec")].find((s) => /Trending/.test(s.innerText)); a.querySelector(".hmore").click(); });
        await until(() => location.hash === "#leaderboard"); await count("#rows > li.row", 10, 120000);
        await pg.evaluate(() => document.querySelector("#rows > li.row .name, #rows > li.row .who").click()); await count("#xboard.xpop table.sbt tbody tr", 1, 60000);
        await simTap(); await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop")); });
      await step("leaderboard, 2025", async () => { await prefs({ pos: "ALL", lbDs: "mlb-2025" }); await pg.reload({ waitUntil: "load" }); await count("#rows > li.row", 20, 90000); await prefs({ lbDs: null }); });
      // a finished season's day rows are stored gzipped (tools/pack_hist.py): a 2025 starter's game log reads hist/days-2025.js.gz
      await step("a 2025 game log (gzipped)", async () => { await prefs({ pos: "SP", lbDs: "mlb-2025" }); await pg.reload({ waitUntil: "load" }); await count("#rows > li.row", 20, 90000);
        await pg.evaluate(() => document.querySelector("#rows > li.row .name, #rows > li.row .who").click()); await count("#xboard.xpop table.sbt tbody tr", 1, 60000);
        await pg.evaluate(() => { const b = [...document.querySelectorAll("#xboard .btabs .btab")].find((x) => /Game Logs/.test(x.textContent)); if (b) b.click(); });
        await count("#xboard table.glbt tbody tr", 3, 90000);
        await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop")); await prefs({ pos: "ALL", lbDs: null }); });
      await step("a player popup", async () => { await pg.reload({ waitUntil: "load" }); await hash("#leaderboard"); await count("#rows > li.row", 20);
        await pg.evaluate(() => document.querySelector("#rows > li.row .name, #rows > li.row .who").click()); await count("#xboard.xpop table.sbt tbody tr", 1, 60000);
        await simTap(); await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop")); });
      // Rankings is a room (27 Nov 2026): the landing offers presets; a new one is named and entered, the room has Rankings | Draft mode, search and position pills, and × saves and leaves
      await step("rankings", async () => { await hash("#rankings"); await count(".rlpage .rlnew", 1, 60000);
        await pg.evaluate(() => document.querySelector(".rlnew").click()); await count("#modal input", 1);
        await pg.evaluate(() => { document.querySelector("#modal input").value = "Check board"; [...document.querySelectorAll("#modal button")].find((x) => /Create and enter/.test(x.textContent)).click(); });
        await count("body.rankroom #rows li", 5, 60000); await count("#rrfind .rrpill", 8); await count("#rrfind input", 1); });
      await step("draft mode", async () => { await pg.evaluate(() => document.querySelector("#rankroomtop .rrsave").click()); await count(".rrwin", 1); await pg.evaluate(() => [...document.querySelectorAll(".rrwin .btn")].find((x) => /Draft mode/.test(x.textContent)).click()); await count("body.rankroom #rows li", 5, 60000);
        await pg.evaluate(() => document.querySelector("#rankroomtop .rrx").click()); await count(".rlpage .rlitem.on", 1);
        await pg.evaluate(() => { const o = JSON.parse(localStorage.getItem("draft2027.rankSets") || "{}"); delete o["Check board"]; localStorage.setItem("draft2027.rankSets", JSON.stringify(o)); localStorage.removeItem("draft2027.ranks"); localStorage.removeItem("draft2027.tiers"); }); });
    }
    // the Leaders bar (29 Oct 2026): the board draws the Leaderboard's bar with the page picker first; a pick (Role → SP) marks its button and
    // narrows the rows; the picker's list moves between the three pages
    if (!QUICK) await step("movers", async () => { await hash("#movers"); await count(".flawpage table tbody tr", 1, 120000);
      await pg.evaluate(() => document.querySelector(".flawpage table tbody tr .pbname").click()); await count(".fxwin", 1);
      // his name in the flaw popup opens his page as the Leaderboard's popup over Movers, the flaw popup gone (23 Oct 2026)
      await pg.evaluate(() => document.querySelector(".fxwin .fxname").click()); await count("#xboard.xpop table.sbt tbody tr", 1, 60000);
      await until(() => !document.querySelector(".fxwin") && !!document.querySelector("#xboard.xpop .xpopx")); await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop"));
      // the pitchers and a position through the bar's Position button (23 Oct 2026; the Leaders bar since 29 Oct), then back, so the next run starts where this one did; a pitcher's row opens the popup too
      await until(() => document.querySelector("#pitchboard .pgrow .lbviews .pgpick .pgcur")?.textContent.trim() === "Movers");
      for (const sd of ["All pitchers", "SS", "All hitters"]) { await pg.evaluate((t) => { document.querySelector('#pitchboard .lbviews .sbview[data-pick="pos"]').click(); [...document.querySelectorAll(".ddmenu .ddi")].find((x) => x.textContent === t).click(); }, sd);
        await until((t) => document.querySelector('#pitchboard .lbviews .sbview[data-pick="pos"]')?.getAttribute("aria-label") === "Position: " + t && document.querySelectorAll(".flawpage table tbody tr").length > 0, sd, 120000);
        if (sd === "All pitchers") { await pg.evaluate(() => document.querySelector(".flawpage table tbody tr .pbname").click()); await count("#xboard.xpop table.sbt tbody tr", 1, 60000);
          await until(() => location.hash === "#movers" && !document.querySelector("#xboard .pbback")); await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop")); } } });
    // Bullpens (28 Oct 2026): the overview's 30 teams, one team's pen through the Team pill, a name's popup, back to every team
    if (!QUICK) await step("bullpens", async () => { await hash("#bullpens"); await count(".bppage table tbody tr", 20, 120000);
      await until(() => document.querySelector("#pitchboard .pgrow .lbviews .pgpick .pgcur")?.textContent.trim() === "Bullpens");   // the Fantasy pages' bar (29 Oct 2026)
      for (const [tm, n] of [["NYY", 5], ["All teams", 20]]) { await pg.evaluate((t) => { document.querySelector('#pitchboard .lbviews .sbview[data-pick="team"]').click(); [...document.querySelectorAll(".ddmenu .ddi")].find((x) => x.textContent.startsWith(t)).click(); }, tm);
        await until(([t, k]) => document.querySelector('#pitchboard .lbviews .sbview[data-pick="team"]')?.getAttribute("aria-label") === "Team: " + t && document.querySelectorAll(".bppage table tbody tr").length >= k, [tm === "All teams" ? "All teams" : tm, n], 60000);
        if (tm === "NYY") { await pg.evaluate(() => document.querySelector(".bppage table tbody tr .pbname").click()); await count("#xboard.xpop table.sbt tbody tr", 1, 60000);
          await until(() => location.hash === "#bullpens" && !!document.querySelector("#xboard.xpop .xpopx")); await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop")); } } });
    // the Fantasy pages' bar (29 Oct 2026): the picker says the page, Window → Recent games and back, the picker to Scoring settings and back
    // the League tab (11 Nov 2026): the connect form, then — with ESPN's API answered by the made-up league in tools/league_fixture.cjs, so no one's
    // real league and no network — a connection, his team, the four views with their tables, a name's popup, and removing the league again
    await step("league", async () => {
      const FIX = JSON.stringify(require("./league_fixture.cjs").league({ points: true, auction: true }));
      await pg.route(/lm-api-reads\.fantasy\.espn\.com/, (r) => r.fulfill({ status: /seasons\/\d{4}\//.test(r.request().url()) && !r.request().url().includes(`/seasons/${FIX.match(/"seasonId":(\d+)/)[1]}/`) ? 404 : 200, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: FIX }));
      await pg.evaluate(() => { localStorage.removeItem("draft2027.league"); localStorage.removeItem("draft2027.leagueui"); });
      await hash("#league"); await count("#hub .lgform input", 1);
      if (!QUICK) {
        await pg.fill("#hub .lgform input", "https://fantasy.espn.com/baseball/league?leagueId=424242"); await pg.evaluate(() => document.querySelector("#hub .lgform button").click());
        await count("#hub .lgteams .lgteam", 8, 30000); await pg.evaluate(() => document.querySelectorAll("#hub .lgteams .lgteam")[2].click());
        await until(() => location.hash === "#league/team" && document.querySelectorAll("#hub table.lgt tbody tr").length >= 15, null, 60000);
        for (const v of ["league", "fa", "draft"]) { await hash("#league/" + v); await until(() => document.querySelectorAll("#hub table.lgt tbody tr").length >= 8, null, 60000); }
        await pg.evaluate(() => document.querySelector("#hub table.lgt .pbname").click());
        await until(() => !!document.querySelector("#xboard.xpop .xpopx") && !!document.querySelector("#xboard.xpop table.sbt tbody tr"), null, 90000);
        await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop") && location.hash === "#league/draft");
      }
      await pg.evaluate(() => { localStorage.removeItem("draft2027.league"); localStorage.removeItem("draft2027.leagueui"); });
      await pg.unroute(/lm-api-reads\.fantasy\.espn\.com/);
    });
    await step("fantasy", async () => { await hash("#fantasy"); await count("#fboard table tbody tr", 10, 90000);
      await until(() => document.querySelector("#fboard .pgrow .lbviews .pgpick .pgcur")?.textContent.trim() === "Fantasy leaderboard" && document.querySelectorAll('#fboard .lbviews .sbview[data-pick]').length >= 5);
      await pg.evaluate(() => { document.querySelector('#fboard .lbviews .sbview[data-pick="win"]').click(); [...document.querySelectorAll(".ddmenu .ddi")].find((x) => x.textContent === "Recent games").click(); });
      await until(() => location.hash === "#fantasy/trending" && document.querySelector('#fboard .lbviews .sbview[data-pick="win"]')?.classList.contains("set")); await count("#fboard table tbody tr", 5, 90000);
      await pg.evaluate(() => { document.querySelector('#fboard .lbviews .sbview[data-pick="win"]').click(); [...document.querySelectorAll(".ddmenu .ddi")].find((x) => x.textContent === "Full season").click(); });
      await until(() => location.hash === "#fantasy/leaders"); await count("#fboard table tbody tr", 10, 90000);
      await pg.evaluate(() => { document.querySelector("#fboard .lbviews .pgpick").click(); [...document.querySelectorAll(".ddmenu .ddi")].find((x) => x.textContent === "Scoring settings").click(); });
      await until(() => location.hash === "#fantasy/settings" && document.querySelector("#fboard .pgrow .lbviews .pgpick .pgcur")?.textContent.trim() === "Scoring settings" && !!document.querySelector("#fboard .fpresets"));
      await pg.evaluate(() => { document.querySelector("#fboard .lbviews .pgpick").click(); [...document.querySelectorAll(".ddmenu .ddi")].find((x) => x.textContent === "Fantasy leaderboard").click(); });
      await until(() => location.hash === "#fantasy/leaders"); await count("#fboard table tbody tr", 10, 90000); });
    await step("phone bar", async () => {   // the bottom bar on a phone (29 Oct 2026): Home · Leaders · Fantasy · League · Settings since 11 Nov 2026; three tabs on 30 Oct (Search and Settings moved to the top bar) — Leaders and Fantasy plain links to the page last open in their group, no sheets — and the search from the bar; hidden on a desktop
      const shown = await pg.evaluate(() => { const b = document.querySelector(".pbar"); return b ? getComputedStyle(b).display !== "none" : null; });
      if (shown === null) throw new Error("no .pbar");
      if (name.startsWith("phone")) { if (!shown) throw new Error("the phone bar is hidden");
        await until(() => document.querySelectorAll(".pbar > a, .pbar > button").length === 4 && document.querySelectorAll(".pbar > a[data-mode]").length === 4 && !document.querySelector('.pbar > a[href="#league"]') && !document.querySelector(".pbarsheet") && getComputedStyle(document.querySelector(".navtog")).display === "none" && document.querySelector(".phtop .phthru") && getComputedStyle(document.querySelector("#gsearch")).display === "none" && document.querySelector('.pbar > a[href="#settings"]') && document.querySelector('.phtop .psbtn') && document.querySelector('.pbar > a[data-mode="home"] svg') && document.querySelector("header.top").offsetHeight <= 90);   // 14 Nov 2026: no top bar, League inside Fantasy, Search the fourth tab
        // the Leaders tab goes to the Leaders page last open (the steps above left the board or Movers) and lights; once the bar's picker has moved
        // to the Leaderboard, the tab remembers that instead; the Fantasy tab the same for its five pages
        const lh = await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="leaderboard"]').getAttribute("href"));
        if (!/^#(leaderboard|trending|pitches|movers)$/.test(lh)) throw new Error("the Leaders tab links to " + lh);
        await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="leaderboard"]').click());
        await until((h) => location.hash === h && document.querySelector('.pbar > a[data-mode="leaderboard"]').getAttribute("aria-current") === "page" && !document.querySelector('.pbar > a[data-mode="draftmode"]').hasAttribute("aria-current"), lh);
        await pg.evaluate(() => { [...document.querySelectorAll(".sbviews.lbviews .pgpick")].find((x) => x.getClientRects().length).click(); [...document.querySelectorAll(".ddmenu .ddi")].find((x) => x.textContent === "Leaderboard").click(); });
        await until(() => location.hash === "#leaderboard" && document.querySelector('.pbar > a[data-mode="leaderboard"]').getAttribute("href") === "#leaderboard"); await count("#rows > li.row", 20, 60000);
        await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="home"]').click()); await until(() => location.hash === "#home" && document.querySelector('.pbar > a[data-mode="home"]').getAttribute("aria-current") === "page");
        const fh = await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="draftmode"]').getAttribute("href"));
        if (!/^#(rankings|draft|fantasy(\/\w+)?|bullpens|mock)$/.test(fh)) throw new Error("the Fantasy tab links to " + fh);
        await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="draftmode"]').click());
        await until((h) => location.hash === h && document.querySelector('.pbar > a[data-mode="draftmode"]').getAttribute("aria-current") === "page" && !document.querySelector('.pbar > a[data-mode="leaderboard"]').hasAttribute("aria-current"), fh);
        // the search from the top bar (30 Oct 2026; the bottom bar's tab before): the magnifier opens the header over the page with the box focused, a pick closes it
        await pg.evaluate(() => document.querySelector(".phtop .psbtn").click());
        await until(() => document.body.classList.contains("psearchon") && getComputedStyle(document.querySelector("header.top")).display !== "none" && document.activeElement === document.getElementById("gq"));
        await pg.type("#gq", "Judge"); await count("#glist .addhit", 1);
        await pg.evaluate(() => [...document.querySelectorAll("#glist .addhit")].find((x) => /^Aaron Judge/.test(x.textContent)).click());
        await until(() => location.hash === "#player/592450" && !document.body.classList.contains("psearchon") && getComputedStyle(document.querySelector("#gsearch")).display === "none"); }
      else { if (shown) throw new Error("the phone bar shows on a desktop");
        await until(() => getComputedStyle(document.querySelector("header.top")).display !== "none" && getComputedStyle(document.querySelector(".pscancel")).display === "none"); } });
    if (!QUICK) {
      // the bar in one spot (29 Oct 2026): on every Leaders and Fantasy page the bar's left edge and top are the same pixels, its picker as wide
      // within a group, and the Leaderboard's, the board's and Movers' table frames share their four edges
      await step("the bar in one spot", async () => {
        const G = {};
        for (const [h, ready, fr] of [["#leaderboard", () => document.querySelectorAll("#rows > li.row").length > 20, "#bscroll"],                                        ["#movers", () => document.querySelectorAll("#pitchboard .flawpage table tbody tr").length > 0, "#pitchboard .flawpage > .pbscroll"], 
                                       ["#fantasy/leaders", () => document.querySelectorAll("#fboard table tbody tr").length > 5], ["#bullpens", () => document.querySelectorAll(".bppage table tbody tr").length > 20], ["#mock", () => !!document.querySelector("#pitchboard .mkset")], ["#fantasy/settings", () => !!document.querySelector("#fboard .fpresets")]]) {
          await hash(h); await until(ready, undefined, 120000); await pg.waitForTimeout(300);
          const g = await pg.evaluate((sel) => { const vis = (q) => [...document.querySelectorAll(q)].find((e) => e.getClientRects().length), R = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); };
            const b = vis(".sbviews.lbviews"), p = b && b.querySelector(".pgpick"), f = sel ? vis(sel) : null; return { bar: b ? R(b) : null, pick: p ? R(p) : null, frame: f ? R(f) : null }; }, fr || null);
          if (!g.bar || !g.pick) throw new Error(h + ": no bar"); if (fr && !g.frame) throw new Error(h + ": no frame"); G[h] = g; }
        const near = (a, b, n = 1, foot = n) => a.every((v, i) => Math.abs(v - b[i]) <= (i === 3 ? foot : n))   /* the foot may differ: the Leaderboard's 25-row page hugs its rows on a tall screen (14 Nov 2026) */, ref = G["#leaderboard"], grp = (h) => (/^#(leaderboard|pitches|movers)$/.test(h) ? "#leaderboard" : "#bullpens");
        for (const h in G) { if (!near(G[h].bar.slice(0, 2), ref.bar.slice(0, 2))) throw new Error(`the bar moves: ${h} at ${G[h].bar.slice(0, 2)} vs ${ref.bar.slice(0, 2)}`);
          const q = G[grp(h)].pick; if (!near(G[h].pick.slice(0, 2), q.slice(0, 2)) || Math.abs(G[h].pick[2] - G[h].pick[0] - (q[2] - q[0])) > 1) throw new Error(`the picker moves: ${h} ${G[h].pick} vs ${q}`);
          if (G[h].frame && !near(G[h].frame, ref.frame, 10, 12)) throw new Error(`the frame differs: ${h} ${G[h].frame} vs ${ref.frame}`); } });
      // the Mock draft (29 Oct 2026): the bar's picker says the page; Start draft opens the room as a popup; its × leaves it (the draft pauses) and
      // the page offers Enter the draft room; Enter reopens it; Escape leaves again; the draft is cleared so the next run starts clean
      await step("mock draft", async () => { await hash("#mock"); await until(() => document.querySelector("#pitchboard .pgrow .lbviews .pgpick .pgcur")?.textContent.trim() === "Mock draft" && !!document.querySelector("#pitchboard .mkset .mkgo"), 90000);
        await pg.evaluate(() => document.querySelector("#pitchboard .mkset .mkgo").click());   /* the home's New mock draft (2 Dec 2026) */
        await until(() => /Start/.test(document.querySelector("#pitchboard .mkset .mkgo")?.textContent || "") && !!document.querySelector("#pitchboard .mkhubx"));
        await pg.evaluate(() => document.querySelector("#pitchboard .mkset .mkgo").click());
        await until(() => { const r = document.querySelector("#mkroom"); return r && !r.hidden && !!r.querySelector(".mktop") && !!r.querySelector(".mklist") ; });
        // a name opens his whole page as the popup over the room and holds the clock; closing it resumes the clock (27 Nov 2026)
        await pg.evaluate(() => document.querySelector("#mkroom .mklist .pbname").click());
        await until(() => { const x = document.querySelector("#xboard"), r = document.querySelector("#mkroom"), b = x && x.getBoundingClientRect(); return x && !x.hidden && x.classList.contains("xpop") && !!x.querySelector(".pgbar") && document.querySelector("#modal").hidden && +getComputedStyle(x).zIndex > +getComputedStyle(r).zIndex && /Paused/.test(document.querySelector("#mkclock").textContent)
          && b.left >= 8 && b.right <= innerWidth - 8 && b.top >= 56 && b.bottom < innerHeight - 40; });   /* a window over the room, the room around it (27 Nov 2026) */
        await pg.keyboard.press("Escape"); await until(() => document.querySelector("#xboard").hidden && !document.querySelector("#mkroom").hidden && !/Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.evaluate((ph) => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Settings/.test(x.textContent)).click(), name.startsWith("phone")); await until(() => !!document.querySelector("#mkroom .mksetpane"));
        await pg.evaluate((ph) => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Board/.test(x.textContent)).click(), name.startsWith("phone")); await until(() => !document.querySelector("#mkroom .mksetpane"));
        // a phone's room is one window (27 Nov 2026): the site's bottom bar hides, the room's tabs are the bar at its foot; My team's head holds still
        if (name.startsWith("phone")) { await until(() => getComputedStyle(document.querySelector("nav.pbar")).visibility === "hidden" && document.querySelectorAll("#mkroom .mknav .mknavb").length === 5);
          await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Teams/.test(x.textContent)).click());
          await until(() => { const sc = document.querySelector("#mkroom .mkside.mkfix .mkscroll"), th = sc && sc.querySelector("thead th"); return !!th && Math.abs(th.getBoundingClientRect().top - sc.getBoundingClientRect().top) < 4; });
          await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Players/.test(x.textContent)).click()); await until(() => !!document.querySelector("#mkroom .mklist")); }
        // the × asks (27 Nov 2026): Keep drafting lets the clock run again, Pause draft leaves with the draft paused, the page offers Return to draft,
        // the room comes back paused with a Resume, Escape opens the window again and End draft ends it
        await pg.keyboard.press("Escape"); await until(() => !!document.querySelector("#mkroom .mkleave") && /Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.evaluate(() => document.querySelector("#mkroom .mkleave .mkstay").click()); await until(() => !document.querySelector("#mkroom .mkleave") && !/Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.keyboard.press("Escape"); await until(() => !!document.querySelector("#mkroom .mkleave .mkpause"));
        await pg.evaluate(() => document.querySelector("#mkroom .mkleave .mkpause").click());
        await until(() => document.querySelector("#mkroom").hidden && /Return to draft/.test(document.querySelector("#pitchboard .mkpagebtns .mkgo")?.textContent || "") && /paused/.test(document.querySelector("#pitchboard .mkcard")?.textContent || ""));
        if (name.startsWith("phone") && await pg.evaluate(() => getComputedStyle(document.querySelector("nav.pbar")).visibility === "hidden")) throw new Error("the site's bottom bar stayed hidden after leaving the room");
        // Return to draft picks the draft back up with the clock running (since 4 Dec 2026, #1049 — it used to come back paused); the top box's own
        // Pause / Resume (6 Dec 2026) stops the clock and starts it again
        await pg.evaluate(() => document.querySelector("#pitchboard .mkpagebtns .mkgo").click()); await until(() => !document.querySelector("#mkroom").hidden && /^Pause$/.test(document.querySelector("#mkroom .mkpzb")?.textContent || "") && !/Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.evaluate(() => document.querySelector("#mkroom .mkpzb").click()); await until(() => /Paused/.test(document.querySelector("#mkclock").textContent) && /Resume/.test(document.querySelector("#mkroom .mkpzb").textContent));
        await pg.evaluate(() => document.querySelector("#mkroom .mkpzb").click()); await until(() => !/Paused/.test(document.querySelector("#mkclock").textContent));
        // rewind (27 Nov 2026): a pick made, the Picks tab's Rewind on it asks, Rewind takes it off the board and leaves the draft paused with Resume
        await pg.evaluate(() => { const s = [...document.querySelectorAll("#mkroom .mkbtns .btn")].find((x) => /Start now/.test(x.textContent)); if (s) s.click(); });
        await until(() => { const d = document.querySelector("#mkroom .mklist .mkdraft"); if (d) d.click(); return (JSON.parse(localStorage.getItem("draft2027.mockdraft") || "{}").log || []).length >= 1; }, null, 45000);
        await pg.evaluate((ph) => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Board/.test(x.textContent)).click(), name.startsWith("phone")); await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mkboardsw .segbtn")].find((x) => /Picks/.test(x.textContent)).click());
        await until(() => !!document.querySelector("#mkroom .mklog li .mkrw"));
        await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mklog li")].find((li) => +li.value === 1).querySelector(".mkrw").click());
        await until(() => !!document.querySelector("#mkroom .mkrewind .mkpause") && /Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.evaluate(() => document.querySelector("#mkroom .mkrewind .mkpause").click());
        await until(() => !document.querySelector("#mkroom .mkrewind") && /Resume/.test(document.querySelector("#mkroom .mkpzb")?.textContent || "") && (JSON.parse(localStorage.getItem("draft2027.mockdraft")).log || []).length === 0);
        await pg.keyboard.press("Escape"); await until(() => !!document.querySelector("#mkroom .mkleave .btn-quiet"));
        // simulate the rest (29 Nov 2026): the draft finishes, every team full, and it is kept as the last mock
        await pg.evaluate(() => document.querySelector("#mkroom .mkleave .mkgo").click());
        await until(() => { const h = JSON.parse(localStorage.getItem("draft2027.mockhist") || "[]"), l = h[0] && h[0].d; return l && l.status === "done" && l.teams.every((t) => t.picks.length > 5); }, 90000);
        await until(() => (JSON.parse(localStorage.getItem("draft2027.mockhist") || "[]")).length > 0);
        // the finished draft asks for a name (2 Dec 2026): keep the default, land on the home page, open History from it
        await until(() => !!document.querySelector("#mkroom .mkleave input"));
        await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mkleave .btn")].find((x) => /Keep default/.test(x.textContent)).click());
        await until(() => document.querySelector("#mkroom").hidden && !!document.querySelector("#pitchboard .mkpagebtns") && /New mock draft/.test(document.querySelector("#pitchboard .mkcard").textContent));
        await pg.evaluate(() => [...document.querySelectorAll("#pitchboard .mkpagebtns .btn")].find((x) => x.textContent === "History").click());
        await until(() => !!document.querySelector("#pitchboard .mkhtable tbody .mkhname")); await pg.evaluate(() => document.querySelector("#pitchboard .mkhtable tbody .mkhname").click());
        await until(() => document.querySelectorAll("#pitchboard .mkteam tbody tr").length > 5);   /* One team */
        for (const m of [/All rosters/, /order/, /price/i]) await pg.evaluate((src) => [...document.querySelectorAll("#pitchboard .mkhist .seg .segbtn")].find((b) => new RegExp(src.slice(1, src.lastIndexOf("/")), src.slice(src.lastIndexOf("/") + 1)).test(b.textContent)).click(), String(m)).then(() => until(() => document.querySelectorAll("#pitchboard .mkteam tbody tr").length > 20));
        await pg.evaluate(() => localStorage.removeItem("draft2027.mockhist"));
        await pg.evaluate(() => { localStorage.removeItem("draft2027.mocklast"); const d = JSON.parse(localStorage.getItem("draft2027.mockdraft") || "null"); });
        await pg.evaluate(() => { const x = document.querySelector("#mkroom .mkx"); if (x) x.click(); }); await pg.waitForTimeout(300);
        await pg.evaluate(() => { localStorage.removeItem("draft2027.mockdraft"); localStorage.removeItem("draft2027.mocklast"); }); await pg.reload(); return;
        await pg.evaluate(() => document.querySelector("#mkroom .mkleave .btn-quiet").click()); await until(() => document.querySelector("#mkroom").hidden && !!document.querySelector("#pitchboard .mkset .mkgo") && !document.querySelector("#pitchboard .mkcard"), 20000);
        await pg.evaluate(() => localStorage.removeItem("draft2027.mockdraft")); });
      await step("settings", async () => { for (const t of ["glossary", "appearance", "key", "how"]) { await hash("#settings/" + t); await count(".stabs .btab", 3); } });
    }
    await step("hitter page", async () => { await hash("#player/592450"); await count("table.sbt tbody tr", 5, 60000);
      await clickAll("#xboard .btabs .btab");
      if (!QUICK) { await count(".sbviews .sbview", 5); await clickAll(".sbviews .sbview"); } });   // the five tables, a row of buttons on both layouts again (25 Oct 2026)
    await step("pitcher page", async () => { await hash("#player/694973"); await count("table.sbt tbody tr", 2, 60000); await clickAll("#xboard .btabs .btab");
      // Raw / Stuff in the header's control row (2 Nov 2026): Stuff, then back to Raw
      await count("#xboard .pgctl .pgcell", 4);
      for (const k of ["Stuff", "Raw"]) { await pg.evaluate(() => document.querySelector("#xboard .pgctl .pgside").click()); await pg.waitForTimeout(300);
        await pg.evaluate((k) => { const o = [...document.querySelectorAll(".ddmenu [role=option], .ddmenu button, .ddmenu li")].find((x) => x.textContent.trim() === k); if (o) o.click(); }, k);
        await until((k) => (document.querySelector("#xboard .pgctl .pgside") || {}).textContent.startsWith(k), k, 20000); } });
    // a name picked from the header search opens his page at the top, through an iPhone putting the page's scroll back once the keyboard has gone
    // (Sean, 23 Oct 2026: Skenes's page, searched from a scrolled page, opened at that page's scroll) — the restore after the blur mimicked
    await step("search from a scrolled page", async () => {
      await pg.evaluate(() => window.scrollTo(0, 600)); await pg.waitForTimeout(1600);   // past the open's own "to the top" moment
      if (!(await pg.evaluate(() => window.scrollY > 100))) throw new Error("the page didn't scroll down");
      await pg.evaluate(() => { const gq = document.getElementById("gq"), y = window.scrollY; gq.addEventListener("blur", () => setTimeout(() => window.scrollTo(0, y), 120), { once: true }); });
      if (name.startsWith("phone")) await pg.evaluate(() => document.querySelector(".phtop .psbtn").click()); else await pg.focus("#gq");   // a phone opens the box from the bar (29 Oct 2026)
      await pg.type("#gq", "Judge"); await count("#glist .addhit", 1);
      await pg.evaluate(() => [...document.querySelectorAll("#glist .addhit")].find((x) => /^Aaron Judge/.test(x.textContent)).click());
      await until(() => { const n = document.querySelector("#xboard .pgbname"); return !!(n && /Aaron Judge/.test(n.textContent) && document.querySelector("table.sbt tbody tr")); });
      await pg.waitForTimeout(1500);
      const y = await pg.evaluate(() => window.scrollY); if (y > 1) throw new Error(`Judge's page opened at ${y}px, not the top`);
    });
    // the iPhone's viewport heal (23 Oct 2026) flips the body's display and back and puts every scroller back: run by hand here, it must leave the
    // page and a sideways-scrolled table exactly where they were
    await step("viewport heal", async () => {
      // a table that scrolls sideways (a phone's season table; a desktop's fit, so there may be none)
      await pg.evaluate(() => { window.scrollTo(0, 500); window.__sc = [...document.querySelectorAll("#xboard .sbscroll, #xboard .brscroll")].find((e) => e.scrollWidth > e.clientWidth + 10) || null; if (window.__sc) window.__sc.scrollLeft = 120; }); await pg.waitForTimeout(1600);
      const before = await pg.evaluate(() => [window.scrollY, window.__sc ? window.__sc.scrollLeft : -1]);
      await pg.evaluate(() => window.__healViewport()); await pg.waitForTimeout(300);
      const after = await pg.evaluate(() => [window.scrollY, window.__sc ? window.__sc.scrollLeft : -1, !!document.querySelector("#xboard .pgbname")]);
      if (before[0] < 100 || (before[1] >= 0 && before[1] < 50)) throw new Error(`the page didn't scroll first (${before})`);
      if (Math.abs(after[0] - before[0]) > 2 || Math.abs(after[1] - before[1]) > 2 || !after[2]) throw new Error(`the heal moved the page: ${before} → ${after}`);
    });
    if (mid) await step("a minors card", async () => { await hash("#player/" + mid); await count("table.sbt tbody tr", 1, 90000); await clickAll("#xboard .btabs .btab"); });
    await ctx.close();
  }
  await browser.close(); srv.close();
  console.log(failed ? `check_site: ${failed} of ${steps} steps failed` : `check_site: all ${steps} steps passed`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error("check_site: " + e.message); process.exit(2); });
