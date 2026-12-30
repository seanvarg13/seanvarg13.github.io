#!/usr/bin/env node
// hist/hand.js: every hitter's xwOBA, percentile and PA against lefties and righties this season (with his parks, then park-neutral), for the xwOBA Splits bars on
// his page (Sean, 30 Dec 2026). The site's own code (window.__handData in app.js) on the freshly built data.js and days-h.js. Run by cloud_daily.py after build_data.py;
// non-fatal there: without it, or with one older than data.js, the section waits until the day rows are in.
//
//   node tools/build_hand.cjs            (needs playwright-core and a Chrome; see tools/headless.cjs)
const fs = require("fs"), path = require("path");
const { serve, launch, DESK } = require("./headless.cjs");
const ROOT = path.resolve(__dirname, ".."), OUT = path.join(ROOT, "hist", "hand.js");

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
  } finally { await browser.close(); srv.close(); }
})().catch((e) => { console.error("build_hand: " + e.message); process.exit(1); });
