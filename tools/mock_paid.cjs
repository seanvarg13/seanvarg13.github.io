/* The Mock draft's $ column is the room's price (Sean, 10 Dec 2026): MK_PAID in app.js is the room's average price for a player of each ADP over
   the curve's price for him, by kind (hitters / starters / relievers). This re-fits it from saved simulated drafts:

     node tools/mock_check.cjs 60 /tmp/sims.json      (saves the drafts)
     node tools/mock_paid.cjs /tmp/sims.json [more.json …]

   It prints a MK_PAID line to paste over the one in app.js, then by ADP band the column now, the column with the new table and what was paid.
   Kernel-smoothed in log ADP (BW=0.15 by default; set BW in the environment). Repo only. */
const fs = require("fs"), path = require("path");
const src = fs.readFileSync(path.join(__dirname, "..", "app.js"), "utf8");
const grab = (re) => JSON.parse(src.match(re)[1]);
const MKT = grab(/const MK_MKT = \{[^}]*prices: (\[[^\]]*\])/), TOP = grab(/const MK_TOP = (\[[^\]]*\])/), P = TOP.concat(MKT.slice(TOP.length));
const RPT = grab(/const MK_RPT = (\[[^\]]*\])/), RPB = +src.match(/const mkRpMul = [^\n]*?return ([\d.]+) \*/)[1];   // a reliever's 0.38 × his place among relievers by ADP (MK_RPT)
// mkCurve in app.js for Sean's room (14 teams, $200, 25 spots): the n-th player by ADP gets the n-th price
function curve(N, T, B) {
  const M = 14 * 25, tot = 14 * 200, sc = M / N, at = (i) => (i < P.length ? P[i] : 0);
  const raw = Array.from({ length: N }, (_, r) => { const t = Math.min(1, r / 60), q = r * (1 + (sc - 1) * t), i = Math.floor(q), f = q - i; return (at(i) * (1 - f) + at(i + 1) * f) / tot; });
  const over = raw.map((v) => Math.max(0, v * T * B - 1)), sum = over.reduce((a, b) => a + b, 0), cash = T * B - N;
  return over.map((v) => 1 + (sum ? v * cash / sum : 0));
}
const C = curve(350, 14, 200);
const sims = [];
for (const f of process.argv.slice(2)) { const d = JSON.parse(fs.readFileSync(f, "utf8")); sims.push(...(Array.isArray(d) ? d : d.sims)); }
if (!sims.length) { console.error("usage: node tools/mock_paid.cjs sims.json [more.json …]   (save them with: node tools/mock_check.cjs 60 sims.json)"); process.exit(2); }
const S = sims.length, by = new Map();
for (const s of sims) for (const l of s.log) if (l.adp != null && l.adp <= 350) (by.get(l.k) || by.set(l.k, { adp: l.adp, pos: l.pos, c: [] }).get(l.k)).c.push(l.cost);
const rpOrd = [...by.values()].filter((x) => x.pos === "RP").sort((a, b) => a.adp - b.adp), rpm = (x) => { const r = rpOrd.indexOf(x); return RPB * (r >= 0 && r < RPT.length ? RPT[r] : 1); };
const rows = [...by.values()].map((x) => ({ ...x, base: Math.max(1, C[x.adp - 1] * (x.pos === "RP" ? rpm(x) : 1)), paid: x.c.reduce((a, b) => a + b, 0) / x.c.length, w: x.c.length / S }));
const K = [1, 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 30, 40, 50, 60, 75, 90, 105, 120, 140, 160, 180, 200, 225, 250, 280, 320, 350], bw = +(process.env.BW || 0.15);
const fit = (kind, k) => { let sp = 0, sb = 0, sw = 0; for (const r of rows) { if (kind !== "all" && r.pos !== kind) continue; const d = Math.log(r.adp / k), w = Math.exp(-d * d / (2 * bw * bw)) * r.w; sp += w * r.paid; sb += w * r.base; sw += w; } return sw > 0.5 ? sp / sb : null; };
const out = { k: K, H: [], SP: [], RP: [] };
for (const kind of ["H", "SP", "RP"]) for (const k of K) { const v = fit(kind, k); out[kind].push(+(v == null ? fit("all", k) : v).toFixed(2)); }
console.log(`const MK_PAID = { k: [${out.k.join(", ")}],\n    H: [${out.H.join(", ")}],\n    SP: [${out.SP.join(", ")}],\n    RP: [${out.RP.join(", ")}] };`);
// the old table, read from app.js, against the new one, by ADP band
const oldT = (() => { const m = src.match(/const MK_PAID = \{ k: (\[[^\]]*\]),\s*H: (\[[^\]]*\]),\s*SP: (\[[^\]]*\]),\s*RP: (\[[^\]]*\]) \};/); return m ? { k: JSON.parse(m[1]), H: JSON.parse(m[2]), SP: JSON.parse(m[3]), RP: JSON.parse(m[4]) } : null; })();
const mul = (T, kind, a) => { if (!T) return 1; const k = T.k, v = T[kind]; if (a <= k[0]) return v[0]; for (let i = 1; i < k.length; i++) if (a <= k[i]) { const f = Math.log(a / k[i - 1]) / Math.log(k[i] / k[i - 1]); return v[i - 1] + (v[i] - v[i - 1]) * f; } return v[v.length - 1]; };
const m = (v) => v.reduce((a, b) => a + b, 0) / Math.max(1, v.length);
console.log(`\n${S} drafts. By ADP: the $ column in app.js now / with this table / the average paid (mean miss per player)`);
for (const [a, b] of [[1, 4], [5, 12], [13, 30], [31, 60], [61, 100], [101, 150], [151, 200], [201, 260], [261, 350]]) {
  const xs = rows.filter((r) => r.adp >= a && r.adp <= b), col = (T) => xs.map((r) => Math.max(1, Math.round(r.base * mul(T, r.pos, r.adp)))), was = col(oldT), now = col(out);
  const miss = (v) => m(xs.map((r, i) => Math.abs(v[i] - r.paid))).toFixed(2);
  console.log(`  ADP ${(a + "-" + b).padEnd(8)} $${m(was).toFixed(1).padStart(5)} (${miss(was)})   $${m(now).toFixed(1).padStart(5)} (${miss(now)})   paid $${m(xs.map((r) => r.paid)).toFixed(1).padStart(5)}`);
}
