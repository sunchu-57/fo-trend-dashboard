import unittest
import pandas as pd
import market, session_view, scalp, nifty

class Release(unittest.TestCase):
    def setUp(self):
        self.now=pd.Timestamp('2026-12-29 09:30:15',tz='Asia/Kolkata')
        self.s=dict(day='2026-12-29',bar='09:30',fastTime='09:30',coverage=1,total=1,fastCoverage=1,
                    rows=[dict(day='2026-12-29',bar='09:30')])

    def test_rollover(self):
        s=self.s
        self.assertIs(session_view.visible(s,self.now),s)
        yesterday=dict(s,day='2026-12-28',rows=[dict(day='2026-12-28',bar='09:30')])
        self.assertTrue(session_view.valid(yesterday,self.now))
        self.assertFalse(session_view.visible(yesterday,self.now)['rows'])
        self.assertFalse(session_view.visible(s,self.now+pd.Timedelta('5min'))['rows'])
        self.assertFalse(session_view.visible(dict(s,fastCoverage=0),self.now)['rows'])
        self.assertFalse(session_view.visible(dict(s,fastTime='09:35'),self.now)['rows'])
        self.assertFalse(session_view.visible(dict(s,fastTime='09:45'),self.now+pd.Timedelta('15min'))['rows'])

    def test_one_minute(self):
        start=self.now.floor('min')
        data=dict(timestamp=[int(start.timestamp())+i for i in (-60,0)],
                  indicators=dict(quote=[dict(open=[2,2],high=[3,3],low=[1,1],close=[2,2],volume=[20,20])]))
        candles=market.candles(data,'1m',self.now)
        self.assertEqual([c[0] for c in candles],['2026-12-29 09:30'])

    def test_replay(self):
        idx=pd.date_range('2026-12-28 09:15',periods=75,freq='5min',tz='Asia/Kolkata').append(
            pd.date_range('2026-12-29 09:15',periods=4,freq='5min',tz='Asia/Kolkata'))
        c=pd.Series([100+i*.03 if i<75 else 102+i-75 for i in range(len(idx))],index=idx,dtype=float)
        f=pd.DataFrame(dict(Open=c-.8,High=c+.1,Low=c-.9,Close=c,Volume=100),index=idx)
        f.loc[idx[-2],'Volume']=200
        f.loc[idx[-4:-2],'Low']-=18
        t=idx[-1]
        self.assertEqual(scalp.decide(f,f,t)['side'],'BUY')
        f.loc[idx[-4],'Volume']=0
        self.assertNotIn('side',nifty.assess(f,f,t)[1])
        self.assertEqual(scalp.replay(f,f,t)['missing'],1)
        self.assertEqual(scalp.replay(f,f,t,True)['filled'],0)
        before=scalp.decide(f,f,t,True)
        f.loc[t,'Volume']=9999
        self.assertEqual(scalp.decide(f,f,t,True),before)
        res=scalp.replay(f,f,t+scalp.STEP,True)
        self.assertEqual(res['filled'],1)
        self.assertAlmostEqual(res['gross'],.8)
        f.loc[idx[-1],'Low']=95
        self.assertEqual(scalp.replay(f,f,t+scalp.STEP,True)['false'],1)
        f.loc[idx[-2],'Volume']=50
        self.assertIsNone(scalp.decide(f,f,t,True))

    def test_sell_stop(self):
        row=dict(side='SELL',stop=102,price=100)
        candle=pd.Series(dict(Open=100,High=102,Low=96,Close=97))
        self.assertEqual(scalp.settle(row,candle,self.now)['pnl'],-2)
        candle.Open=103
        self.assertNotIn('pnl',scalp.settle(row,candle,self.now))
