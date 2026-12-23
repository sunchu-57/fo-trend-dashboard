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
        for t,ok in [('2026-12-17 08:44',False),('2026-12-17 08:45',True),('2026-12-17 08:59',True),('2026-12-17 09:00',True),('2026-12-17 15:30',True),('2026-12-19 10:00',False)]:
            self.assertEqual(schedule_watch.due(pd.Timestamp(t)),ok)
    def test_gates(self):
        self.strict()
        for change in [dict(coverage=79),dict(fastCoverage=79),dict(day='2026-12-16'),dict(fastTime="11:10"),dict(bar='11:00')]:
            self.assertFalse(list(notify.messages({**self.s,**change},self.now)))
    def test_replay(self):
        self.s['dayEvents'][0]['source']='Replay'
        self.assertEqual(len(list(notify.messages(self.s,self.now))),0)
    def candidates(self):
        self.s['rows']=[dict(day=self.s['day'],symbol=str(i),bar='11:15',strength='Strong',
            dGate='Long',dEMA5=1,confirmed=True,check='11:15',openRule='O=L',rs=95-i,rv=2,distance=1,price=2,base=1) for i in range(8)]
    def strict(self):
        self.s['lists']=dict(coverage=80,asof=self.s['day']+' 11:15',long=[
            dict(symbol=str(i),direction='BUY',price=100,sl=99,day=self.s['day'],at='11:15',volume=2,rs=96-i) for i in range(6)])
    def test_limit(self):
        self.candidates()
        self.assertFalse(list(notify.messages(self.s,self.now)))
        self.strict()
        self.assertEqual([k for k,m in notify.messages(self.s,self.now)],['INTRADAY BUY/'+str(i) for i in range(3)])
        self.s['lists']['long']=[]
        self.assertFalse(list(notify.messages(self.s,self.now)))
    def test_sell(self):
        self.strict()
        l=self.s['lists']
        l['short']=[dict(l.pop('long')[0],direction='SELL',rs=10,sl=102)]
        self.assertEqual(list(notify.messages(self.s,self.now))[0][0],'INTRADAY SELL/0')
        l['short'][0]['at']='11:00'
        self.assertFalse(list(notify.messages(self.s,self.now)))
    def test_nifty(self):
        for bias in ['Bullish','Bearish']:
            self.s['nifty']=f'25,123.00  •  5m {bias}  •  15m {bias}'
            key='NIFTY/'+bias
            self.assertEqual(list(notify.messages(self.s,self.now))[0][0],key)
            self.assertFalse(list(notify.messages(self.s,self.now,[key])))
        self.s['nifty']='25,123.00  •  5m Mixed  •  15m Bearish'
        self.assertFalse(list(notify.messages(self.s,self.now)))
    def test_hold_only(self):
        row=dict(opening='O=L',symbol='A&B',last=101,at='11:00',ref=100.5,pivot=100,rv=2,rs=95,why='Held beyond first candle')
        self.s['vcp']=dict(session=self.s['day'],ready=True,candle='11:15',covered=80,confirmed=[row,row])
        result=list(notify.messages(self.s,self.now))
        self.assertEqual(len(result),1)
        self.assertIn('A%26B',result[0][1])
        self.assertFalse(list(notify.messages(self.s,self.now,[result[0][0]])))
        row['opening']='Neither'
        self.assertEqual(len(list(notify.messages(self.s,self.now))),1)
        for change in [dict(at='10:45'),dict(why='First break · awaiting hold')]:
            self.s['vcp']['confirmed']=[dict(row,**change)]
            self.assertFalse(list(notify.messages(self.s,self.now)))
    def test_btst(self):
        self.candidates()
        t='15:00'
        now=pd.Timestamp(self.s['day']+' '+t,tz='Asia/Kolkata')
        self.s.update(bar=t,fastTime=t,events=[dict(day=self.s['day'],symbol='1',changed=t,status='BUY',price=2,sl=1)])
        for row in self.s['rows']:row['bar']=t
        self.assertFalse(list(notify.messages(self.s,now)))
        self.s['lists']=dict(coverage=80,asof=self.s['day']+' '+t,swing=[dict(symbol='1',opening='Neither',direction='Swing / BTST')])
        self.assertEqual(list(notify.messages(self.s,now))[0][0],'BTST BUY/1')
    @patch('notify.requests.post')
    def test_dedupe(self,post):
        self.strict()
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

class Intraday15(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace as Bar
        t=pd.Timestamp('2026-12-17 10:00',tz='Asia/Kolkata')
        self.m=Bar(Index=t-pd.Timedelta(minutes=30),h=104,l=98)
        self.p=Bar(Index=t-pd.Timedelta(minutes=15),h=103,l=101,fast15=100,dayHigh=104,dayLow=98,ready=True,rs=80,rv=1.0)
        self.x=Bar(Index=t,ready=True,o=102,price=105,openRule='O=L',rs=90,rv=1.5)
    def hit(self):
        import intraday
        return intraday.entry(self.x,self.p,self.m,dict(end='10:00',atr=1,rv=1))
    def test_opening_cutoff(self):
        import intraday
        for side in ('BUY','SELL'):
            if side=='SELL':
                self.p.fast15=104
                self.x.price=97
                self.x.rs=self.p.rs=20
            for clock in ('10:30','10:45','14:45'):
                self.x.Index=pd.Timestamp('2026-12-17 '+clock,tz='Asia/Kolkata')
                self.p.Index=self.x.Index-pd.Timedelta(minutes=15)
                self.m.Index=self.p.Index-pd.Timedelta(minutes=15)
                self.x.openRule='Neither'
                hit=intraday.entry(self.x,self.p,self.m,dict(end=clock,atr=1,rv=1))
                if clock=='10:30':self.assertIsNone(hit)
                else:
                    self.assertEqual(hit['status'],side)
                    self.assertEqual(hit['opening'],'Neither')
    def test_inside(self):
        self.assertEqual(self.hit()['status'],'BUY')
        self.p.fast15=101
        self.assertIsNone(self.hit())
    def test_short(self):
        self.p.fast15=104
        self.x.price=97
        self.x.rs=self.p.rs=20
        self.x.openRule='O=H'
        self.assertEqual(self.hit()['status'],'SELL')
        self.x.price=98
        self.assertIsNone(self.hit())
    def test_day_high(self):
        self.x.price=103.5
        self.assertIsNone(self.hit())
        self.x.price=104
        self.assertIsNone(self.hit())
    def test_colour(self):
        self.x.o=106
        self.assertIsNone(self.hit())
    def test_no_contraction(self):
        self.m.h=100
        self.assertIsNone(self.hit())
    def test_open(self):
        self.x.openRule='Near low'
        self.assertIsNone(self.hit())
    def test_missing(self):
        self.m=None
        self.assertIsNone(self.hit())
    def test_coverage(self):
        self.x.ready=False
        self.assertIsNone(self.hit())
    def test_sustained_rank(self):
        self.p.rs=79.99
        self.assertIsNone(self.hit())
        self.p.rs,self.x.rs=95,79
        self.assertIsNone(self.hit())
    def test_short_rank(self):
        self.p.fast15=104
        self.x.price=97
        self.x.openRule='O=H'
        self.x.rs,self.p.rs=10,20.01
        self.assertIsNone(self.hit())
        self.x.rs,self.p.rs=21,10
        self.assertIsNone(self.hit())
    def test_setup_volume(self):
        self.p.rv=.99
        self.x.rv=5
        self.assertIsNone(self.hit())
    def test_breakout_volume(self):
        self.x.rv=1.49
        self.assertIsNone(self.hit())
    def test_missing_metric(self):
        self.p.rs=float('nan')
        self.assertIsNone(self.hit())

class DailySwing(unittest.TestCase):
    def setUp(self):
        import dailytrend
        self.module=dailytrend
        dates=pd.bdate_range('2026-08-01',periods=80,tz='Asia/Kolkata')
        c=pd.Series([100+i*.3 for i in range(80)],index=dates)
        self.frame=pd.DataFrame(dict(open=c,high=c+1,low=c-1,close=c,volume=1000))
    def test_trend(self):
        r=self.module.assess(self.frame)
        self.assertEqual((r['dSide'],r['dHold'],r['dState']),('Long',5,'Continuing'))
    def test_pullback(self):
        self.frame.iloc[-1,3]-=.9
        self.assertEqual(self.module.assess(self.frame)['dState'],'Pullback')
    def test_deterioration(self):
        self.frame.iloc[-2:,3]-=2
        self.assertEqual(self.module.assess(self.frame)['dState'],'Trend break')
    def test_extension(self):
        self.frame.iloc[-1,3]+=10
        self.assertEqual(self.module.assess(self.frame)['dState'],'Extended')
    def test_exclude_future(self):
        stamp=self.frame.index[-2]
        r=self.module.screen_daily({'X':self.frame},stamp,1)
        self.frame.iloc[-1,3]+=20
        self.assertEqual(r,self.module.screen_daily({'X':self.frame},stamp,1))
    def test_stale(self):
        self.assertFalse(self.module.screen_daily({'X':self.frame.iloc[:-1]},self.frame.index[-1],1))
    def test_low_coverage(self):
        self.assertFalse(self.module.screen_daily({'X':self.frame},self.frame.index[-1],2)['X']['dGate'])

class StockLists(unittest.TestCase):
    def test_direction(self):
        from stocklists import passes
        self.assertTrue(passes('Long',95,'O=L',94,100))
        self.assertTrue(passes('Long',95,'Near low',94,100))
        self.assertFalse(passes('Long',95,'O=L',95,100))
        self.assertTrue(passes('Short',93,'O=H',94,100))
        self.assertTrue(passes('Short',89,'O=H',94,100))
    def test_prior_level(self):
        from stocklists import levels
        ix=pd.bdate_range('2025-12-18','2026-12-17',tz='Asia/Kolkata')
        h=pd.DataFrame(dict(high=101.,low=99.,close=100.),index=ix)
        h.iloc[-1,0]=200
        self.assertEqual(levels(h,ix[-1])['Long'],101.)
        self.assertEqual(levels(h,ix[-1])['year'],101.)
        self.assertIsNone(levels(h.tail(90),ix[-1]))
    def test_breakout_held(self):
        from stocklists import levels
        ix=pd.bdate_range('2025-12-18','2026-12-17',tz='Asia/Kolkata')
        h=pd.DataFrame(dict(high=101.,low=99.,close=100.),index=ix)
        h.iloc[-3:-1]=[105.,102.,103.]
        self.assertEqual(levels(h,ix[-1])['Long'],101.)
        h.iloc[-2]=[103.,99.,100.]
        self.assertEqual(levels(h,ix[-1])['Long'],105.)
    def test_twenty_percent_inclusive(self):
        from stocklists import passes
        for side,opening,level in [('Long','O=L',75),('Short','O=H',95)]:
            self.assertTrue(passes(side,80,opening,level,100))
            self.assertFalse(passes(side,79.99,opening,level,100))
            self.assertTrue(passes(side,85,opening,level,100))

class SessionReview(unittest.TestCase):
    def test_prior_and_close_separate(self):
        import stocklists
        at=pd.Timestamp('2026-12-18 15:30',tz='Asia/Kolkata')
        z=pd.DataFrame(dict(symbol=['TEST']*2,openRule=['O=L','Neither'],price=[99,98],dayHigh=[101,102]),index=[at-pd.Timedelta(minutes=15),at])
        prior={'TEST':dict(dGate='Long',dDate='2026-12-17')}
        board=dict(dailyRows=[dict(symbol='TEST',dGate='',dDate='2026-12-18')])
        with patch.object(stocklists,'rank',return_value=z),patch.object(stocklists,'levels',return_value={'Long':103,'year':102}),patch.object(stocklists.intraday,'read',return_value=[]):
            v=stocklists.scan({'TEST':z},{'TEST':z},prior,board,at,1,review=True)
            self.assertEqual([a['counts']['opening'] for a in v['review']],[1,0])
            self.assertEqual(v['counts']['trend'],0)
            self.assertEqual(v['review'][0]['baseline'],'2026-12-17')
            self.assertEqual(v['baseline'],'2026-12-18')
            self.assertFalse(v['swing'])

class Failover(unittest.TestCase):
    def setUp(self):
        import standby,time
        self.link=standby.Link()
        self.link.role='laptop'
        self.now=pd.Timestamp('2026-12-18 11:16',tz='Asia/Kolkata')
        self.local=dict(day='2026-12-18',fastTime='11:15',bar='11:15',coverage=10,total=10,fastCoverage=10,lists=dict(coverage=8),rows=[{}]*10)
        self.primary=dict(self.local,source='desktop')
        self.link.peer=self.primary,time.monotonic()

    def test_disconnect_and_recover(self):
        import time
        self.assertIs(self.link.select(self.local,self.now)[0],self.primary)
        self.link.peer=self.primary,time.monotonic()-41
        self.assertIs(self.link.select(self.local,self.now)[0],self.local)
        self.link.peer=self.primary,time.monotonic()
        self.assertIs(self.link.select(self.local,self.now)[0],self.primary)

    def test_reject_old_and_incomplete(self):
        for change in [dict(day='2026-12-17'),dict(fastTime='11:10',bar='11:00'),dict(fastTime='11:20'),dict(lists={'coverage':7}),dict(coverage=7),dict(bar='11:00')]:
            self.link.peer=dict(self.primary,**change),self.link.peer[1]
            self.assertIs(self.link.select(self.local,self.now)[0],self.local)

    def test_review(self):
        self.assertIn('Review only',self.link.select({},self.now+pd.Timedelta(hours=1))[1])
        self.assertIs(self.link.select(self.local,self.now+pd.Timedelta(days=1))[0],self.local)

    def test_private_data(self):
        import standby
        data=standby.public(dict(self.local,webhook='X',settings='X',dayEvents=[dict(symbol='ABC',paperNet=2,fill=9)]))
        self.assertEqual(data['dayEvents'],[dict(symbol='ABC')])
        self.assertNotIn('settings',data)
        self.assertNotIn('webhook',data)

    def test_encrypted_transport(self):
        import standby,socket,threading
        from cryptography.fernet import Fernet,InvalidToken
        box=Fernet(Fernet.generate_key())
        with socket.socket() as server:
            server.bind(('127.0.0.1',0))
            server.listen()
            def respond():
                conn,_=server.accept()
                with conn:
                    try:standby.serve(conn,box,lambda:self.primary)
                    except InvalidToken:pass
            self.primary['updated']='2026-12-18 11:15:30'
            for key in (box,Fernet(Fernet.generate_key())):
                th=threading.Thread(target=respond,daemon=True)
                th.start()
                if key is box:self.assertEqual(standby.pull(server.getsockname(),key)['source'],'desktop')
                else:
                    with self.assertRaises((EOFError,OSError)):standby.pull(server.getsockname(),key)
                th.join(6)
                self.assertFalse(th.is_alive())
            th=threading.Thread(target=respond,daemon=True)
            th.start()
            self.assertIs(standby.pull(server.getsockname(),box,self.primary),self.primary)
            th.join(6)

class SavedSessions(unittest.TestCase):
    def setUp(self):
        self.now=pd.Timestamp('2026-12-20 15:22',tz='Asia/Kolkata')
        self.fri=dict(day='2026-12-18',bar='15:30',rows=[dict(day='2026-12-18',bar='15:30')],total=1,coverage=1,dayEvents=[dict(position='Tracking')])

    def test_recover_archive(self):
        import session_view,json
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'last.json').write_text('{')
            (p/'2026-12-18.json').write_text(json.dumps(self.fri))
            (p/'2026-12-19.json').write_text('{}')
            self.assertEqual(session_view.restore(p,self.now),self.fri)
    def test_review_isolation(self):
        import session_view
        shown=dict(self.fri)
        session_view.label(shown,self.now)
        self.assertEqual(shown['prices'],{})
        self.assertEqual(shown['dayEvents'][0]['position'],'Review')
        self.assertEqual(self.fri['dayEvents'][0]['position'],'Tracking')
        self.assertFalse(list(notify.messages(self.fri,self.now)))
    def test_monday(self):
        import session_view
        now=self.now+pd.Timedelta(days=1)
        monday=dict(self.fri,day='2026-12-21',bar='09:30',rows=[dict(day='2026-12-21',bar='09:30')])
        self.assertIs(session_view.choose({'day':monday['day']},self.fri,now),self.fri)
        self.assertIs(session_view.choose(monday,self.fri,now),monday)
        self.assertFalse(session_view.valid(monday,self.now))
    def test_peer_weekend(self):
        import standby,time
        link=standby.Link()
        link.role='laptop'
        link.peer=self.fri,time.monotonic()
        self.assertIs(link.select({},self.now)[0],self.fri)

class RetryCoverage(unittest.TestCase):
    def test_complete_only(self):
        import feed
        now=pd.Timestamp('2026-12-22 10:05',tz='Asia/Kolkata')
        idx=pd.date_range(now.normalize()+pd.Timedelta('9h30min'),periods=3,freq='15min')
        b=pd.DataFrame(dict(valid=True,warm=True,norm=1.),index=idx)
        b.attrs['last5']={'stamp':now.isoformat()}
        old=b.iloc[:-1]
        results={'A':old,'B':b}
        errors={'C':'Missing'}
        with patch.object(feed,'fetch',return_value=None) as fetch,patch.object(feed,'features',side_effect=lambda s,*args:b if s=='A' else old):
            feed.recover(dict(A='A.NS',B='B.NS',C='C.NS'),results,errors,now)
            self.assertEqual(fetch.call_count,2)
            self.assertIs(results['A'],b)
            self.assertNotIn('C',results)
            self.assertIn('C',errors)

class TrendDelivery(unittest.TestCase):
    @patch('notify.requests.post')
    def test_restart_and_reversal(self,post):
        post.return_value.status_code=200
        with tempfile.TemporaryDirectory() as d:
            for t,bias in [('10:00','Bullish'),('10:15','Bullish'),('10:30','Mixed'),('10:45','Bearish'),('11:00','Bullish')]:
                now=pd.Timestamp('2026-12-22 '+t,tz='Asia/Kolkata')
                s=dict(day='2026-12-22',total=100,coverage=100,fastCoverage=100,bar=t,fastTime=t,nifty=f'25,000  •  5m {bias}  •  15m {bias}')
                notify.send('mock',s,lambda:now,Path(d))
            self.assertEqual(post.call_count,3)

from types import SimpleNamespace
import pandas as pd
from vcp import bases,evaluate,scan
import unittest
class SwingBases(unittest.TestCase):
 def setUp(self):
  self.d=pd.Timestamp('2026-12-21',tz='Asia/Kolkata')
  self.b=pd.DataFrame(dict(price=[99,101,101.4],o=[98,99,101],ema9=98,ema23=97,rising=True,dayHigh=[99.9,101.1,101.6],openRule='O=L',vwap=99,slotRV=2.,rank15=90.),index=pd.date_range(self.d+pd.Timedelta('9h30min'),periods=3,freq='15min'))
  self.base=SimpleNamespace(window=20,pattern='VCP proxy',pivot=100,floor=97,rs=90,a=9,b=6,c=3,dry=.60)
 def result(self):return evaluate('TEST',self.base,self.b,self.d)
 def test_hold(self):
  self.assertEqual(self.result()[0],'confirmed')
  self.assertEqual(self.result()[1]['at'],'09:45')
  self.b=self.b.iloc[:2];self.assertIn('awaiting',self.result()[1]['why'])
 def test_lost(self):
  self.b.loc[self.b.index[-1],'price']=99
  self.assertIn('Support lost 10:00',self.result()[1]['why'])
 def test_other(self):
  for opening in ['Neither','O=H','Near low']:
   self.b['openRule']=opening
   self.assertEqual(self.result()[0],'confirmed')
   self.assertEqual(self.result()[1]['opening'],opening)
  self.b['openRule']=['O=L','O=L','Neither']
  self.assertEqual(self.result()[0],'confirmed')
 def test_weak_first(self):
  self.b.loc[self.b.index[1],'slotRV']=1.
  self.assertEqual(self.result()[0],'review')
 def test_gap(self):
  self.b.loc[self.b.index[0],'price']=101
  self.assertEqual(self.result()[0],'review')
 def test_pause(self):self.assertIn('pause',scan({}, {},self.d,218))
 def test_month(self):
  f=pd.DataFrame(dict(high=[100]*21,low=[90]*11+[94]*6+[97]*4,close=99,volume=[100]*17+[60]*4))
  self.assertEqual(next(x for x in bases(f) if x['window']==20)['pattern'],'VCP proxy')
 def test_close_review(self):
  self.b=self.b.iloc[:2].copy();self.b.index=pd.date_range(self.d+pd.Timedelta('15h15min'),periods=2,freq='15min')
  self.assertEqual(self.result()[0],'review')

class MorningSwing(unittest.TestCase):
    def test_session_low(self):
        import speed
        start=pd.Timestamp('2026-12-22 09:15',tz='Asia/Kolkata')
        t=int(start.timestamp())
        q=dict(open=[100,101,102],low=[100,100.5,99])
        data=dict(timestamp=[t,t+60,t+120],indicators=dict(quote=[q]))
        at=lambda n:start+pd.Timedelta(minutes=n)
        self.assertIsNone(speed.opening_low(data,at(0)))
        self.assertEqual(speed.opening_low(data,at(1)),100)
        self.assertEqual(speed.opening_low(data,at(2)),100)
        self.assertEqual(speed.opening_low(data,at(3)),0)
        q['low'][2]=None
        self.assertIsNone(speed.opening_low(data,at(3)))
        data['timestamp'].pop(1)
        self.assertIsNone(speed.opening_low(data,at(2)))
    def test_morning(self):
        import speed
        plan=dict(session='2026-12-22',plan=[dict(symbol='A',window=20,daily=90,pivot=110)])
        t=pd.Timestamp('2026-12-22 10:30',tz='Asia/Kolkata')
        with patch.object(speed,'morning_prices',{'A':(t,100,101),'B':(t,80,81)}):
            self.assertEqual(len(speed.morning(plan,t)['rows']),1)
            self.assertIsNone(speed.morning(plan,t+pd.Timedelta(minutes=1)))
            self.assertIsNone(speed.morning(plan,t-pd.Timedelta(minutes=76)))
            self.assertEqual(speed.morning(plan,t-pd.Timedelta(minutes=75))['rows'],[])
            speed.morning_prices['A']=(t-pd.Timedelta(minutes=2),100,101)
            self.assertFalse(speed.morning(plan,t)['rows'])
            speed.morning_prices['A']=(t,0,101)
            self.assertFalse(speed.morning(plan,t)['rows'])

class OpeningMomentum(unittest.TestCase):
    def setUp(self):
        import opening
        self.o=opening
        self.t=pd.Timestamp('2026-12-22 09:16',tz='Asia/Kolkata')
        self.a=dict(meta=dict(symbol='M&M.NS'),timestamp=[int(self.t.timestamp())-60-86400*i for i in (6,5,1,0)],
                    indicators=dict(quote=[dict(open=[100]*4,high=[102]*4,low=[100]*4,close=[101.8]*4,volume=[100,100,100,200])]))
        self.q=self.a['indicators']['quote'][0]
        for k,v in dict(history={},observed={},symbols={'M&M'}).items():
            obj=patch.object(opening,k,v);obj.start();self.addCleanup(obj.stop)
    def result(self):
        return self.o.evaluate('M&M',self.a,self.t,self.o.baseline(self.a,self.t))
    def test_one_minute_feed(self):
        import speed
        with patch('speed.requests.get') as get,patch.dict(speed.prices,{}),patch.dict(speed.morning_prices,{}):
            get.return_value.json.return_value={'chart':{'result':[self.a]}}
            speed.monitor_quote('M&M','M&M.NS',self.t)
            self.assertIn('range=5d',get.call_args.args[0])
            self.assertFalse(self.o.snapshot(self.t)['rows'])
            r=self.o.snapshot(self.t+pd.Timedelta(seconds=15))['rows'][0]
            self.assertEqual((r['side'],r['price'],r['volume']),('BUY',101.8,2))
            self.assertFalse(self.o.snapshot(self.t+pd.Timedelta(seconds=75))['rows'])
            self.assertFalse(self.o.snapshot(self.t+pd.Timedelta(minutes=75))['active'])
    def test_sell(self):
        self.q['open'][-1]=102;self.q['close'][-1]=100
        self.assertEqual(self.result()['side'],'SELL')
    def test_volume(self):
        self.q['volume'][-1]=149
        self.assertEqual(self.result(),{})
        self.q['volume'][0]=None
        self.assertIsNone(self.result())
    def test_break_low_and_gap(self):
        self.t+=pd.Timedelta(minutes=1)
        self.assertIsNone(self.result())
        self.a['timestamp'].append(int(self.t.timestamp())-60)
        for k,x in dict(open=101,high=104,low=99,close=103,volume=300).items():self.q[k].append(x)
        self.assertEqual(self.o.evaluate('M&M',self.a,self.t,[[100,200]]*3),{})
        self.q['low'][-1]=100
        self.assertEqual(self.o.evaluate('M&M',self.a,self.t,[[100,200]]*3)['side'],'BUY')
    def test_alert_limits(self):
        s=dict(at='09:16',total=10,checked=7,rows=[dict(symbol=i,volume=2) for i in range(5)])
        sent=dict(minutes=[],symbols=[0])
        self.assertFalse(self.o.picks(s,sent))
        s['checked']=8
        self.assertEqual([r['symbol'] for r in self.o.picks(s,sent)],[1,2])
        sent['minutes'].append('09:16')
        self.assertFalse(self.o.picks(s,sent))
    def test_missing_volume_is_watch_only(self):
        self.q['volume'][-1]=0
        self.o.observe('M&M',self.a,self.t)
        snap=self.o.snapshot(self.t+pd.Timedelta(seconds=15))
        self.assertEqual(snap['rows'][0]['side'],'Watch')
        self.assertEqual(snap['missing'],1)
        self.assertEqual(snap['checked'],0)
        snap['checked']=1
        self.assertFalse(self.o.picks(snap,dict(minutes=[],symbols=[])))
    def test_reversal_and_volume(self):
        self.q['volume'][-1]=140
        self.assertEqual(self.o.assess('x',self.a,self.t,[[100]]*3)['side'],'Watch')
        self.q['low'][-1]=99
        self.assertEqual(self.o.assess('x',self.a,self.t,[[100]]*3),{})
    def test_upstox_candles(self):
        import openfeed
        rows=[['2026-12-22T09:16:00+05:30',103,105,102,104,240],['2026-12-22T09:15:00+05:30',100,104,100,103,210]]
        data=openfeed.series(rows)
        with self.assertRaises(ValueError):openfeed.series(rows*2)
        r=self.o.assess('x',data,self.t+pd.Timedelta(minutes=1),[[100,200]]*3)
        self.assertEqual(r['side'],'BUY')
        self.assertEqual(r['reason'],'Held 2 minutes · Extended')
        self.assertEqual(r['volume'],2.25)
    def test_request_budget(self):
        from openfeed import Limit
        lim=Limit()
        self.assertEqual(sum(lim.allow(0) for _ in range(100)),25)
        self.assertTrue(lim.allow(2))

class DesktopDiscord(unittest.TestCase):
    @patch('notify.requests.post')
    def test_nifty_swings_and_intraday(self,post):
        case=Automation()
        case.setUp()
        case.strict()
        s=case.s
        post.return_value.status_code=200
        with tempfile.TemporaryDirectory() as d:
            def send():return notify.send('mock',s,lambda:case.now,Path(d),focused=True)
            self.assertTrue(list(notify.messages(s,case.now)))
            s['lists']['short']=[dict(s['lists']['long'][1],direction='SELL',rs=8,sl=102)]
            s['lists']['long']=s['lists']['long'][:1]
            s['nifty']='25,000  •  5m Bullish  •  15m Bullish'
            s['vcp']=dict(session=s['day'],ready=True,candle='11:15',covered=80,
                confirmed=[dict(symbol='ABC',last=101,at='11:00',ref=100.5,pivot=100,rv=2,rs=95,why='Held beyond first candle')])
            send();send()
            self.assertEqual(post.call_count,1)
            msg=post.call_args.kwargs['json']['content']
            self.assertIn('SWING BUY · ABC',msg)
            self.assertIn('NIFTY BULLISH',msg)
            self.assertIn('INTRADAY BUY · 0',msg)
            self.assertIn('INTRADAY SELL · 1',msg)
    @patch('notify.requests.post')
    def test_separate_btst_silent(self,post):
        now=pd.Timestamp('2026-12-22 15:01',tz='Asia/Kolkata')
        row=dict(symbol='ABC',day='2026-12-22',bar='15:00',rs=80,rv=2)
        s=dict(day=row['day'],total=100,coverage=100,fastCoverage=100,bar='15:00',fastTime='15:00',
            rows=[row],events=[dict(row,changed='15:00',status='BUY',price=101,sl=99)],
            lists=dict(asof='2026-12-22 15:00',coverage=100,swing=[dict(row,direction='Swing / BTST')]))
        self.assertTrue(list(notify.messages(s,now)))
        with tempfile.TemporaryDirectory() as d:notify.send('mock',s,lambda:now,Path(d),focused=True)
        post.assert_not_called()

class SenderSelection(unittest.TestCase):
    def test_local_selection_and_cloud_precedence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.assertTrue(notify.local_sender(root))
            (root/'paired.flag').touch()
            (root/'laptop.flag').touch()
            self.assertFalse(notify.local_sender(root))
            (root/'local-discord.flag').touch()
            self.assertTrue(notify.local_sender(root))
            self.assertTrue((root/'laptop.flag').exists() and (root/'paired.flag').exists())
            (root/'cloud-alerts.flag').touch()
            self.assertFalse(notify.local_sender(root))

class IntradayDiscord(unittest.TestCase):
    @patch('notify.requests.post')
    def test_fresh_only_and_repeat_suppression(self,post):
        post.return_value.status_code=200
        case=Automation()
        case.setUp()
        case.strict()
        s=case.s
        s['nifty']='25,000  •  5m Mixed  •  15m Mixed'
        for side,t in [('BUY','10:00'),('SELL','14:45')]:
            with self.subTest(side=side),tempfile.TemporaryDirectory() as d:
                post.reset_mock()
                row=dict(symbol='XYZ',direction=side,day=s['day'],price=100,rs=93 if side=='BUY' else 7,
                         volume=2,sl=99 if side=='BUY' else 101,at='09:45')
                s.update(bar=t,fastTime=t,lists={'coverage':80,'asof':s['day']+' '+t,
                         'long' if side=='BUY' else 'short':[row]})
                now=pd.Timestamp(s['day']+' '+t,tz='Asia/Kolkata')
                def send():notify.send('mock',s,lambda:now,Path(d),focused=True)
                send()
                post.assert_not_called()
                row['at']=t
                send();send()
                post.assert_called_once()
                msg=post.call_args.kwargs['json']['content']
                self.assertIn('INTRADAY '+side+' · XYZ ₹100.00',msg)
                self.assertIn(t+' IST',msg)
                self.assertIn('SL ₹',msg)
                self.assertNotIn('NIFTY',msg)
