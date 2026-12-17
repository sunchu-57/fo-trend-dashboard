"""Shadow analysis. Rows are (IST end HH:MM, open, high, low, close)."""
from math import isfinite
def checks(prior,bars,d):
    p=bars[-1][4];o=bars[0][1]
    if min(p,o)<=0 or len(bars)<2:raise ValueError('Missing opening data')
    move=100*d*(p/o-1)
    valid=round(o,2)==round((min(x[3] for x in bars) if d==1 else max(x[2] for x in bars)),2)
    room=None
    if len(prior)==75 and all(all(isfinite(v) and v>0 for v in r[1:5]) for r in prior):
        h=[d*b[2 if d==1 else 3] for b in prior]
        levels=[max(h)]+[v for i,v in enumerate(h) if 2<=i<len(h)-2 and v>max(h[i-2:i]+h[i+1:i+3])]
        room=min([100*(v-d*p)/p for v in levels if v>d*p],default=float('inf'))
    return dict(openOK=valid,move=round(move,4),rangeOK=.3-1e-9<=move<=6+1e-9,
                momentum=d*(p-bars[-2][4])>0,room='Unknown' if room is None else 'Clear' if room==float('inf') else round(room,4),
                roomOK=room is not None and room>=.5-1e-9)
def trail(later,d):
    # Reset at entry. A confirmed breach can only fill at the next bar open.
    if not later:return None
    i,j=(2,3) if d==1 else (3,2)
    extreme=d*later[0][i];level=d*later[0][j]
    for k,b in enumerate(later[1:],1):
        if d*b[4]<level:
            return b[0],round(later[k+1][1],2) if k+1<len(later) else None
        if d*b[i]>extreme:
            extreme=d*b[i];level=max(level,min(d*b[j],d*later[k-1][j]))
def pnl(d,q,entry,out):
    return round(round(d*q*(out-entry),2)-round(.0005*q*(entry+out),2),2)

def record(snapshot,frames,simulated,indexbars):
    import json,io,csv,html,paper
    path=paper.DIR/'UDS.json'
    store=json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    day=snapshot['day']
    rows=list(simulated)
    for b in paper.trades(json.loads(paper.BOOK.read_text(encoding='utf8')) if paper.BOOK.exists() else {}):
        rows.append(dict(strategy='BTST',origin='15m',stock=b['Stock'],side='BUY',signal=b['Session']+' 15:00',
                   reference=b['Reference'],entry=b['Entry'],qty=b['Qty'],state=b['State'],net=b['Net'],exitTime=b['AsOf']))
    for r in rows:
        m,s,t=r['strategy'],r['stock'],r['signal']
        key='/'.join([t,m,s]);d=1 if r['side']=='BUY' else -1
        bars=frames[s].attrs.get('session5',[]) if s in frames and t[:10]==day and str(frames[s].index[-1].date())==day else []
        if key not in store:
            if t[:10]!=day:continue
            at=[b for b in bars if b[0]<=t[-5:]]
            if len(at)<2 or at[-1][0]!=t[-5:] or at[0][0]!='09:20':continue
            chk=checks(frames[s].attrs.get('prior',[]),at,d)
            reasons=[msg for k,msg in [('openOK','Opening extreme broken'),('rangeOK','Outside 0.3–6%'),('momentum','Momentum failed'),('roomOK','Prior bars missing' if chk['room']=='Unknown' else 'Room below 0.5%')] if not chk[k]]
            store[key]=dict(time=t,book=m,stock=s,side=r['side'],reference=r['reference'],origin=r['origin'],
                   btstMomentum=bool(chk['openOK'] and chk['momentum']),review=' · '.join(reasons) or 'Pass',move=chk['move'],room=chk['room'],trail='',trailFill='',trailNet='')
        a=store[key]
        if 'decision' not in a or (a['decision']=='Index unavailable' and t[:10]==day):
            from datetime import datetime,timedelta
            hm=t[-5:]
            prev=(datetime.fromisoformat(t)-timedelta(minutes=15)).strftime('%H:%M')
            op,now,before=[indexbars.get(f) for f in ('open',hm,prev)]
            a.update(indexMove='',index15='')
            if not op or not now or (m=='Intraday' and not before):
                a['decision']='Index unavailable'
            else:
                a.update(indexMove=round((now/op-1)*100,3),index15=round((now/before-1)*100,3) if before else '')
                if m=='BTST':
                    a['decision']='BTST comparison' if a.get('btstMomentum') and now>op else 'BTST filtered'
                elif a['review']!='Pass':a['decision']=a['review']
                elif d*(now-op)<=0:a['decision']='Nifty vs open'
                elif m=='Intraday' and d*(now-before)<=0:a['decision']='Nifty last 15m'
                else:a['decision']='Qualified'

        a.update(state=r['state'],entry=r['entry'],qty=r['qty'],baseNet=r['net'] if r['state']=='Closed' else '',
                 filteredNet=r['net'] if r['state']=='Closed' and a['review']=='Pass' else '')
        if r['entry'] and r['qty'] and bars:
            hit=trail([b for b in bars if b[0]>t[-5:]],d)
            if hit and (r['state']!='Closed' or day+' '+hit[0]<r['exitTime']):
                a.update(trail=day+' '+hit[0],trailFill=hit[1] or '',trailNet=pnl(d,r['qty'],r['entry'],hit[1]) if hit[1] else '')
    counts={}
    for a in sorted(store.values(),key=lambda x:(x['time'],x['stock'])):
        d=a['time'][:10]
        verdict=a['decision']
        if verdict=='Qualified':
            if not a.get('qty'):verdict='Awaiting fill' if a['state']=='Pending entry' else 'No paper fill'
            elif a['book']=='Intraday':
                counts[d]=counts.get(d,0)+1
                if counts[d]>4:verdict='Daily limit'
                elif a['side']=='SELL':verdict='Short comparison'
                else:verdict='Long comparison'
            else:verdict='Swing comparison'
        a['result']=verdict
        a['trialNet']=a['baseNet'] if verdict in ('Swing comparison','Long comparison','Short comparison','BTST comparison') else ''
    paper.write(path,json.dumps(store,allow_nan=False))
    buf=io.StringIO()
    page="""<!doctype html><meta charset=utf-8><style>body{background:#0b1723;color:#dae8f3;font:15px system-ui;padding:16px}a,h2{color:#66e7cc}table{border-collapse:collapse;white-space:nowrap}td,th{padding:10px;border-bottom:1px solid #28405a;text-align:left}th{background:#183146}b{color:#ffc867}</style>
    <a href="/">← Scanner</a>　<a href="/UDS.csv" download>Export CSV</a><h2>SwingScanner • entry review</h2>
    <p>The original scanner and paper results are controls. The new comparison starts from those fills. Pass requires the opening extreme, 0.3–6% move, directional 5m close and 0.5% room. Clear means no prior level ahead. Unknown blocks entry. Shorts mirror longs. Times IST and prices in ₹.</p>
    <p>Intraday requires Nifty direction from open and over 15 minutes. First four qualifying filled references across both sides count, with no backfill. Swing requires Nifty above open. BTST tests opening equality, positive 5m momentum and Nifty above open without room or range requirements. BTST is diagnostic only. Its average loss grew in testing. Original signals and simulated fills remain separate. Filtered net keeps only passing closed fills. Trail shows an earlier structural break with next bar fill when available, independent of the entry filter. Blank means no result. No capital reassignment.</p>"""
    page+='<b>Snapshot '+html.escape(snapshot['updated'])+' IST • '+str(snapshot['coverage'])+'/'+str(snapshot['total'])+'</b>'
    if store:
        fields='time book stock side reference result entry state trialNet baseNet indexMove index15 move room origin qty trail trailFill trailNet review filteredNet decision'.split()
        for kind in ('Long comparison','Short comparison','Swing comparison','BTST comparison'):
            group=[v for v in store.values() if v['time'].startswith(day) and v['result']==kind]
            closed=[v['trialNet'] for v in group if v['trialNet']!='']
            page+=f'<p>{kind} · {len(group)} fills · {len(closed)} closed · ₹{sum(closed):,.2f} realised</p>'
        writer=csv.DictWriter(buf,fieldnames=fields,extrasaction='ignore');writer.writeheader()
        page+='<table><tr>'+''.join('<th>'+f+'</th>' for f in fields)+'</tr>'
        for k,a in sorted(store.items(),reverse=True):
            writer.writerow(a)
            page+='<tr>'+''.join('<td>'+html.escape(str(a[f]))+'</td>' for f in fields)+'</tr>'
        page+='</table>'
    else:page+='<p>No recorded signals yet.</p>'
    paper.write(paper.DIR/'UDS.csv',buf.getvalue())
    paper.write(paper.DIR/'UDS.html',page)
