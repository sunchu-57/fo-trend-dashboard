"""Read-only daily contraction and completed 15-minute breakout screen."""
import pandas as pd
import numpy as np
from collections import Counter

def measures(f):
    f=f.sort_index()
    c=f.close
    m=c.ewm(span=9,adjust=False).mean()
    l=c.ewm(span=23,adjust=False).mean()
    valid=(f[['open','high','low','close','volume']]>0).all(axis=1)&(f.high>=f[['open','close','low']].max(axis=1))&(f.low<=f[['open','close']].min(axis=1))
    return pd.DataFrame(dict(ok=valid.rolling(60).sum()==60,ret=c/c.shift(20)-1,
        high52=f.high.rolling('364D',min_periods=220).max(),pivot=f.high.rolling(20).max(),
        prior=c,trend=(m>l)&(l>l.shift(5))&(c>=l)&(c>=c.shift(50)*1.05),
        ),index=f.index)

# Window, three consecutive range lengths, full range ceiling, final range ceiling.
WINDOWS={5:((2,2,1),5,3),20:((10,6,4),18,5),63:((32,21,10),25,7),
         125:((65,40,20),32,9),240:((120,80,40),40,12)}

def bases(f):
    h,l,v,c=(f[k].to_numpy() for k in ['high','low','volume','close'])
    for n,(parts,cap,tight) in WINDOWS.items():
        if len(f)<n:continue
        high=h[-n:].max();low=l[-n:].min()
        if not low>0 or high/low>1+cap/100 or c[-1]<high*.95:continue
        a,b,t=parts
        def width(start,end):
            return 100*(h[start:end].max()/l[start:end].min()-1)
        p,q,r=width(-n,-b-t),width(-b-t,-t),width(-t,None)
        if n==5:
            dry=v[-5:].mean()/v[-21:-5].mean()
            pattern='Tight base'
        else:
            dry=v[-t:].mean()/v[-n:-t].mean()
            if r>tight:continue
            if p>q>r and r<=.70*p:pattern='VCP proxy'
            elif high/low<=1+cap*.60/100 and r<=tight*.8:pattern='Flat base'
            else:continue
        if not np.isfinite(dry) or dry>.85:continue
        yield dict(window=n,pattern=pattern,pivot=float(high),floor=float(l[-max(t,3):].min()),a=p,b=q,c=r,dry=dry)

def checks(r):
    if not r.ok or not np.isfinite(r.high52):return 'Daily history incomplete'
    if not r.trend:return 'Prior uptrend missing'
    if r.prior<.8*r.high52:return 'Over 20% below high'
    if not (r.rs>=80):return 'Daily RS below 80'
    return ''

def evaluate(s,r,b,day):
    pivot=round(r.pivot,2)
    row=dict(symbol=s,window=int(r.window),pattern=r.pattern,pivot=pivot,floor=round(r.floor,2),daily=round(r.rs,1),
             widths=' / '.join('%.1f'%n for n in (r.a,r.b,r.c)),dry=round(r.dry,2))
    if b.empty:return 'review',dict(row,why='Missing bars')
    last=b.iloc[-1]
    row.update(last=round(last.price,2),opening=last.openRule)
    ix=np.flatnonzero(b.price.round(2).values>pivot)
    if not len(ix):
        if last.price<r.floor or last.price<.95*r.pivot:return 'review',dict(row,why='Below base or too far')
        return 'watch',dict(row,why='Waiting for close above pivot',gap=round(100*(pivot/last.price-1),2))
    i=ix[0];x=b.iloc[i];stamp=b.index[i]
    row.update(at=stamp.strftime('%H:%M'),ref=round(x.price,2),rv=round(x.slotRV,2) if np.isfinite(x.slotRV) else None,
               rs=round(x.rank15,1) if np.isfinite(x.rank15) else None,opening=x.openRule)
    reasons=[]
    if stamp.hour==15 and stamp.minute==30:reasons.append('Closing review only')
    if i==0 or b.index[i-1]!=stamp-pd.Timedelta(minutes=15):reasons.append('No prior 15m confirmation')
    elif not (b.rank15.iloc[i-1]>=80 and x.rank15>=80):reasons.append('RS not sustained')
    if not (x.price>x.o and x.price>x.vwap and x.price>x.ema9>x.ema23 and x.rising):reasons.append('Trend or VWAP')
    if i and x.price<=b.dayHigh.iloc[i-1]:reasons.append('Below earlier high')
    if not np.isfinite(x.slotRV) or x.slotRV<1.5:reasons.append('Volume <1.5x or missing')
    if x.price>pivot*1.02:reasons.append('Over 2% extended')
    if reasons and x.openRule!='O=L':reasons.append('Open differs from low')
    row['passed']=not reasons and x.openRule=='O=L'
    tail=b.iloc[i+1:]
    lost=tail[(tail.price.round(2)<=pivot)|(tail.price<=tail.vwap)]
    if len(lost):reasons.append('Support lost '+lost.index[0].strftime('%H:%M'))
    elif last.price>pivot*1.02 and not reasons:reasons.append('Now extended')
    elif x.openRule=='O=L' and last.openRule!='O=L' and not reasons:reasons.append('Opening low broken')
    if reasons:return 'review',dict(row,why=' · '.join(reasons))
    if x.openRule!='O=L':return 'other',dict(row,why='Open differs from low · observation only')
    return 'confirmed',dict(row,why='First break · awaiting hold' if i==len(b)-1 else 'Held beyond first candle')

def scan(history,frames,t,total):
    day=t.normalize()
    out=dict(confirmed=[],other=[],watch=[],review=[],excluded={},asof=t.strftime('%Y-%m-%d %H:%M'),total=total)
    def pause(msg):
        return dict(out,pause=msg)
    if total<1:return pause('Universe unavailable')
    dates=Counter()
    for f in frames.values():
        a=f.index[f.index<day]
        if len(a):dates[a[-1].normalize()]+=1
    if not dates or dates.most_common(1)[0][1]<total*.8:return pause('Prior session coverage below 80%')
    prior=dates.most_common(1)[0][0]
    out['prior']=str(prior.date())
    pool={};bars={}
    expected=pd.date_range(day+pd.Timedelta('9h30min'),t,freq='15min')
    for s,f in history.items():
        if s not in frames:continue
        a=f.loc[(f.index<=prior)&(f.volume>0)]
        if len(a)<220 or a.index[-1]!=prior:continue
        b=frames[s].loc[day:t]
        if not b.index.equals(expected) or not b.valid.all() or not b.warm.all() or b.norm.isna().any():continue
        pool[s]=a
        bars[s]=b
    if not pool:return pause('No matching history and intraday bars')
    common=Counter(tuple(f.index[-21:]) for f in pool.values()).most_common(1)[0][0]
    daily={s:measures(f).iloc[-1] for s,f in pool.items() if tuple(f.index[-21:])==common}
    z=pd.DataFrame(daily).T
    z=z[z.ok.astype(bool)&z.high52.notna()].copy()
    out['covered']=len(z)
    if len(z)<total*.8:return pause('Matched coverage below 80%')
    z['rs']=100*z.ret.rank(pct=True)
    ranks=pd.DataFrame({s:bars[s].norm for s in z.index}).rank(axis=1,pct=True)*100
    out['eligible']={str(n):sum(len(pool[s])>=n for s in z.index) for n in WINDOWS}
    for s,r in z.iterrows():
        why=checks(r)
        if why:out['excluded'][s]=why;continue
        found=False
        for base in bases(pool[s]):
            if out['eligible'][str(base['window'])]<.8*total:continue
            found=True
            from types import SimpleNamespace
            group,row=evaluate(s,SimpleNamespace(rs=r.rs,**base),bars[s].assign(rank15=ranks[s]),day)
            out[group].append(row)
        if not found:out['excluded'][s]='No eligible tight base near resistance with dry volume' 
    for group in ('confirmed','other','review','watch'):out[group].sort(key=lambda a:-a['daily'])
    return out
