// All-time top xwOBA seasons for home (Sean, 18 Nov 2026) → hist/topxw.js, from hist/career-bb.js + hist/index.js.
// 300+ PA (110 in 2020); both footings (pk = with his parks, n = park-neutral), top 25 each. Run after build_career.py.
const fs = require("fs"), path = require("path"), R = path.join(__dirname, "..");
global.window = {}; require(R + "/hist/career-bb.js"); require(R + "/hist/index.js");
const c = window.DRAFT_CAREER_BB, K = c.keys, iPA = K.indexOf("pa"), iN = K.indexOf("txw") + 1, iP = K.indexOf("txwpk") + 1;
const who = {}; for (const p of window.DRAFT_INDEX.players) for (const s of p.s) if (s[0] === "mlb-" + s[1] && s[2] === "H") { const w = (who[p.id] = who[p.id] || { n: p.name, t: {}, pa: {} }); w.t[s[1]] = s[5]; w.pa[s[1]] = s[4]; }
const all = [];
for (const [id, ys] of Object.entries(c.p)) for (const [y, r] of Object.entries(ys)) {
  const pa = who[id] && who[id].pa[y]; if (!(pa >= (+y === 2020 ? 110 : 300)) || !who[id]) continue;
  all.push({ id: +id, nm: who[id].n, y: +y, tm: who[id].t[y] || "", pa, n: r[iN], pk: r[iP] != null ? r[iP] : r[iN] });
}
// ranked by the share of that season's league (the site shows them on this season's scale, 27 Dec 2026); the file keeps each season's own numbers
require(R + "/data.js");
const IL = (window.DRAFT_INDEX.lg) || {}, lgW = (y) => (+y === window.DRAFT_DATA.meta.season ? window.DRAFT_DATA.meta.consts.lgwOBA : IL["mlb-" + y]);
for (const x of all) if (!(lgW(x.y) > 0)) throw new Error("no league wOBA for " + x.y);
const top = (k) => all.filter((x) => x[k] != null).sort((a, b) => b[k] / lgW(b.y) - a[k] / lgW(a.y)).slice(0, 25).map((x) => [x.id, x.nm, x.y, x.tm, x.pa, +x[k].toFixed(4)]);
const PK = c.pkeys, iU = PK.indexOf("stuff"), pw = {};
for (const p of window.DRAFT_INDEX.players) for (const s of p.s) if (s[0] === "mlb-" + s[1] && s[2] === "P") { const w = (pw[p.id] = pw[p.id] || { n: p.name, t: {}, ip: {} }); w.t[s[1]] = s[5]; w.ip[s[1]] = s[4]; }
const D = window.DRAFT_DATA.meta, LG = Object.assign({ [D.season]: D.consts.lgERA }, D.lgEras);
// best nERA seasons (Sean, 9 Dec 2026: "for best seasons can we add the same table but for pitchers too")
const iNE = PK.indexOf("nera"), ne = [];
for (const [id, ys] of Object.entries(c.pp || {})) for (const [y, r] of Object.entries(ys)) {
  const w = pw[id], ip = w && w.ip[y]; if (!(ip >= (+y === 2020 ? 60 : 162)) || r[iNE] == null) continue;
  if (LG[y]) ne.push([+id, w.n, +y, w.t[y] || "", ip, +(+r[iNE]).toFixed(3), r[iNE] / LG[y]]);   // ranked against that season's league
}
ne.sort((a, b) => a[6] - b[6]); ne.length = Math.min(ne.length, 25); ne.forEach((r) => r.pop());
// best Stuff+ seasons (28 Dec 2026), in xnERA's place
const st = [];
for (const [id, ys] of Object.entries(c.pp || {})) for (const [y, r] of Object.entries(ys)) {
  const w = pw[id], ip = w && w.ip[y]; if (!(ip >= (+y === 2020 ? 60 : 162)) || r[iU] == null) continue;
  st.push([+id, w.n, +y, w.t[y] || "", ip, r[iU]]);
}
st.sort((a, b) => b[5] - a[5]); st.length = Math.min(st.length, 25);
fs.writeFileSync(R + "/hist/topxw.js", "window.DRAFT_TOPXW = " + JSON.stringify({ pk: top("pk"), n: top("n"), ne, st }) + ";\n");
