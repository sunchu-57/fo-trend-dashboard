"""Time-aligned evidence available at each 15-minute close."""
import pandas as pd
import numpy as np

def enrich(b,f):
    day=b.index.normalize()
    op=b.o.groupby(day).transform('first').round(2)
    lo=b.l.groupby(day).cummin().round(2)
    hi=b.h.groupby(day).cummax().round(2)
    b['dayLow'],b['dayHigh']=lo,hi
    b['openRule']=np.select([hi==lo,op==lo,op==hi,(op-lo)/op<=.0005,(hi-op)/op<=.0005],
                            ['Flat','O=L','O=H','Near low','Near high'],default='Neither')
    b['rv5']= (f.Volume/f.Volume.shift().rolling(20).mean().replace(0,np.nan)).reindex(b.index)
    for suffix,c in [('5',f.Close),('15',b.price)]:
        a=c.ewm(span=5,adjust=False).mean()
        d=c.ewm(span=9,adjust=False).mean()
        b['fast'+suffix]=a
        b['slow'+suffix]=d
        b['side'+suffix]=pd.Series(np.select([c>np.maximum(a,d),c<np.minimum(a,d)],['Above both','Below both'],default='In zone'),index=c.index)
        b['bias'+suffix]=pd.Series(np.select([(c>a)&(a>d)&(d>d.shift()),(c<a)&(a<d)&(d<d.shift())],['Bullish','Bearish'],default='Mixed'),index=c.index)
    b['aligned']=(b.bias5=='Bullish')&(b.bias15=='Bullish')&(b.openRule=='O=L')
    b['confirmed']=b.aligned&(b.rv5>=1.0)&(b.rv>=1.5)

def evidence(x):
    def num(v):return round(float(v),2) if np.isfinite(v) else None
    out={k:num(getattr(x,k)) for k in ('fast5','slow5','fast15','slow15','rv5','dayHigh','dayLow')}
    out.update(rv15now=num(x.rv),openRule=x.openRule,side5=x.side5,side15=x.side15,bias5=x.bias5,bias15=x.bias15,
               confirmed=bool(x.confirmed),test='Passed' if x.confirmed else 'Low volume' if x.aligned else 'Blocked')
    return out
