"""Rebuild with separate code: plain Python, bar by bar, buys and sells written out, nothing shared with baseline_engine.py except the loaded minute bars."""
import os, sys, json, math, collections, numpy as np, pandas as pd, baseline_data as data
def rebuild(d, rate, tf, n, fast, ctx, stopk, lo, hi):                      # EMA baseline and his exit only
    ny=d.index.tz_convert("America/New_York").tz_localize(None); T=d.index; mn=[int(x.timestamp())//60 for x in T.to_pydatetime()]
    o,h,l,c,off=[d[k].tolist() for k in("open","high","low","close","off")]; N=len(o); sess=[int((x.hour*60+x.minute+420)%1440) for x in ny]; day=((ny+pd.Timedelta(hours=7)).normalize()).strftime("%Y-%m-%d").tolist()
    a=lambda k:2/(k+1)
    E=H=None; F=[None]*len(fast); bar=None; hb=None; atr=None; pc=None; bars=[]; nb=0
    up=dn=99; ul=dh=0.0; lastbear=lastbull=None; base_prev=None; hist=[]; pos=None; pend=None; out=[]
    dh_=dl_=None; ph=pl=None; dop=pcl=None; cnt=0; ah=al=lh=ll=None; bu=bd=False; cur=None
    for i in range(N):
        if day[i]!=cur:
            if cur is not None and cnt>=300: ph,pl,pcl=dh_,dl_,c[i-1]
            cur=day[i]; dh_,dl_=h[i],l[i]; dop=o[i]; cnt=0; ah=al=lh=ll=None; bu=bd=False
        cnt+=1
        # open a trade decided at the last bar's close
        if pend and pos is None and lo<=i<hi:
            s,st=pend; px=o[i]; risk=s*(px-st); raw=px-off[i]
            if risk>0 and 2*rate*raw<=risk/3:
                a1,a2=(dh0,ph) if s>0 else (dl0,pl)
                pos=dict(e=i,s=s,px=px,st=st,risk=risk,left=1.0,g=0.0,k=rate*raw,t1=a1 if a1 is not None and s*(a1-px)>0 else None,t2=a2 if a2 is not None and s*(a2-px)>0 else None,arm=False,lv=None)
        pend=None
        dh_=max(dh_,h[i]); dl_=min(dl_,l[i])
        m=sess[i]
        if 180<=m<540: ah=h[i] if ah is None else max(ah,h[i]); al=l[i] if al is None else min(al,l[i])
        if 600<=m<840: lh=h[i] if lh is None else max(lh,h[i]); ll=l[i] if ll is None else min(ll,l[i])
        if m>=600 and ah is not None: bu|=h[i]>ah; bd|=l[i]<al
        if m>=900 and lh is not None: bu|=h[i]>lh; bd|=l[i]<ll
        dh0,dl0=dh_,dl_
        # build bars
        b=mn[i]//tf
        if bar is None or bar[0]!=b: bar=[b,o[i],h[i],l[i],c[i]]
        else: bar[2]=max(bar[2],h[i]); bar[3]=min(bar[3],l[i]); bar[4]=c[i]
        hc=c[i]; hend=i==N-1 or mn[i+1]//(4*tf)!=mn[i]//(4*tf); Hknown=H
        if hend: H=hc if H is None else H+a(n)*(hc-H); Hknown=H
        end=i==N-1 or mn[i+1]//tf!=b
        # manage
        def close(px,sl): 
            p=pos; p["g"]+=p["left"]*p["s"]*(px-p["px"]); p["k"]+=p["left"]*rate*(1+sl)*(px-off[i]); out.append((T[p["e"]],T[i],p["s"],(p["g"]-p["k"])/p["risk"],day[p["e"]]))
        if pos:
            p=pos; s=p["s"]; x=p["st"] if p["lv"] is None else (max(p["st"],p["lv"]) if s>0 else min(p["st"],p["lv"]))
            if (l[i]<=x if s>0 else h[i]>=x): close(min(x,o[i]) if s>0 else max(x,o[i]),1); pos=None
            else:
                for key in("t1","t2"):
                    t=p[key]
                    if t is not None and (h[i]>=t if s>0 else l[i]<=t):
                        p["g"]+=.25*s*(t-p["px"]); p["k"]+=.25*rate*(t-off[i]); p["left"]-=.25; p[key]=None
                        if key=="t2" or p["t2"] is None: p["st"]=max(p["st"],p["px"]) if s>0 else min(p["st"],p["px"])
                if not p["arm"] and Hknown is not None and s*(Hknown-p["px"])>=p["risk"] and l[i]<=Hknown<=h[i]: p["arm"]=True
                if p["arm"] and end and s*(bar[4]-bar[1])<0: p["lv"]=bar[3] if s>0 else bar[2]
                if i-p["e"]>=7200 or i==N-1: close(c[i],0); pos=None
        if end:
            _,bo,bh,bl,bc=bar; pb=E; E=bc if E is None else E+a(n)*(bc-E); F=[bc if f is None else f+a(k)*(bc-f) for f,k in zip(F,fast)]
            tr=max(bh,pc)-min(bl,pc) if pc is not None else bh-bl; atr=tr if atr is None else atr+(tr-atr)/14
            hist.append(E); slope=E-hist[-11] if len(hist)>10 else float("nan"); lines=F if fast else [E]
            soon=i+1<N and mn[i+1]-mn[i]<=5
            if nb>=max(n,50)*3:
                for s in(1,-1):
                    ag=up if s>0 else dn; ext=ul if s>0 else dh; b_l=bl if s>0 else bh
                    if s*(pc-pb)>0 and s*(b_l-E)<=.1*atr: ext=b_l if ag>=8 else (min(ext,b_l) if s>0 else max(ext,b_l)); ag=0
                    elif ag<8: ag+=1; ext=min(ext,b_l) if s>0 else max(ext,b_l)
                    if s*(bc-E)<-.5*atr: ag=99
                    ref=lastbear if s>0 else lastbull
                    ok=True
                    if ctx=="slope": ok=s*slope>0
                    if ctx in("both",): ok=pcl is not None and s*(bc-dop)>0 and s*(bc-pcl)>0
                    if ctx in("both","sessions"): ok=ok and (bu if s>0 else bd)
                    if ag<8 and s*(bc-bo)>0 and ref is not None and s*(bc-ref)>0 and all(s*(bc-f)>0 for f in lines) and ok and soon:
                        if i+1>=lo and i+1<hi and pos is None: pend=(s,b_l if stopk=="flip" else ext)
                        ag=99
                    if s>0: up,ul=ag,ext
                    else: dn,dh=ag,ext
            if bc<bo: lastbear=bh
            if bc>bo: lastbull=bl
            pc=bc; nb+=1; bar=None
    return out
def summary(z):
    D=collections.defaultdict(float)
    for x in z: D[x[4]]+=x[3]
    v=list(D.values()); m=sum(v)/len(v); sd=math.sqrt(sum((q-m)**2 for q in v)/(len(v)-1)); r=[x[3] for x in z]; return len(z),m/sd*math.sqrt(len(v)),sum(q for q in r if q>0)/-sum(q for q in r if q<0),sum(r)
if __name__=="__main__":
    HERE=os.path.dirname(os.path.abspath(__file__)); J=json.load(open(os.path.join(HERE,"result.json"))); at=lambda d,x:int(d.index.searchsorted(pd.Timestamp(x,tz="America/New_York").tz_convert("UTC")))
    for nm,f,rate in(("gold",data.gold,6e-5),("nq",data.nq,5e-5)):
        d=f(); z=rebuild(d,rate,15,50,(9,18),"both","flip",at(d,"2021-07-01"),len(d)); t=pd.read_csv(os.path.join(HERE,f"taught_{nm}.csv.gz"),parse_dates=["time","out"]); s=J[nm]["taught"]
        same=len(z)==len(t) and all(a[0]==b.time and a[1]==b.out and (a[2]>0)==(b.side==0) and abs(a[3]-b.net)<1e-6 for a,b in zip(z,t.itertuples()))
        print(nm,"as taught: rebuilt",[round(x,4) for x in summary(z)],"study",s["trades"],round(s["t"],4),round(s["pf"],4),round(s["total"],4),"every trade identical:",same,flush=True)
        if not same:
            A={(a[0],a[2]>0):a for a in z}; B={(b.time,b.side==0):b for b in t.itertuples()}; print(" only rebuild",len(A.keys()-B.keys()),"only study",len(B.keys()-A.keys()),"R differs",sum(abs(A[k][3]-B[k].net)>1e-6 for k in A.keys()&B.keys())); print(sorted(A.keys()^B.keys())[:5])
        for c in J[nm]["confirm"]:
            x=c["setting"]; fast={"9/18":(9,18),"5/13":(5,13),"none":()}[x[3]]
            for lo,hi,w in(("2021-07-01","2024-01-01",c["scan"]),("2024-01-01",None,c["stats"])):
                z=rebuild(d,rate,x[0],x[2],fast,x[4],x[5],at(d,lo),at(d,hi) if hi else len(d)); print(nm,x,lo,[round(q,4) for q in summary(z)],"study",w["trades"],round(w["t"],4),round(w["pf"],4),flush=True)
