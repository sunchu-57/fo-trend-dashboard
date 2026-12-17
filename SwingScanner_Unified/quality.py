from strength import attach
from confirmation import enrich
"""Price leadership using only completed candles. All time labels are IST ends."""
import pandas as pd
import numpy as np
from retest import recovery
ZONE='Asia/Kolkata'

def features(symbol,raw,now):
    f=raw[['Open','High','Low','Close','Volume']].copy()
    f.index=f.index.tz_convert(ZONE)
    f=f[(f.index.minute%5==0)&(f.index.second==0)]
    f=f.sort_index().between_time('09:15','15:25')
    f=f[~f.index.duplicated(keep='last')]
    f.index+=pd.Timedelta(minutes=5)
    f=f.loc[f.index<=now].dropna()
    if f.empty: raise ValueError('No completed candles')
    d=f.index.normalize()
    slot=(f.index.hour*60+f.index.minute-555)//5
    v=f.Volume
    bad=(slot!=f.groupby(d).cumcount()+1)|((v<=0)&(slot!=1))|(f.Low<=0)
    vw=(((f.High+f.Low+f.Close)/3*v).groupby(d).cumsum()/v.groupby(d).cumsum().replace(0,np.nan))
    g=f.groupby(f.index.ceil('15min'))
    b=g.agg(o=('Open','first'),h=('High','max'),l=('Low','min'),price=('Close','last'),vol=('Volume','sum'),n=('Low','count'))
    b=b[b.n==3].copy()
    c=b.price
    day=b.index.normalize()
    b['symbol']=symbol
    b['valid']=~bad.groupby(d).cummax().reindex(b.index)
    b['vwap']=vw.reindex(b.index)
    b['hold']=100*(f.Close>=vw).rolling(12).mean().reindex(b.index)
    b['ema9']=c.ewm(span=9,adjust=False).mean()
    b['ema23']=c.ewm(span=23,adjust=False).mean()
    b['rising']=b.ema23>b.ema23.shift(2)
    b['rv']=b.vol/b.vol.shift().rolling(20).mean().replace(0,np.nan)
    # Compare like-for-like session volume. Exclude prior sessions with missing bars.
    cum=b.vol.groupby(day).cumsum().where(b.valid)
    typical=cum.groupby(b.index.strftime('%H:%M')).shift(1)
    typical=typical.groupby(b.index.strftime('%H:%M')).rolling(4,min_periods=3).median().droplevel(0).reindex(b.index)
    b['sessionRV']=cum/typical.replace(0,np.nan)
    slots=b.index.strftime("%H:%M")
    volumes=b.vol.where(b.valid & (b.vol>0))
    hist=volumes.groupby(slots).shift(1)
    b["slotBase"]=hist.groupby(slots).rolling(4,min_periods=3).median().droplevel(0).reindex(b.index)
    b["slotRV"]=volumes/b.slotBase
    enrich(b,f)
    b['level']=b.h.shift().rolling(4).max()
    b['floor']=b.l.shift().rolling(4).min()
    hi=b.h.groupby(day).cummax()
    lo=b.l.groupby(day).cummin()
    op=b.o.groupby(day).transform('first')
    b['gain']=100*(c/op-1)
    b['clv']=100*(c-lo)/(hi-lo).replace(0,np.nan)
    b['hour']=100*(c/c.shift(4)-1)
    tr=pd.concat([b.h-b.l,(b.h-c.shift()).abs(),(b.l-c.shift()).abs()],axis=1).max(axis=1)
    b['atr']=tr.shift().rolling(14).mean().replace(0,np.nan)
    b['norm']=(c-op)/b.atr
    b['distance']=(c-b.ema9)/b.atr
    b['shape']=(c-b.l)/(b.h-b.l).replace(0,np.nan)
    b['support']=b[['vwap','ema23']].max(axis=1)
    # Reconstruct the original runner check using only the prefix available.
    # Legacy VWAP uses 15-minute typical prices. The new screen also checks 5m VWAP.
    e5=c.ewm(span=5,adjust=False).mean()
    e20=c.ewm(span=20,adjust=False).mean()
    vw15=((b.h+b.l+c)/3*b.vol).groupby(day).cumsum()/b.vol.groupby(day).cumsum().replace(0,np.nan)
    draw=(hi-b.l).groupby(day).cummax()
    def avg(x):
        return x.groupby(day).cumsum()/(b.groupby(day).cumcount()+1)
    b['original']=(b.groupby(day).cumcount()>=5)&(b.gain>=.4)&(b.clv>=65)&(c>=e5)&(c>=e20)&(c>=vw15)&(draw<=np.maximum(avg(tr.rolling(14,min_periods=1).mean())*2.2,(hi-lo)*.55))&(avg(c>=vw15)>=.6)&(avg(c>=e20)>=.6)
    b['warm']=b.groupby(day).cumcount()<=np.arange(len(b))-30
    import intraday
    from speed import last5
    b=b.replace([np.inf,-np.inf],np.nan)
    b.attrs['intraday']=intraday.candles(f,vw,bad.groupby(d).cummax())
    b.attrs['session5']=[(t.strftime('%H:%M'),o,h,l,p) for t,o,h,l,p in f.loc[(d==d[-1])&~bad.groupby(d).cummax(),['Open','High','Low','Close']].itertuples(name=None)]
    earlier=f.loc[d<d[-1]]
    if not earlier.empty:
        prior=earlier.loc[earlier.index.normalize()==earlier.index[-1].normalize()]
        b.attrs['prior']=[('',*row) for row in prior[['Open','High','Low','Close']].itertuples(index=False,name=None)]
    b.attrs['last5']=last5(f,vw,bad.groupby(d).cummax())
    return b

def rank(frames,universe):
    z=pd.concat(frames).sort_index()
    z=z[z.valid&z.warm&z.norm.notna()&z.rv.notna()].copy()
    gr=z.groupby(level=0)
    z['breadth']=100*(z.gain>0).groupby(level=0).transform('mean')
    z['coverage']=gr.price.transform('size')
    z['rs']=100*gr.norm.rank(pct=True)
    z['rsHour']=100*gr.hour.rank(pct=True)
    z['ready']=z.coverage>=max(2,universe*.8)
    z['trend']=(z.gain>0)&(z.price>z.vwap)&(z.price>z.ema9)&(z.ema9>z.ema23)
    z['breakout']=z.trend&(z.price>z.level)&(z.rv>=1.5)&(z['shape']>=.7)
    z['quality']=z.ready&z.trend&z.rising&(z.rs>=80)&(z.rsHour>=70)&(z.hold>=100*10/12-1e-6)&(z.clv>=75)&(z.distance<=2)
    z['leader']=z.quality&z.breakout
    return z

def blockers(x,base=None,passed=False,volume=True):
    rules=[(x.openRule=='O=L','Open must equal session low'),(x.bias5=='Bullish','5m EMA trend unconfirmed'),(x.bias15=='Bullish','15m EMA trend unconfirmed'),(x.rv5>=1,'5m volume below average'),(x.ready,'Low coverage'),(passed,'No confirmed hour'),
           (base is not None and x.price>base,'Not above watch price'),
           (x.price>x.vwap,'Below VWAP'),(x.price>x.ema23,'Below EMA23'),
           (x.rs>=80,'RS below 80'),(x.hold>=83,'VWAP hold below 10/12'),
           (x.clv>=65,'Below upper 35%'),(x.distance<=1.5,'Extended above EMA9')]
    if volume:rules.append((x.rv>=1.5,'Volume below 1.5×'))
    return [reason for passed,reason in rules if not passed]

def continuation(g,at):
    # Observe leaders separately. Never change the strict signal or paper ledger.
    stamp=min(at,at.replace(hour=15,minute=0,second=0,microsecond=0))
    h=g.loc[:stamp].tail(5)
    if len(h)!=5 or h.index[-1]!=stamp or stamp.strftime('%H:%M')<'11:15' or stamp.value-h.index[0].value!=3600_000_000_000:
        return {}
    x=h.iloc[-1]
    if not (h.ready.all() and x.rs>=85 and x.gain>=1 and x.clv>=75 and
            x.rising and x.price>x.ema9>x.ema23 and x.price>x.vwap and
            x.hold>=83 and x.hour>0 and x.sessionRV>=1.2 and
            (h.price.iloc[1:]>h.support.iloc[1:]).all()):
        return {}
    return dict(swingAt=stamp.strftime('%H:%M'),swingPrice=round(float(x.price),2),
                swingRS=round(float(x.rs),2),sessionVolume=round(float(x.sessionRV),2),
                swingHour=round(float(x.hour),2),swingOpen=x.openRule,
                swingSupport=round(float(x.support),2),swingGain=round(float(x.gain),2),
                swingNote='Extended' if x.distance>1.5 else 'Pullback' if x.price<h.price.iloc[-2] else 'Rising')

def late_bar(g,at,minute,prefix):
    stamp=at.replace(hour=15,minute=minute,second=0,microsecond=0)
    prev=stamp-pd.Timedelta(minutes=15)
    if at<stamp:return {}
    if stamp not in g.index or prev not in g.index:
        return {prefix+'Why':'Missing candles',prefix+'Pass':False}
    x=g.loc[stamp]
    high=g.loc[prev,'h']
    rules=[(x.ready and g.loc[prev,'ready'],'Low coverage'),
           (x.price>x.o,'Not green'),(x.price>high,'No breakout'),
           (x.h>x.l and x.price-x.o>=(x.h-x.l)*.5,'Small body'),
           (x['shape']>=2/3,'Weak finish'),(x.clv>=75,'Below top quarter'),
           (x.price>x.vwap,'Below VWAP'),(x.price>x.ema23 and x.rising,'EMA23 weak'),
           (x.slotRV>=1.5,'Low volume' if pd.notna(x.slotRV) else 'Insufficient history')]
    failed=[msg for ok,msg in rules if not ok]
    data=dict(Pass=not failed,Why=', '.join(failed) or 'Passed',Vol=x.slotRV,
              Shares=x.vol,Base=x.slotBase,Price=x.price,Open=x.o,High=x.h,Low=x.l,
              PrevHigh=high,RS=x.rs,VWAP=x.vwap,EMA23=x.ema23,Opening=x.openRule)
    return {prefix+k:(v if isinstance(v,(str,bool)) else round(float(v),3) if pd.notna(v) else None)
            for k,v in data.items()}

def screen(frames,total):
    z=rank(frames,total)
    if z.empty:raise ValueError('No valid candles')
    t=z.index.max()
    live=z.loc[[t]]
    if len(live)<total*.8:raise ValueError('Coverage below 80%')
    rows,events=[],[]
    for sym,g in z.groupby('symbol'):
        if g.index.max()!=t:continue
        g=g.sort_index()
        now=g.iloc[-1]
        watch=g.between_time('10:15','14:15')
        if not watch.empty:
            # Separate broader watch list from stricter 15:00 paper signals.
            watch=watch[(watch.openRule=='O=L')&watch.ready&(watch.price>watch.vwap)&(watch.price>watch.ema9)&
                        (watch.gain>0)&watch.rising&(watch.rs>=80)&(watch.hold>=83)&
                        (watch.clv>=75)&(watch.distance<=2)]
        rec=recovery(g)
        row=dict(symbol=sym,day=str(t.date()),bar=t.strftime('%H:%M'),start='',base=None,
                 setup='Monitor',status='Monitor',changed='',buy='',entry=None,sl=None,pnl=None,
                 check='',hour=None,move=None,price=now.price,rs=now.rs,hold=now.hold,
                 clv=now.clv,rv=now.rv,distance=now.distance,vwap=now.vwap,rsHour=now.rsHour,
                 gain=now.gain,reason='Awaiting the 15:00 decision')
        if not watch.empty:
            ts=watch.index[0]
            base=watch.iloc[0]
            row.update(start=ts.strftime('%H:%M'),base=base.price,move=100*(now.price/base.price-1),
                       setup='Breakout' if base.leader else 'VWAP hold',status='Watching')
            ht=ts+pd.Timedelta('60min')
            if ht in g.index:
                h=g.loc[ht]
                row['hour']=100*(h.price/base.price-1)
                if h.price>base.price and h.price>h.vwap and h.rs>=80 and h.hold>=83 and h.clv>=70:
                    row.update(check=ht.strftime('%H:%M'),checkPrice=h.price,status='Held')
                else:row.update(status='Weak')
        if rec and g.loc[rec[1],'openRule']=='O=L':
            _,when,_=rec
            row.update(reclaim=when.strftime('%H:%M'),reclaimed=g.loc[when,'price'],setup='Recovery')
            if row['status']=='Monitor':row['status']='Watching'
        dt=t.normalize()+pd.Timedelta('15h')
        if dt in g.index:
            x=g.loc[dt]
            reasons=blockers(x,row['base'],bool(row['check'] and row['check']<='15:00'))
            row.update(rs15=x.rs,hold15=x.hold,rv15=x.rv,clv15=x.clv,dist15=x.distance,
                       legacy='Yes' if x.original else 'No')
            if reasons:
                row.update(status='Shortlist' if reasons==['Volume below 1.5×'] else 'Filtered',reason=' • '.join(reasons))
            else:
                stop=max(x.vwap,x.ema23)
                row.update(buy='15:00',entry=x.price,sl=stop,pnl=100*(now.price/x.price-1),
                           reason='Passed 15:00 screen • '+x.openRule+' • bullish 5m/15m • volume '+format(x.rv5,'.2f')+'× / '+format(x.rv,'.2f')+'×',status='BUY',changed='15:00')
                def event(bar,side,why):
                    events.append(dict(day=row['day'],symbol=sym,opening=bar.openRule,status=side,changed=bar.name.strftime('%H:%M'),
                                       price=bar.price,sl=stop,reason=why))
                event(x,'BUY',row['reason'])
                for time,y in g.loc[g.index>dt].iterrows():
                    reason=('Stop touched' if y.l<=stop else 'VWAP lost' if y.price<y.vwap else
                            'EMA23 lost' if y.price<y.ema23 else 'Lost BUY reference' if y.price<x.price else '')
                    if reason:
                        row.update(status='SELL',changed=time.strftime('%H:%M'),exitRef=y.price,reason=reason)
                        event(y,'SELL',reason)
                        break
                    if time.strftime('%H:%M')=='15:30':
                        row.update(status='Held close',reason='Above entry and support at close')
        row.update(continuation(g,t))
        row.update(late_bar(g,t,15,'late'))
        row.update(late_bar(g,t,30,'final'))
        attach(row,g)
        rows.append(row)
    leaders=sorted((r for r in rows if r.get('swingAt')),
                   key=lambda r:(-r['swingRS'],-r['sessionVolume'],r['symbol']))
    for i,r in enumerate(leaders[:5],1):
        r['swingRank']=i
    return t,rows,events,live
