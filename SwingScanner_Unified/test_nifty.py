import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import nifty,notify,signal_log

class NiftyTests(unittest.TestCase):
    def setUp(self):
        idx=pd.date_range('2026-12-24 09:15',periods=75,freq='5min',tz='Asia/Kolkata').append(
            pd.date_range('2026-12-28 09:15',periods=8,freq='5min',tz='Asia/Kolkata'))
        c=pd.Series([25000.+i*5 for i in range(len(idx))],index=idx)
        self.f=pd.DataFrame(dict(Open=c-1,High=c+1,Low=c-2,Close=c,Volume=100))
        self.t=idx[-1]
        self.etf=self.f/100
    def result(self):
        return nifty.assess(self.f,self.etf,self.t)[1]
    def test_both(self):
        self.assertEqual(self.result()['side'],'BUY')
        for f in (self.f,self.etf):
            k=51000 if f is self.f else 510
            f['Open'],f['Close']=k-f.Open,k-f.Close
            f['High'],f['Low']=k-f.Low,k-f.High
        self.assertEqual(self.result()['side'],'SELL')
    def test_cutoff(self):
        n=self.result()
        self.assertEqual(n['slow'],'09:45')
        self.assertEqual(n['at'],'09:50')
        self.f.iloc[-1]=0
        self.assertEqual(self.result(),n)
    def test_room(self):
        self.f.iloc[70,1]=self.f.iloc[-2].Close+2
        self.assertIn('resistance',self.result()['reason'])
        self.assertNotIn('side',self.result())
    def test_structure(self):
        self.f.iloc[-2,2]-=15
        self.assertNotIn('side',self.result())
    def test_no_break(self):
        self.f.iloc[-3,1]+=10
        self.assertNotIn('side',self.result())
    def test_volume(self):
        self.etf.iloc[-2,4]=0
        self.assertNotIn('side',self.result())
        self.etf=None
        self.assertNotIn('side',self.result())
    def test_wrong_side_vwap(self):
        self.etf.iloc[-2,:4]-=3
        self.assertIn('failed',self.result()['reason'])
    def test_missing(self):
        self.f=self.f.drop(self.f.index[-3])
        self.assertNotIn('side',nifty.read(lambda ticker:self.f,self.t)[1])
    def snapshot(self):
        return dict(day='2026-12-28',bar='09:45',fastTime='09:50',coverage=90,total=100,fastCoverage=90,niftyCall=self.result())
    @patch('notify.requests.post')
    def test_delivery(self,post):
        s=self.snapshot()
        post.return_value.status_code=200
        with tempfile.TemporaryDirectory() as d:
            for _ in range(2):notify.send('mock',s,lambda:self.t,Path(d),True)
            self.assertEqual(post.call_count,1)
            self.assertIn('NIFTY BUY · 09:50',post.call_args.kwargs['json']['content'])
        self.assertFalse(list(notify.messages(s,self.t+pd.Timedelta(minutes=5))))
        self.assertFalse(list(notify.messages(dict(s,reviewOnly=True),self.t)))
    def test_history(self):
        with tempfile.TemporaryDirectory() as d,patch.object(signal_log,'folder',Path(d)):
            s=self.snapshot()
            for _ in range(2):signal_log.record(s,self.t)
            rows=signal_log.update(s['day'])
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['price'],self.result()['price'])
            self.assertFalse(signal_log.update('2026-12-29'))
