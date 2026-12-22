"""Read-only Dhan market data. No order endpoints."""
import csv,json,time,os,html,math
from datetime import datetime,date,timedelta,timezone
from pathlib import Path
import requests
from paper import DIR,write
TZ=timezone(timedelta(hours=5,minutes=30))
BOOK=DIR/'Calls.json'
PAGE=DIR/'Calls.html'
def clock(): return datetime.now(TZ)
def reasons(r):
    h=r['history']
    fail=[]
    if r.get('dGate')!='Long':fail.append('Daily: '+r.get('dWhy','unavailable'))
    elif r['price']<=r['dEMA5']:fail.append('Below daily EMA5')
    if not r['check']:
        if r.get('start'):
            end=(datetime.strptime(r['start'],'%H:%M')+timedelta(hours=1)).strftime('%H:%M')
            fail.append('1h check at '+end if r.get('bar','')<end else '1h check failed')
        else:fail.append('No 15m watch')
    if r.get('bias5','Bullish')!='Bullish':fail.append('5m EMA')
    if r.get('bias15','Bullish')!='Bullish':fail.append('15m EMA')
    if r.get('openRule')!='O=L':fail.append('Open must equal session low')
    if r.get('rv5',1)<1:fail.append('5m vol <1×')
    if r['rv']<1.5:fail.append('15m vol <1.5×')
    if not r.get('confirmed',False) and not fail:fail.append('Below support')
    if r['rs']<80:fail.append('RS <80')
    if r['hold']<83:fail.append('VWAP hold')
    if r['distance']>1.5:fail.append('Extended')
    if r.get('base') is not None and r['price']<=r['base']:fail.append('Below watch')
    if len(h)<2 or h[-1]['strength']!='Strong' or h[-2]['strength'] not in ('Holding','Strong','Pullback','Reclaimed') or h[-1]['price']<=h[-2]['price']:fail.append('15m trend unconfirmed')
    return fail
def qualified(r):
    return not reasons(r)
def mark():pass
