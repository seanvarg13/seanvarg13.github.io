import requests,re,time,os,json
S=requests.Session();S.headers["User-Agent"]="season-stats-research/1.0 (generic client) curl"
U="https://eng.koreabaseball.com/Teams/PlayerSearch.aspx";P="ctl00$ctl00$ctl00$ctl00$cphContainer$cphContainer$cphContent$cphContent$"
def form(s): return dict(re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"',s))
codes=json.load(open("web/kb/codes.json"))
s=S.get(U,timeout=30).text
for t in("ss","kt","ht","lg","ob","sk","lt","nc","hh","wo"):
    for p in "56789":
        f=form(s);f[P+"hfTeam"]=t;f[P+"hfPosition"]=p;f["__EVENTTARGET"]=P+"lbtnSearch";f["__EVENTARGUMENT"]=""
        r=S.post(U,data=f,timeout=30).text;c=re.findall(r'PlayerInfo(Hitter|Pitcher)/Summary\.aspx\?pcode=(\d+)"[^>]*>([^<]+)',r);print(t,p,len(c),[x[2] for x in c[:3]],flush=True)
        for k,i,n in c: codes[i]=(k,n)
        time.sleep(.7)
json.dump(codes,open("web/kb/codes.json","w"));print(len(codes),flush=True)
for i,(k,n) in codes.items():
    f=f"web/kb/{i}.html"
    if os.path.exists(f): continue
    r=S.get(f"https://eng.koreabaseball.com/Teams/PlayerInfo{k}/Summary.aspx?pcode={i}",timeout=30)
    if r.status_code!=200: print(r.status_code,i);time.sleep(10);continue
    open(f,"w").write(re.sub(r'value="[^"]{300,}"','',r.text));time.sleep(.5)
print("done")
