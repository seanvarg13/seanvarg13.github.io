// the logo (Sean, 31 Dec 2026: "just the ball"). node tools/build_icons.cjs writes every icon
const {launch}=require("./headless.cjs");const OUT=__dirname+"/../icons/",BL="#6ab6dc",NV="#13294b",W="#fff";
const ball=(cx,cy,r,o)=>{const id="c"+Math.round(cx+cy+r);let g="";for(const sd of(o.one?[1]:[-1,1])){const R=r*1.02,ox=cx+sd*r*1.42;g+=`<circle cx="${ox}" cy="${cy}" r="${R}" fill="none" stroke="${o.st}" stroke-width="${r*.035*(o.w||1)}"/>`;
 /* eleven pairs of stitches, the first and last ending at the ball's edge (Sean, 1 Jan 2027: no thin line at the ends) */
 for(let i=0;i<=10;i++){const a=-.64+.137*i,px=ox-sd*R*Math.cos(a),py=cy+R*Math.sin(a),t=a*-sd,l=r*.144;for(const q of[-1,1]){const dx=q*l,dy=-l*.62;const X=dx*Math.cos(t)-dy*Math.sin(t),Y=dx*Math.sin(t)+dy*Math.cos(t);g+=`<path d="M${px} ${py}l${X} ${Y}" stroke="${o.st}" stroke-width="${r*.042*(o.w||1)}" stroke-linecap="round"/>`}}}
 return `<g transform="rotate(${o.rot||0} ${cx} ${cy})"><clipPath id="${id}"><circle cx="${cx}" cy="${cy}" r="${r}"/></clipPath><circle cx="${cx}" cy="${cy}" r="${r}" fill="${o.f||W}"/><g clip-path="url(#${id})">${g}</g><circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${o.e||NV}" stroke-width="${o.ew||0}"/></g>`};

const B=(r,k=1)=>ball(512,512,r,{st:NV,rot:28,ew:26*r/372*k,e:NV,w:1.65*k});
const sq=(rx,body)=>`<rect width="1024" height="1024" rx="${rx}" fill="${BL}"/>`+body;
const mac=`<g transform="translate(100 100) scale(${824/1024})">${sq(1024*.2237,B(372))}</g>`;
const F={"icon-512":[512,sq(0,B(372))],"icon-192":[192,sq(0,B(372))],"icon-180":[180,sq(0,B(372))],"icon-32":[32,sq(200,B(430,1.35))],"app-512":[512,mac],"app-192":[192,mac],"logo-fg":[128,B(410,1.15)]};
(async()=>{const b=await launch(),p=await b.newPage({deviceScaleFactor:1});for(const [n,[s,x]] of Object.entries(F)){await p.setViewportSize({width:s,height:s});await p.setContent(`<style>*{margin:0}svg{display:block}</style><svg width="${s}" height="${s}" viewBox="0 0 1024 1024">${x}</svg>`);await p.screenshot({path:OUT+n+".png",omitBackground:true})}
await b.close()})()