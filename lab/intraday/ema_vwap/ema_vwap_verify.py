"""Rebuild with separate code: plain Python, straight from the CSV, no shared functions with ema_vwap.py."""
import gzip, csv, math, sys, collections, os
from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo
import pandas as pd
NY=ZoneInfo("America/New_York"); HERE=os.path.dirname(os.path.abspath(__file__)); F=os.path.join(HERE,"..","..","data_fut","NAS100_fut_1m.csv.gz")
rows=[]; off={}
for r in csv.DictReader(gzip.open(F,"rt")):
    u=datetime.fromisoformat(r["time"]); u=u if u.tzinfo else u.replace(tzinfo=timezone.utc); key=(u.year,u.month,u.day,u.hour)
    if key not in off: off[key]=u.astimezone(NY).utcoffset()
    n=(u+off[key]).replace(tzinfo=None); rows.append((n,float(r["open"]),float(r["high"]),float(r["low"]),float(r["close"]),float(r["volume"]),r["contract"]))
cnt=collections.Counter(); con={}
for x in rows:
    q=x[0].hour*60+x[0].minute
    if 570<=q<960: cnt[x[0].date()]+=1; con.setdefault(x[0].date(),x[6])
ds=sorted(con); roll={b for a,b in zip(ds,ds[1:]) if con[a]!=con[b]}
good={d for d in ds if cnt[d]==390 and d not in roll}
def run(ema,k,anchor,cut,rule,lo,hi):
    a=2/(ema+1); E=None; pv=vv=0.0; sess=None; out=[]; pos=0; done=False; pend=None; cur=None
    N=len(rows)
    for i,(n,o,h,l,c,v,ct) in enumerate(rows):
        q=n.hour*60+n.minute; d=n.date(); rth=570<=q<960
        s=((n+timedelta(hours=6)).date(),ct) if anchor=="session" else (d if rth else None)
        if s!=sess: sess=s; pv=vv=0.0
        pv+=(h+l+c)/3*v; vv+=v
        if d!=cur: cur=d; pos=0; done=False; pend=None
        live=rth and d in good and lo<=d<hi
        if live and pend:                                  # orders from the bar that just closed fill at this open
            for what in pend:
                if what=="x":
                    net=pos*(o-px)-5e-5*(o+px); out.append((d,pos,em,q,px,o,100*net/px)); pos=0
                    if rule=="first_only" or (rule=="one_winner" and net>0): done=True
                elif not done: pos=what; px=o; em=q
            pend=None
        nx=rows[i+1][0] if i+1<N else None
        endbar= nx is None or (nx.date(),(nx.hour*60+nx.minute)//k)!=(d,q//k)
        if endbar: E=c if E is None else E+a*(c-E)
        if not live: continue
        if q==959:
            if pos: out.append((d,pos,em,960,px,c,100*(pos*(c-px)-5e-5*(c+px))/px)); pos=0
        elif endbar:
            V=pv/vv; pend=[]
            if pos and pos*(c-E)<0: pend.append("x")
            if (pos==0 or pend) and not done and q+1<=cut:
                if E>V and c>E: pend.append(1)
                elif E<V and c<E: pend.append(-1)
    return out
A,B,S=date(2021,5,3),date(2030,1,1),date(2024,1,1)
mine=run(11,3,"rth",945,"one_winner",A,B); t=pd.read_csv(os.path.join(HERE,"posted_trades.csv.gz"))
ok=len(mine)==len(t) and all(str(m[0])==r.day[:10] and m[1]==r.side and m[2]==r.entry_min and m[3]==r.exit_min and m[4]==r.entry and m[5]==r.exit and abs(m[6]-r.net)<1e-9 for m,r in zip(mine,t.itertuples()))
print("posted rule:",len(mine),"vs",len(t),"all trades identical:",ok)
R=pd.read_csv(os.path.join(HERE,"scan.csv.gz")); import random; random.seed(4)
cells=[141,279,475]+random.sample(range(504),7)
for j in cells:
    r=R.iloc[j]; z=run(int(r.ema),int(r.bar),r.vwap,int(r.cutoff),r.rule,A,S); D=collections.defaultdict(float)
    for x in z: D[x[0]]+=x[6]
    v=list(D.values()); m=sum(v)/len(v); sd=math.sqrt(sum((x-m)**2 for x in v)/(len(v)-1)); tt=m/sd*math.sqrt(len(v)); w=sum(x[6] for x in z if x[6]>0); lo=-sum(x[6] for x in z if x[6]<0)
    print(int(r.ema),int(r.bar),r.vwap,int(r.cutoff),r.rule,len(z),int(r.trades),round(tt,4),round(r.t,4),round(w/lo,4),round(r.pf,4),"OK" if len(z)==r.trades and abs(tt-r.t)<1e-6 else "MISMATCH")
