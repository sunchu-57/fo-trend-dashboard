import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import notify,schedule_watch

class Automation(unittest.TestCase):
    def setUp(self):
        self.now=pd.Timestamp('2026-12-17 11:16',tz='Asia/Kolkata')
        self.s=dict(day='2026-12-17',coverage=80,total=100,fastCoverage=80,bar='11:15',fastTime='11:15',
                    dayEvents=[dict(symbol='FIXTURE',day='2026-12-17',changed='11:15',status='BUY',price=1,source='Observed')])
    def test_window(self):
        for t,ok in [('2026-12-17 08:59',False),('2026-12-17 09:00',True),('2026-12-17 15:30',True),('2026-12-19 10:00',False)]:
            self.assertEqual(schedule_watch.due(pd.Timestamp(t)),ok)
    def test_gates(self):
        for change in [dict(coverage=79),dict(fastCoverage=79),dict(day='2026-12-16'),dict(fastTime="11:10"),dict(bar='11:00')]:
            self.assertFalse(list(notify.messages({**self.s,**change},self.now)))
    def test_replay(self):
        self.s['dayEvents'][0]['source']='Replay'
        self.assertEqual(len(list(notify.messages(self.s,self.now))),0)
    def candidates(self):
        self.s['rows']=[dict(day=self.s['day'],symbol=str(i),bar='11:15',strength='Strong',
            confirmed=True,check='11:15',openRule='O=L',rs=95-i,rv=2,distance=1,price=2,base=1) for i in range(8)]
    def test_limit(self):
        self.candidates()
        self.assertEqual([k for k,m in notify.messages(self.s,self.now)],['Strong 15m watch/'+str(i) for i in range(3)])
        for row in self.s['rows']:row['strength']='Pullback'
        self.assertFalse(list(notify.messages(self.s,self.now)))
    def test_btst(self):
        self.candidates()
        for t,side in [('15:00','BUY'),('15:15','SELL')]:
            now=pd.Timestamp(self.s['day']+' '+t,tz='Asia/Kolkata')
            self.s.update(bar=t,fastTime=t,events=[dict(day=self.s['day'],symbol='1',changed=t,status=side,price=2)])
            for row in self.s['rows']:row['bar']=t
            self.assertEqual(len(list(notify.messages(self.s,now))),int(side=='BUY'))
            if side=='SELL':self.assertEqual(len(list(notify.messages(self.s,now,['BTST BUY/1']))),1)
    @patch('notify.requests.post')
    def test_dedupe(self,post):
        self.candidates()
        with tempfile.TemporaryDirectory() as d:
            post.return_value.status_code=429
            for code in (429,200,200):
                post.return_value.status_code=code
                notify.send('mock',self.s,lambda:self.now,Path(d))
            self.assertEqual(post.call_count,2)
            self.assertIn('11:15 IST',post.call_args.kwargs['json']['content'])
            self.assertEqual(post.call_args.kwargs['json']['allowed_mentions']['parse'],[])

class SwingWatch(unittest.TestCase):
    def test_recovery_without_open_low_is_watch_only(self):
        from quality import continuation
        times=pd.date_range('2026-12-17 14:00',periods=7,freq='15min',tz='Asia/Kolkata')
        frame=pd.DataFrame(dict(ready=True,rs=94,gain=2,clv=90,rising=True,price=[100,101,102,104,103,90,89],
                ema9=101,ema23=99,vwap=98,hold=100,hour=3,sessionRV=1.7,support=99,
                openRule='Neither',distance=0.8),index=times)
        before=continuation(frame.iloc[:5],times[4])
        self.assertEqual(before['swingNote'],'Pullback')
        self.assertNotIn('buy',before)
        self.assertEqual(before,continuation(frame,times[-1]))
        frame.loc[times[2],'price']=97
        self.assertEqual(continuation(frame,times[-1]),{})
    def test_missing_slot(self):
        from quality import continuation
        self.assertEqual(continuation(pd.DataFrame(index=pd.date_range('2026-12-17',periods=3)),
                                      pd.Timestamp('2026-12-17 15:00')), {})

class Startup(unittest.TestCase):
    @patch('single.time.sleep')
    @patch('single.local')
    @patch('single.Server')
    def test_release_wait(self,server,local,sleep):
        import single,errno
        server.side_effect=[OSError(errno.EADDRINUSE,'busy'),'ready']
        local.return_value.__enter__.return_value.get.side_effect=single.requests.ConnectionError()
        self.assertEqual(single.bind_dashboard(None,False,True),'ready')
        sleep.assert_called_once()
    @patch('single.local')
    @patch('single.Server')
    def test_leave_other_service(self,server,local):
        import single,errno
        server.side_effect=OSError(errno.EADDRINUSE,'busy')
        s=local.return_value.__enter__.return_value
        s.get.return_value.text='different service'
        with self.assertRaises(RuntimeError):single.bind_dashboard(None,False,True)
        s.post.assert_not_called()

class LateCandle(unittest.TestCase):
    def setUp(self):
        self.t=pd.Timestamp('2026-12-17 15:15',tz='Asia/Kolkata')
        self.g=pd.DataFrame(dict(h=[102,105],l=100,o=101,price=104,ready=True,
            shape=.8,clv=90,vwap=101,ema23=100,rising=True,slotRV=2,slotBase=100,
            rs=88,vol=200,openRule='O=L'),index=[self.t-pd.Timedelta(minutes=15),self.t])
    def check(self):
        from quality import late_bar
        return late_bar(self.g,self.t,15,'late')['latePass']
    def test_time(self):
        from quality import late_bar
        self.assertTrue(self.check())
        self.assertEqual(late_bar(self.g,self.t,30,'final'),{})
    def test_red(self):
        self.g['o']=105
        self.assertFalse(self.check())
    def test_volume(self):
        for v in [float('nan'),1.49]:
            self.g['slotRV']=v
            self.assertFalse(self.check())
    def test_high(self):
        self.g['h']=105
        self.assertFalse(self.check())
