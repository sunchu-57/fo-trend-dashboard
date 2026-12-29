import unittest
import pandas as pd
import hold_test as h

class TestHold(unittest.TestCase):
    def setUp(self):
        self.t=pd.Timestamp('2026-12-29 11:00',tz='Asia/Kolkata')
        self.row=dict(day='2026-12-29',at='11:00',side='BUY',stop=98)
        self.f=pd.DataFrame(dict(Open=[99,99],High=[100,103],Low=[98,98],Close=[99,102]),index=[self.t-10*h.M,self.t-5*h.M])
        self.m=pd.DataFrame(dict(Open=[101,101,102,103,104,105,106,107],High=110,Low=101,Close=range(101,109)),index=pd.date_range(self.t-2*h.M,periods=8,freq=h.M))
    def result(self):
        return h.compare(self.row,self.f,self.m,self.t+6*h.M)
    def test_no_lookahead(self):
        a=self.result()
        self.assertTrue(a['early'] and a['accepted'])
        self.assertEqual(a['delayed']['entry'],103)
        self.m.iloc[-1,2]=97
        b=self.result()
        self.assertTrue(b['early'] and b['accepted'])
        self.assertEqual(b['delayed']['exit'],98)
        self.assertTrue(b['immediate']['held'])
        self.m.iloc[2,2]=99
        self.assertTrue(self.result()['early'])
        self.assertIsNone(self.result()['delayed'])
    def test_missing(self):
        self.assertIsNone(h.compare(self.row,self.f,self.m,self.t+5*h.M))
        self.m=self.m.drop(self.t)
        self.assertIsNone(self.result())
    def test_short(self):
        self.row.update(side='SELL',stop=102)
        for f in [self.m,self.f]:
            f['Open'],f['Close']=200-f.Open,200-f.Close
            f['High'],f['Low']=200-f.Low,200-f.High
        self.assertTrue(self.result()['delayed']['bp']>0)
        self.assertTrue(self.result()['early'])
