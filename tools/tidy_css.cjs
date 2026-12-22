#!/usr/bin/env node
/* Tidy the stylesheet (Sean, 22 Dec 2026, item 24 of the review: "Rebuild the stylesheet"). Rewrites styles.css with the same cascade and less of it:
   - drops selectors that need a class or id nothing in app.js / themes.js / defaults.js / index.html can make, and rules left with none
   - drops declarations always beaten by a stronger or later one on the same selector
   - squeezes the specificity padding, :not(#_#_…._._…), to ranks: every distinct (ids, classes) total keeps its place in the order, so every pair of
     rules still resolves the same way (checked on the whole sheet before it is written)
   - shortens each comment to its first sentence; the stories are in docs/HISTORY.md and git
   @layer blocks are left as they are. After running it, compare the pages with tools/css_same.cjs.
   Usage: node tools/tidy_css.cjs [in.css] [out.css]     repo only, run by hand; needs acorn */
const fs = require("fs"), path = require("path"), R = path.resolve(__dirname, "..") + "/";
const acorn = () => { for (const m of ["acorn", "/opt/node-tools/node_modules/acorn"]) { try { return require(m); } catch (e) { /* the next one */ } } throw new Error("acorn isn't installed (npm install acorn)"); };
const ac = acorn();
// the parser: a tree of { t: "rule" | "group" | "at" | "raw", ... } with source ranges, and a comma splitter that respects brackets and quotes
const parse=function(s){let i=0;const n=s.length;
 const skip=()=>{for(;;){while(i<n&&/\s/.test(s[i]))i++;if(s.startsWith("/*",i)){i=s.indexOf("*/",i)+2;continue}break}};
 function block(end){const out=[];for(;;){const a=i;skip();if(i>=n||s[i]=="}")return out;const st=i;let d=0,q=null;while(i<n){const c=s[i];if(q){if(c=="\\")i++;else if(c==q)q=null}else if(s.startsWith("/*",i)){i=s.indexOf("*/",i)+2;continue}else if(c=='"'||c=="'")q=c;else if(c=="("||c=="[")d++;else if(c==")"||c=="]")d--;else if(!d&&(c=="{"||c==";"||c=="}"))break;i++}
  const pre=s.slice(st,i).replace(/\/\*[^]*?\*\//g," ").trim();
  if(s[i]==";"){i++;out.push({t:"at",pre,a:st,b:i,lead:a});continue}
  if(s[i]!="{")throw Error("bad at "+st+" "+pre.slice(0,80));
  i++;if(/^@(media|supports|container|layer)/.test(pre)){const k=block();i++;out.push({t:"group",pre,kids:k,a:st,b:i,lead:a})}
  else if(pre[0]=="@"){let dd=1;while(dd){if(s[i]=="{")dd++;if(s[i]=="}")dd--;i++}out.push({t:"raw",pre,a:st,b:i,lead:a})}
  else{const ds=[];for(;;){skip();if(s[i]=="}"){i++;break}const da=i;let d2=0,q2=null;while(i<n){const c=s[i];if(q2){if(c=="\\")i++;else if(c==q2)q2=null}else if(s.startsWith("/*",i)){i=s.indexOf("*/",i)+2;continue}else if(c=='"'||c=="'")q2=c;else if(c=="(")d2++;else if(c==")")d2--;else if(!d2&&(c==";"||c=="}"))break;i++}
     const tx=s.slice(da,i).replace(/\/\*[^]*?\*\//g," ").trim();if(s[i]==";")i++;if(!tx)continue;const c=tx.indexOf(":");let v=tx.slice(c+1).trim();const imp=/!\s*important$/i.test(v);v=v.replace(/\s*!\s*important$/i,"");ds.push({p:tx.slice(0,c).trim(),v,imp})}
   out.push({t:"rule",sel:pre,ds,a:st,b:i,lead:a})}}}
 return block()};
const split=function(s,ch=","){const o=[];let d=0,q=null,b=0;for(let i=0;i<s.length;i++){const c=s[i];if(q){if(c==q)q=null}else if(c=='"'||c=="'")q=c;else if(c=="("||c=="[")d++;else if(c==")"||c=="]")d--;else if(c==ch&&!d){o.push(s.slice(b,i).trim());b=i+1}}o.push(s.slice(b).trim());return o};
const cssIn=process.argv[2]||R+"styles.css",cssOut=process.argv[3]||cssIn;const css=fs.readFileSync(cssIn,"utf8");
const str=new Set(),pre=new Set(),suf=new Set();const words=s=>{for(const w of s.split(/[^\w-]+/))if(w){str.add(w);str.add(w.toLowerCase())}};
for(const f of ["app.js","themes.js","defaults.js"]){const ast=ac.parse(fs.readFileSync(R+f,"utf8"),{ecmaVersion:"latest"});(function w(n){if(!n||typeof n!="object")return;if(Array.isArray(n))return n.forEach(w);if(!n.type)return;
 if(n.type=="Literal"&&typeof n.value=="string")words(n.value);else if(n.type=="Literal"&&n.regex)words(n.regex.pattern);
 else if(n.type=="TemplateLiteral")n.quasis.forEach((q,i)=>{const s=q.value.cooked;words(s);let m=s.match(/([\w-]+)$/);if(m&&i<n.quasis.length-1)pre.add(m[1]);m=s.match(/^([\w-]+)/);if(m&&i)suf.add(m[1])});
 else if(n.type=="BinaryExpression"&&n.operator=="+"){const L=x=>x.type=="BinaryExpression"&&x.operator=="+"?L(x.right):x;const l=L(n.left);if(l.type=="Literal"&&typeof l.value=="string"){const m=l.value.match(/([\w-]+)$/);if(m)pre.add(m[1])}}
 for(const k in n)w(n[k])})(ast)}
words(fs.readFileSync(R+"index.html","utf8"));
const P=[...pre].filter(x=>x.length>=2&&!/^\d+$/.test(x));
const alive=x=>x!=="_"&&(str.has(x)||P.some(p=>x.startsWith(p)&&x.length>p.length));
const LIVE={"data-mode":new Set("home leaderboard flaws mock bullpens settings player".split(" ")),"data-pg":new Set("home leaderboard flaws mock bullpens settings player".split(" "))};
const cmp=(a,b)=>a[0]-b[0]||a[1]-b[1]||a[2]-b[2];const add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
const maxs=v=>v.reduce((a,b)=>cmp(a,b)>=0?a:b,[0,0,0]);
// tokenise a selector into simple parts; returns [{t:text, s:spec, live:bool, kind}] with combinators as kind "comb"
function toks(s){const out=[];let i=0;while(i<s.length){const t=s.slice(i);let m;
 if(m=/^\s*([>+~]|\s)\s*/.exec(t)){out.push({k:"comb",t:m[1].trim()||" ",s:[0,0,0]});i+=m[0].length;continue}
 if(m=/^#((?:\\.|[\w-])+)/.exec(t)){out.push({k:"id",t:m[0],n:m[1],s:[1,0,0],ok:alive(m[1])});i+=m[0].length;continue}
 if(m=/^\.((?:\\.|[\w-])+)/.exec(t)){out.push({k:"cls",t:m[0],n:m[1],s:[0,1,0],ok:alive(m[1])});i+=m[0].length;continue}
 if(t[0]=="["){let j=0,q=null;for(;;j++){if(q){if(t[j]==q)q=null}else if(t[j]=='"'||t[j]=="'")q=t[j];else if(t[j]=="]")break}const a=t.slice(0,j+1),mm=/^\[([\w-]+)="([^"]*)"\]$/.exec(a);const ok=!(mm&&LIVE[mm[1]]&&!LIVE[mm[1]].has(mm[2]))&&!/^\[data-season/.test(a);out.push({k:"attr",t:a,s:[0,1,0],ok});i+=j+1;continue}
 if(m=/^::[\w-]+(\([^)]*\))?/.exec(t)){out.push({k:"pe",t:m[0],s:[0,0,1],ok:true});i+=m[0].length;continue}
 if(m=/^:([\w-]+)/.exec(t)){const n=m[1];let full=m[0],inner=null;if(t[m[0].length]=="("){let d=0,j=m[0].length,q=null;for(;;j++){const e=t[j];if(q){if(e==q)q=null}else if(e=='"'||e=="'")q=e;else if(e=="(")d++;else if(e==")"&&!--d)break}inner=t.slice(m[0].length+1,j);full=t.slice(0,j+1)}
  i+=full.length;
  if(/^(before|after|first-line|first-letter)$/.test(n)){out.push({k:"pe",t:full,s:[0,0,1],ok:true});continue}
  if(inner!=null&&/^(is|not|has|where)$/.test(n)){const parts=split(inner).map(x=>({x,r:simp(x)}));const sp=n=="where"?[0,0,0]:maxs(parts.map(p=>spec(p.x)));
    const keep=parts.filter(p=>p.r!==null);
    if(n=="not"){if(!keep.length){out.push({k:"pad",t:"",s:sp,ok:true});continue}{const nm=maxs(keep.map(p=>spec(p.r)));if(nm[2]>sp[2])keep.push({r:(sp[2]?"_":"")+"#_".repeat(sp[0])+"._".repeat(sp[1])})}out.push({k:"ps",t:":not("+keep.map(p=>p.r).join(", ")+")",s:sp,ns:maxs(keep.map(p=>spec(p.r))),ok:true});continue}
    if(!keep.length){out.push({k:"ps",t:full,s:sp,ok:false});continue}
    if(n!="where"){const nm=maxs(keep.map(p=>spec(p.r)));if(nm[2]>sp[2]){if(sp[2]>1)throw Error("filler "+s);keep.push({x:"",r:(sp[2]?"_":"")+"#_".repeat(sp[0])+"._".repeat(sp[1])})}}
    const one=n=="is"&&keep.length==1&&!/[\s>+~]/.test(keep[0].r)?keep[0].r:null;
    if(one!==null&&!/^[a-zA-Z*]/.test(one)){out.push({k:"ps",t:one,s:sp,ns:spec(one),ok:true});continue}
    out.push({k:"ps",t:":"+n+"("+keep.map(p=>p.r).join(", ")+")",s:sp,ns:n=="where"?[0,0,0]:maxs(keep.map(p=>spec(p.r))),ok:true});continue}
  if(inner!=null&&/^nth-(last-)?child$/.test(n)&&/ of /.test(inner)){const S=inner.split(/ of /)[1];out.push({k:"ps",t:full,s:add([0,1,0],maxs(split(S).map(spec))),ok:true});continue}
  out.push({k:n=="root"?"root":"ps",t:full,s:[0,1,0],ok:true});continue}
 if(m=/^[a-zA-Z][\w-]*/.exec(t)){out.push({k:"tag",t:m[0],s:[0,0,1],ok:true});i+=m[0].length;continue}
 if(t[0]=="*"){out.push({k:"tag",t:"*",s:[0,0,0],ok:true});i++;continue}
 throw Error("token at "+t.slice(0,60)+" in "+s.slice(0,120))}
 return out}
const spec=s=>toks(s).reduce((a,t)=>add(a,t.s),[0,0,0]);
// text without dead parts and padding; null when it can never match
function simp(s){const T=toks(s);if(T.some(t=>t.ok===false))return null;let o="",rootIn=false;for(let i=0;i<T.length;i++){const t=T[i];if(t.k=="comb"){rootIn=false;o+=t.t==" "?" ":" "+t.t+" ";continue}if(t.k=="root"){if(rootIn)continue;rootIn=true}if(t.k=="pad"){if(!t.t)continue}o+=t.t}
 // a compound left empty (all padding): *
 {const lead=T[0]&&T[0].k=="comb"&&T[0].t!=" "?T[0].t+" ":"";let r=lead?o.trim().slice(T[0].t.length).trim():o;r=r.replace(/(^|[\s>+~]) (?=[>+~]|$)/g,"$1* ").trim();return lead+(r||"*")}}
const tree=parse(css);const st={rules:0,sels:0,decl:0};let ord=0;const all=[];
(function w(k,ctx,lay){for(const x of k){if(x.kids)w(x.kids,ctx+"|"+x.pre,lay||/^@layer/.test(x.pre));if(x.t!="rule")continue;x.lay=lay;x.ctx=ctx;x.ps=split(x.sel).map(s=>({o:s,n:simp(s),sp:spec(s)}));st.sels+=x.ps.filter(p=>p.n===null).length;x.ps=x.ps.filter(p=>p.n!==null);if(!x.ps.length)st.rules++;x.ds.forEach(d=>{d.o=ord++;d.rule=x;d.ctx=ctx});all.push(x)}})(tree,"",false);
const HTMLC=new Set("tsans oldlook nopattern mkhistpg pgfoot swirl-img newlook".split(" "));
// can the first compound of s be the <html> element itself?
const mayRoot=s=>{const T=toks(s);let ok=false;for(const t of T){if(t.k=="comb"||t.k=="pe")break;if(t.k=="id"||(t.k=="cls"&&!HTMLC.has(t.n))||(t.k=="tag"&&t.t!="*"&&t.t!="html"))ok=true;if(t.k=="ps"&&/^:is\(/.test(t.t)&&split(t.t.slice(4,-1)).every(x=>!mayRoot(x)))ok=true}return !ok};
const noRoot=s=>{const m=/^:root (?![>+~])(.+)$/.exec(s);return m&&!mayRoot(m[1])?m[1]:s};
for(const x of all)for(const p of x.ps)p.n=noRoot(p.n);
// always beaten: the same core selector + property set stronger or later in the same or an unconditional context
const SH={margin:["margin-top","margin-right","margin-bottom","margin-left"],padding:["padding-top","padding-right","padding-bottom","padding-left"],background:["background-color","background-image","background-position","background-size","background-repeat"],border:["border-width","border-color","border-style","border-top","border-right","border-bottom","border-left","border-top-width","border-right-width","border-bottom-width","border-left-width","border-top-color","border-right-color","border-bottom-color","border-left-color","border-top-style","border-right-style","border-bottom-style","border-left-style"],font:["font-size","font-weight","font-family","font-style","line-height"],flex:["flex-grow","flex-shrink","flex-basis"],overflow:["overflow-x","overflow-y"],inset:["top","right","bottom","left"],"border-top":["border-top-width","border-top-color","border-top-style"],"border-bottom":["border-bottom-width","border-bottom-color","border-bottom-style"],"border-left":["border-left-width","border-left-color","border-left-style"],"border-right":["border-right-width","border-right-color","border-right-style"],"border-radius":["border-top-left-radius","border-top-right-radius","border-bottom-left-radius","border-bottom-right-radius"],gap:["row-gap","column-gap"]};
const up={};for(const k in SH)for(const l of SH[k])(up[l]=up[l]||[]).push(k);
const best=new Map();for(const x of all)if(!x.lay)for(const p of x.ps)for(const d of x.ds){const k=p.n+"\0"+d.p;(best.get(k)||best.set(k,[]).get(k)).push({sp:p.sp,d})}
const beats=(a,b)=>(a.d.imp!=b.d.imp?a.d.imp:(cmp(a.sp,b.sp)||a.d.o-b.d.o)>0);
for(const x of all){if(x.lay)continue;for(const d of x.ds){if(!x.ps.length)continue;d.dead=x.ps.every(p=>{const me={sp:p.sp,d};return [d.p,...(up[d.p]||[])].some(q=>(best.get(p.n+"\0"+q)||[]).some(o=>o.d!==d&&(o.d.ctx===""||o.d.ctx===d.ctx)&&beats(o,me)))});if(d.dead)st.decl++}}
for(const x of all)x.live=x.ps.length&&x.ds.some(d=>!d.dead);
// ranks: every distinct total specificity keeps its place; ids first, then classes inside each id count
const use=[];for(const x of all)if(x.live&&!x.lay)for(const p of x.ps){p.b=spec(p.n);use.push(p)}
const G=new Map(),LIM=+process.env.LIM||16;for(const p of use){const k=p.sp[0]*1000+p.sp[1],g=G.get(k)||G.set(k,{A:p.sp[0],B:p.sp[1],a:0,b:0}).get(k);g.a=Math.max(g.a,p.b[0]);g.b=Math.max(g.b,p.b[1])}
// mixed radix: walk the distinct (ids, classes) totals upward, stepping the class count and moving to one more id when it passes LIM
{let a=0,b=-1;for(const k of [...G.keys()].sort((x,y)=>x-y)){const g=G.get(k);if(g.a>a){a=g.a;b=-1}b=Math.max(b+1,g.b);if(b>LIM&&b>g.b){a++;b=g.b}g.na=a;g.nb=b}}
const pad=(s,a,b,cc)=>{if(!a&&!b&&!cc)return s;if(a<0||b<0||cc<0)throw Error("negative pad "+[a,b,cc]+" "+s);const t=":not("+"#_".repeat(a)+"._".repeat(b)+")",T=toks(s);let i=0,o="";
 // put it at the end of the first compound, before a pseudo-element
 for(;i<T.length&&T[i].k!="comb"&&T[i].k!="pe";i++)o+=T[i].t;const rest=T.slice(i).map(t=>t.k=="comb"?(t.t==" "?" ":" "+t.t+" "):t.t).join("");return (o||"*")+(a||b?t:"")+(cc?":not(_)".repeat(cc):"")+rest};
let mx=[0,0],padc=0;for(const p of use){const g=G.get(p.sp[0]*1000+p.sp[1]),A=g.na,B=g.nb;const a=A-p.b[0],b=B-p.b[1],cc=p.sp[2]-p.b[2];p.t=pad(p.n,a,b,cc);const chk=spec(p.t);if(cmp(chk,[A,B,p.sp[2]]))throw Error("spec "+chk+" want "+[A,B,p.sp[2]]+" "+p.t);mx=[Math.max(mx[0],a),Math.max(mx[1],b)];if(cc)padc++}
// order check on the whole sheet
{const u=use.slice().sort((x,y)=>cmp(x.sp,y.sp));for(let i=1;i<u.length;i++){const a=cmp(u[i-1].sp,u[i].sp),b=cmp(spec(u[i-1].t),spec(u[i].t));if(Math.sign(a)!==Math.sign(b))throw Error("order "+u[i-1].o+" | "+u[i].o)}}
// comments: the first sentence, no more than a line
const short=t=>t.replace(/\/\*([^]*?)\*\//g,(m,b)=>{let s=b.replace(/\s+/g," ").trim().replace(/^[-=—\s]+|[-=—\s]+$/g,"");if(!s)return"";s=s.replace(/\s*\((?:Sean|\d+ \w+ 2026)[^()]*(?:\([^()]*\)[^()]*)*\)/g,"");if(s.length>130){let k=-1;for(const re of [/\.\s/g,/;\s/g,/:\s/g,/,\s/g]){let q,l=-1;while((q=re.exec(s))&&q.index<=130)if(q.index>=30){l=q.index;break}if(l>0){k=l;break}}s=k>0?s.slice(0,k):s.slice(0,s.lastIndexOf(" ",127))+"…"}return"/* "+s.replace(/[\s,;:]+$/,"")+" */"});
let out="";const line=(x,ind)=>ind+[...new Set(x.ps.map(p=>p.t||p.n))].join(", ")+" { "+x.ds.filter(d=>!d.dead).map(d=>d.p+": "+d.v+(d.imp?" !important":"")).join("; ")+"; }\n";
let held="";(function w(k,ind){for(const x of k){const lead=short((css.slice(x.lead,x.a).match(/\/\*[^]*?\*\//g)||[]).join("\n")).split("\n").filter(Boolean);
 for(const l of lead)held+=ind+l+"\n";
 if(x.t=="group"){const save=out,h=held;out="";held="";w(x.kids,ind+"  ");const inner=out;out=save;held="";if(!inner.trim())continue;out+=h+ind+x.pre+" {\n"+inner+ind+"}\n";continue}
 if(x.t!="rule"){out+=held+ind+css.slice(x.a,x.b).replace(/\/\*[^]*?\*\//g,"").trim()+"\n";held="";continue}
 if(!x.live){held="";continue}
 out+=held+line(x,ind);held=""}})(tree,"");
fs.writeFileSync(cssOut,out);console.log(st,"rules",all.filter(x=>x.live).length,"of",all.length,css.length,"->",out.length,"gz",require("zlib").gzipSync(css).length,"->",require("zlib").gzipSync(out).length,"max pad",mx,"elements padded",padc,"levels",G.size,"top",[...G.values()].map(g=>g.na).reduce((a,b)=>Math.max(a,b)));
