#!/usr/bin/env node
/* The Mock draft against Sean's real 2026 auction (Sean, 9 Dec 2026: "review the current mock draft logic and ensure that it matches the
   draft behavior that i sent you from the prior season ... the rankings have been adjusted a bit so i want to ensure it goes as my draft did").
   Plays N whole 14 x $200 auctions on the room's own logic in headless Chrome (window.__mkSim in app.js: every seat bid by the computer, what
   Simulate the rest runs, nothing saved), then sets them beside his real draft (hist/auction-2027.js in nomination order, plus the six players
   the site can't match): the n-th dearest price, price bands, money spent by lot, average price by stage of the draft, and the split between
   hitters, starters and relievers, each with where the real draft falls among the simulated ones (a real value at the 0th or 100th percentile
   is a behaviour the room doesn't reproduce), and how many deep players the computer teams threw out early (Sean, 10 Dec 2026: "Heriberto
   Hernandez and Chase Meidroth and Sean Burke shouldn't get nominated early"), the $ column against what the room paid, by ADP, and how closely the
   nominations follow the board and what coming up early does to a price, set beside his room (tools/mock_board2026.json: the 2026 preseason ADP
   of each player he sold — Sean, 10 Dec 2026: "make it so it like mostly goes by the general draft board order ... I'm also not sure if a guy going
   earlier than his draft board slot suggests should be causing his price to be much higher than the board says. Idk if that happened in my real
   draft").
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
  const stage = {}; for (const [a, b] of [[0, 14], [14, 50], [50, 100], [100, 150], [150, 200], [200, 250], [250, 350]]) { const v = L.slice(a, b); stage[`${a + 1}-${b}`] = { avg: v.reduce((s, x) => s + x.cost, 0) / v.length, cheap: v.filter((x) => x.cost <= 2).length / v.length * 100, le4: v.filter((x) => x.cost <= 4).length / v.length * 100 }; }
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

  const realLog = realDraft(), real = profile(realLog), P = sims.map((s) => profile(s.log));   /* once: require() caches hist/auction-2027.js */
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
  for (const s in real.stage) { line(`lots ${s} avg $`, real.stage[s].avg, (p) => p.stage[s].avg, 1); line(`lots ${s} %$1-2`, real.stage[s].cheap, (p) => p.stage[s].cheap); line(`lots ${s} %$1-4`, real.stage[s].le4, (p) => p.stage[s].le4); }
  for (const g of ["H", "SP", "RP"]) { line(`${g} $ share %`, real.pos[g].share, (p) => p.pos[g].share, 1); line(`${g} players`, real.pos[g].n, (p) => p.pos[g].n); line(`${g} top price`, real.pos[g].top[0], (p) => p.pos[g].top[0]); }
  // nominations: lots <= 150 whose nominee's ADP is past 2 x the lot + 30 (Burke, ADP 158, at lot 45 is one), per draft, and the worst few
  const odd = []; for (const s of sims) for (const l of s.log) if (l.n <= 150 && l.adp > 2 * l.n + 30) odd.push(l);
  odd.sort((a, b) => (b.adp - 2 * b.n) - (a.adp - 2 * a.n));
  console.log(`\ndeep players thrown out early (lot <= 150, ADP past 2 x lot + 30): ${(odd.length / N).toFixed(1)} a draft${odd.length ? " — " + odd.slice(0, 4).map((l) => `${l.nm} (ADP ${l.adp}) at lot ${l.n}`).join("; ") : ""}`);
  // who the room pays most for: the board's top 12 by ADP and their average price
  const pr = {}; for (const s of sims) for (const l of s.log) (pr[l.k] = pr[l.k] || { nm: l.nm, adp: l.adp, val: l.val, pos: l.pos, c: [] }).c.push(l.cost);
  console.log("\nthe board's top 12: ADP, $ column, average price in the sims (10th-90th)");
  for (const x of Object.values(pr).filter((x) => x.adp <= 12).sort((a, b) => a.adp - b.adp)) console.log(`  ${String(x.adp).padStart(2)} ${x.nm.padEnd(24)} $${String(x.val).padStart(3)}   ${f(x.c.reduce((a, b) => a + b, 0) / x.c.length, 1).padStart(6)}  (${q(x.c, 0.1)}-${q(x.c, 0.9)})`);
  // the $ column against what the room paid, by ADP (each player once, his average over the drafts): the column is meant to be the room's price
  const m = (v) => (v.length ? v.reduce((a, b) => a + b, 0) / v.length : NaN);
  console.log("\nthe $ column against the average price paid, by ADP: all / hitters / starters / relievers");
  for (const [a, b] of [[1, 4], [5, 12], [13, 30], [31, 60], [61, 100], [101, 150], [151, 200], [201, 260], [261, 350]]) {
    const xs = Object.values(pr).filter((x) => x.adp >= a && x.adp <= b), one = (v) => (v.length ? `$${f(m(v.map((x) => x.val)), 1)} / $${f(m(v.map((x) => m(x.c))), 1)}` : "–");
    console.log(`  ADP ${(a + "-" + b).padEnd(8)} ${one(xs).padEnd(16)} ${one(xs.filter((x) => x.pos === "H")).padEnd(16)} ${one(xs.filter((x) => x.pos === "SP")).padEnd(16)} ${one(xs.filter((x) => x.pos === "RP"))}`);
  }
  // what each room pays at a spot on its board, by kind (Sean, 22 Dec 2026): the measure the $ values are built on (MK_SLOT / MK_NTH in app.js). His spots are the
  // 2026 preseason ADP's rank among the players he sold, the mock's its own ADP's; the 2027 board has fewer starters near the top, so theirs run above his spot for spot
  { const A = new Map(JSON.parse(fs.readFileSync(path.join(__dirname, "mock_board2026.json"), "utf8")).lots);
    const sl = (v) => { v.sort((x, y) => x.a - y.a).forEach((x, i) => { x.s = i + 1; }); return v; };
    const RR = sl(realLog.filter((l) => A.has(l.n)).map((l) => ({ a: A.get(l.n), c: l.cost, pos: l.pos }))), SS = sims.flatMap((s) => sl(s.log.map((l) => ({ a: l.adp, c: l.cost, pos: l.pos }))));
    const sd = (v) => { const l = v.map((x) => Math.log(x)), u = m(l); return Math.sqrt(m(l.map((x) => (x - u) ** 2))); };
    console.log("\naverage price at each stretch of the board, real / mock (spread = sd of log price, real / mock):");
    for (const [lo, hi] of [[1, 4], [5, 12], [13, 30], [31, 60], [61, 100], [101, 150], [151, 200], [201, 260], [261, 350]]) {
      const g = (v, k) => v.filter((x) => x.s >= lo && x.s <= hi && (!k || x.pos === k)).map((x) => x.c), one = (k) => { const a = g(RR, k), b = g(SS, k); return a.length || b.length ? `$${f(m(a), 1)} / $${f(m(b), 1)}` : "–"; };
      console.log(`  spots ${(lo + "-" + hi).padEnd(8)} ${one().padEnd(16)} spread ${f(sd(g(RR)), 2)} / ${f(sd(g(SS)), 2)}   H ${one("H").padEnd(16)} SP ${one("SP").padEnd(16)} RP ${one("RP")}`); } }
  // the board order: each lot's board slot = his ADP's rank among the players sold; on slot = within 15% of it (slot / lot), early = 15%+ before it
  const rb = JSON.parse(fs.readFileSync(path.join(__dirname, "mock_board2026.json"), "utf8")).lots, realAdp = new Map(rb);
  const R0 = realLog.filter((l) => realAdp.has(l.n)).map((l) => ({ n: l.n, cost: l.cost, a: realAdp.get(l.n) }));
  const slots = (lots) => { const L = lots.filter((x) => x.a != null).sort((x, y) => x.a - y.a); L.forEach((x, i) => { x.br = i + 1; x.e = x.br / x.n; }); return L; };
  const spear = (xs, ys) => { const rk = (v) => { const o = v.map((x, i) => [x, i]).sort((a, b) => a[0] - b[0]), r = []; o.forEach(([, i], j) => { r[i] = j; }); return r; }; const a = rk(xs), b = rk(ys), n = a.length, c = (n - 1) / 2; let t = 0, ta = 0, tb = 0; for (let i = 0; i < n; i++) { t += (a[i] - c) * (b[i] - c); ta += (a[i] - c) ** 2; tb += (b[i] - c) ** 2; } return t / Math.sqrt(ta * tb); };
  const order = (L) => { const T = L.filter((x) => x.br <= 150), k = (p) => T.filter(p).length / T.length * 100, U = L.filter((x) => x.n <= 200);
    return [k((x) => x.e >= 0.87 && x.e < 1.15), k((x) => x.e >= 1.15), k((x) => x.e < 0.87), k((x) => x.e >= 1.5 || x.e < 0.67), spear(U.map((x) => x.n), U.map((x) => x.br))]; };
  const oR = order(slots(R0)), oS = sims.map((s) => order(slots(s.log.map((l) => ({ n: l.n, cost: l.cost, a: l.adp }))))), oM = oR.map((_, i) => m(oS.map((o) => o[i])));
  console.log("\nhow closely nominations follow the board (players on the top 150 of the board; his board = the 2026 preseason ADP):");
  const ol = (lab, o) => console.log(`  ${lab.padEnd(6)} within 15% of their slot ${f(o[0], 0).padStart(3)}%   15%+ early ${f(o[1], 0).padStart(3)}%   15%+ late ${f(o[2], 0).padStart(3)}%   50%+ off ${f(o[3], 0).padStart(3)}%   lot-to-board rank correlation (lots 1-200) ${f(o[4], 3)}`);
  ol("real", oR); ol("mock", oM);
  // coming up early and the price: log price against the same board slot's typical price (a smooth fit of log price on board slot, per draft)
  const resid = (L) => { const bins = [1, 4, 8, 13, 20, 30, 45, 65, 90, 120, 160, 210, 270, 400], fit = [];
    for (let i = 0; i < bins.length - 1; i++) { const v = L.filter((x) => x.br >= bins[i] && x.br < bins[i + 1]); fit.push({ c: Math.sqrt(bins[i] * (bins[i + 1] - 1)), v: v.length ? q(v.map((x) => Math.log(x.cost)), 0.5) : null }); }
    const P = fit.filter((p) => p.v != null), at = (br) => { if (br <= P[0].c) return P[0].v; for (let i = 1; i < P.length; i++) if (br <= P[i].c) { const t = Math.log(br / P[i - 1].c) / Math.log(P[i].c / P[i - 1].c); return P[i - 1].v + (P[i].v - P[i - 1].v) * t; } return P[P.length - 1].v; };
    for (const x of L) x.res = Math.log(x.cost) - at(x.br); return L; };
  const rR = resid(slots(R0)), rS = sims.flatMap((s) => resid(slots(s.log.map((l) => ({ n: l.n, cost: l.cost, a: l.adp })))));
  console.log("\ncoming up early or late and the price, against what players of the same board slot went for (median; lots per draft):");
  for (const [lo, hi, tag] of [[1, 60, "board 1-60"], [61, 150, "board 61-150"]]) for (const [a, b, lab] of [[0, 0.87, "15%+ late"], [0.87, 1.15, "on slot"], [1.15, 99, "15%+ early"]]) {
    const pick = (L) => L.filter((x) => x.e >= a && x.e < b && x.br >= lo && x.br <= hi), pc = (L) => (L.length ? `${((Math.exp(q(L.map((x) => x.res), 0.5)) - 1) * 100).toFixed(0)}%` : "–");
    const vR = pick(rR), vS = pick(rS);
    console.log(`  ${tag.padEnd(13)} ${lab.padEnd(11)} real ${pc(vR).padStart(5)} (${String(vR.length).padStart(2)} lots)   mock ${pc(vS).padStart(5)} (${(vS.length / N).toFixed(1).padStart(4)} a draft)`);
  }
})().catch((e) => { console.error(e); process.exit(2); });
