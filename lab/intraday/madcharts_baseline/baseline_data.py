"""1-minute bars for the Baseline study. Gold: HistData 2021-2025 (UTC-5, UTC-4 while Europe is on summer time) plus the lab's 2026 file.
Nasdaq: the lab's NQ futures, joined at each contract change so the jump between contracts is not a price move."""
import os, sys, numpy as np, pandas as pd
LAB=os.environ.get('LAB',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..'))
# HistData's gold files are not in this repo. Clone github.com/Craig-Pang/QuantXAU and point QUANTXAU at it.
HD=os.path.join(os.environ.get('QUANTXAU','QuantXAU'),'XAUUSD/dataAnalysis/data/historical/HISTDATA_COM_ASCII_XAUUSD_M1%d/DAT_ASCII_XAUUSD_M1_%d.csv')
CUT=pd.Timestamp('2026-04-21',tz='UTC')
def gold(cut=CUT):
    fr=[]
    for y in range(2021,2026):
        d=pd.read_csv(HD%(y,y),sep=';',header=None,names=['t','open','high','low','close','v'])
        utc=(pd.to_datetime(d.t.astype(str),format='%Y%m%d %H%M%S')+pd.Timedelta(hours=5)).dt.tz_localize('UTC')
        lon=utc.dt.tz_convert('Europe/London').dt.tz_localize(None)-utc.dt.tz_localize(None)
        d['time']=utc-lon; fr.append(d[['time','open','high','low','close']])
    l=pd.read_csv(LAB+'/data_1m/XAUUSD_1m_2026.csv.gz'); l['time']=pd.to_datetime(l.time,unit='s',utc=True)
    d=pd.concat([f for f in fr]+[l[['time','open','high','low','close']]]); d=d.drop_duplicates('time',keep='last').sort_values('time')
    d=d[d.time<cut].set_index('time'); d['off']=0.0; return d
def nq(cut=CUT):
    sys.path.insert(0,LAB); from tools import vwap as vw
    m=vw.load('NAS100'); m=m[m.index<cut].copy(); c=m.contract.to_numpy(); r=np.flatnonzero(c[1:]!=c[:-1])+1
    off=np.zeros(len(m)); o,cl=m.open.to_numpy(),m.close.to_numpy()
    for i in r: off[:i]+=o[i]-cl[i-1]
    for k in('open','high','low','close'): m[k]=m[k]+off
    m['off']=off; return m[['open','high','low','close','off']]
if __name__=='__main__':
    g=gold(); h=pd.read_csv(LAB+'/data/XAUUSD_1h.csv.gz'); h['time']=pd.to_datetime(h.time,utc=True); h=h.set_index('time')
    a=g.resample('1h').agg({'high':'max','low':'min','close':'size'}); j=a[a.close>=55].join(h,rsuffix='_h',how='inner'); ok=((j.high-j.high_h).abs()<=.5)&((j.low-j.low_h).abs()<=.5)
    print(ok.groupby(j.index.year).agg(['mean','size'])); print(len(g),g.index[0],g.index[-1])
    n=nq(); print(len(n),n.index[0],n.index[-1],'largest roll-joined offset',n.off.iloc[0])
