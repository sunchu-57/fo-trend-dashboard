"""Paper trades from existing scanner events, separate from option and BTST books."""
import csv,html,io,json
from datetime import datetime,timedelta
from collections import defaultdict
import paper

def offset(stamp,mins):
    return (datetime.fromisoformat(stamp)+timedelta(minutes=mins)).strftime('%Y-%m-%d %H:%M')

def capture(book,s):
    day=s['day']
    cutoff=day+' '+max([s.get('fastTime') or s['bar']]+[v[-1][0][-5:] for v in s['dayCharts'].values() if v])
    for strat,events in [('Intraday',s['dayEvents']),('Swing',s['fastEvents'])]:
        for e in events:
            sym=e['symbol']
            key='/'.join((day,strat,sym))
            if strat=='Swing' and e['status']=='SELL':
                if key in book and not book[key]['trigger']:
                    book[key].update(trigger=day+' '+e['changed'],why=e['reason'])
                continue
            # Preserve earlier recorded trades and all exit handling.
            expected='O=L' if e['status']=='BUY' else 'O=H'
            if strat=='Intraday' and e['changed']<='10:30' and key not in book and day>'2026-12-16' and e.get('opening')!=expected:continue
            row=book.setdefault(key,dict(strategy=strat,origin=e.get('source','Observed'),stock=sym,
                side=e['status'],signal=day+' '+e['changed'],reference=round(e['price'],2),stop=e['sl'],
                trigger='',why='',bars={},next=''))
            if e.get('closed') and not row['trigger']:
                row.update(trigger=day+' '+e['closed'],why=e['exitReason'])
    for r in book.values():
        d=r['signal'][:10]
        swing=r['strategy']=='Swing'
        if d>day:continue
        if d<day:
            if not swing or (r['trigger'] and r['trigger']<d+' 15:30'):continue
            if not r['next']:r['next']=day
            if day!=r['next']:continue
        history={x['time']:x['strength'] for row in s['rows'] if row['symbol']==r['stock'] for x in row['history']}
        for b in s['dayCharts'].get(r['stock'],[]):
            t=b[0]
            if t<=r['signal'] or t>cutoff:continue
            if d<day and t[-5:]>'10:20':break
            r['bars'].setdefault(t,[round(b[1],2),round(b[4],2)])
            if d<day and not r['trigger']:
                why=('5m close at or below initial support' if b[4]<=r['stop'] else
                     '15m support lost' if history.get(t[-5:])=='Support lost' else
                     'Next session 10:15' if t[-5:]=='10:15' else '')
                if why:r.update(trigger=t,why=why)
            if r['trigger'] and t>r['trigger']:break
    return cutoff

def calculate(book,cutoff):
    output=[]
    active=defaultdict(list)
    for x in sorted(book.values(),key=lambda x:(x['signal'],x['stock'])):
        r={k:v for k,v in x.items() if k not in ('bars','next')}
        r.update(state='Pending entry',qty=0,entryTime='',entry='',exitTime='',exit='',asof='',mark='',gross='',cost='',net='')
        output.append(r)
        bars=x['bars'];sign=1 if r['side']=='BUY' else -1
        start=r['signal'];first=offset(start,5)
        if first not in bars:
            if cutoff>=first:r.update(state='Missing data',why='No next candle')
            continue
        price=bars[first][0]
        group=(r['strategy'],r['origin'])
        slots=active[group]
        slots[:]=[p for p in slots if not p['exitTime'] or p['exitTime']>start]
        if len(slots)>=5 or price>100000 or price<=0 or sign*(price-r['stop'])<=0:
            r.update(state='Skipped',why='Five positions in use' if len(slots)>=5 else 'Opening price outside limits')
            continue
        qty=int(100000//price)
        r.update(entryTime=start,entry=price,qty=qty,state='Open')
        slots.append(r)
        if r['trigger']:
            t=r['trigger']
            end=offset(t,5) if t[-5:]!='15:30' else (x['next']+' 09:20' if x['next'] else '')
            if end and end in bars:
                r.update(exitTime=offset(end,-5),exit=bars[end][0],state='Closed')
            elif end and cutoff>=end:
                r.update(state='Missing data')
                continue
            else:r.update(state='Pending exit')
        if r['state']=='Closed':
            mark=r['exit'];tm=r['exitTime']
        else:
            tm=max(bars);mark=bars[tm][1]
            if tm<cutoff and (r['strategy']=='Intraday' or tm[-5:]!='15:30' or cutoff[-5:]>='09:20'):
                r.update(state='Missing data',asof=tm,mark=mark)
                continue
            if r['strategy']=='Intraday' and not r['trigger'] and tm[-5:]>='15:15':
                r.update(state='Missing data',why='Unresolved intraday exit')
                continue
        gross=round(sign*(mark-price)*qty,2)
        costs=round((price+(r['exit'] or 0))*qty*paper.COST,2)
        r.update(mark=mark,asof=tm,gross=gross,cost=costs,net=round(gross-costs,2))
    return output

FIELDS='stock side state signal reference stop qty entryTime entry trigger exitTime exit asof mark gross cost net why strategy origin'.split()
def render(rows,cutoff):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=FIELDS)
    w.writeheader();w.writerows(rows)
    paper.write(paper.DIR/'StrategyTrades.csv','\ufeff'+buf.getvalue())
    def cell(x):
        if isinstance(x,float):return f'{x:,.2f}'
        return html.escape(str(x)) if x!='' else '—'
    out="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Paper trades</title>
<style>body{background:#091521;color:#e6f1fc;font:15px system-ui;margin:2%}a,h2,.pos{color:#68e8c8}.neg{color:#ff8798}p{color:#bbcee1;max-width:1050px;line-height:1.55}section{overflow:auto;max-height:440px}th,td{white-space:nowrap;padding:10px;text-align:right;border-bottom:1px solid #284257}th,td:first-child{position:sticky;top:0;background:#19304a}td:first-child{left:0;top:auto}th:first-child{left:0;z-index:2}table{border-spacing:0}summary{cursor:pointer}button{background:#153549;border:1px solid #557285;padding:9px;color:white}</style>
<a href="StrategyTrades.csv" download>Export all trades ↓</a>　<button onclick="location.reload()">Refresh</button>
<h1>Paper trades · Intraday and Swing 5m</h1>"""
    out+=f'<p>Through {cutoff} IST · INR · Simulated shares. From 17 Dec 2026, new longs require Open = Low and shorts require Open = High at the signal close. Each strategy and origin is an independent test. Avoid adding the balances together.</p>'
    out+='<details><summary>How to read a position</summary><p>Intraday BUY opens a long and SELL opens a short. Swing BUY opens a long and SELL triggers its exit. Signal and stop refer to the underlying. Reference is the signal close. Entry and exit are the following five-minute opens, confirmed once that candle finishes. A close at 11:30 and the next open share the same boundary time. Skipped means no fill. Pending exit still has exposure. Replay reconstructs earlier signals. Observed means the scanner saw the signal on a fresh scan. Neither is a broker fill.</p></details>'
    cols='stock side state qty entry mark net signal reference stop entryTime trigger exitTime exit why asof gross cost'.split()
    labels='Stock|Signal|State|Qty|Entry ₹|Mark ₹|Net ₹|Signal IST|Ref ₹|Stop ₹|Entry IST|Exit trigger IST|Exit IST|Exit ₹|Reason|As of IST|Gross ₹|Costs ₹'.split('|')
    for session in sorted({cutoff[:10]}|{x['signal'][:10] for x in rows},reverse=True):
        out+=f'<h2>Entry date · {session}</h2>'
        for strat in ['Intraday','Swing']:
            for org in ['Observed','Replay']:
                a=[x for x in rows if x['strategy']==strat and x['origin']==org and x['signal'][:10]==session]
                if not a and org=='Replay':continue
                out+=f'<h3>{strat} · {org}</h3>'
                if not a:
                    out+='<p>No recorded entries.</p>';continue
                closed=[x for x in a if x['state']=='Closed']
                opened=[x for x in a if x['state'] in ('Open','Pending exit')]
                out+=f"<p>{len(a)} signals · {len(closed)} closed · {len(opened)} open · {sum(x['state']=='Skipped' for x in a)} skipped · {sum(x['state']=='Missing data' for x in a)} data gaps · {sum(x['state']=='Pending entry' for x in a)} awaiting entry</p>"
                for label,g in [('Realised',closed),('Open',opened)]:
                    val=sum(x['net'] for x in g)
                    out+=f'<b class="{"pos" if val>=0 else "neg"}">{label} ₹{val:,.2f}</b>　'
                out+='<section><table><tr>'+''.join('<th>'+l+'</th>' for l in labels)+'</tr>'
                for x in sorted(a,key=lambda r:r['signal'],reverse=True):
                    out+='<tr>'+''.join('<td>'+cell(x[k])+'</td>' for k in cols)+'</tr>'
                out+='</table></section>'
    out+='<p>₹5 lakh per independent model. Up to five concurrent ₹1 lakh allocations before charges. Ties alphabetically, exits first. Fixed notional, no compounding. Estimated costs 0.05% each filled side. Open net excludes future exit costs. No slippage or margin model. Missing data excluded from P&amp;L. Positions carried to the next observed session require consecutive session coverage. BTST and CE reports are separate.</p>'
    paper.write(paper.DIR/'StrategyTrades.html',out)

def record(s):
    path=paper.DIR/'strategy-book.json'
    book=json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    cutoff=capture(book,s)
    paper.write(path,json.dumps(book,allow_nan=False,default=float))
    rows=calculate(book,cutoff)
    render(rows,cutoff)
    return rows
