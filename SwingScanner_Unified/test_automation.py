import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import notify,schedule_watch

class Automation(unittest.TestCase):
    def setUp(self):
        self.now=pd.Timestamp('2026-12-17 11:21',tz='Asia/Kolkata')
        self.s=dict(day='2026-12-17',coverage=80,total=100,fastCoverage=80,bar='11:15',fastTime='11:20',
                    dayEvents=[dict(symbol='FIXTURE',day='2026-12-17',changed='11:20',status='BUY',price=1,source='Observed')])
    def test_window(self):
        for t,ok in [('2026-12-17 08:59',False),('2026-12-17 09:00',True),('2026-12-17 15:30',True),('2026-12-19 10:00',False)]:
            self.assertEqual(schedule_watch.due(pd.Timestamp(t)),ok)
    def test_gates(self):
        for change in [dict(coverage=79),dict(fastCoverage=79),dict(day='2026-12-16'),dict(fastTime='11:15'),dict(bar='11:00')]:
            self.assertFalse(list(notify.messages({**self.s,**change},self.now)))
    def test_replay(self):
        self.s['dayEvents'][0]['source']='Replay'
        self.assertEqual(len(list(notify.messages(self.s,self.now))),1)
    @patch('notify.requests.post')
    def test_dedupe(self,post):
        with tempfile.TemporaryDirectory() as d:
            post.return_value.status_code=429
            for code in (429,200,200):
                post.return_value.status_code=code
                notify.send('mock',self.s,lambda:self.now,Path(d))
            self.assertEqual(post.call_count,2)
            self.assertIn('11:20 IST',post.call_args.kwargs['json']['content'])
            self.assertEqual(post.call_args.kwargs['json']['allowed_mentions']['parse'],[])
