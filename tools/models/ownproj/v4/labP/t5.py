from h import *
X=np.c_[Q0[:,CLEAN],XN];P=pickle.load(open("t4.pkl","rb"))
def dm(a,w):
    o=np.zeros(R)
    for y in np.unique(yr): u=yr==y;o[u]=a[u]-np.average(a[u],weights=w[u]+1e-9)
    return o
w0=ro.w.values.copy()
for y in range(2008,2015): u=yr==y;w0[u]=woba(ro[u],2015)
er=P["ert"];wo=dm(w0,wt);best=dm((P["wa"]+P["wr"])/4+P["wc"]/2,wt)
ACT["BB_"]=0
bab=((ro.S+ro.D+ro["T"])/(ro.BIP-ro.HR).replace(0,np.nan)).fillna(0).values;ACT["BAB"]=bab;SN["BAB"]="BABIP";P_("zero","BAB",np.zeros(R));P_("s1","BAB",sum(OP[c] for c in "SDT"));P_("comp","BAB",sum(P[c] for c in "SDT"))
for s in(.7,.85,1.15): P_(f"comp*{s}","BAB",s*sum(P[c] for c in "SDT"))
u=np.isin(yr,DEV)
for n,a,b in(("wOBA",best,wo),("ER",best,er)):
    for y in DEV: q=yr==y;print(n,y,np.polyfit(best[q],b[q],1,w=np.sqrt(wt[q]))[0].round(2),end=" ")
    print()
v=wt/(1+wt/1500)
for s in(.6,.7,.8):
    t=er-s*wo;a=gb(X,t,v,y0=2010,ny=12);r=rd(X,t,v,lam=3000);P[("era",s)]=a;P[("err",s)]=r
    P_(f"{s} gb",'ER',s*best+a);P_(f"{s} rd",'ER',s*best+r);P_(f"{s} avg",'ER',s*best+(a+r)/2)
    P_(f"{s} avg+direct",'ER',(s*best+(a+r)/2)*.67+.33*(P["era"]+P["err"])/2)
pickle.dump(P,open("t5.pkl","wb"))
