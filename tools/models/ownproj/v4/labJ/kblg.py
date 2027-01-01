# KBO league rates by season from the official English site's career tables of 2026's players (two-way fit, age), anchored to 2026's official totals
import re,html,glob,json,numpy as np,pandas as pd
c=json.load(open("web/kb/codes.json"));cl=lambda r:[re.sub(r"\s+"," ",html.unescape(re.sub("<[^>]+>","",x))).strip() for x in re.findall(r"<t[dh].*?</t[dh]>",r,re.S)]
def ip(s):
    m=re.match(r"(\d+)?\s*(?:(\d)/3)?$",s.strip());return int(m.group(1) or 0)*3+int(m.group(2) or 0) if m else 0
B=[];P=[]
def rows(s):
    for tb in re.findall(r"<table.*?</table>",s,re.S):
        r=[cl(x) for x in re.findall(r"<tr.*?</tr>",tb,re.S)]
        if r and r[0][:3] in(["YEAR","TEAM","AVG"],["YEAR","TEAM","ERA"]): return r
    return []
for i,(k,n) in c.items():
    try:s=open(f"web/kb/{i}.html",errors="replace").read()
    except: continue
    by=re.search(r"Born.{0,200}?((?:19|20)\d\d)",re.sub("<[^>]+>"," ",s),re.S);by=int(by.group(1)) if by else np.nan
    r=rows(s)
    for x in r[1:]:
        if len(x)<15 or not re.fullmatch(r"\d{4}",x[0]): continue
        f=lambda v:float(v.replace(",","") or 0)
        if k=="Hitter":
            g,ab,ru,h,d,t,hr=map(f,x[3:10]);bb,hb,so=map(f,x[14:17]);B.append([i,by,int(x[0]),(ab+bb+hb)*1.0135,h-d-t-hr,d,t,hr,bb,hb,so])
        else: P.append([i,by,int(x[0]),f(x[11]),f(x[13])-f(x[14]),f(x[14]),f(x[15]),f(x[16]),f(x[17]),f(x[19]),ip(x[12])])
b=pd.DataFrame(B,columns="id by y PA S D T HR BB HBP SO".split());p=pd.DataFrame(P,columns="id by y PA N HR BB HBP SO ER OUTS".split())
for d in(b,p): d["BIP"]=d.PA-d.SO-d.BB-d.HBP;d["BIN"]=d.BIP-d.HR
b["N"]=b.S+b.D+b["T"]
b.to_pickle("kb-h.pkl");p.to_pickle("kb-p.pkl")
if __name__=="__main__":
    print(len(b),len(p),b.by.notna().mean());print(b.groupby("y").PA.sum().astype(int).to_dict());print(p.groupby("y").PA.sum().astype(int).to_dict())
