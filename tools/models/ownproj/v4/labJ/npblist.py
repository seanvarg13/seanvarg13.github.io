# NPB seasons of every MLB player the rule asks about: id, year, line -> npb-lines.pkl
import json,pandas as pd,re
from npbmatch import nz
b=pd.read_pickle("npb-hit.pkl");p=pd.read_pickle("npb-pit.pkl")
h=pd.read_pickle("../labH/all-hitting.pkl");q=pd.read_pickle("../labH/all-pitching.pkl")
al=pd.concat([h[h.sp==1],q[q.sp==1]]);al=al[al.PA>0];ID={};
for n,i in zip(al.name,al.id): ID.setdefault(nz(n),set()).add(int(i))
# same name, another man (age, or he was playing in the US that year)
NO={605228,472610,474892,622110,429440,622491,805074}
FZ={"Gurriel, Yulieski":493329,"Otani, Shohei":660271,"Tsutsugo, Yoshitomo":660294,"Chen, Wei-Ying":612672,"Senga, Koudai":673540,"Spangenberg, Cory":605486}
M=dict(FZ)
for k,n,how,i,_,_,t,_ in json.load(open("npb-cand.json")):
    if how=="exact" and i not in NO: M[n]=i
JP="黒田 博樹=Hiroki Kuroda|福留 孝介=Kosuke Fukudome|岩村 明憲=Akinori Iwamura|松坂 大輔=Daisuke Matsuzaka|小林 雅英=Masa Kobayashi|薮田 安彦=Yasuhiko Yabuta|岡島 秀樹=Hideki Okajima|福盛 和男=Kazuo Fukumori|川上 憲伸=Kenshin Kawakami|上原 浩治=Koji Uehara|井川 慶=Kei Igawa|五十嵐 亮太=Ryota Igarashi|高橋 尚成=Hisanori Takahashi|建山 義紀=Yoshinori Tateyama|高橋 建=Ken Takahashi|青木 宣親=Norichika Aoki|岩隈 久志=Hisashi Iwakuma|和田 毅=Tsuyoshi Wada|藤川 球児=Kyuji Fujikawa|田中 賢介=Kensuke Tanaka|西岡 剛=Tsuyoshi Nishioka|田中 将大=Masahiro Tanaka|ダルビッシュ 有=Yu Darvish|ボーグルソン=Ryan Vogelsong|スウィーニー=Brian Sweeney|ベイル=John Bale|ジョーンズ=Mitch Jones"
J=dict(x.split("=") for x in JP.split("|"));J["川﨑 宗則"]=J["川崎 宗則"]=J["川﨑 宗則"]="Munenori Kawasaki"
sp=lambda s:re.sub(r"\s+"," ",s.replace("\u3000"," ")).strip()
for k,v in J.items():
    c=ID.get(nz(v),set());(len(c)!=1) and print("??",v,c);c and M.update({k:min(c)})
for d in(b,p): d["nm"]=[sp(x) for x in d.name]
M={sp(k):v for k,v in M.items()}
for d,o in((b,"npb-h.pkl"),(p,"npb-p.pkl")):
    d["id"]=d.nm.map(M);e=d[d.id.notna()].copy();e["id"]=e.id.astype(int);e.to_pickle(o);print(o,len(e),e.id.nunique())
miss=[k for k in M if k not in set(b.nm)|set(p.nm)];print("no line",miss)
print(b[(b.y<2008)&b.nm.str.contains("ジョーンズ|岩村|福留")][["y","nm","PA","HR","SO","BB"]])
# two men of one name in a season?
for d in(b,p):
    e=d[d.id.notna()];c=e.groupby(["id","y"]).size();print("two lines a season:",c[c>1].to_dict())
