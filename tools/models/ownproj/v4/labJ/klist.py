import json,os,re,html,sys
from kcand import Y,NM
L=json.load(open("web/en-list.json"));FX={"Robert Stock":"Robert_Stock","Mike Tauchman":"Mike_Tauchman","Sean Nolin":"Sean_Nolin","Matt Dermody":"Matt_Dermody","Drew Anderson":"Drew_Anderson","Elieser Hernández":"Elieser_Hernández","Eric Lauer":"Eric_Lauer"}
KT=r"(Samsung|SSG|SK Wyv|KT Wiz|Kt Wiz|Kia|KIA|LG Twins|Doosan|Lotte Giants|NC Dinos|Hanwha|Nexen|Kiwoom|Woori|Hyundai)[A-Za-z ]*"
def info(x):
    f="web/en/"+x.replace("/","_")+".html"
    if not os.path.exists(f): return None
    s=open(f).read();a=s.find('class="infobox');z=s.find("</table>",a);b=re.sub(r"\s+"," ",html.unescape(re.sub("<[^>]+>"," ",s[a:z])))
    yy=set()
    for m in re.finditer(KT+r"\( ?([\d–, \-]+|[^)]*present ?)\)",b):
        for q in re.findall(r"(\d{4})(?: ?– ?(\d{4}|present))?",m[2]): yy|=set(range(int(q[0]),(2026 if q[1]=="present" else int(q[1] or q[0]))+1))
    return yy,[(re.search(rf'href="(https://{l}\.wikipedia\.org/wiki/[^"]+)"',s) or [0,None])[1] for l in("ja","ko")]
def go():
    o=[];bad=[]
    for n,x,i in L:
        r=info(x or FX[n])
        if r is None: bad.append(n);continue
        yy,(ja,ko)=r
        if not yy: bad.append(n+" noKBO");continue
        for j in i:
            if j==669701: continue
            if any(y-3<=v<y for y in Y[j] for v in yy): o.append((n,j,sorted(yy),[y for y in Y[j] if any(y-3<=v<y for v in yy)],ja,ko))
    return o,bad
if __name__=="__main__":
    o,bad=go()
    for a in o: print(*a[:4],"ja" if a[4] else "-","ko" if a[5] else "-")
    print(len(o),bad)
