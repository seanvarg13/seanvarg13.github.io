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

// his iPhone's home-screen app (22 Dec 2026): iOS draws its own status bar, so the page has 393 x 793, the last 34 of them the home strip
const IPHONE = { ...PHONE, viewport: { width: 393, height: 793 } }, STRIP = 34;
// Whatever scrolls on the open page, taken to its very end and put back (Sean, 22 Dec 2026: "some of the percentile bars are covered by the bottom tab
// thing" at the end of the bars; no step had ever scrolled that far). The last line there has to clear the phone's bottom bar, or the home strip where
// there's no bar; a table's own window has to show more than a couple of rows (the Mock draft's Trends had two on his phone); and a full-screen page's
// × has to be there still. → what's wrong, a line each
const END = (strip) => {
  const cs = getComputedStyle, shown = (e) => e.getClientRects().length > 0 && cs(e).visibility !== "hidden", one = (q) => [...document.querySelectorAll(q)].find(shown), R = (e) => e.getBoundingClientRect(), doc = document.scrollingElement;
  const over = (e) => { const r = R(e), q = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(24, r.height / 2)); return !!q && e.contains(q); };   // not covered: his page over the draft room hides the room's own tabs on a computer
  const root = one("#xboard.xpop") || one("#mkroom") || document.body, bars = [...document.querySelectorAll(".pbar, #mkroom .mknav")].filter((e) => shown(e) && over(e)).map((e) => R(e).top).filter((y) => y > innerHeight / 2);
  const foot = bars.length ? Math.min(...bars) : innerHeight - strip, bad = [], first = root === document.body ? doc : root;
  const folded = (e) => { for (let d = e.closest("details:not([open])"); d; d = d.parentElement.closest("details:not([open])")) if (!(d.firstElementChild && d.firstElementChild.contains(e))) return true; return false; };
  const S = [first, ...root.querySelectorAll("*")].filter((e, i) => !i || (e.scrollHeight > e.clientHeight + 2 && /auto|scroll/.test(cs(e).overflowY) && shown(e))), was = S.map((x) => x.scrollTop);
  for (const x of S) { x.scrollTop = 1e7; const box = x === doc ? root : x; let low = 0, who = "";
    for (const e of box.querySelectorAll("*")) { if (![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()) || !shown(e) || folded(e) || e.closest(".pbar, .mknav")) continue; const r = R(e); if (r.width < 3 || r.height < 3 || r.bottom <= low) continue;
      let b = r.bottom, out = false; for (let a = e; a && a !== box && !out; a = a.parentElement) { const q = cs(a); if (q.position === "fixed") out = true; else if (a !== e && q.overflowY !== "visible") { const c = R(a).bottom; if (r.top >= c - 1) out = true; b = Math.min(b, c); } }
      if (!out && b > low) { low = b; who = e.textContent.trim().slice(0, 28); } }
    if (low > foot + 4) bad.push(`scrolled to the end, "${who}" sits ${Math.round(low - foot)} px under the ${bars.length ? "bottom bar" : "screen's foot"}`);
    if (x !== first && x.matches(".sbscroll, .brscroll, .pbscroll, .board-scroll, .mklist") && x.clientHeight < 130 && x.scrollHeight > 4 * x.clientHeight) bad.push(`a table's window is ${x.clientHeight} px tall for ${x.scrollHeight} px of rows`); }
  const X = one(".mkhubx, #xboard.xpop .xpopx"); if (X && (R(X).bottom < 4 || R(X).top > innerHeight)) bad.push("the × scrolled away");
  // what's put away is off the screen (26 Dec 2026: on a computer the draft room had stayed over the page after Pause draft)
  for (const e of document.querySelectorAll("[hidden]")) if (cs(e).display !== "none") bad.push(`${e.id || e.className || e.tagName} is put away but still on the screen`);
  // a player's page from the top down (22 Dec 2026: in the draft room his 2027 boxes had slid over his tabs, and a gray strip showed under the top bar)
  const xb = one("#xboard"), card = xb && xb.querySelector(":scope > .cardtop"), tabs = xb && xb.querySelector(":scope > .ptabs"), hd = one("header.top");
  if (card && tabs && R(tabs).top < R(card).bottom - 2) bad.push(`his tabs start ${Math.round(R(card).bottom - R(tabs).top)} px up inside his banner`);
  if (card && hd && xb.matches(".xpop") && Math.abs(R(xb).top - R(hd).bottom) > 1) bad.push(`his window starts ${Math.round(R(xb).top - R(hd).bottom)} px from the top bar`);
  if (tabs && innerWidth > 1240 && new Set([...tabs.querySelectorAll(".btab")].filter(shown).map((t) => Math.round(R(t).top))).size > 1) bad.push("his tabs take two rows");
  // his header (24 Dec 2026): in the UNC pair every letter and number in it wears the jersey's outline ("make all of the text like that not just a select portion of it"), except in its
  // white boxes, where only an open one's do; and in any scheme the Summary's labels keep to one line, no two of a row's numbers run together, and the year's pill is clear of the career's
  if (card) { const bands = [xb.querySelector(":scope > .pgbar"), card].filter(Boolean), said = (e) => `"${e.textContent.trim().slice(0, 16)}" in his header`;
    if (document.documentElement.dataset.uni === "unc") for (const e of bands.flatMap((b) => [...b.querySelectorAll("*")])) { if (!shown(e) || e.closest("svg, .ddlist, .ddmenu") || ![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue; const line = parseFloat(cs(e).webkitTextStrokeWidth) > 0, plain = e.closest(".pgctl, .pgx, .xpopx, .fchip, .fanttile") && !e.closest(".ddon, [aria-pressed=true]"); if (line === !!plain) bad.push(`${said(e)} ${plain ? "is outlined on white" : "has no outline"}`); }
    for (const row of card.querySelectorAll(".pbsrow")) { let last = null; for (const e of row.querySelectorAll(".pbsl, .pbsh, .pbsv")) { if (!shown(e)) continue; const g = document.createRange(); g.selectNodeContents(e); const L = [...g.getClientRects()].filter((r) => r.width > 1); if (!L.length) continue;
      const box = { l: Math.min(...L.map((r) => r.left)), r: Math.max(...L.map((r) => r.right)) }; if (Math.max(...L.map((r) => r.bottom)) - Math.min(...L.map((r) => r.top)) > 34) bad.push(`${said(e)} takes two lines`);
      if (last && box.l < last.r + 2) bad.push(`${said(e)} runs into the number before it`); if (e.matches(".sep") && box.l < R(e).left + 1) bad.push(`${said(e)} stands on the line beside it`); last = box; } }
    const pills = [...card.querySelectorAll(".pbchip")].filter(shown).map(R).sort((x, y) => x.top - y.top); if (pills.some((r, i) => pills.slice(0, i).some((q) => r.top < q.bottom + 2 && r.bottom > q.top - 2 && r.left < q.right + 2 && r.right > q.left - 2))) bad.push("two pills in his header touch"); }   /* a pitcher has two a row: nERA and xnERA */
  // a letter's painted edge isn't cut off by the box it's in (23 Dec 2026: "James Wood" had lost the left of its J, "Caglianone" the foot of its g). Each piece of lettering is tried with a J
  // in front and a g at the end, since the names change
  const pen = document.createElement("canvas").getContext("2d");
  for (const e of root.querySelectorAll("*")) { const c = cs(e), edge = parseFloat(c.webkitTextStrokeWidth) / 2; if (!edge || e.closest("svg, table") || e.matches(".pbdot") /* the dot at the start of his position line is cut off on purpose */ || !shown(e) || folded(e) || ![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    const g = document.createRange(); g.selectNodeContents(e); const L = [...g.getClientRects()].filter((r) => r.width > 1); if (!L.length) continue; pen.font = `${c.fontWeight} ${c.fontSize} ${c.fontFamily}`;
    const J = pen.measureText("J"), q = pen.measureText("g"), z = L[L.length - 1], left = Math.min(...L.map((r) => r.left)) - J.actualBoundingBoxLeft - edge, foot = z.top + (J.fontBoundingBoxAscent * z.height) / (J.fontBoundingBoxAscent + J.fontBoundingBoxDescent) + q.actualBoundingBoxDescent + edge;
    for (let a = e; a && a !== root; a = a.parentElement) { const k = cs(a); if (k.display === "inline" || (k.overflowX === "visible" && k.overflowY === "visible")) continue; if (a.scrollWidth > a.clientWidth + 1 || a.scrollHeight > a.clientHeight + 12) break; const r = R(a);
      if (left < r.left + a.clientLeft - 0.6 || foot > r.top + a.clientTop + a.clientHeight + 0.6) bad.push(`"${e.textContent.trim().slice(0, 20)}" is cut off by its box`); break; } }
  // an edge is painted behind its letters, not over them (24 Dec 2026: without paint-order on the same rule a computer's open page link was all navy edge)
  for (const e of root.querySelectorAll("*")) { const c = cs(e); if (parseFloat(c.webkitTextStrokeWidth) > 0 && !/^stroke/.test(c.paintOrder) && shown(e) && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) bad.push(`the edge of "${e.textContent.trim().slice(0, 20)}" is painted over its letters`); }
  // a button's letters are one color on one ground (24 Dec 2026: the picked nERA tab had its "n" in a little blue box). Appearance's cards are little pictures of a theme
  for (const b of root.querySelectorAll("button:not(.uniopt, .fontcard), a.btn, header.top .modes > a")) { if (!shown(b)) continue; const T = [b, ...b.querySelectorAll("*")].filter((e) => shown(e) && !e.closest("svg") && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()));
    const box = (e) => { for (let a = e; a !== b; a = a.parentElement) { const g = cs(a).backgroundColor; if (!/, 0\)$|transparent/.test(g) && g !== cs(b).backgroundColor) return true; } return false; };
    if (new Set(T.map((e) => cs(e).webkitTextFillColor)).size > 1 || T.some(box)) bad.push(`the button "${b.textContent.trim().slice(0, 20)}" is in two colors`); }
  // nothing sits under a panel's ×
  const shut = one("#pop .pop-close"); if (shut) for (const e of document.querySelectorAll("#pop :is(button, select, input)")) { if (e === shut || !shown(e)) continue; const r = R(e), x = R(shut); if (r.right > x.left + 1 && r.left < x.right - 1 && r.bottom > x.top + 1 && r.top < x.bottom - 1) bad.push(`"${e.textContent.trim().slice(0, 20)}" sits under the panel's ×`); }
  // the Leaderboard's names stand over their own numbers (23 Dec 2026: with the fonts already in, the first draw's header was measured in another typeface than its rows)
  const ch = one("#colhead"), row = ch && one("#rows > li.row:not(.brgap):not(.brtot) .row-main");
  if (row) { const cells = (e) => [...e.children].flatMap((c) => (cs(c).display === "contents" ? [...c.children] : [c])).filter((c) => R(c).width > 1), H = cells(ch), C = cells(row);
    const off = H.find((h, i) => C[i] && Math.max(Math.abs(R(h).left - R(C[i]).left), Math.abs(R(h).right - R(C[i]).right)) > 1.5); if (off) bad.push(`the column name "${off.textContent.trim()}" is out of line with its numbers`); }
  // nothing springs back at its end on an iPhone, and a swipe that starts on a table that only goes sideways still scrolls the page (23 Dec 2026)
  if (cs(document.documentElement).overscrollBehaviorY !== "none") bad.push("the page itself bounces");
  for (const e of root.querySelectorAll("*")) { const c = cs(e), y = /auto|scroll/.test(c.overflowY), x = /auto|scroll/.test(c.overflowX); if ((!x && !y) || !shown(e)) continue;
    const sx = x && e.scrollWidth > e.clientWidth + 1, sy = y && e.scrollHeight > e.clientHeight + 1, who = `${e.tagName.toLowerCase()}.${String(e.getAttribute("class") || "").split(" ").slice(0, 2).join(".")}`;
    /* a long career's season table passes a swipe on to the page while it rests at an end (sbEdge in app.js): the one that may */
    const rest = e.matches(".sbwin.sbend") && (e.scrollTop <= 1 || e.scrollTop >= e.scrollHeight - e.clientHeight - 1);
    if ((sx && c.overscrollBehaviorX !== "none") || (sy && c.overscrollBehaviorY !== "none" && !rest)) bad.push(`${who} bounces at its end`);
    if (sx && !sy && c.overscrollBehaviorY !== "auto" && first === doc && doc.scrollHeight > innerHeight + 1 && !e.closest("header, .pbar, .pop, .phwin")) bad.push(`a swipe on ${who} can't scroll the page`); }
  // one thin line round things, and no shadow but the site's own (23 Dec 2026: a table's shadow had made the page beside it a shade darker than the white gaps between its columns). A percentile bubble's
  // white ring is Savant's, the samples in Appearance draw a uniform's own stripe, and the halo on a colored pill is what makes its white number readable
  const SH = "rgba(19, 41, 75, 0.34)";   // the one soft shadow boxes, bars, tables and buttons have (28 Dec 2026, --sh in styles.css): no other
  const ink = (q) => !!q && !/, 0\)$|transparent/.test(q);
  for (const e of root.querySelectorAll("*")) { if (e.closest("svg, .uniopt") || !shown(e) || e === document.activeElement) continue; const c = cs(e), who = () => `${e.tagName.toLowerCase()}.${String(e.getAttribute("class") || "").split(" ").slice(0, 2).join(".")}`;
    const parts = c.boxShadow === "none" ? [] : [...c.boxShadow.matchAll(/(rgba?\([^)]*\)) (-?[\d.]+)px (-?[\d.]+)px ([\d.]+)px (-?[\d.]+)px/g)].filter((m) => ink(m[1]));
    if (parts.some((m) => +m[4] > 0 && m[1] !== SH) || /drop-shadow/.test(c.filter) || (c.textShadow !== "none" && !e.matches(".uchip, .uchip *"))) bad.push(`${who()} has a shadow`);
    const wide = ["Top", "Right", "Bottom", "Left"].filter((s) => parseFloat(c[`border${s}Width`]) > 1.05 && c[`border${s}Style`] !== "none" && ink(c[`border${s}Color`])).length;
    if (!e.matches(".bub") && (wide > 1 || parts.some((m) => !+m[2] && !+m[3] && !+m[4] && +m[5] > 1.05))) bad.push(`${who()} has a bold outline`); }
  // in the UNC pair the picked one of a set of buttons is the jersey's color and the others are white (Sean, 26 Dec 2026: "when there are other button options let's make the selected one be the
  // [light blue] fill and the others be just white fill"), and a box that stands on that color is white too: filled the same, it had only its line to show it was a box
  if (document.documentElement.dataset.uni === "unc") { pen.fillStyle = cs(document.documentElement).getPropertyValue("--uj").trim(); const J = `rgb(${pen.fillStyle.match(/\w\w/g).map((x) => parseInt(x, 16)).join(", ")})`, on = (e) => { while (e && !ink(cs(e).backgroundColor)) e = e.parentElement; return e ? cs(e).backgroundColor : ""; };
    for (const e of root.querySelectorAll(".segbtn, .mkpill, .ptab, .hdropt, .pbtn, .btab, .sbview, .obrk, .mkbt, .mksnd, .mkqswb, .mkqpill, .mkfbtn, .mkfsearch, header.top .modes > a")) { if (!shown(e)) continue;
      const it = e.matches('.on, .ddon, [aria-pressed="true"], [aria-selected="true"], [aria-expanded="true"], [aria-current]:not([aria-current="false"]), .mkqpill:not(.mkqoff)');
      if ((on(e) === J) !== it) bad.push(`"${(e.textContent.trim() || e.className).slice(0, 20)}" is ${it ? "picked and white" : "not picked and filled in"}`); }
    for (const e of root.querySelectorAll("*")) { if (e.closest("svg, .uniopt") || e.matches("table, thead, tbody, tr, th, td, #pagerbot [aria-current]") || !shown(e)) continue; const c = cs(e); if ((ink(c.backgroundColor) && c.backgroundColor !== J) || on(e.parentElement) !== J) continue;
      const line = (q) => ink(q) && q !== J, sides = ["Top", "Right", "Bottom", "Left"].filter((s) => parseFloat(c[`border${s}Width`]) > 0 && c[`border${s}Style`] !== "none" && line(c[`border${s}Color`])).length, ring = c.boxShadow.match(/^(rgba?\([^)]*\)) 0px 0px 0px 1px/);
      if (sides > 2 || (ring && line(ring[1]))) bad.push(`"${(e.textContent.trim() || e.className).slice(0, 20)}" is a box in the color of what it stands on`); } }
  // every table on his page is in a .tbx, under its own name, and nothing in one sticks out of its sides (23 Dec 2026)
  if (xb) { for (const t of xb.querySelectorAll("table.sbt")) if (shown(t) && !t.closest(".tbx")) bad.push(`a table outside a .tbx: "${t.textContent.trim().slice(0, 28)}"`);
    for (const e of [...xb.querySelectorAll(".tbx")].filter(shown)) { const r = R(e); if (r.left < 0 || r.right > innerWidth + 1) bad.push(`"${e.textContent.trim().slice(0, 28)}" runs off the page`);
      for (const c of e.children) { const q = R(c); if (q.width > 1 && (q.left < r.left - 1 || q.right > r.right + 1)) bad.push(`${c.className} sticks out of "${e.textContent.trim().slice(0, 28)}"`); } } }
  S.forEach((x, i) => { x.scrollTop = was[i]; }); return bad;
};

// the bold italic number of a column is its best among the qualified players listed (23 Dec 2026: under "last 100 PA" the season's bests were being matched, so a .422 was marked with a .446 above it)
const MARKS = () => { const D = window.DRAFT_DATA, ref = new Set(D.players.filter((p) => (p.type === "P" ? p.bf : p.pa) >= D.meta.refMinPA).map((p) => p.type + p.id)), bad = [];
  const rows = [...document.querySelectorAll("#rows > li.row[data-key]")].filter((r) => ref.has(r.dataset.key)).map((r) => [...r.querySelectorAll(".pct:not(.off)")]), val = (c) => (c ? parseFloat([...c.childNodes].filter((x) => x.nodeType === 3).map((x) => x.textContent).join("")) : NaN);
  for (let i = 0; rows[0] && i < rows[0].length; i++) { const all = rows.map((r) => val(r[i])).filter((x) => !isNaN(x)), ends = [Math.min(...all), Math.max(...all)];
    for (const r of rows) if (r[i] && r[i].dataset.lead && !ends.includes(val(r[i]))) bad.push(`${val(r[i])} is marked as the best ${(r[i].querySelector(".lbl") || {}).textContent}, the list has ${ends.join(" to ")}`); }
  return bad; };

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
  for (const [name, vp] of [["phone", IPHONE], ["desktop", DESK]]) {
    if (process.env.VIEW && process.env.VIEW !== name) continue;   // VIEW=phone or desktop: one size, so the two can run side by side
    const ctx = await browser.newContext(vp);
    if (process.env.SCHEME) {   // SCHEME=cowboys: the check in that color scheme, UNC Main otherwise
      const LS = { "draft2027.scheme": JSON.stringify(process.env.SCHEME) };
      for (const m of fs.readFileSync(path.join(ROOT, "themes.js"), "utf8").matchAll(/getItem\("(draft2027\.\w+1)"\)/g)) LS[m[1]] = "1";   // the one-time moves, or the page goes back to the default
      await ctx.addInitScript((o) => { for (const k in o) if (localStorage.getItem(k) == null) localStorage.setItem(k, o[k]); }, LS);
    }
    const pg = await ctx.newPage(), errs = [];
    if (name === "phone") { try { await (await ctx.newCDPSession(pg)).send("Emulation.setSafeAreaInsetsOverride", { insets: { top: 0, topMax: 0, bottom: STRIP, bottomMax: STRIP } }); } catch (e) { /* an older Chrome: no home strip */ } }
    const foot = async (at) => { const bad = await pg.evaluate(END, name === "phone" ? STRIP : 0); if (bad.length) throw new Error((at ? at + ": " : "") + [...new Set(bad)].slice(0, 2).join("; ")); };
    const marks = async () => { const bad = await pg.evaluate(MARKS); if (bad.length) throw new Error(bad.slice(0, 2).join("; ")); };
    pg.on("dialog", (d) => d.accept());   // a confirm() (ending a mock draft) is answered yes
    // pictures and fonts from elsewhere aren't the site's to check, and they slow it down; MLB's API (a bio, a game log) stays
    await pg.route(/^https?:\/\//, (r) => { const q = r.request(); return !q.url().startsWith(base) && ["image", "font", "media"].includes(q.resourceType()) ? r.abort() : r.continue(); });
    pg.on("request", (r) => { if (/^https:\/\/fonts\.(googleapis|gstatic)\.com/.test(r.url())) errs.push("a font asked for from Google: " + r.url().slice(8, 90)); });   // they're in fonts/ (23 Dec 2026)
    pg.on("pageerror", (e) => errs.push("script error: " + e.message.split("\n")[0]));
    pg.on("response", (r) => { const u = r.url(); if (u.startsWith(base) && r.status() >= 400 && !OK_404.test(u.split("?")[0])) errs.push(`HTTP ${r.status()} ${u.slice(base.length).split("?")[0]}`); });
    const hash = async (h) => { await pg.evaluate((x) => { location.hash = x; }, h); await pg.waitForTimeout(300); };
    // poll for a page's content, giving up at once when the page has thrown (a broken page shouldn't cost a minute's wait)
    let stepAt = 0;   // errs' length when the step began
    const until = async (fn, arg, ms = 60000) => { const t0 = Date.now(); ms = Math.min(ms, +process.env.MAXWAIT || ms);   /* MAXWAIT: a shorter wait while working on the check */
      for (;;) { if (await pg.evaluate(fn, arg).catch(() => false)) return;
        if (errs.slice(stepAt).some((e) => e.startsWith("script error"))) throw new Error("gave up waiting after the error");
        if (Date.now() - t0 > ms) throw new Error(`timed out after ${ms / 1000} s: ${String(fn).slice(0, 140)}`); await pg.waitForTimeout(250); } };
    const press = (sel) => pg.locator(sel).first().click({ timeout: 6000 }).catch(() => { throw new Error(`"${sel}" can't be pressed: it's out of sight or something lies over it`); });   /* a real click where the button stands */
    const count = (sel, n, ms) => until(([s, k]) => document.querySelectorAll(s).length >= k, [sel, n], ms);
    const clickAll = async (sel, end) => { const n = await pg.$$eval(sel, (a) => a.length); for (let i = 0; i < n; i++) { await pg.evaluate(([s, k]) => { const b = document.querySelectorAll(s)[k]; if (b) b.click(); }, [sel, i]); await pg.waitForTimeout(500); if (end) await foot(end + " " + (i + 1)); } return n; };
    // a Similar name in the Leaderboard's popup opens him in the popup, the × still there (Sean, 21 Oct 2026: under a last-N-PA window it drew his
    // old-style card under the popup, out of sight; with no window it went to his full page, which has no ×)
    const tabTo = (name) => pg.evaluate((n) => { const b = [...document.querySelectorAll("#xboard .ptabs .btab")].find((x) => x.textContent === n); if (!b) throw new Error("no tab " + n); b.click(); }, name);
    // Stats starts with his Playing time (a pitcher's Workload), as wide as the season table's title under it
    const topBox = async (name) => { await until((n) => { const row = document.querySelector("#xboard .ptabs + .pbboxrow"), box = row && row.querySelector(".pbplay"); return !!(box && box.querySelector(".pbinfohd").textContent.startsWith(n) && box.querySelectorAll(".plcell").length === 5 && row.nextElementSibling.matches(".sblock")); }, name, 60000);
      const off = await pg.evaluate(() => { const [a, b] = ["#xboard .pbplay", "#xboard .sblock .sbhead"].map((q) => document.querySelector(q).getBoundingClientRect()); return Math.max(Math.abs(a.left - b.left), Math.abs(a.right - b.right)); }); if (await pg.evaluate(() => !!document.querySelector("#xboard .pbduo"))) {   // a computer: Bio left of it on one row
        const [a, b] = await pg.evaluate(() => [...document.querySelectorAll("#xboard .pbduo > .pbinfo")].map((e) => { const r = e.getBoundingClientRect(); return [r.top, r.right, r.left]; })); if (!b || Math.abs(a[0] - b[0]) > 1.5 || a[1] > b[2]) throw new Error(`Bio isn't left of ${name} on one row`); }
      else if (off > 1.5) throw new Error(`${name} is ${off}px out of line with the season table`); };
    const simTap = async () => { await tabTo("Stats"); await count("#xboard.xpop .simname", 1, 60000);
      const who = await pg.evaluate(() => { const b = document.querySelector("#xboard.xpop .simname"), w = b.textContent.replace(/ '\d\d$/, ""); b.click(); return w; });
      await until((w) => { const n = document.querySelector("#xboard.xpop .pgbname"); return !!(n && n.textContent.startsWith(w) && document.querySelector("#xboard.xpop .xpopx") && document.getElementById("modal").hidden && document.querySelector("#xboard.xpop table.sbt tbody tr")); }, who, 90000); };
    const prefs = async (patch) => { await pg.evaluate((p) => { let o = {}; try { o = JSON.parse(localStorage.getItem("draft2027.prefs") || "{}"); } catch (e) {} Object.assign(o, { v: 2 }, p); localStorage.setItem("draft2027.prefs", JSON.stringify(o)); }, patch); };
    const step = async (label, fn) => {
      if (process.env.ONLY && !new RegExp(process.env.ONLY).test(label)) return;
      steps++; const n0 = stepAt = errs.length, t0 = Date.now(); let thrown = null;
      try { await fn(); await foot(); } catch (e) { thrown = e.message.split("\n")[0]; }
      const bad = errs.slice(n0).concat(thrown ? [thrown] : []);
      if (bad.length) failed++;
      console.log(`${bad.length ? "FAIL" : "ok  "} ${name.padEnd(7)} ${label.padEnd(28)} ${((Date.now() - t0) / 1000).toFixed(1)} s${bad.length ? "  — " + [...new Set(bad)].slice(0, 4).join(" | ") : ""}`);
    };
    await step("home", async () => {
      await pg.goto(base + "#home", { waitUntil: "load", timeout: 120000 });
      await count("#hub .hc table", 6, 90000);
      await until(() => !/Loading game-by-game/.test(document.querySelector("#hub").innerText), null, 120000);
      await until((t) => [t, "Source Sans 3"].every((f) => [...document.fonts].some((x) => x.family.replace(/"/g, "") === f && x.status === "loaded")), process.env.SCHEME === "cowboys" ? "Barlow Condensed" : "Barlow Semi Condensed", 20000);   // the lettering and the text face, from fonts/
    });
    await step("leaderboard, hitters", async () => { await pg.evaluate(() => Promise.all([...document.fonts].map((f) => f.load().catch(() => 0))));   // every face already in, as on a second visit: a font that lands later measures the columns again and hides a bad first draw
      await hash("#leaderboard"); await count("#rows > li.row", 20); await foot("first draw"); await marks();
      // the heat map on the sorted column and no other (Sean, 22 Dec 2026)
      const hot = await pg.evaluate(() => [...document.querySelectorAll("#rows > li.row:nth-child(3) :is(.score, .pct)")].filter((x) => x.style.background || x.classList.contains("softheat")).length); if (hot !== 1) throw new Error(`${hot} heat-mapped columns on the Leaderboard, not 1`);
      // the filters are a row of buttons, one per page, each opening its own dropdown (25 Oct 2026), and nothing else: the list of pages that led it went with Movers (24 Dec 2026)
      await count("#tbtns .sbviews .sbview", 5); const bar = await pg.$$eval("#tbtns .sbviews .sbview", (a) => a.map((x) => x.textContent.trim()).join(" · ")); if (bar !== "Position · Stats · Splits · Dates · Table format") throw new Error("the Leaders bar reads " + bar);
      for (const k of ["positions", "stats", "dates"]) { await pg.evaluate((p) => document.querySelector('#tbtns [data-panel="' + p + '"]').click(), k); await until(() => !document.getElementById("pop").hidden); await foot(k + " panel"); }
      await pg.evaluate(() => document.querySelector('#tbtns [data-panel="dates"]').click()); await until(() => document.getElementById("pop").hidden);
      if (await pg.$("#pagerbot .pbtn[title='Next page']:not([disabled])")) { await pg.evaluate(() => document.querySelector("#pagerbot .pbtn[title='Next page']").click()); await until(() => { const c = document.querySelector("#pagerbot [aria-current]"); return c && c.textContent === "2"; }); } });
    // a sideways swipe on a cell reaches the table (26 Dec 2026: the no-bounce rule had made every cell swallow it on a computer)
    if (name === "desktop") await step("the table scrolls sideways", async () => { await pg.setViewportSize({ width: 900, height: 700 }); await hash("#home"); await hash("#leaderboard"); await count("#rows > li.row", 20); await pg.waitForTimeout(600);
      const at = await pg.evaluate(() => { const b = document.getElementById("bscroll"), r = document.querySelector("#rows > li.row .who").getBoundingClientRect(); b.scrollLeft = 0; return { more: b.scrollWidth - b.clientWidth, x: r.left + 10, y: r.top + r.height / 2 }; });
      if (at.more > 5) { await pg.mouse.move(at.x, at.y); await pg.mouse.wheel(200, 0); await pg.waitForTimeout(500);
        if (!(await pg.evaluate(() => document.getElementById("bscroll").scrollLeft > 0))) throw new Error("a sideways swipe doesn't move the table"); }
      await pg.evaluate(() => { document.getElementById("bscroll").scrollLeft = 0; }); await pg.setViewportSize(DESK.viewport); });
    await step("leaderboard, pitchers", async () => { await prefs({ pos: "SP" }); await pg.reload({ waitUntil: "load" }); await count("#rows > li.row", 20); });
    if (!QUICK) {
      await step("leaderboard, last 100 PA", async () => { await prefs({ pos: "ALL" }); await pg.reload({ waitUntil: "load" }); await hash("#home"); await count("#hub .hc a.hcl", 2);
        await pg.evaluate(() => { const a = [...document.querySelectorAll("#hub .hc")].find((s) => / Last /.test(s.querySelector("h2").textContent)); a.querySelector(".hcl").click(); });
        await until(() => location.hash === "#leaderboard"); await count("#rows > li.row", 10, 120000);
        await until(() => Object.keys(window.DRAFT_DAYS || {}).some((k) => k[0] === "H"), null, 120000); await pg.waitForTimeout(900); await marks();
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
        // a page opens on Stats, the first tab; Bio is a phone's last (1 Jan 2027)
        await count("#xboard.xpop .pctbox .svpct", 1, 60000); const row = await pg.$$eval("#xboard .ptabs .btab", (a) => a.map((x) => (x.classList.contains("on") ? "*" : "") + x.textContent).slice(0, 3).join(" ")); if (row !== (name === "phone" ? "*Stats Projections xwOBA" : "*Stats Fantasy Projections")) throw new Error("his tabs start " + row);
        if (await pg.$(name === "phone" ? "#xboard.xpop :is(.pbinfo:not(.pbplay), .fgproj)" : "#xboard.xpop .fgproj")) throw new Error("Bio or the projections on Stats"); await topBox("Playing time");
        if (name === "phone") { await tabTo("Bio"); await count("#xboard.xpop .pbinfobd", 1, 60000); if (await pg.$("#xboard.xpop :is(table.sbt, .pbplay)")) throw new Error("more than his bio on Bio"); }
        await tabTo("Projections"); await count("#xboard.xpop .fgproj", 1, 60000); if (await pg.$("#xboard.xpop :is(.pbinfo, .pctbox)")) throw new Error("more than the projections on their tab");
        await clickAll("#xboard .btabs .btab", "tab"); await tabTo("Stats"); await count("#xboard.xpop table.sbt tbody tr", 1, 60000); await foot("Stats");
        await simTap(); await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop")); });
    }
    // a link to a page that's gone lands on one that isn't: Movers (24 Dec 2026), the Pitching+ board and Recent on the Leaderboard, Rankings on the Mock draft
    if (!QUICK) await step("old links", async () => { for (const [h, m] of [["#movers", "leaderboard"], ["#flaws", "leaderboard"], ["#pitches", "leaderboard"], ["#trending", "leaderboard"], ["#rankings", "mock"]]) { await hash("#settings"); await until(() => document.body.dataset.mode === "settings"); await hash(h);
      await until((x) => document.body.dataset.mode === x, m, 15000); if (m === "leaderboard") await count("#rows > li.row", 20, 60000); }
      if (await pg.$('a[href="#movers"], a[href="#flaws"]')) throw new Error("a link to Movers"); });
    // Bullpens (28 Oct 2026): the overview's 30 teams, one team's pen through the Team pill, a name's popup, back to every team
    if (!QUICK) await step("bullpens", async () => { await hash("#bullpens"); await count(".bppage table tbody tr", 20, 120000);
      await until(() => document.querySelector("#pitchboard .pgrow .lbviews .pgpick .pgcur")?.textContent.trim() === "Bullpens");   // Depth charts' bar, its pages as a list first
      for (const [tm, n] of [["NYY", 5], ["All teams", 20]]) { await pg.evaluate((t) => { document.querySelector('#pitchboard .lbviews .sbview[data-pick="team"]').click(); [...document.querySelectorAll(".ddmenu .ddi")].find((x) => x.textContent.startsWith(t)).click(); }, tm);
        await until(([t, k]) => document.querySelector('#pitchboard .lbviews .sbview[data-pick="team"]')?.getAttribute("aria-label") === "Team: " + t && document.querySelectorAll(".bppage table tbody tr").length >= k, [tm === "All teams" ? "All teams" : tm, n], 60000);
        if (tm === "NYY") { await pg.evaluate(() => document.querySelector(".bppage table tbody tr .pbname").click()); await count("#xboard.xpop table.sbt tbody tr", 1, 60000);
          await until(() => location.hash === "#bullpens" && !!document.querySelector("#xboard.xpop .xpopx")); await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#xboard.xpop")); } } });
    // a Similar name, the arrow back to who he came from (his tab and place), and the page's own link in the header or bottom bar closing the popup (31 Dec 2026)
    await step("back and home", async () => { await hash("#home"); await count("#hub .pbname", 5, 60000); await pg.evaluate(() => document.querySelector("#hub .pbname").click());
      const nm = () => pg.evaluate(() => document.querySelector("#xboard.xpop .pgbname").textContent); await count("#xboard.xpop table.sbt tbody tr", 1, 60000);
      const first = await nm(); if (await pg.$("#xboard .pgback")) throw new Error("a back arrow with nobody to go back to");
      await tabTo("Similar"); const names = "#xboard.xpop .btabbody .linkbtn"; await count(names, 3, 60000);
      const top = await pg.evaluate(() => { const x = document.getElementById("xboard"); x.scrollTop = 60; return x.scrollTop; });
      await pg.evaluate((q) => [...document.querySelectorAll(q)].find((b) => !document.querySelector("#xboard .pgbname").textContent.includes(b.textContent.replace(/ '\d\d$/, ""))).click(), names);
      await until((f) => document.querySelector("#xboard.xpop .pgbname")?.textContent !== f && !!document.querySelector("#xboard .pgback"), first, 90000);
      const g = await pg.evaluate(() => [".pgback", ".xpopx"].map((q) => { const r = document.querySelector("#xboard " + q).getBoundingClientRect(); return [r.width, r.height, r.top, r.left, r.right]; }));
      if ([0, 1, 2].some((i) => Math.abs(g[0][i] - g[1][i]) > .6) || g[0][4] > g[1][3] || g[1][3] - g[0][4] > 20) throw new Error("the back arrow isn't the ×'s twin: " + JSON.stringify(g));
      await press("#xboard .pgback"); await until((f) => document.querySelector("#xboard.xpop .pgbname")?.textContent === f && !document.querySelector("#xboard .pgback"), first, 60000);
      await until((t) => document.querySelector("#xboard .ptabs [aria-selected='true'], #xboard .ptabs [aria-pressed='true']")?.textContent === "Similar" && Math.abs(document.getElementById("xboard").scrollTop - t) < 3, top, 30000);
      await press(name === "phone" ? '.pbar a[data-mode="home"]' : '.modes a[data-mode="home"]'); await until(() => !document.querySelector("#xboard.xpop") && document.body.dataset.mode === "home" && !document.getElementById("hub").hidden, null, 15000); });
    await step("phone bar", async () => {   // the bottom bar on a phone (29 Oct 2026): Home · Leaders · Fantasy · League · Settings since 11 Nov 2026; three tabs on 30 Oct (Search and Settings moved to the top bar) — every tab a plain link, no sheets — and the search from the bar; hidden on a desktop
      const shown = await pg.evaluate(() => { const b = document.querySelector(".pbar"); return b ? getComputedStyle(b).display !== "none" : null; });
      if (shown === null) throw new Error("no .pbar");
      if (name.startsWith("phone")) { if (!shown) throw new Error("the phone bar is hidden");
        const wide = await pg.evaluate(() => [...document.querySelectorAll(".pbar > a")].filter((a) => { const r = document.createRange(); r.selectNodeContents(a.querySelector("span") || a); return r.getBoundingClientRect().width > a.getBoundingClientRect().width; }).map((a) => a.textContent.trim()));
        if (wide.length) throw new Error("a tab's name is wider than its tab: " + wide.join(", "));
        await until(() => document.querySelectorAll(".pbar > a, .pbar > button").length === 5 && document.querySelectorAll(".pbar > a[data-mode]").length === 5 && !document.querySelector('.pbar > a[href="#league"]') && !document.querySelector(".pbarsheet") && document.querySelector(".phtop .phthru") && getComputedStyle(document.querySelector("#gsearch")).display === "none" && document.querySelector('.pbar > a[href="#settings"]') && document.querySelector('.phtop .psbtn') && document.querySelector('.pbar > a[data-mode="home"] svg') && document.querySelector("header.top").offsetHeight <= 90);   // 14 Nov 2026: no top bar, League inside Fantasy, Search the fourth tab
        const lh = await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="leaderboard"]').getAttribute("href"));
        if (lh !== "#leaderboard") throw new Error("the Leaders tab links to " + lh);
        await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="leaderboard"]').click());
        await until((h) => location.hash === h && document.querySelector('.pbar > a[data-mode="leaderboard"]').getAttribute("aria-current") === "page" && !document.querySelector('.pbar > a[data-mode="draftmode"]').hasAttribute("aria-current"), lh); await count("#rows > li.row", 20, 60000);
        await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="home"]').click()); await until(() => location.hash === "#home" && document.querySelector('.pbar > a[data-mode="home"]').getAttribute("aria-current") === "page");
        const fh = await pg.evaluate(() => document.querySelector('.pbar > a[data-mode="draftmode"]').getAttribute("href"));
        if (fh !== "#mock") throw new Error("the Fantasy tab links to " + fh);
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
      // the bar in one spot (29 Oct 2026): on the Leaderboard and Depth charts' three pages it starts at the same height, on the outer line of the table under it (24 Dec 2026), the tables
      // sharing their sides; a phone's Leaders page has it as wide as the table with nothing to swipe to, and the list of Depth charts' pages keeps its width from one to the next
      await step("the bar in one spot", async () => {
        const G = {};
        for (const [h, ready] of [["#leaderboard", () => document.querySelectorAll("#rows > li.row").length > 20], ["#bullpens", () => document.querySelectorAll(".bppage table tbody tr").length > 20],
                                  ["#depth/lin", () => document.querySelectorAll(".depthpage table tbody tr").length > 5], ["#depth/rot", () => document.querySelectorAll(".depthpage table tbody tr").length > 5]]) {
          await hash(h); await until(ready, undefined, 120000); await pg.waitForTimeout(300);
          const g = await pg.evaluate(() => { const vis = (q) => [...document.querySelectorAll(q)].find((e) => e.getClientRects().length), R = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
            const b = vis(".sbviews.lbviews"), p = b && b.querySelector(".pgpick"), f = vis("#bscroll, .listpage > :is(.pbscroll, .sbscroll)"); return { bar: b ? R(b) : null, swipe: b ? b.scrollWidth - b.clientWidth : 0, pick: p ? R(p) : null, frame: f ? R(f) : null }; });
          if (!g.bar) throw new Error(h + ": no bar"); if (!g.frame) throw new Error(h + ": no table"); if (!g.pick !== (h === "#leaderboard")) throw new Error(h + (g.pick ? ": a list of pages in the bar" : ": no list of pages in the bar")); G[h] = g; }
        const off = (a, b, n = 1) => Math.abs(a - b) > n, ref = G["#leaderboard"], pk = G["#bullpens"].pick;
        for (const h in G) { const g = G[h]; if (off(g.bar[1], ref.bar[1]) || off(g.bar[0], ref.bar[0])) throw new Error(`the bar moves: ${h} at ${g.bar.slice(0, 2)} vs ${ref.bar.slice(0, 2)}`);
          if (off(g.bar[0], g.frame[0] - 1, 0.6)) throw new Error(`${h}: the bar starts at ${g.bar[0]}, the table's line is at ${g.frame[0] - 1}`);
          if (off(g.frame[0], ref.frame[0]) || (name === "phone" && off(g.frame[2], ref.frame[2])))   /* a computer's tables are as wide as their contents (28 Dec 2026) */ throw new Error(`the table's sides differ: ${h} ${g.frame} vs ${ref.frame}`);
          if (g.pick && (off(g.pick[0], pk[0]) || off(g.pick[2] - g.pick[0], pk[2] - pk[0]))) throw new Error(`the list of pages moves: ${h} ${g.pick} vs ${pk}`); }
        if (name === "phone" && (ref.swipe > 1 || off(ref.bar[2], ref.frame[2] + 1, 0.6))) throw new Error(`the Leaders bar ends at ${ref.bar[2]} (${ref.swipe} px to swipe), its table at ${ref.frame[2] + 1}`); });
      // the Mock draft (29 Oct 2026): the bar's picker says the page; Start draft opens the room as a popup; its × leaves it (the draft pauses) and
      // the page offers Enter the draft room; Enter reopens it; Escape leaves again; the draft is cleared so the next run starts clean
      await step("mock draft", async () => { await hash("#mock"); await until(() => !!document.querySelector("#pitchboard .mkset .mkgo"), null, 90000);
        await pg.evaluate(() => document.querySelector("#pitchboard .mkset .mkgo").click());   /* the home's New mock draft (2 Dec 2026) */
        await until(() => /Start/.test(document.querySelector("#pitchboard .mkset .mkgo")?.textContent || "") && !!document.querySelector("#pitchboard .mkhubx")); await foot("setup");
        await pg.evaluate(() => document.querySelector("#pitchboard .mkset .mkgo").click());
        await until(() => { const r = document.querySelector("#mkroom"); return r && !r.hidden && !!r.querySelector(".mktop") && !!r.querySelector(".mklist") ; });
        // a name opens his whole page as the popup over the room; Escape closes it (27 Nov 2026)
        await pg.evaluate(() => document.querySelector("#mkroom .mklist .pbname").click());
        await until(() => { const x = document.querySelector("#xboard"), b = x && x.getBoundingClientRect(); return x && !x.hidden && x.classList.contains("xpop") && !!x.querySelector(".pgbar") && document.querySelector("#modal").hidden
          && b.height > 200 && x.contains(document.elementFromPoint(innerWidth / 2, (b.top + b.bottom) / 2)); });   /* his page over the room; the clock keeps running (6 Dec 2026) */
        await count("#xboard.xpop .ptabs .btab", 1, 60000); await foot("his page in the room");
        // over his tabs his last season in fantasy points, not his 2027 (26 Dec 2026), and on a phone no top bar: his page has the whole screen
        await count("#xboard.xpop .pbfant .fanttile", 3, 60000); const rp = await pg.evaluate(() => { const h = document.querySelector("header.top"), x = document.querySelector("#xboard"); return { bar: h.getClientRects().length > 0, top: x.getBoundingClientRect().top, says: x.querySelector(".pbfant").textContent }; });
        if (!/^20\d\d · /.test(rp.says) || !/points per/.test(rp.says) || /ADP/.test(rp.says)) throw new Error("the boxes in his header read " + rp.says.slice(0, 80));
        if (name === "phone" ? rp.bar || Math.abs(rp.top) > 1 : !rp.bar) throw new Error(`in the room his page starts at ${rp.top}, the top bar ${rp.bar ? "shows" : "is gone"}`);
        await pg.keyboard.press("Escape"); await until(() => document.querySelector("#xboard").hidden && !document.querySelector("#mkroom").hidden && !/Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.evaluate((ph) => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Settings/.test(x.textContent)).click(), name.startsWith("phone")); await until(() => !!document.querySelector("#mkroom .mksetpane")); await foot("the room's Settings");
        await pg.evaluate((ph) => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Board/.test(x.textContent)).click(), name.startsWith("phone")); await until(() => !document.querySelector("#mkroom .mksetpane"));
        // a phone's room is one window (27 Nov 2026): the site's bottom bar hides, the room's tabs are the bar at its foot; My team's head holds still
        if (name.startsWith("phone")) { await until(() => getComputedStyle(document.querySelector("nav.pbar")).visibility === "hidden" && document.querySelectorAll("#mkroom .mknav .mknavb").length === 5);
          await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Teams/.test(x.textContent)).click());
          await until(() => !!document.querySelector("#mkroom table.mkteam thead th")); await foot("the room's Teams");
          await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Players/.test(x.textContent)).click()); await until(() => !!document.querySelector("#mkroom .mklist")); }
        // the × asks (27 Nov 2026): Keep drafting lets the clock run again, Pause draft leaves with the draft paused, the page offers Return to draft,
        // the room comes back paused with a Resume, Escape opens the window again and End draft ends it
        await pg.keyboard.press("Escape"); await until(() => !!document.querySelector("#mkroom .mkleave") && /Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.evaluate(() => document.querySelector("#mkroom .mkleave .mkstay").click()); await until(() => !document.querySelector("#mkroom .mkleave") && !/Paused/.test(document.querySelector("#mkclock").textContent));
        // (26 Dec 2026: pressed as a finger would, not from inside the page. The card with Return to draft had been squeezed to nothing for four days, and .click() went on working)
        await pg.keyboard.press("Escape"); await until(() => !!document.querySelector("#mkroom .mkleave .mkpause"));
        await press("#mkroom .mkleave .mkpause");
        await until(() => document.querySelector("#mkroom").hidden && /Return to draft/.test(document.querySelector("#pitchboard .mkpagebtns .mkgo")?.textContent || "") && /paused/.test(document.querySelector("#pitchboard .mkcard")?.textContent || "")); await foot("a paused draft's page");
        const tall = await pg.evaluate(() => Math.max(...[...document.querySelectorAll("#pitchboard .mkpagebtns .btn")].map((b) => b.getBoundingClientRect().height))); if (tall > 40) throw new Error(`the Mock draft page's buttons are ${tall} px tall`);   /* the size of the site's others (26 Dec 2026) */
        const seen = await pg.evaluate(() => { document.querySelector("#pitchboard").scrollTop = 0; const box = document.querySelector("#pitchboard .mkcard"), b = box.getBoundingClientRect(), t = document.querySelector("#pitchboard .mkhomeg").getBoundingClientRect(); return [...box.querySelectorAll("h2, p, .btn")].filter((e) => { const r = e.getBoundingClientRect(); return r.height < 5 || r.bottom > b.bottom + 1 || r.bottom > t.top + 1; }).map((e) => e.textContent.slice(0, 24)); });
        if (seen.length) throw new Error("a paused draft's page hides " + seen.join(", "));
        if (name.startsWith("phone") && await pg.evaluate(() => getComputedStyle(document.querySelector("nav.pbar")).visibility === "hidden")) throw new Error("the site's bottom bar stayed hidden after leaving the room");
        // Return to draft picks the draft back up with the clock running (since 4 Dec 2026, #1049 — it used to come back paused); the top box's own
        // Pause / Resume (6 Dec 2026) stops the clock and starts it again
        await press("#pitchboard .mkpagebtns .mkgo"); await until(() => { const b = document.querySelector("#mkroom .mkpzb"); if (b && /Start now/.test(b.textContent)) b.click(); return !!b; });   /* the minute before the draft: Pause's button is Start now (11 Dec 2026) */
        await until(() => !document.querySelector("#mkroom").hidden && /^Pause$/.test(document.querySelector("#mkroom .mkpzb")?.textContent || "") && !/Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.evaluate(() => document.querySelector("#mkroom .mkpzb").click()); await until(() => /Paused/.test(document.querySelector("#mkclock").textContent) && /Resume/.test(document.querySelector("#mkroom .mkpzb").textContent));
        // a tap on Queue, or any redraw, leaves the list where he has scrolled it, on every frame (Sean, 1 Jan 2027: "this weird bump movement thingy")
        if (name.startsWith("phone")) await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Players/.test(x.textContent)).click()); await until(() => document.querySelectorAll("#mkroom .mklist tr[data-k]").length > 120);
        const bump = await pg.evaluate(async () => { const fr = () => new Promise((r) => requestAnimationFrame(r)), L = () => document.querySelector("#mkroom .mklist"); L().scrollTop = 3000; await fr(); await fr();
          const mid = () => { const b = L().getBoundingClientRect(); return [...L().querySelectorAll("tr[data-k]")].find((t) => t.getBoundingClientRect().top > b.top + 120 && t.querySelector(".mkqpill")); }, k = mid().dataset.k, row = () => L().querySelector(`tr[data-k="${k}"]`), at = () => (row() ? row().getBoundingClientRect().top - L().getBoundingClientRect().top : 1e4), was = at(), word = () => row().querySelector(".mkqpill").textContent, w0 = word(); let off = 0, n = 0, when, w1;
          for (const go of [() => row().querySelector(".mkqpill").click(), () => row().querySelector(".mkqpill").click(), () => document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })), () => document.querySelector("#mkroom .mkleave .mkstay").click()]) { go(); for (let i = 0; i < 25; i++) { await fr(); const d = Math.abs(at() - was); if (d > off) { off = d; when = n; } } n++; if (!w1) w1 = word(); }
          return { off: Math.round(off), when, w0, w1, w2: word() }; });
        if (bump.off > 1 || !/^queue$/i.test(bump.w0) || !/^queued$/i.test(bump.w1) || !/^queue$/i.test(bump.w2)) throw new Error("the room's list moved on a Queue tap: " + JSON.stringify(bump));
        await foot("the room's list, scrolled");
        // and it keeps his place through the Queue, another tab and a player's page (the same day)
        if (name.startsWith("phone")) { const spot = () => pg.evaluate(() => { const l = document.querySelector("#mkroom .mklist"), t = l.getBoundingClientRect().top; return [...l.querySelectorAll("tr[data-k]")].filter((x) => x.getBoundingClientRect().top > t + 40).slice(0, 2).map((x) => x.dataset.k + " " + Math.round(x.getBoundingClientRect().top - t)).join(); }), was = await spot();
          const go = (re) => pg.evaluate((re) => [...document.querySelectorAll("#mkroom .mkqswb, #mkroom .mknavb")].find((x) => new RegExp(re).test(x.textContent)).click(), re);
          for (const [a, b] of [["^Queue", "^Draft board"], ["Teams", "Players"]]) { await go(a); await pg.waitForTimeout(150); await go(b); await pg.waitForTimeout(150); const is = await spot(); if (is !== was) throw new Error(`after ${a} the draft board stands at ${is}, before it at ${was}`); }
          await pg.evaluate(() => { const l = document.querySelector("#mkroom .mklist"), t = l.getBoundingClientRect().top; [...l.querySelectorAll("tr[data-k]")].find((x) => x.getBoundingClientRect().top > t + 120).querySelector(".pbname").click(); });
          await until(() => !document.querySelector("#xboard").hidden && document.querySelector("#mkroom").hidden); await pg.waitForTimeout(400); await pg.keyboard.press("Escape"); await until(() => !document.querySelector("#mkroom").hidden); await pg.waitForTimeout(300); const is = await spot(); if (is !== was) throw new Error(`after a player's page the draft board stands at ${is}, before it at ${was}`); }
        await pg.evaluate(() => document.querySelector("#mkroom .mkpzb").click()); await until(() => !/Paused/.test(document.querySelector("#mkclock").textContent));
        // rewind (27 Nov 2026): a pick made, the Picks tab's Rewind on it asks, Rewind takes it off the board and leaves the draft paused with Resume
        await pg.evaluate(() => { const s = [...document.querySelectorAll("#mkroom .mkbtns .btn")].find((x) => /Start now/.test(x.textContent)); if (s) s.click(); });
        await until(() => { const d = document.querySelector("#mkroom .mklist .mkdraft"); if (d) d.click(); return (JSON.parse(localStorage.getItem("draft2027.mockdraft") || "{}").log || []).length >= 1; }, null, 45000);
        await pg.evaluate((ph) => [...document.querySelectorAll("#mkroom .mknav .mknavb")].find((x) => /Board/.test(x.textContent)).click(), name.startsWith("phone")); await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mkqswb")].find((x) => /Picks/.test(x.textContent)).click());
        await until(() => !!document.querySelector("#mkroom .mklog li .mkrw"));
        await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mklog li")].find((li) => +li.value === 1).querySelector(".mkrw").click());
        await until(() => !!document.querySelector("#mkroom .mkrewind .mkpause") && /Paused/.test(document.querySelector("#mkclock").textContent));
        await pg.evaluate(() => document.querySelector("#mkroom .mkrewind .mkpause").click());
        await until(() => !document.querySelector("#mkroom .mkrewind") && /Resume/.test(document.querySelector("#mkroom .mkpzb")?.textContent || "") && (JSON.parse(localStorage.getItem("draft2027.mockdraft")).log || []).length === 0);
        await pg.keyboard.press("Escape"); await until(() => !!document.querySelector("#mkroom .mkleave .btn-quiet"));
        // simulate the rest (29 Nov 2026): the draft finishes, every team full, and it is kept as the last mock
        await pg.evaluate(() => document.querySelector("#mkroom .mkleave .mkgo").click());
        await until(() => { const h = JSON.parse(localStorage.getItem("draft2027.mockhist") || "[]"), l = h[0] && h[0].d; return l && l.status === "done" && l.teams.every((t, i) => l.log.filter((x) => x[0] === i).length > 5); }, 90000);   /* kept packed: [team, player, price] (mkPack) */
        await until(() => (JSON.parse(localStorage.getItem("draft2027.mockhist") || "[]")).length > 0);
        // the finished draft asks for a name (2 Dec 2026): keep the default, land on the home page, open History from it
        await until(() => !!document.querySelector("#mkroom .mkleave input"));
        await pg.evaluate(() => [...document.querySelectorAll("#mkroom .mkleave .btn")].find((x) => /Keep default/.test(x.textContent)).click());
        await until(() => document.querySelector("#mkroom").hidden && !!document.querySelector("#pitchboard .mkpagebtns") && /New mock draft/.test(document.querySelector("#pitchboard .mkcard").textContent));
        await pg.evaluate(() => [...document.querySelectorAll("#pitchboard .mkpagebtns .btn")].find((x) => x.textContent === "History").click());
        await until(() => !!document.querySelector("#pitchboard .mkhtable tbody .mkhname")); await foot("History"); await pg.evaluate(() => document.querySelector("#pitchboard .mkhtable tbody .mkhname").click());
        await until(() => document.querySelectorAll("#pitchboard .mkteam tbody tr").length > 5); await foot("an opened draft");   /* One team */
        for (const m of [/All rosters/, /order/, /price/i]) await pg.evaluate((src) => [...document.querySelectorAll("#pitchboard .mkhist .seg .segbtn")].find((b) => new RegExp(src.slice(1, src.lastIndexOf("/")), src.slice(src.lastIndexOf("/") + 1)).test(b.textContent)).click(), String(m)).then(() => until(() => document.querySelectorAll("#pitchboard .mkteam tbody tr").length > 20));
        await foot("an opened draft's last view");
        await pg.evaluate(() => document.querySelector("#pitchboard .mkhubx").click()); await until(() => [...document.querySelectorAll("#pitchboard .mkpagebtns .btn")].some((x) => x.textContent === "Trends"));
        await pg.evaluate(() => [...document.querySelectorAll("#pitchboard .mkpagebtns .btn")].find((x) => x.textContent === "Trends").click()); await until(() => !!document.querySelector("#pitchboard .mktrends .mktrbar"));
        await pg.evaluate(() => { if (document.querySelectorAll("#pitchboard .mktrends tbody tr").length < 6) [...document.querySelectorAll("#pitchboard .mktrbar .sbview")].find((x) => /^Snake/.test(x.textContent)).click(); });   /* the draft just simulated is a snake */
        await until(() => document.querySelectorAll("#pitchboard .mktrends tbody tr").length > 5); await foot("Trends");
        await pg.evaluate(() => localStorage.removeItem("draft2027.mockhist"));
        await pg.evaluate(() => { localStorage.removeItem("draft2027.mocklast"); const d = JSON.parse(localStorage.getItem("draft2027.mockdraft") || "null"); });
        await pg.evaluate(() => { const x = document.querySelector("#mkroom .mkx"); if (x) x.click(); }); await pg.waitForTimeout(300);
        await pg.evaluate(() => { localStorage.removeItem("draft2027.mockdraft"); localStorage.removeItem("draft2027.mocklast"); }); await pg.reload(); });
      await step("settings", async () => { for (const t of ["glossary", "appearance", "sync", "how"]) { await hash("#settings/" + t); await count(".stabs .btab", 3); if (t !== "glossary") await count({ appearance: ".sbody .aset", sync: ".sbody .syncbox .syncrow", how: ".sbody .sgh + .prose" }[t], 1); await foot(t); } });
    }
    await step("hitter page", async () => { await hash("#player/592450"); await count("#xboard .ptabs .btab", 5, 60000); await tabTo("Stats"); await count("#xboard .sblock table.sbt tbody tr", 5, 60000); await count("#xboard .svrow .svvl", 5, 60000);
      // the Skills pills (30 Dec 2026): four of them, on xISO, xBABIP, K% and BB%, always in the same order, and with the line under them they make the xwOBA bar's number
      { const xw = await pg.evaluate(() => { const r = [...document.querySelectorAll("#xboard .svrow")].find((g) => g.querySelector(".svlbl").textContent === "xwOBA"); return r && r.querySelector(".svvl").textContent; });
        if (await pg.evaluate(() => [...document.querySelectorAll("#xboard .svsecname")].some((x) => /^(Skills|xwOBA Splits)$/.test(x.textContent)))) throw new Error("Skills or xwOBA Splits is back on the Stats tab");
        await tabTo("xwOBA"); await count("#xboard .svimpt", 4, 60000); const order = await pg.evaluate(() => { const L = [...document.querySelectorAll("#xboard .pctcols .svrow")].filter((g) => g.querySelector(".svimpt")).map((g) => (g.querySelector(".svlbl") || {}).textContent || ""), n = (t) => t.replace(/^[^A-Za-z]+/, ""); return L.map(n).filter((t) => ["xISO", "xBABIP", "K%", "xK%", "BB%", "xBB%"].includes(t)).join(" "); });
        const [P, foot] = await pg.evaluate(() => { const T = (q) => [...document.querySelectorAll("#xboard .pctcols " + q)].map((x) => x.textContent); return [T(".svrow .svimpt"), [...document.querySelectorAll("#xboard .svsum")].map((g) => [...g.querySelectorAll("text")].map((x) => x.textContent))]; });
        const N = (t) => Number(t.replace("−", "-")), pts = P.map(N), V = foot.map((r) => N(r[1])), end = V.pop(), from = V.shift(), sum = (a) => a.reduce((x, y) => x + y, 0);   /* the league's | the four skills, the other factors | his */
        if (pts.length !== 4 || order !== "xISO xBABIP K% BB%" || V.length < 2 || sum(pts) !== V[0] || end !== Number(xw) || Math.abs(1000 * from + sum(V) - 1000 * end) > 0.5) throw new Error(`the Skills pills (${P.join(" ")}, ${foot.map((r) => r.join(" ")).join(", ")}) don't make his xwOBA, ${xw}`);
        if (await pg.evaluate(() => document.querySelectorAll("#xboard .pctone .svsub").length)) throw new Error("a drop-down under the Skills bars is open before he taps it");
        for (const k of ["K%", "BB%"]) { await pg.evaluate((k) => { const t = [...document.querySelectorAll("#xboard .pctone .svfold")].find((x) => x.textContent === k); t.dispatchEvent(new MouseEvent("click", { bubbles: true })); }, k); await pg.waitForTimeout(400); }
        const kids = await pg.evaluate(() => [...document.querySelectorAll("#xboard .pctone .svlbl.svsub:not(.svvl)")].map((x) => x.textContent).join(" ")); if (!/^Z-Contact% O-Contact% Whiff% Z-Swing% O-Swing%$/.test(kids)) throw new Error("under the Skills bars: " + kids); }
      { await tabTo("Splits"); await pg.waitForFunction(() => { const g = [...document.querySelectorAll("#xboard .svgrp")].find((x) => x.querySelector(".svsecname").textContent === "xwOBA Splits"); return g && !/–/.test(g.textContent); }, null, { timeout: 30000 }).catch(() => {});
        const h = await pg.evaluate(() => { const g = [...document.querySelectorAll("#xboard .svgrp")].find((x) => x.querySelector(".svsecname").textContent === "xwOBA Splits"); return g ? [...g.querySelectorAll(".svrow")].map((r) => [...r.querySelectorAll("text")].map((t) => t.textContent).join(" ")) : []; });   /* vs LHP / vs RHP, each with its PA (30 Dec 2026) */
        if (h.length !== 2 || !/^vs LHP \.\d{3} \d+/.test(h[0]) || !/^vs RHP \.\d{3} \d+/.test(h[1])) throw new Error(`the xwOBA Splits bars read "${h.join(" | ")}"`); }
      await tabTo("Stats");
      // the year list opened while his files are still landing stays open (22 Dec 2026: every late file's redraw took it down)
      await pg.evaluate(() => [...document.querySelectorAll("#xboard .pgctl *")].filter((x) => /^20\d\d/.test(x.textContent.trim())).pop().click()); await count(".ddmenu", 1); await pg.waitForTimeout(1500);
      if (!(await pg.evaluate(() => !!document.querySelector(".ddmenu")))) throw new Error("a redraw closed the year list"); await pg.keyboard.press("Escape"); await until(() => !document.querySelector(".ddmenu"));
      // the Type tab (30 Dec 2026): his own row, then his type's hitters, the closest first; on a phone the whole table fits
      await tabTo("Type"); await count("#xboard .typet tbody tr", 17, 60000);
      { const [M, wide] = await pg.evaluate(() => { const t = document.querySelector("#xboard .typet"), w = t.closest(".sbscroll"), c = [...t.querySelectorAll("thead tr:last-child th")].filter((x) => !x.classList.contains("gapc")).findIndex((x) => x.textContent === "Match"); return [[...t.querySelectorAll("tbody tr:not(.spc)")].slice(1).map((r) => Number([...r.cells].filter((x) => !x.classList.contains("gapc"))[c].textContent)), w.scrollWidth - w.clientWidth]; });
        if (M.some((v, i) => !(v > 0 && v <= 100) || (i && v > M[i - 1]))) throw new Error("the Type tab's matches read " + M.join(", ")); if (wide > 1) throw new Error(`the Type tab's table is ${wide} px too wide`); const yrs = await pg.evaluate(() => new Set([...document.querySelectorAll("#xboard .typet")][0].textContent.match(/'\d\d/g)).size); if (yrs < 3) throw new Error("the Type tab lists " + yrs + " seasons"); }
      const tyBar = (n) => pg.evaluate((n) => document.querySelectorAll("#xboard .typetab .sbview")[n].click(), n);
      await tyBar(1); await until(() => new Set(document.querySelector("#xboard .typet")?.textContent.match(/'\d\d/g)).size === 1); await count("#xboard .typet tbody tr", 17); await tyBar(0); await until(() => new Set(document.querySelector("#xboard .typet")?.textContent.match(/'\d\d/g)).size > 2);
      await clickAll("#xboard .btabs .btab", "tab"); await tabTo("Splits"); await count("#xboard .splitsbox table tbody tr", 3);
      // what a split shows is one bar, By pitch the last of its choices (24 Dec 2026), and the bar stays put from one to the next
      const kinds = "#xboard .splitsbox > .sbviews:not(.spby) .sbview", sp = await pg.$$eval(kinds, (a) => a.map((x) => x.textContent.trim()).join(" · ")); if (sp !== "Standard · Fantasy · Raw · By pitch") throw new Error("the Splits bar reads " + sp);
      // measured on a painted page: a redraw puts the header's stripe back in its next frame, and caught before it the bar read 12px high once in a dozen runs (25 Dec 2026)
      const at = () => pg.evaluate(async (q) => { await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))); const r = document.querySelector(q).getBoundingClientRect(); return r.top + scrollY; }, kinds), y0 = await at();
      for (const [i, q] of [[3, ".vsptbox"], [0, ".splitsbox:not(.vsptbox)"]]) { await pg.evaluate(([k, n]) => document.querySelectorAll(k)[n].click(), [kinds, i]); await count(`#xboard ${q} table tbody tr`, i ? 5 : 3); const y = await at(); if (Math.abs(y - y0) > 0.6) throw new Error(`the Splits bar moves ${y - y0} px`); await foot(i ? "By pitch" : "Splits"); }
      await tabTo("Stats"); await count("table.sbt tbody tr", 5);   // every tab, then back to Stats
      if (!QUICK) { await count(".sbviews .sbview", 5); await clickAll(".sbviews .sbview"); } });   // the five tables, a row of buttons on both layouts again (25 Oct 2026)
    await step("pitcher page", async () => { await hash("#player/694973"); await count("table.sbt tbody tr", 2, 60000); await topBox("Workload"); await clickAll("#xboard .btabs .btab", "tab");
      // SIERA is worked out in two places, the build and app.js: every stored one has to be the page's own (25 Dec 2026), and each build-up has to end on the number its tab is named for
      const [n, off] = await pg.evaluate(() => window.__sieraCheck()); if (!n || off.length) throw new Error(`${off.length} of ${n} stored SIERAs differ from the page's: ${JSON.stringify(off.slice(0, 2))}`);
      // The arsenal excludes exactly the swings xWhiff excludes. Keep the headline Whiff% on its own sample.
      const wrongSwings = await pg.evaluate(() => {
        const d = window.DRAFT_DATA, sw = d.meta.arsenalFields.indexOf("sw");
        return d.players.filter(p => p.type === "P" && p.ctx?.st?.[6] != null && p.ctx.arsenal &&
          p.ctx.arsenal.reduce((n, a) => n + a[sw], 0) !== p.ctx.st[6]).map(p => p.id);
      });
      if (wrongSwings.length) throw new Error("Whiff and xWhiff swing counts differ for " + wrongSwings.slice(0, 5).join(", "));
      { await tabTo("SIERA"); await count("#xboard .luckbox .rollname", 1, 60000);
        const [want, end] = await pg.evaluate(() => [document.querySelector("#xboard .luckbox .rollname").textContent.split(" ").pop(), [...document.querySelectorAll("#xboard .kbuild tbody tr:not(.tot, .kkid, .knote) .krk")].map((x) => x.textContent).filter(Boolean).pop()]);
        if (!/^[-−]?\d+\.\d\d$/.test(want) || want !== end) throw new Error(`SIERA reads ${want}, its build-up ends on ${end}`); }
      // the bars: every section he picked, in his order, xK% and xBB% among them (31 Dec 2026: xBB% had dropped out without a word)
      { await tabTo("Stats"); await count("#xboard .pctcols svg", 1, 60000); const T = await pg.evaluate(() => [...document.querySelectorAll("#xboard .pctcols svg text")].map((x) => x.textContent.trim())); for (const k of ["Whiffs & Strikes", "Run Prevention", "Process", "xK%", "K%", "xBB%", "BB%", "SIERA"]) if (!T.includes(k)) throw new Error(`the ${k} bar is missing`); if (T.includes("FIP")) throw new Error("the FIP bar is back (off the site since 31 Dec 2026)"); }
      // the Stuff xK% tab: the season table's stored numbers are the page's; the title, the All pitches row, the league's K% plus the points of speed and extension and of the three rates and the page's header are one number
      const [xn, xoff] = await pg.evaluate(async () => { if (!window.DRAFT_CAREER_BB) await new Promise((r) => { const x = document.createElement("script"); x.src = "hist/career-bb.js"; x.onload = x.onerror = r; document.head.append(x); }); return window.__xwCheck(); });
      if (!xn || xoff.length) throw new Error(`${xoff.length} of ${xn} stored xwOBAs differ from the page's: ${JSON.stringify(xoff.slice(0, 2))}`);
      const [sn, soff] = await pg.evaluate(() => window.__stuffCheck()); if (!sn || soff.length) throw new Error(`${soff.length} of ${sn} stored Stuff xK% differ from the page's: ${JSON.stringify(soff.slice(0, 2))}`);
      { await tabTo("Stuff xK%"); await count("#xboard .stuffbox tr.tot", 4, 60000);
        const r = await pg.evaluate(() => { const q = document.querySelector("#xboard .stuffbox"), T = [...q.querySelectorAll("tr.tot")].map((tr) => [...tr.children].map((c) => parseFloat(c.textContent.replace("−", "-"))));
          return [parseFloat(q.querySelector(".rollname").textContent.split(" ").pop()), T[0][5], T[1][5], [T[2][5], ...T[3].slice(6)].filter(Number.isFinite).reduce((a, b) => a + b, 0), +[...document.querySelectorAll("#xboard .pbsum .cur .pbchip")].pop().textContent]; });
        if (!(r[0] > 5) || r[0] !== r[1] || r[4] !== r[0] || Math.abs(r[2] + r[3] - r[0]) > 0.3) throw new Error("Stuff xK% (title, All pitches, league, points, header) reads " + r.join(", ")); }
      // the Pitches tab: two seasons and their change under each pitch, every season, the year's own total beside the page's Stuff xK%, and the Splits tab's parts of a season adding up to it
      { const view = (n) => pg.evaluate((x) => { const b = [...document.querySelectorAll("#xboard .sbview")].find((y) => y.textContent === x); if (!b) throw new Error("no " + x); b.click(); }, n);
        const last = () => pg.evaluate(() => { const t = [...document.querySelectorAll("#xboard .pitt")].pop(); return [...t.querySelectorAll("tbody tr")].map((r) => [...r.cells].filter((x) => !x.matches(".gapc")).map((x) => x.textContent)); });
        const sx = await pg.evaluate(() => parseFloat(document.querySelector("#xboard .xsum2, #xboard .pgbar, #xboard .cardtop") ? [...document.querySelectorAll("#xboard .rollname")].map((x) => (/Stuff xK% ([\d.]+)/.exec(x.textContent) || [])[1]).find(Boolean) : NaN));
        await tabTo("Pitches"); await count("#xboard .pitt .heat", 8, 60000); const a = await last(); if (a.length !== 3 || a[2][0] !== "Change") throw new Error("Pitches, two seasons: " + JSON.stringify(a));
        const now = a[1], k2 = parseFloat(now[1]); if (!(Math.abs(k2 - sx) <= 0.6)) throw new Error(`Pitches: his season comes to ${k2}, his Stuff xK% is ${sx}`);
        await view("Year by year"); await until(() => document.querySelectorAll("#xboard .pitt tr.pitd").length === 0, null, 20000); await foot("the Pitches tab"); await view("Year over year");
        await tabTo("Splits"); await count("#xboard .splitsbox table tbody tr", 2, 60000); await view("Pitches");
        for (const by of ["Platoon", "Home / Away", "Month", "1st / 2nd half"]) { await view(by); await count("#xboard .pitt tbody tr", 4, 60000); const n = (await last()).reduce((q, x) => q + (+x[5] || 0), 0);
          if (n !== +now[5]) throw new Error(`Splits, pitches by ${by}: ${n} of his ${now[5]}`); }
        await foot("the Splits tab's pitches"); await view("Standard"); await view("Platoon"); await tabTo("Stuff xK%"); await count("#xboard .stuffbox tr.tot", 4, 60000); }
      { await tabTo("Similar"); await count("#xboard .psimt tbody tr", 10, 60000); }
      await count("#xboard .pgctl .pgcell", 3);   // year, level, Filters: the Raw / Stuff button went with xnERA
      if (/nERA|Stuff\+/.test(await pg.evaluate(() => document.body.innerText))) throw new Error("nERA, xnERA or Stuff+ is on the page");
      await tabTo("Stats"); });   // the next steps scroll this page: at desktop size the SIERA tab has nothing to scroll, which failed the morning's --quick run and no other (25 Dec 2026)
    // a folded section is drawn when it's opened, with the page long back on this season: it still has to be the page's season, and must leave this season's numbers alone. Until 26 Dec 2026 a
    // 2024 page's build-ups were measured on 2026's league, and opening one put the 2024 numbers in the player's 2026 row
    // under a filter his header has a third row, In split, with the season table's own In Split numbers (Sean, 1 Jan 2027)
    if (!QUICK) await step("a filter's row in his header", async () => {
      for (const [id, keys] of [[694973, ["SIERA", "IP", "K%"]], [592450, ["xwOBA", "PA", "BA"]]]) { await hash("#player/" + id); await count("table.sbt tbody tr", 2, 60000); await tabTo("Stats"); await pg.waitForTimeout(900);
        await pg.evaluate(() => { const b = [...document.querySelectorAll("#xboard .sblock button")].find((x) => x.textContent.trim() === "Standard"); if (b) b.click(); }); await pg.waitForTimeout(400);   /* an earlier step may have left a hitter's table on another view */
        if (await pg.evaluate(() => !!document.querySelector("#xboard .pbsrow.insplit"))) throw new Error("In split shows with no filter on");
        await pg.evaluate(() => [...document.querySelectorAll("#xboard .pgctl button")].find((b) => /Filters/.test(b.textContent)).click()); await until(() => [...document.querySelectorAll("button")].some((b) => b.offsetParent && /^vs L/.test(b.textContent.trim())));
        await pg.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.offsetParent && /^vs L/.test(b.textContent.trim())).click());
        await until(() => { const r = document.querySelector("#xboard .pbsrow.insplit"), t = document.querySelector("#xboard tr.insplit"); return r && t && !/…/.test(r.textContent + t.textContent); }, null, 90000); await pg.waitForTimeout(900);
        const bad = await pg.evaluate((keys) => { const H = [...document.querySelectorAll("#xboard .pbshead > span")].map((x) => x.textContent), r = [...document.querySelector("#xboard .pbsrow.insplit").children].map((x) => x.textContent), t = [...document.querySelector("#xboard tr.insplit").cells].map((x) => x.textContent.replace("%", ""));
          return [...keys.filter((k) => !t.includes(r[H.indexOf(k)])).map((k) => `${k} ${r[H.indexOf(k)]} isn't in the season table's In Split row`), ...r.slice(1).filter((v) => v.length > 6).map((v) => `a number reads ${v}`)]; }, keys);
        if (bad.length) throw new Error(bad.join("; ")); await foot(`${id}, a filter on`); } });
    if (!QUICK) await step("a past season's sections", async () => {
      const line = () => pg.evaluate(() => { const t = document.querySelector("#xboard .cardtop") || document.querySelector("#xboard .pgbar"); return t.innerText.replace(/\s+/g, " ").trim(); });
      const year = async (y) => { await until(() => [...document.querySelectorAll("#xboard .pgctl *")].some((x) => /^20\d\d/.test(x.textContent.trim())), null, 60000);
        await pg.evaluate(() => [...document.querySelectorAll("#xboard .pgctl *")].filter((x) => /^20\d\d/.test(x.textContent.trim())).pop().click()); await count(".ddmenu", 1);
        await pg.evaluate((y) => { const o = [...document.querySelectorAll(".ddmenu *")].filter((x) => x.textContent.trim() === y).pop(); if (!o) throw new Error("no " + y + " in the year list"); o.click(); }, y);
        await until((y) => { const c = [...document.querySelectorAll("#xboard .pgctl *")].filter((x) => /^20\d\d/.test(x.textContent.trim())).pop(); return !!(c && c.textContent.trim().startsWith(y) && document.querySelector("table.sbt tbody tr")); }, y, 90000); await pg.waitForTimeout(900); };
      const unfold = async (n) => { await count("#xboard details.tabfold", n, 60000); await pg.evaluate(() => { for (const d of document.querySelectorAll("#xboard details.tabfold")) if (!d.open) d.querySelector("summary").click(); }); await until((n) => [...document.querySelectorAll("#xboard details.tabfold")].filter((d) => d.children.length > 1).length >= n, n); };
      for (const [id, tab, n] of [[592450, "xwOBA", 3], [694973, "Game Logs", 1]]) { await hash("#player/" + id); await count("table.sbt tbody tr", 2, 60000); await tabTo("Stats"); await pg.waitForTimeout(700); const was = await line(), now = String(await pg.evaluate(() => window.DRAFT_DATA.meta.season)); await year("2024"); await tabTo(tab); await unfold(n);
        // on a slow machine a build-up's league column fills a moment after its section opens: wait for both before comparing (26 Dec 2026, GitHub's runner read two)
        // what a tap drew has to be what the page itself draws with that season in effect: leave the tab and come back, with the sections still open
        const inside = () => pg.evaluate(() => [...document.querySelectorAll("#xboard details.tabfold")].map((d) => d.innerText).join(" ").replace(/\s+/g, " ")); await until(() => ![...document.querySelectorAll("#xboard details.tabfold")].some((d) => /Loading/.test(d.innerText)), null, 30000); await pg.waitForTimeout(1500); const words = await inside(), onTab = (t) => until((t) => (document.querySelector("#xboard .ptabs .btab.on") || {}).textContent === t, t); await tabTo("Stats"); await onTab("Stats"); await until(() => !document.querySelector("#xboard details.tabfold")); await tabTo(tab); await onTab(tab); await until(([w, n]) => { const D = [...document.querySelectorAll("#xboard details.tabfold")]; return D.length >= n && D.map((d) => d.innerText).join(" ").replace(/\s+/g, " ") === w; }, [words, n], 15000).catch(() => {}); const again = await inside();
        if (words !== again) { const A = words.split(" "), B = again.split(" "), i = A.findIndex((x, k) => x !== B[k]); throw new Error(`2024's folded sections read "${A.slice(i, i + 8).join(" ")}" when tapped and "${B.slice(i, i + 8).join(" ")}" when the page draws them`); } if (/undefined|NaN|Nothing to show here/.test(words)) throw new Error("a folded section of 2024 has a hole in it");
        await tabTo("Stats"); await year(now); await tabTo("Stats"); await pg.waitForTimeout(700); const is = await line(); if (is !== was) throw new Error(`after a look at 2024 his ${now} reads "${is.slice(0, 120)}", before it "${was.slice(0, 120)}"`); } });
    // the season table is whole when the career fits one screen, else a window that fits it and scrolls inside itself, the column names and the totals staying put (Sean, 24 Dec 2026).
    // It opens on the latest seasons, a redraw leaves it where he has it, and only at rest at an end does it hand a swipe on to the page
    if (!QUICK) await step("a long career's table", async () => {
      const [old, young] = await pg.evaluate(() => { const P = window.DRAFT_DATA.players.filter((p) => p.type === "H" && p.pa >= 100).sort((a, b) => b.age - a.age); return [P[0].id, P[P.length - 1].id]; });
      if (name === "desktop") await pg.setViewportSize({ width: DESK.viewport.width, height: 700 });
      const look = () => pg.evaluate(() => { const R = (e) => e.getBoundingClientRect(), q = (s) => document.querySelector("#xboard " + s), sc = q(".sblock .sbscroll"), t = sc.querySelector("table"), hd = q(".sblock .sbhead"), nav = document.querySelector("nav.pbar");
        for (let i = 0; i < 6; i++) scrollBy(0, R(hd).top - R(q(".pgrule")).bottom - 8);   // his table's title right under the pinned header
        const th = R(t.tHead.rows[0].cells[0]), tot = [...t.tBodies[0].rows].filter((r) => r.classList.contains("tot")).map((r) => R(r.cells[0])), cur = R(t.querySelector("tr.cur").cells[0]), foot = nav && R(nav).height ? R(nav).top : innerHeight;
        return { win: sc.classList.contains("sbwin"), fits: R(sc).bottom <= foot + 1, room: foot - R(sc).bottom, held: Math.abs(th.top - R(sc).top) < 2 && Math.abs(tot[tot.length - 1].bottom - R(sc).bottom) < 2, cur: cur.top >= th.bottom - 1 && cur.bottom <= tot[0].top + 1, at: Math.round(sc.scrollTop), max: sc.scrollHeight - sc.clientHeight, swipe: getComputedStyle(sc).overscrollBehaviorY }; });
      const put = async (y) => { await pg.evaluate((v) => { document.querySelector("#xboard .sblock .sbscroll").scrollTop = v; }, y); await pg.waitForTimeout(400); return look(); };
      const must = (z, at) => { if (!z.win) throw new Error(at + ": a long career with no window"); if (!z.fits) throw new Error(`${at}: the table runs ${Math.round(-z.room)}px past the screen`); if (!z.held) throw new Error(at + ": the column names or the totals moved"); };
      await hash("#player/" + old); await count("#xboard .ptabs .btab", 5, 60000); await tabTo("Stats");   // an address keeps the tab the last page was on
      await count("#xboard .sblock .sbscroll tbody tr", 10, 60000); await pg.waitForTimeout(1500); await look(); let z = await look();
      must(z, "opened"); if (!z.cur || z.at < z.max - 1) throw new Error("it doesn't open on his latest season"); if (z.swipe !== "auto") throw new Error("a swipe at its end can't move the page");
      z = await put(Math.round(z.max / 2)); must(z, "halfway"); if (z.swipe !== "none") throw new Error("it can bounce");
      await pg.evaluate(() => window.dispatchEvent(new Event("hashchange"))); await pg.waitForTimeout(500); const y = await look(); must(y, "after a redraw"); if (Math.abs(y.at - z.at) > 1) throw new Error(`a redraw moved it from ${z.at} to ${y.at}`);
      z = await put(0); must(z, "at his first seasons"); if (z.swipe !== "auto") throw new Error("a swipe at its top can't move the page");
      await hash("#player/" + young); await until((id) => location.hash.endsWith(id) && document.querySelectorAll("#xboard .sblock .sbscroll tbody tr").length > 2, String(young)); await pg.waitForTimeout(800); z = await look();
      if (z.win || !z.fits) throw new Error("a short career isn't whole"); if (name === "desktop") await pg.setViewportSize(DESK.viewport); });
    // a name picked from the header search opens his page at the top, through an iPhone putting the page's scroll back once the keyboard has gone
    // (Sean, 23 Oct 2026: Skenes's page, searched from a scrolled page, opened at that page's scroll) — the restore after the blur mimicked
    await step("search from a scrolled page", async () => {
      await pg.waitForTimeout(1600); await pg.evaluate(() => window.scrollTo(0, 600)); await pg.waitForTimeout(300);   // past the last page's own "to the top" moment (toTop)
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
    if (mid) await step("a minors card", async () => { await hash("#player/" + mid); await count("table.sbt tbody tr", 1, 90000); await clickAll("#xboard .btabs .btab", "tab"); });
    await ctx.close();
  }
  await browser.close(); srv.close();
  console.log(failed ? `check_site: ${failed} of ${steps} steps failed` : `check_site: all ${steps} steps passed`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.error("check_site: " + e.message); process.exit(2); });
