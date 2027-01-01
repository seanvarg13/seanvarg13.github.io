# per hitter, season and level: sums off the site's day rows, all season and the last part (60-day half-life), and the top half of his exit velocities
import gzip,json,os,pickle,numpy as np,time
R="/home/user/seanvarg13.github.io/"
def J(p):
    s=(gzip.open(R+p,"rt") if p.endswith("gz") else open(R+p)).read();i=s.index('"] = ')+5 if '"] = ' in s[:200] else s.index("=")+1
    return json.loads(s[i:].strip().rstrip(";"))
K=["pit","sw","whf","zpit","zsw","osw","zcon","ocon","pa","k","bb","hbp","ibb","hr","bip","h","tb","wbh","wnum","brl","hh","bbe","evsum","evn","strk","gbh","puh","ld","gbp","pulln","bngb","f9pit","f9sw","f9whf","f9wnum","f9wden","fupit","fusw","fuwhf","fuwnum","fuwden","brpit","brsw","brwhf","brwnum","brwden","ofpit","ofsw","ofwhf","ofwnum","ofwden","evfbs","evfbn","evlds","evldn","evgbs","evgbn","brfb","bsn","bssum"]
if __name__=="__main__":
    out={};t0=time.time()
    fs=[("mlb",y) for y in range(2015,2026)]+[(l,y) for l in("aaa","aa","ap","a") for y in range(2021,2026)]
    for l,y in fs:
        f=f"hist/days-{'' if l=='mlb' else l+'-'}{y}.js.gz"
        if not os.path.exists(R+f): continue
        df=J(f"hist/{l}-{y}.js")["dayFields"]["H"];D=J(f);ix=[df.index(k) for k in K];iv=df.index("evs");ih=df.index("hand");iday=df.index("day");last=max(r[iday] for k,v in D.items() if k[0]=="H" for r in v);m=len(df)
        for k,v in D.items():
            if k[0]!="H": continue
            a=np.array([[float(r[j] or 0) if j<len(r) else 0. for j in ix] for r in v]);w=.5**((last-np.array([r[iday] for r in v]))/45.);h=np.array([r[ih] for r in v])
            ev=np.sort([e for r in v for e in (r[iv] or []) if e]);n=len(ev);top=ev[n//2:]
            out[(int(k[1:].split(":")[0]),y,l)]=(a.sum(0),(a*w[:,None]).sum(0),a[h==0].sum(0)[[8,18,9,10]],a[h==1].sum(0)[[8,18,9,10]],np.array([n,top.sum(),len(top),(top**2).sum(),(ev**2).sum(),ev.sum(),ev[-5:].mean() if n>=5 else 0]))
        print(l,y,len(D),last,round(time.time()-t0),flush=True)
    pickle.dump((K,out),open("days.pkl","wb"))
