#!/usr/bin/env node
/* The Mock draft against Sean's real 2026 auction (Sean, 9 Dec 2026: "review the current mock draft logic and ensure that it matches the
   draft behavior that i sent you from the prior season ... the rankings have been adjusted a bit so i want to ensure it goes as my draft did").
   Plays N whole 14 x $200 auctions on the room's own logic in headless Chrome (window.__mkSim in app.js: every seat bid by the computer, what
   Simulate the rest runs, nothing saved), then sets them beside his real draft (hist/auction-2027.js in nomination order, plus the six players
   the site can't match): the n-th dearest price, price bands, money spent by lot, average price by stage of the draft, and the split between
   hitters, starters and relievers, each with where the real draft falls among the simulated ones (a real value at the 0th or 100th percentile
   is a behaviour the room doesn't reproduce), and how many deep players the computer teams threw out early (Sean, 10 Dec 2026: "Heriberto
   Hernandez and Chase Meidroth and Sean Burke shouldn't get nominated early").
   Usage: node tools/mock_check.cjs [N=20] [out.json]       repo only; ~11 s a draft */
const path = require("path"), fs = require("fs"), H = require("./headless.cjs");
const ROOT = path.resolve(__dirname, "..");

// his draft: the 344 lots the site matched, plus the six it can't (no 2026 MLB line) at the prices his recap gave them
const MISSING = [[93, "Ryan Pepiot", 13, "SP"], [237, "Joe Musgrove", 1, "SP"], [305, "Jordan Westburg", 1, "H"], [325, "Aidan Miller", 1, "H"], [348, "Justin Steele", 1, "SP"], [349, "Luis Carpio", 1, "H"]];
function realDraft() {
  global.window = {}; require(path.join(ROOT, "hist/auction-2027.js"));
  const txt = fs.readFileSync(path.join(ROOT, "data.js"), "utf8"), D = JSON.parse(txt.slice(txt.indexOf("{"), txt.lastIndexOf("}") + 1));
  const by = new Map(D.players.map((p) => [p.type + p.id, p]));
  const log = Object.entries(window.DRAFT_AUC27.p).map(([k, [n, cost, nm]]) => { const p = by.get(k); return { n, k, cost, nm, pos: k[0] === "H" ? "H" : p && p.primary === "RP" ? "RP" : "SP" }; });
  for (const [n, nm, cost, pos] of MISSING) log.push({ n, k: nm, cost, nm, pos });
  return log.sort((a, b) => a.n - b.n);
}

function profile(log) {
  const L = log.slice().sort((a, b) => a.n - b.n), N = L.length, sum = L.reduce((s, x) => s + x.cost, 0), sorted = L.map((x) => x.cost).sort((a, b) => b - a);
  const band = (lo, hi) => L.filter((x) => x.cost >= lo && x.cost <= hi).length;
  const bands = { "$60+": band(60, 999), "$40-59": band(40, 59), "$30-39": band(30, 39), "$20-29": band(20, 29), "$10-19": band(10, 19), "$5-9": band(5, 9), "$3-4": band(3, 4), "$2": band(2, 2), "$1": band(1, 1) };
  const cum = {}; let acc = 0; L.forEach((x, i) => { acc += x.cost; if ([10, 25, 50, 75, 100, 150, 200, 250, 300].includes(i + 1)) cum[i + 1] = acc / sum; });
  const stage = {}; for (const [a, b] of [[0, 14], [14, 50], [50, 100], [100, 150], [150, 200], [200, 250], [250, 350]]) { const v = L.slice(a, b); stage[`${a + 1}-${b}`] = { avg: v.reduce((s, x) => s + x.cost, 0) / v.length, cheap: v.filter((x) => x.cost <= 2).length / v.length * 100 }; }
  const pos = {}; for (const g of ["H", "SP", "RP"]) { const v = L.filter((x) => x.pos === g), d = v.reduce((s, x) => s + x.cost, 0); pos[g] = { n: v.length, share: d / sum * 100, top: v.map((x) => x.cost).sort((a, b) => b - a).slice(0, 3) }; }
  return { N, sum, sorted, top20: sorted.slice(0, 20).reduce((a, b) => a + b, 0) / 20, bands, cum, stage, pos };
}

(async () => {
  const N = +(process.argv[2] || 20), out = process.argv[3];
  const { srv, base } = await H.serve(ROOT), br = await H.launch();
  const pg = await (await br.newContext({ viewport: { width: 1300, height: 900 }, serviceWorkers: "block" })).newPage();
  pg.on("pageerror", (e) => console.log("page error:", e.message));
  await pg.goto(base + "#home"); await pg.waitForFunction(() => !!window.__mkSim, null, { timeout: 90000 });
  const sims = [];
  for (let i = 0; i < N; i++) {
    const r = await pg.evaluate(() => window.__mkSim()); sims.push(r);
    const bad = r.log.length !== r.set.teams * r.set.spots || r.left.some((x) => x < 0) || new Set(r.log.map((l) => l.k)).size !== r.log.length;
    process.stdout.write(`draft ${i + 1}/${N}: ${r.log.length} lots${bad ? "  <-- WRONG: lots, money or a player sold twice" : ""}\n`);
  }
  await br.close(); srv.close();
  if (out) fs.writeFileSync(out, JSON.stringify(sims));

  const real = profile(realDraft()), P = sims.map((s) => profile(s.log));
  const q = (v, p) => { const s = v.slice().sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };
  const at = (v, x) => { const lo = v.filter((y) => y < x - 1e-9).length, eq = v.filter((y) => Math.abs(y - x) <= 1e-9).length; return Math.round((lo + eq / 2) / v.length * 100); };
  const f = (x, d) => (x == null || isNaN(x) ? "–" : (+x).toFixed(d));
  const line = (lab, r, get, d = 0) => { const v = P.map(get).filter((x) => x != null && !isNaN(x)); const pc = at(v, r);
    console.log(lab.padEnd(18), f(r, d).padStart(7), "   " + [q(v, 0.1), q(v, 0.5), q(v, 0.9)].map((x) => f(x, d)).join(" / ").padEnd(24), String(pc).padStart(4) + (pc <= 5 || pc >= 95 ? "  <--" : "")); };
  console.log(`\n${N} simulated drafts (14 teams, $200, 25 spots) beside Sean's 2026 auction\n${"".padEnd(18)} ${"real".padStart(7)}   sims 10th / 50th / 90th    real's pct`);
  for (let i = 0; i < 12; i++) line(`#${i + 1} price`, real.sorted[i], (p) => p.sorted[i]);
  line("top-20 average", real.top20, (p) => p.top20, 1);
  for (const b in real.bands) line(b + " players", real.bands[b], (p) => p.bands[b]);
  for (const c in real.cum) line(`spent by lot ${c}`, real.cum[c], (p) => p.cum[c], 3);
  for (const s in real.stage) { line(`lots ${s} avg $`, real.stage[s].avg, (p) => p.stage[s].avg, 1); line(`lots ${s} %$1-2`, real.stage[s].cheap, (p) => p.stage[s].cheap); }
  for (const g of ["H", "SP", "RP"]) { line(`${g} $ share %`, real.pos[g].share, (p) => p.pos[g].share, 1); line(`${g} players`, real.pos[g].n, (p) => p.pos[g].n); line(`${g} top price`, real.pos[g].top[0], (p) => p.pos[g].top[0]); }
  // nominations: lots <= 150 whose nominee's ADP is past 2 x the lot + 30 (Burke, ADP 158, at lot 45 is one), per draft, and the worst few
  const odd = []; for (const s of sims) for (const l of s.log) if (l.n <= 150 && l.adp > 2 * l.n + 30) odd.push(l);
  odd.sort((a, b) => (b.adp - 2 * b.n) - (a.adp - 2 * a.n));
  console.log(`\ndeep players thrown out early (lot <= 150, ADP past 2 x lot + 30): ${(odd.length / N).toFixed(1)} a draft${odd.length ? " — " + odd.slice(0, 4).map((l) => `${l.nm} (ADP ${l.adp}) at lot ${l.n}`).join("; ") : ""}`);
  // who the room pays most for: the board's top 12 by ADP and their average price
  const pr = {}; for (const s of sims) for (const l of s.log) (pr[l.k] = pr[l.k] || { nm: l.nm, adp: l.adp, val: l.val, c: [] }).c.push(l.cost);
  console.log("\nthe board's top 12: ADP, $ column, average price in the sims (10th-90th)");
  for (const x of Object.values(pr).filter((x) => x.adp <= 12).sort((a, b) => a.adp - b.adp)) console.log(`  ${String(x.adp).padStart(2)} ${x.nm.padEnd(24)} $${String(x.val).padStart(3)}   ${f(x.c.reduce((a, b) => a + b, 0) / x.c.length, 1).padStart(6)}  (${q(x.c, 0.1)}-${q(x.c, 0.9)})`);
})().catch((e) => { console.error(e); process.exit(2); });
