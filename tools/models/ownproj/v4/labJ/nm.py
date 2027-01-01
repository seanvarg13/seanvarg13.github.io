# NPB player-seasons (100+ PA / 30+ IP) -> MLB ids by name; listed when he has an MLB season in the three years after
import pandas as pd,difflib,json
from npbmatch import nz
PE=json.load(open("../people.json"))
def rev(t): a=t.split(",");return nz("".join(a[1:]+a[:1]))
b=pd.read_pickle("npb-hit.pkl");p=pd.read_pickle("npb-pit.pkl")
h=pd.read_pickle("../labH/all-hitting.pkl");q=pd.read_pickle("../labH/all-pitching.pkl")
o=[]
for k,d,z,f in(("H",b[b.PA>=100],h,"PA"),("P",p[p.OUTS>=90],q,"PA")):
    m=z[(z.sp==1)&(z.y>=2009)&(z.PA>0)];N={}
    for n,i in zip(m.name,m.id): N.setdefault(nz(n),set()).add(int(i))
    Y=m.groupby("id").y.agg(set).to_dict();keys=list(N)
    for n,g in d.groupby("name"):
        r=rev(n);ys=sorted(g.y)
        c=N.get(r);how="exact"
        if not c:
            w=difflib.get_close_matches(r,keys,3,.8);c=set().union(*[N[x] for x in w]) if w else None;how="fuzzy"
        for i in c or []:
            t=sorted(y for y in Y[i] if any(y-3<=v<=y-1 for v in ys))
            if t: o.append([k,n,how,i,m[m.id==i].name.iloc[0],ys,t,m[m.id==i].by.iloc[0]])
json.dump(o,open("npb-cand.json","w"),default=int)
for x in o:print(*x)
