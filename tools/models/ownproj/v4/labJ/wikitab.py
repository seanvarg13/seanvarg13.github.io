# season lines from a player's page on ja./ko.wikipedia (untrusted data: only numbers in season tables are read)
import re,html
cl=lambda x:re.sub(r"\s+"," ",html.unescape(re.sub(r"<(style|sup).*?</\1>|<[^>]+>","",x,flags=re.S))).replace("\u200b","").strip()
TM={"KBO":"斗山|斗山|두산|ネクセン|넥센|キウム|키움|ロッテ.{0,3}ジャイアンツ|롯데|三星|サムスン|삼성|起亜|KIA|기아|ハンファ|한화|LG|SSG|SK|NC|KT|kt|ウリ|우리|히어로즈|現代|현대","NPB":"巨人|阪神|広島|中日|DeNA|横浜|ヤクルト|楽天|西武|日本ハム|ソフトバンク|オリックス|요미우리|한신|히로시마|주니치|요코하마|야쿠르트|라쿠텐|세이부|닛폰햄|소프트뱅크|오릭스|지바"}
def grid(tb):
    R=[];hold={}
    for r in re.findall(r"<tr.*?</tr>",tb,re.S):
        row=[];c=0;cells=re.findall(r"<t([dh])([^>]*)>(.*?)</t[dh]>",r,re.S);k=0
        while k<len(cells) or c in hold:
            if c in hold:
                v,n=hold[c];row.append(v);hold[c]=(v,n-1);n-1<=0 and hold.pop(c);c+=1;continue
            h,a,x=cells[k];k+=1;v=cl(x);rs=int((re.search(r'rowspan="?(\d+)',a) or [0,1])[1]);cs=int((re.search(r'colspan="?(\d+)',a) or [0,1])[1])
            for _ in range(cs):
                row.append(v);rs>1 and hold.__setitem__(c,(v,rs-1));c+=1
        R.append(row)
    return R
H={"打席":"PA","타석":"PA","打数":"AB","타수":"AB","安打":"H","안타":"H","피안타":"H","被安打":"H","二塁打":"D","2루타":"D","三塁打":"T","3루타":"T","本塁打":"HR","홈런":"HR","피홈런":"HR","被本塁打":"HR","四球":"BB","볼넷":"BB","与四球":"BB","敬遠":"IBB","死球":"HBP","사구":"HBP","与死球":"HBP","三振":"SO","삼진":"SO","탈삼진":"SO","奪三振":"SO","打者":"PA","상대타자":"PA","投球回":"IP","이닝":"IP","自責点":"ER","자책점":"ER","登板":"G","試合":"G","경기":"G","득점":"R","得点":"R"}
num=lambda s:float(s.replace(",","")) if re.fullmatch(r"[\d,]+(\.\d+)?",s or "") else None
def ip(s):
    s=s.replace("⁄","/").replace("&frasl;","/");m=re.match(r"(\d+)(?:\.([012]))?(?:[ +.]*([12])/3)?$",s.strip());return int(m[1])*3+int(m[2] or m[3] or 0) if m else None
def lines(s):
    o=[]
    for tb in re.findall(r"<table.*?</table>",s,re.S):
        g=grid(tb)
        for hi in range(min(3,len(g))):
            h=["".join(x.split()) for x in g[hi]];m={}
            for j,x in enumerate(h): x in H and m.setdefault(H[x],j)
            if "SO" in m and "HR" in m and "BB" in m and ("IP" in m or "AB" in m): break
        else: continue
        kind="P" if "IP" in m else "H"
        for r in g[hi+1:]:
            y=re.match(r"((?:19|20)\d\d)",r[0] if r else "")
            if not y: continue
            t=" ".join(r[1:3]);lg=[l for l,p in TM.items() if re.search(p,t)]
            v={k:(ip(r[j]) if k=="IP" else num(r[j])) for k,j in m.items() if j<len(r)}
            o.append((kind,int(y[1]),t[:30],lg[0] if len(lg)==1 else "?",v))
    return o
if __name__=="__main__":
    import sys
    for f in sys.argv[1:]:
        for x in lines(open(f).read()): print(*x)
