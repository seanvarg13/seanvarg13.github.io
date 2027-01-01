import json,os,numpy as np
S=os.environ["SITE"]+"/";F=json.loads(open(S+"hist/fgproj-2027.js").read().split("=",1)[1].strip().rstrip(";"));o=json.load(open("ours.json"))
s=open(S+"data.js").read();d=json.loads(s[s.index("=")+1:].strip().rstrip(";"));nm={str(p["id"]):p["name"] for p in d["players"]}
for k,ks,lead,pt in(("H",F["hk"],["wOBA","HR","SB","RBI"],"PA"),("P",F["pk"],["ERA","SO","SV","W"],"IP")):
    a=[i for i in o[k] if i in F[k] and "0" in F[k][i]];X=np.array([[np.nan if v is None else v for v in o[k][i]] for i in a]);Z=np.array([[np.nan if v is None else v for v in F[k][i]["0"]] for i in a],float);j=ks.index(pt);big=(X[:,j]>(250 if k=="H" else 50))&(Z[:,j]>(250 if k=="H" else 50))
    print(k,len(a),"ours and Steamer's, regulars",big.sum())
    print("  totals ours/Steamer",{c:(round(sum(v[n] or 0 for v in o[k].values())),round(sum((v["0"][n] or 0) for v in F[k].values() if "0" in v))) for n,c in enumerate(ks) if c in("PA","HR","R","RBI","SB","IP","G","GS","W","SV","HLD","SO")})
    for n,c in enumerate(ks):
        if np.isfinite(X[big,n]).sum()>9: u=big&np.isfinite(X[:,n]);print("  ",c.ljust(6),"mean",round(X[u,n].mean(),3),round(Z[u,n].mean(),3),"sd",round(X[u,n].std(),3),round(Z[u,n].std(),3),"r",round(np.corrcoef(X[u,n],Z[u,n])[0,1],2))
    for c in lead:
        n=ks.index(c);q=sorted([i for i in o[k] if o[k][i][j]>(300 if k=="H" else 40)],key=lambda i:o[k][i][n] or 0,reverse=c not in("ERA",))[:10];print("  ",c,[(nm.get(i,i),o[k][i][n],(F[k].get(i,{}).get("0") or [None]*20)[n]) for i in q])
    n=j;q=sorted(range(len(a)),key=lambda z:-abs(X[z,n]-Z[z,n]))[:14];print("   biggest gaps",pt,[(nm.get(a[z],a[z]),round(X[z,n]),round(Z[z,n])) for z in q])
