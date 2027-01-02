#!/usr/bin/env node
// hist/hand.js: every hitter's xwOBA, percentile and PA against lefties and righties this season (with his parks, then park-neutral), for the xwOBA Splits bars on
// his page (Sean, 30 Dec 2026). The site's own code (window.__handData in app.js) on the freshly built data.js and days-h.js. Run by cloud_daily.py after build_data.py;
// non-fatal there: without it, or with one older than data.js, the section waits until the day rows are in.
// hist/handy.js: the same for every finished season, one table under those bars (2 Jan 2027). Made again when a season file has joined hist/, or with --past
// (after a rescore, and after any change to the xwOBA formula).
//
//   node tools/build_hand.cjs [--past]   (needs playwright-core and a Chrome; see tools/headless.cjs)
const fs = require("fs"), path = require("path");
const { serve, launch, DESK } = require("./headless.cjs");
const ROOT = path.resolve(__dirname, ".."), OUT = path.join(ROOT, "hist", "hand.js"), PAST = path.join(ROOT, "hist", "handy.js");
const cur = +/"season":\s*(\d{4})/.exec(fs.readFileSync(path.join(ROOT, "data.js"), "utf8").slice(0, 20000))[1];
// the finished seasons (data.js's own is hand.js's) with a file of their own, and the ones handy.js has
const seasons = fs.readdirSync(path.join(ROOT, "hist")).map((f) => (/^mlb-(\d{4})\.js$/.exec(f) || [])[1]).filter((y) => y && +y !== cur).sort();
const had = () => { try { const w = {}; new Function("window", fs.readFileSync(PAST, "utf8"))(w); return w.DRAFT_HANDY.y.join(); } catch (e) { return ""; } };

(async () => {
  const t0 = Date.now(), { srv, base } = await serve(ROOT), browser = await launch();
  try {
    const page = await (await browser.newContext(DESK)).newPage(), errs = [];
    page.on("pageerror", (e) => errs.push(e.message));
    // nothing outside the repo is needed (fonts, MLB's API for a bio): leave it out, so the run is quick and the same every time
    await page.route(/^https?:\/\//, (r) => (r.request().url().startsWith(base) && !/\/build\.json/.test(r.request().url()) ? r.continue() : r.abort()));
    await page.goto(base + "#home", { waitUntil: "load", timeout: 120000 });
    await page.waitForFunction(() => typeof window.__handData === "function", null, { timeout: 60000 });
    const data = await page.evaluate(() => window.__handData());
    if (errs.length) throw new Error("the page threw: " + errs.slice(0, 3).join(" | "));
    const n = Object.keys((data && data.p) || {}).length; if (!n) throw new Error("no hitters came back");
    const json = JSON.stringify(data);
    fs.writeFileSync(OUT, "window.DRAFT_HAND = " + json + ";\n");
    console.log(`hist/hand.js (${(json.length / 1024).toFixed(0)} KB, ${((Date.now() - t0) / 1000).toFixed(0)} s): ${n} hitters`);
    if (process.argv.includes("--past") || had() !== seasons.join()) {
      const p = {}, left = seasons.slice(), t1 = Date.now();
      await Promise.all([0, 1, 2, 3].map(async () => {                 // a tab a season, four at a time
        for (let y; (y = left.shift());) {
          const g = await (await browser.newContext(DESK)).newPage(); g.on("pageerror", (e) => errs.push(e.message));
          await g.route(/^https?:\/\//, (r) => (r.request().url().startsWith(base) && !/\/build\.json/.test(r.request().url()) ? r.continue() : r.abort()));
          await g.goto(base + "#home", { waitUntil: "load", timeout: 120000 }); await g.waitForFunction(() => typeof window.__handYear === "function", null, { timeout: 60000 });
          const o = await g.evaluate((k) => window.__handYear(k), "mlb-" + y); await g.context().close();
          if (Object.keys(o).length < 200) throw new Error(`only ${Object.keys(o).length} hitters for ${y}`);
          for (const id in o) (p[id] = p[id] || {})[y] = o[id];
        }
      }));
      if (errs.length) throw new Error("the page threw: " + errs.slice(0, 3).join(" | "));
      const j = JSON.stringify({ y: seasons, p }); fs.writeFileSync(PAST, "window.DRAFT_HANDY = " + j + ";\n");
      console.log(`hist/handy.js (${(j.length / 1024).toFixed(0)} KB, ${((Date.now() - t1) / 1000).toFixed(0)} s): ${seasons[0]}-${seasons[seasons.length - 1]}, ${Object.keys(p).length} hitters`);
    }
  } finally { await browser.close(); srv.close(); }
})().catch((e) => { console.error("build_hand: " + e.message); process.exit(1); });
