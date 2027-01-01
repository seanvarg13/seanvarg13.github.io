import json,re,html,sys,unicodedata,pandas as pd,urllib.parse
from getcat import g
nz=lambda s:re.sub(r"[^a-z]","",re.sub(r"\b(jr|sr|ii|iii)\b","",re.sub(r"\(.*?\)","",unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower())))
d=json.load(open("web/cat/out.json"))
s=open("web/cat/kr.html").read();b=s.find('id="mw-pages"')
for x,t in re.findall(r'href="/wiki/([^":]+)" title="([^"]+)"',s[b:s.find('id="catlinks"')]): d.setdefault(html.unescape(t),[x,["kr"]])
h=pd.read_pickle("../labH/all-hitting.pkl");p=pd.read_pickle("../labH/all-pitching.pkl");m=pd.concat([h[h.sp==1],p[p.sp==1]]);m=m[m.y>=2009];N={}
for n,i,y in zip(m.name,m.id,m.y): N.setdefault(nz(n),set()).add(int(i))
def rev(t): a=re.sub(r"\(.*","",t).split();return nz("".join(a[1:]+a[:1]))
out={}
for t,(x,c) in d.items():
    k=nz(t) if nz(t) in N else rev(t) if rev(t) in N else None
    if k: out[t]=(x,sorted(N[k]))
print(len(out),flush=True)
for t,(x,i) in out.items():
    s=g("https://en.wikipedia.org/wiki/"+x,"web/en/"+nz(t)+("-"+str(len(t)) if "(" in t else "")+".html")
json.dump(out,open("web/en-list.json","w"));print("done")
