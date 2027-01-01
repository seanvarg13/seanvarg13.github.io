import re,glob,html,pandas as pd,sys
def rows(f):
    s=open(f,errors="replace").read();o=[];hd=[]
    for tr in re.findall(r"<tr.*?</tr>",s,re.S):
        c=[html.unescape(re.sub(r"<[^>]+>","",x)).replace("\u3000"," ").strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>",tr,re.S)]
        if "sthd" in tr: hd=[x.replace("\n","") for x in c]
        elif "ststats" in tr: o.append(c)
    return hd,o
def go():
    B=[];P=[]
    for f in sorted(glob.glob("web/npb/*-id[bp]1_*.html")):
        y=int(f.split("/")[-1][:4]);tm=f.split("_")[-1][:-5];hd,R=rows(f);n=lambda x:float(x.replace(",","") or 0) if re.fullmatch(r"[\d,]*",x) else 0
        for c in R:
            if "idb1" in f:
                q=c[2:2+19]
                if len(q)<19: print("short",f,c);continue
                B.append([y,tm,c[1],c[0]]+[n(x) for x in q])
            else: P.append([y,tm,c[1],c[0],hd]+[c[2:]])
    return B,P
if __name__=="__main__":
    B,P=go();b=pd.DataFrame(B,columns="y tm name hand G PA AB R H D T HR TB RBI SB CS SH SF BB IBB HBP SO GDP".split());print(b.groupby("y").agg({"PA":"sum","HR":"sum","tm":"nunique","name":"size"}))
    print(P[0]);print(P[-1]);print(rows("web/npb/2006-idb1_g.html")[0]);print(rows("web/npb/2006-idp1_g.html")[0])
