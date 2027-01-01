# official English KBO pages (robots.txt allows /Teams/) of the listed men, by the player code their Wikipedia pages link
import re,glob,os,json,time,requests
import klist
S=requests.Session();S.headers["User-Agent"]="season-stats-research/1.0 (generic client) curl"
PC={}
xs={i:n for n,x,i in []}
L={a[1]:a for a in klist.go()[0]};EN={}
for n,x,i in json.load(open("web/en-list.json")):
    for j in i: EN[j]="web/en/"+str(x or klist.FX[n]).replace("/","_")+".html"
L.setdefault(623454,("Drew Anderson",623454,[2024,2025],[2026]))
for i,a in L.items():
    c=set()
    for f in(f"web/ko/p{i}.html",f"web/ja/p{i}.html",EN.get(i,"")):
        if os.path.exists(f): c|=set(re.findall(r'koreabaseball\.com[^"]*?(?:pcode|playerId)(?:=|%3D)(\d+)',open(f).read(),re.I))
    PC[i]=sorted(c)
json.dump(PC,open("pcodes.json","w"));print("without a code:",[(L[i][0],i,L[i][2][-2:]) for i in L if not PC[i]])
for i,c in PC.items():
    for p in c:
        for k in("Hitter","Pitcher"):
            f=f"web/off/{i}-{p}-{k[0]}.html"
            if os.path.exists(f): continue
            r=S.get(f"https://eng.koreabaseball.com/Teams/PlayerInfo{k}/Summary.aspx?pcode={p}",timeout=30);time.sleep(.6)
            if r.status_code==200: open(f,"w").write(re.sub(r'value="[^"]{300,}"','',r.text))
            else: print(r.status_code,f,flush=True)
print("done")
