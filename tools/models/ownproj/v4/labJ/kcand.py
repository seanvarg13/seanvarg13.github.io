import re,html,json,pandas as pd,unicodedata,sys
nz=lambda s:re.sub(r"[^a-z]","",re.sub(r"\b(jr|sr|ii|iii)\b","",re.sub(r"\(.*?\)","",unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower())))
h=pd.read_pickle("../labH/all-hitting.pkl");p=pd.read_pickle("../labH/all-pitching.pkl");m=pd.concat([h[h.sp==1],p[p.sp==1]]);m=m[(m.y>=2009)&(m.PA>0)]
Y=m.groupby("id").y.agg(lambda s:sorted(set(s))).to_dict();NM=m.groupby("id").name.first().to_dict();N={}
for n,i in zip(m.name,m.id): N.setdefault(nz(n),set()).add(int(i))
t=open('web/flist.html').read();F={}
ry=None
for x in re.findall(r'<tr.*?</tr>',t,re.S):
    c=[re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>','',c))).strip() for c in re.findall(r'<t[dh].*?</t[dh]>',x,re.S)]
    if len(c)>5 and c[0]!="Player":
        yy=[int(v) for v in re.findall(r"20[0-2]\d|199\d"," ".join(c[4:]))]
        l=re.search(r'href="/wiki/([^":]+)"',x)
        if yy:F.setdefault(nz(c[0]),[c[0],l and l.group(1),min(yy),max(yy),c[1]])
if __name__=="__main__":
    S=[]
    for k,(n,l,a,b,ha) in F.items():
        for i in N.get(k,[]):
            q=[y for y in Y[i] if a+1<=y<=b+3]
            if q: S.append((n,i,a,b,ha,q,Y[i][-1]));print(*S[-1])
    print(len(S),"unmatched later:",[v[0] for k,v in F.items() if k not in N and v[3]>=2008])
