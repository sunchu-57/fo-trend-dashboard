"""Stock screens only. No ledger, fill prices, orders or messaging."""
import pandas as pd
import math
import intraday
from quality import rank

def levels(f,day):
    h=f.loc[f.index<day].tail(260)
    if len(h)<220 or (day-h.index[0]).days<350:return
    h=h.loc[h.index>=day-pd.Timedelta(days=364)]
    if len(h)<220 or h[['high','low','close']].isna().any().any():return
    # Most recent close clearing a 20-session boundary, held on subsequent closes.
    out={'year':float(h.high.max())}
    for sign,key,col in [(1,'Long',h.high),(-1,'Short',h.low)]:
        prior=(sign*col).rolling(20).max().shift()
        close=h.close*sign
        line=sign*col.iloc[-20:].max() if sign==1 else -col.iloc[-20:].min()
        for i in range(1,6):
            if close.iloc[-i:].min()>prior.iloc[-i]:
                line=prior.iloc[-i]
                break
        out[key]=round(float(sign*line),2)
    return out

def passes(side,p,op,level,year):
    return round(p*100)*5>=round(year*100)*4 and ((side=='Long' and p>level) or
                             (side=='Short' and p<level))

def scan(history,frames,prior,board,t,total,review=False):
    day=t.normalize()
    levels_by={s:v for s in prior if s in history and (v:=levels(history[s],day))}
    z=rank([f.loc[(f.index>=day)&(f.index<=t)] for f in frames.values()],total)
    groups={}
    for sym,g in z.groupby('symbol'):
        if sym in levels_by:
            bars=list(g.sort_index().itertuples())
            five={b['stamp']:b for b in intraday.read(frames[sym],str(day.date()))} if prior[sym].get('dGate') else {}
            groups[sym]=(bars,five)
    def snapshot(at,daily):
        counts=dict(trend=0,opening=0,near=0)
        output=dict(swing=[],long=[],short=[],coverage=0,asof=at.strftime('%Y-%m-%d %H:%M'),
                    beforeVolume=0,counts=counts,baseline=next((r['dDate'] for r in daily.values()),'Unavailable'),
                    dailyCoverage=len(daily))
        current={}
        for sym,(bars,five) in groups.items():
            prefix=[x for x in bars if x.Index<=at]
            if prefix and prefix[-1].Index==at:current[sym]=(prefix,five)
        output['coverage']=len(current)
        if len(current)<total*.8:return output
        for sym,(bars,five) in current.items():
            evaluate(sym,bars,five,daily,output,counts,at)
        for key in ('swing','long','short'):output[key].sort(key=lambda row:-row['volume'])
        return output

    def evaluate(s,bars,five,daily,output,counts,t):
        last=bars[-1]
        lv=levels_by[s]
        year=max(lv['year'],last.dayHigh)
        def item(r,x):
            side=r['dGate']
            return dict(symbol=s,day=str(day.date()),direction=side,trend=r['dState'],dailyDate=r['dDate'],
                dailyRS=r['dRS'],ema9=r['dEMA9'],opening=x.openRule,level=lv[side],
                high52=round(year,2),gap=round(100*(1-last.price/year),2),at=x.Index.strftime('%H:%M'),
                price=round(x.price,2),last=round(last.price,2),volume=round(x.rv,2),rs=round(x.rs,2))
        r=daily.get(s,{})
        side=r.get('dGate')
        if side:
            counts['trend']+=1
            if last.openRule==('O=L' if side=='Long' else 'O=H'):
                counts['opening']+=1
            if round(last.price*100)*5>=round(year*100)*4:counts['near']+=1
        if side and passes(side,last.price,last.openRule,lv[side],year):
            output['beforeVolume']+=1
            d=1 if side=='Long' else -1
            # After 15:15 only the two closing windows count. A later reversal
            # through the breakout level or VWAP cancels the watch.
            for i in range(len(bars)-1,max(0,len(bars)-5),-1):
                x,p=bars[i],bars[i-1]
                if t.hour==15 and t.minute>=15 and x.Index.strftime('%H:%M')<'15:15':break
                if not (x.ready and p.ready and x.Index-p.Index==pd.Timedelta(minutes=15)):continue
                if not (x.slotRV>=1.5 and math.isfinite(x.slotRV) and d*(x.price-x.o)>0 and
                    d*(x.price-(p.h if d==1 else p.l))>0 and abs(x.price-x.o)>=.5*(x.h-x.l) and
                    (x.price-x.l if d==1 else x.h-x.price)>=(x.h-x.l)*2/3 and
                    all(d*(a.price-a.vwap)>0 and d*(a.price-lv[side])>0 and d*(a.price-a.ema23)>0 for a in bars[i:]) and
                    d*(last.price-r['dEMA5'])>0):continue
                output['swing'].append(dict(item(r,x),volume=round(x.slotRV,2),direction='Swing / BTST' if d==1 else 'Bearish swing'))
                break
        r=prior[s]
        side=r.get('dGate')
        if not side or not passes(side,last.price,last.openRule,lv[side],year):return
        for i in range(2,len(bars)):
            x=bars[i]
            if x.Index not in five:continue
            hit=intraday.entry(x,bars[i-1],bars[i-2],five[x.Index])
            if not hit or hit['status']!=('BUY' if side=='Long' else 'SELL') or not passes(side,x.price,x.openRule,lv[side],max(lv['year'],x.dayHigh)):continue
            d=1 if side=='Long' else -1
            if d*(x.price-r['dEMA5'])<=0 or d*(x.price-x.vwap)<=0:continue
            if not all(d*(a.price-lv[side])>0 and d*(a.price-a.vwap)>0 for a in bars[i:]):continue
            output['long' if d==1 else 'short'].append(dict(item(r,x),direction=hit['status'],sl=hit['sl'],setup=hit['reason']))
            break

    result=snapshot(t,{r['symbol']:r for r in board['dailyRows']})
    if review:
        result['review']=[snapshot(when,prior) for when in sorted(z.index.unique()) if when<=t]
    return result
