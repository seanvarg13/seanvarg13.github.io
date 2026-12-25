#!/usr/bin/env node
// hist/xngap.js: each MLB pitcher-season's nERA − xnERA (null without an xnERA), batters faced and xBB%, by the site's own code (window.__xnGap in app.js):
// the season table's xnERA and xBB% columns. It was made by hand, once, so a new season's row would have read "–" all year (22 Dec 2026, item 1 of the
// review). Run by cloud_daily.py after build_data.py with the season being built (and the one just finished, the morning data.js moves on).
//
//   node tools/build_xngap.cjs 2027 [2026 …]      (needs playwright-core and a Chrome; see tools/headless.cjs)
const fs = require("fs"), path = require("path");
const { serve, launch, DESK } = require("./headless.cjs");
const ROOT = path.resolve(__dirname, ".."), FILE = path.join(ROOT, "hist", "xngap.js"), YEARS = process.argv.slice(2).filter((y) => /^\d{4}$/.test(y));

(async () => {
  if (!YEARS.length) throw new Error("name a season");
  const t0 = Date.now(), win = {};
  if (fs.existsSync(FILE)) new Function("window", fs.readFileSync(FILE, "utf8"))(win);
  const all = win.DRAFT_XNGAP || {}, { srv, base } = await serve(ROOT), browser = await launch(), did = [];
  try {
    const page = await (await browser.newContext(DESK)).newPage(), errs = [];
    page.on("pageerror", (e) => errs.push(e.message));
    // nothing outside the repo, and no build.json: a page whose stamp doesn't match it reloads itself, which would end the run half way
    await page.route(/^https?:\/\//, (r) => (r.request().url().startsWith(base) && !/\/build\.json/.test(r.request().url()) ? r.continue() : r.abort()));
    await page.goto(base + "#home", { waitUntil: "commit", timeout: 120000 });
    await page.waitForFunction(() => typeof window.__xnGap === "function", null, { timeout: 90000 });
    for (const y of YEARS) {
      let late; const got = await Promise.race([page.evaluate((y) => window.__xnGap(+y), y), new Promise((_, no) => { late = setTimeout(() => no(new Error(y + " took over 90 s")), 90000); })]); clearTimeout(late);
      const n = Object.keys(got || {}).length; if (n < 30) { console.log(`${y}: only ${n} pitchers, left as it was`); continue; }
      for (const id in all) if (all[id][y]) { delete all[id][y]; if (!Object.keys(all[id]).length) delete all[id]; }
      for (const id in got) (all[id] = all[id] || {})[y] = got[id];
      did.push(`${y} (${n} pitchers)`);
    }
    if (errs.length) throw new Error("the page threw: " + errs.slice(0, 3).join(" | "));
  } finally { await browser.close(); srv.close(); }
  if (!did.length) return;
  fs.writeFileSync(FILE, "window.DRAFT_XNGAP = " + JSON.stringify(all) + ";\n");
  console.log(`hist/xngap.js: ${did.join(", ")} · ${(fs.statSync(FILE).size / 1024).toFixed(0)} KB, ${((Date.now() - t0) / 1000).toFixed(0)} s`);
})().catch((e) => { console.error("build_xngap: " + e.message); process.exit(1); });
