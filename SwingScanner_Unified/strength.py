"""Descriptive trend states from completed 15-minute bars only."""
from confirmation import evidence
def describe(g):
    points=[]
    prev=None
    for x in g.itertuples():
        above=x.price>=x.vwap and x.price>=x.ema23
        if prev is None:
            label,why='Opening','First completed candle'
        elif not above:
            test='VWAP and EMA23' if x.price<min(x.vwap,x.ema23) else ('VWAP' if x.price<x.vwap else 'EMA23')
            if x.price<min(x.vwap,x.ema23) and prev.price<min(prev.vwap,prev.ema23):
                label,why='Support lost','Two closes below VWAP and EMA23'
            else:
                label,why='Weakening','Below '+test
        elif prev.price<max(prev.vwap,prev.ema23):
            label,why='Reclaimed','Back above VWAP and EMA23'
        elif x.price<prev.price or x.price<x.ema9:
            label,why='Pullback','Above VWAP and EMA23, momentum eased'
        elif (len(points)>=3 and x.rising and x.price>x.ema9>x.ema23 and x.rs>=80
              and x.hold>=83 and x.clv>=70 and x.price>prev.price and x.ready):
            label,why='Strong','Rising, top 20% RS, VWAP held 10/12 or better'
        else:
            label,why='Holding','Above VWAP and EMA23, strength unconfirmed'
        points.append(dict(**evidence(x),time=x.Index.strftime('%H:%M'),strength=label,why=why,
                           price=round(x.price,2),vwap=round(x.vwap,2),ema23=round(x.ema23,2),rs=round(x.rs,1)))
        prev=x
    return points

def attach(row,g):
    points=describe(g)
    latest=points[-1]
    row.update(evidence(g.iloc[-1]))
    row.update(strength=latest['strength'],why=latest['why'],ema23=latest['ema23'],
               opening=float(g.o.iloc[0]),at1015=next((p['price'] for p in points if p['time']=='10:15'),None),
               history=points)
