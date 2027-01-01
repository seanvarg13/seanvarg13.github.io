"""final.pkl -> ours.json, in hist/fgproj-2027.js's columns"""
from s1 import *
import pickle,sys
from s2 import J
from s3 import PK,TEAM
DATA,res=pickle.load(open("s1.pkl","rb"));A,B,P=pickle.load(open("final.pkl","rb"));TY=2027;out={"H":{},"P":{}};c=C[TY];SCALE=1.24
for gr,k in(("hitting","H"),("pitching","P")):
    ro=DATA[gr][0];q=(ro.y==TY).values;ids=ro.id.values[q];age=ro.age.values[q];pa=dict(zip(*[(i,p) for g,cc,i,p in P if g==gr and cc=="PA"][0]));PA=np.array([pa[i] for i in ids])
    R={cc:d-np.average(d,weights=PA)+lg for g,cc,d,lg in A if g==gr}
    R={a:np.maximum(v,.0005) for a,v in R.items()}
    bip=1-R["SO"]-R["BB"]-R["HBP"];hr=R["HR"]*bip;bn=bip-hr;s,d,t=[R[x]*bn for x in("S","D","T")];h=s+d+t+hr;w=c[0]*R["BB"]+c[1]*R["HBP"]+c[2]*s+c[3]*d+c[4]*t+c[5]*hr
    N={(num):(v-(np.average(v,weights=PA) if num not in("PA","OUTS") else 0),L) for g,num,v,L in B if g==gr};lw=np.average(w,weights=PA)
    l26=load(gr);l26=l26[(l26.y==2026)&(l26.sp==1)]
    if k=="H":
        PA=PA*182900/max(PA.sum(),1) if abs(PA.sum()/182900-1)<.15 else PA
        ab=(1-R["BB"]-R["HBP"]-.0085);tof=R["BB"]+R["HBP"]+s;L={x:l26[x].sum()/l26.PA.sum() for x in("R","RBI")};rpa=L["R"]
        rate=lambda n,base:np.maximum(N[n][0]+base,0);r=rate("R",N["R"][1]);rb=rate("RBI",N["RBI"][1]);sb=np.maximum(N["SB"][0]+N["SB"][1],0)*tof;g=PA/np.clip(N["PA"][0]+N["PA"][1],1.5,4.55);g=np.minimum(g,162)
        for n,i in enumerate(ids):
            if PA[n]<20: continue
            pk=PK.get((TY,TEAM.get((TY,i))));F=0
            if pk is not None:
                lr={x:R_[2] for x,R_ in DATA[gr][5].items()};z=np.array([lr[x][-1] for x in COMP]);zz=z*np.exp(pk)
                def W(v): b=1-v[0]-v[1]-v[2];hh=v[3]*b;bb=b-hh;return c[0]*v[1]+c[1]*v[2]+c[5]*hh+bb*(c[2]*v[4]+c[3]*v[5]+c[4]*v[6])
                F=W(zz)-W(z)
            avg,obp,slg=h[n]/ab[n],h[n]+R["BB"][n]+R["HBP"][n],(s[n]+2*d[n]+3*t[n]+4*hr[n])/ab[n]
            out["H"][str(i)]=[round(w[n],4),round(100*((w[n]-F-lw)/SCALE/rpa+1)),round(g[n],1),round(PA[n],1),round(hr[n]*PA[n],1),round(r[n]*PA[n],1),round(rb[n]*PA[n],1),round(sb[n]*PA[n],1),round(R["BB"][n]*100,2),round(R["SO"][n]*100,2),round(avg,4),round(obp,4),round(slg,4),round(obp+slg,4),round(slg-avg,4),round((s[n]+d[n]+t[n])/(1-R["BB"][n]-R["HBP"][n]-R["SO"][n]-hr[n]-.0007),4),None]
    else:
        gp={cc:dict(zip(i,p)) for g_,cc,i,p in P if g_==gr};G=np.array([gp["G"][i] for i in ids]);GS=np.array([gp["GS"][i] for i in ids]);PA=PA*182900/PA.sum() if abs(PA.sum()/182900-1)<.15 else PA
        outs=np.clip(N["OUTS"][0]+N["OUTS"][1],.55,.85)*PA;e_=.5*N["ER"][0]+.3*(w-lw);er=np.maximum(e_-np.average(e_,weights=PA)+N["ER"][1],.03)*PA;ip=outs/3
        gb={}
        ds=[J("data.js"),J("hist/mlb-2025.js"),J("hist/mlb-2024.js")]
        for y,ds_ in enumerate(ds):
            pl=[p for p in ds_["players"] if p["type"]=="P" and p["m"].get("gb") is not None];lg=sum(p["m"]["gb"]*p["bf"] for p in pl)/sum(p["bf"] for p in pl)
            if y==0: lg0=lg
            for p in pl: a=gb.setdefault(int(p["id"]),[0,0]);u=p["bf"]*.65*.6**y;a[0]+=u*(p["m"]["gb"]-lg);a[1]+=u
        raw={num:v for g,num,v,L in B if g==gr};G=G*20800/G.sum() if abs(G.sum()/20800-1)<.15 else G;tot={x:l26[x].sum() for x in("W","SV","HLD")};cr={}
        for x in tot: v=np.maximum(raw[x]-np.average(raw[x],weights=G)+N[x][1]-(0 if x=="W" else .012),0);cr[x]=v*tot[x]/(v*G).sum()
        for n,i in enumerate(ids):
            if ip[n]<5: continue
            g_=gb.get(int(i),[0,0]);gs=min(GS[n],G[n]);gs=0 if gs<.5 else gs
            out["P"][str(i)]=[round(er[n]*9/ip[n],3),round((h[n]+R["BB"][n])*PA[n]/ip[n],3),round(G[n],1),round(gs,1),round(ip[n],2),round(cr["W"][n]*G[n],1),None,round(cr["SV"][n]*G[n],1),round(cr["HLD"][n]*G[n],1),round(R["SO"][n]*PA[n],1),round(R["SO"][n]*100,2),round(R["BB"][n]*100,2),round((R["SO"][n]-R["BB"][n])*100,2),round(lg0+g_[0]/(g_[1]+90),2) if g_[1]>20 else None,round(hr[n]*PA[n]*9/ip[n],3),None]
json.dump(out,open("ours.json","w"),separators=(",",":"));print({k:len(v) for k,v in out.items()})
