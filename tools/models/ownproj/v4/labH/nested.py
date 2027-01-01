import final as F
from ev import *
from scipy import stats
ro,A,N,X,Y,O,O1,B=pickle.load(open("inputs.pkl","rb"));act=actual(ro);yr=ro.y.values;YS=[2016,2017,2018,2019,2021,2022,2023,2024,2025,2026];T=YS[2:]
sts=("wOBA","SO","BB","HR","BABIP");C_={};PP={}
for m in(0,.3,.6,1):
    o={c:O[c]+(O1[c]-O[c])*m/F.PM[c] for c in COMPS}
    for lam in(1000,1500,3000,6000):
        for frm in(2009,2013): k=(m,lam,frm);P=F.compile_(ro,F.stage2(ro,o,Y,B,F.ALL,lam,frm,YS),Y);PP[k]={s:P[s] for s in sts};C_[k]={s:dict(zip(YS,score(ro,act,P[s],s,YS))) for s in sts}
for s in sts:
    pick={y:min(C_,key=lambda k:np.mean([C_[k][s][z] for z in YS if z<y])) for y in T};e=[C_[pick[y]][s][y] for y in T]
    print(s,"nested %.1f"%np.mean(e),"25-26 %.1f"%np.mean(e[-2:]),"range over grid %.1f-%.1f"%(min(np.mean([C_[k][s][y] for y in T]) for k in C_),max(np.mean([C_[k][s][y] for y in T]) for k in C_)),[round(v) for v in e],pick[2023],pick[2026])
P=F.compile_(ro,F.stage2(ro,O1,Y,B,[x for x in F.ALL if x not in("spr","sprx")],1500,2009,YS),Y)
print("no spring",{s:round(np.mean(score(ro,act,P[s],s,T)),1) for s in sts},"25-26",{s:round(np.mean(score(ro,act,P[s],s,[2025,2026])),1) for s in sts})
pr=pickle.load(open("preds.pkl","rb"))
for s in("wOBA","SO","BB","HR","BABIP","SB","R","RBI"):
    p=np.array([pr[(i,y)][s] if y>=2016 else 0 for i,y in zip(ro.id,yr)]);e=np.array(score(ro,act,p,s,YS))
    for rv in("Steamer","ZiPS"): r=np.array([riv(rv,s,y) for y in YS]);d=(r-e)[2:];print(s,rv,"8 seasons: gain %.1f%%, wins %d/8, paired t %.1f p(two-sided) %.4f"%(100*d.mean()/r[2:].mean(),(d>0).sum(),stats.ttest_1samp(d,0)[0],stats.ttest_1samp(d,0)[1]),"| 23-26 p %.2f"%stats.ttest_1samp(d[-4:],0)[1])
