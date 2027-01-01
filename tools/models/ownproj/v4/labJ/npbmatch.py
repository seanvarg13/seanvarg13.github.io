# every NPB player-season 100+ PA / 30+ IP whose name is an MLB player's with a season in the three years after
import re,unicodedata,pandas as pd,json
from parsenpb import go
nz=lambda s:re.sub(r"[^a-z]","",re.sub(r"\b(jr|sr|ii|iii)\b","",unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()))
B,P=go();b=pd.DataFrame(B,columns="y tm name hand G PA AB R H D T HR TB RBI SB CS SH SF BB IBB HBP SO GDP".split())
J={'登板':'G','打者':'BF','投球回':'IP','安打':'H','本塁打':'HR','四球':'BB','故意四':'IBB','死球':'HBP','三振':'SO','自責点':'ER','失点':'R','HB':'HBP'}
R=[]
for y,t,n,h,hd,c in P:
    hd=[x.replace(" ","").replace("\u3000","") for x in hd[2:]];v=dict(zip(hd,c));v={J.get(k,k):x for k,x in v.items() if k};i=hd.index("IP") if "IP" in hd else hd.index("投球回")
    f=lambda x:float(str(x).replace(",","")) if re.fullmatch(r"[\d,.]+",str(x)) else 0.
    fr=c[i+1].strip();ou=f(c[i])*3+({".1":1,".2":2}.get(fr,0))
    R.append([y,t,n]+[f(v.get(k)) for k in("G","BF","H","HR","BB","IBB","HBP","SO","R","ER")]+[ou])
p=pd.DataFrame(R,columns="y tm name G BF H HR BB IBB HBP SO R ER OUTS".split())
b.to_pickle("npb-hit.pkl");p.to_pickle("npb-pit.pkl")
if __name__=="__main__":
    print(p.groupby("y")[["BF","H","HR","BB","SO","HBP","ER","OUTS"]].sum().join(b.groupby("y")[["PA","H","HR","BB","SO","HBP","D","T"]].sum(),rsuffix="h"))
