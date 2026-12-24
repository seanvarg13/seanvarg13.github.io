#!/usr/bin/env node
/* What a stylesheet change touches (Sean, 22 Dec 2026): opens the site's pages, tabs and panels in headless Chrome and, in every state, compares each
   element's computed style (every property, ::before and ::after too) under styles.css and under another copy of it. No DIFF lines = nothing moved; for a
   deliberate change the lines say exactly what else it reached.
     git show HEAD:styles.css > /tmp/old.css; node tools/css_same.cjs /tmp/old.css phone pages
   Usage: node tools/css_same.cjs <other.css> [phone|desk|wide|mid] [pages|hit|pit|mock] [light|dark]     repo only, run by hand; ~1 minute each
   SCHEME=cowboys (or unc-alt …) compares in that color scheme, UNC Main otherwise; LSET='{"draft2027.look":"new"}' sets other saved Appearance settings first;
   TMAX (ms) caps the clicking. SKIP='#xboard > .pgbar, #xboard > .cardtop' leaves those boxes and what's in them out: a page lists its first 8 changes only, so a restyled header hides
   anything else it touched (24 Dec 2026). */
const fs = require("fs"), path = require("path"), { serve, launch, PHONE, DESK } = require("./headless.cjs");
const [, , OTHER, V = "phone", G = "pages", TH = "light"] = process.argv, T0 = Date.now();
if (!OTHER) { console.error("css_same: which stylesheet to compare with?"); process.exit(2); }
(async()=>{const {srv,base}=await serve(path.resolve(__dirname,"..")),b=await launch();const c=await b.newContext({...(V=="phone"?PHONE:V=="wide"?{...DESK,viewport:{width:1720,height:1000}}:V=="mid"?{...DESK,viewport:{width:900,height:800}}:DESK),deviceScaleFactor:1,colorScheme:TH});const pg=await c.newPage();
const hit=new Set();let N=0;
const NEW=fs.readFileSync(OTHER,"utf8"),SEEN=new Set();let NS=0,NE=0;const CMP = async ([css, skip]) => { const link = document.querySelector('link[rel=stylesheet][href*="styles.css"]'); if (!link || !link.sheet) return { n: 0, props: 0, diff: [] };
  if (!window.__cs) { const f = document.createElement("style"); f.textContent = "*,*::before,*::after{transition:none!important;animation:none!important}"; document.head.append(f); const st = document.createElement("style"); st.textContent = css; link.after(st); st.sheet.disabled = true;
    /* one set of faces for the two sheets, always on and all in: a face landing late under one of them differs by the fallback's widths, which hides anything else about that element */
    let faces = ""; for (const sh of [link.sheet, st.sheet]) for (let i = sh.cssRules.length - 1; i >= 0; i--) if (sh.cssRules[i] instanceof CSSFontFaceRule) { if (sh === link.sheet) faces = sh.cssRules[i].cssText + faces; sh.deleteRule(i); }
    const ff = document.createElement("style"); ff.textContent = faces; document.head.append(ff); await Promise.all([...document.fonts].map((x) => x.load().catch(() => 0))); await document.fonts.ready;
    window.__cs = st; const P = new Set(); const w = (rs) => { for (const r of rs) { if (r.cssRules && r.cssRules.length) w(r.cssRules); if (r.style) for (const p of r.style) if (!p.startsWith("--")) P.add(p); } }; w(link.sheet.cssRules); window.__pp = [...P]; }
  const els = [...document.querySelectorAll("*")].filter((e) => !["SCRIPT", "STYLE", "HEAD", "META", "LINK", "TITLE"].includes(e.tagName) && !(skip && e.closest(skip))), P = window.__pp, S = String.fromCharCode(1);
  const sc = els.filter((e) => e.scrollTop || e.scrollLeft).map((e) => [e, e.scrollTop, e.scrollLeft]);
  const take = () => els.map((e) => { let o = ""; for (const ps of [null, "::before", "::after"]) { const c = getComputedStyle(e, ps); if (ps && c.content === "none") { o += S + "none"; continue; } for (const p of P) o += S + c.getPropertyValue(p); } return o; });
  const a = take(); link.sheet.disabled = true; window.__cs.sheet.disabled = false; const b = take(); link.sheet.disabled = false; window.__cs.sheet.disabled = true; void document.body.offsetHeight; for (const [e, t, l] of sc) { e.scrollTop = t; e.scrollLeft = l; }
  const diff = []; for (let i = 0; i < els.length && diff.length < 8; i++) if (a[i] !== b[i]) { const x = a[i].split(S), y = b[i].split(S), j = x.findIndex((v, k) => v !== y[k]); diff.push([els[i].tagName + "." + String(els[i].getAttribute("class")).slice(0, 60) + "#" + els[i].id, P[(j - 1) % P.length] || "?", (x[j] || "").slice(0, 60), (y[j] || "").slice(0, 60), document.body.dataset.mode]); }
  return { n: els.length, props: P.length, diff }; };
const probe=async()=>{const r=await pg.evaluate(CMP,[NEW,process.env.SKIP||""]).catch(e=>({err:e.message.split("\n")[0]}));if(r.err){console.log("SNAPERR",r.err.slice(0,120));return}NS++;NE+=r.n;for(const d of r.diff){const k=d.join(" | ");if(!SEEN.has(k)){SEEN.add(k);if(SEEN.size<40)console.log("DIFF",V,k)}}};const LS=JSON.parse(process.env.LSET||"{}");
/* a saved scheme only holds once every "each device moves to it once" flag in themes.js is set, or the page clears it and draws the default */
if(process.env.SCHEME){for(const m of fs.readFileSync(path.resolve(__dirname,"../themes.js"),"utf8").matchAll(/getItem\("(draft2027\.\w+1)"\)/g))LS[m[1]]="1";LS["draft2027.scheme"]=JSON.stringify(process.env.SCHEME)}
await pg.addInitScript(o=>{for(const k in o)localStorage.setItem(k,o[k])},LS);const wait=ms=>pg.waitForTimeout(ms);const go=async(h,t=3500)=>{await pg.goto(base+"#"+h,{waitUntil:"commit"});await wait(t);await probe()};
const all=async(sel,ms=300,max=40)=>{const n=await pg.evaluate(sel=>[...document.querySelectorAll(sel)].filter(x=>x.offsetParent).length,sel).catch(()=>0);for(let i=0;i<Math.min(n,max);i++){if(Date.now()-T0>+(process.env.TMAX||62000))return;await pg.evaluate(([sel,i])=>{const e=[...document.querySelectorAll(sel)].filter(x=>x.offsetParent)[i];e&&e.click()},[sel,i]).catch(()=>{});await wait(ms);await probe()}};
const tap=async(t,s="button,a")=>{const r=await pg.evaluate(([t,s])=>{const e=[...document.querySelectorAll(s)].filter(x=>x.offsetParent&&x.textContent.trim().replace(/\s*[▾▸•]\s*$/,"")==t)[0];if(!e)return 0;e.click();return 1},[t,s]).catch(()=>0);if(!r)console.log("MISSED",V,"no button \""+t+"\" on",await pg.evaluate(()=>location.hash).catch(()=>"?"));await wait(500);await probe();return r};
/* the Mock draft keeps its open page (History, Trends) when the address changes, so leave each by its × (22 Dec 2026: the group had sat on History and never reached the rest) */
const shut=async()=>{await pg.evaluate(()=>{const x=document.querySelector(".mkhubx");x&&x.click()});await wait(500)};
const tabs=async()=>{const T=await pg.$$eval(".btabs .btab",e=>e.map(x=>x.textContent)).catch(()=>[]);for(const t of T){await pg.evaluate(t=>{const e=[...document.querySelectorAll(".btabs .btab")].find(x=>x.textContent==t);e&&e.click()},t);await wait(1100);await probe();await all(".btabbody summary",300,5);await all(".btabbody .sbview",250,5)}};
const J={
 pages:async()=>{await go("home",5000);await go("leaderboard",4500);for(const m of ["Position","Stats","Splits","Dates","Table format"]){await tap(m);await pg.keyboard.press("Escape");await wait(150)}await go("bullpens",4000);await go("depth/lin",3000);await go("depth/rot",2500);for(const s of ["glossary","key","how","appearance"])await go("settings/"+s,1200)},
 hit:async()=>{await go("player/592450",6500);await tabs();await tap("Stats");await all(".sblock .sbview",250,8);await tap("Standard");await tap("Show minors");await tap("Filters");await tap("2026")},
 pit:async()=>{await go("player/554430",6500);await tabs();await tap("Raw");await tap("Filters")},
 mock:async()=>{await go("mock",4500);await tap("History");await all("main .linkbtn",300,3);await all("main .segbtn, main .sbview",250,5);await shut();await tap("Trends");await shut();await tap("New mock draft");await pg.evaluate(()=>{const e=[...document.querySelectorAll(".mkset button")].filter(x=>x.offsetParent&&/start|enter|open/i.test(x.textContent))[0];e&&e.click()});await wait(1200);await probe();await tap("Start now");await wait(5000);await probe();await all("#mkroom .mknavb button, #mkroom .mknav button",600,6);await all("#mkroom .mkqswb, #mkroom .mkfbtn, #mkroom .mkfsearch",400,6);await tap("Pause");await tap("Resume")}
};
await J[G]();console.log(V,TH,G,process.env.LSET||"","snaps",NS,"elements",NE,"diffs",SEEN.size,((Date.now()-T0)/1000).toFixed(0)+"s");await b.close();srv.close();process.exit()})().catch(e=>{console.log("FAIL",V,G,e.message.slice(0,200));process.exit(1)});
