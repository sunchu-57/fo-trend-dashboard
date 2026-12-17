"""Watch recoveries without promoting them to automatic entries."""
def recovery(g):
    setups=g.between_time('10:15','14:15')
    setups=setups[setups.breakout & setups.ready & setups.rising & (setups.rs>=70)
                  & (setups.rsHour>=70) & (setups.hold>=83) & (setups.clv>=75)
                  & (setups.distance<=2)]
    matches=[]
    for start,b in setups.iterrows():
        follow=g.loc[start:].iloc[1:5]
        dipped=False
        for t,x in follow.iterrows():
            if (t-start).total_seconds()>3600 or t.strftime('%H:%M')>'14:15':break
            if x.price<=max(x.vwap,x.ema23):break
            if x.price<b.level and x.vol<b.vol:dipped=True
            if (dipped and x.price>=b.price and x.ready and x.trend and x.rsHour>=70
                and x.rs>=70 and x.clv>=75 and x.hold>=83 and x.distance<=2):
                matches.append((start,t,b))
                break
    return min(matches,key=lambda z:z[1]) if matches else None
