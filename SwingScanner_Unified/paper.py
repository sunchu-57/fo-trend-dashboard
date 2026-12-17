"""Reproducible paper cohorts. No broker or messaging connections."""
import csv, json, io, html
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DIR=ROOT/'reports'
DIR.mkdir(exist_ok=True)
# Seed a first installation only. Never replace a user's ledger or reports.
import shutil
if not any(DIR.iterdir()) and (ROOT/'examples').is_dir():
    for item in (ROOT/'examples').iterdir():
        if item.is_file() and not (DIR/item.name).exists():
            shutil.copyfile(item,DIR/item.name)
BOOK=DIR/'book.json'
COST=.0005
def write(path,content):
    temp=path.with_suffix('.tmp')
    temp.write_text(content,encoding='utf8')
    temp.replace(path)

def capture(book,s):
    day=s['day']
    # Freeze the first observed decision, including an empty shortlist.
    if s['bar']>='15:00' and day not in book:
        picks=[dict(symbol=e['symbol'],ref=round(e['price'],2),stop=round(e['sl'],2))
               for e in s['events'] if e['status']=='BUY' and e.get('opening')=='O=L']
        book[day]=dict(picks=sorted(picks,key=lambda p:p['symbol']),bars={},sales={},next='')
    for d,b in book.items():
        if d>day: continue
        if d<day:
            if not b['next']:b['next']=day
            if day!=b['next']:continue
        for p in b['picks']:
            sym=p['symbol']
            bars=b['bars'].setdefault(sym,{})
            for c in s['charts'].get(sym,[]):
                if c[0][:10]!=day:continue
                if (d==day and c[0][-5:]>'15:00') or (d<day and c[0][-5:]<='10:30'):
                    bars.setdefault(c[0],[round(x,2) for x in c[1:5]])
            if d==day:
                for e in s['events']:
                    if e['symbol']==sym and e['status']=='SELL':
                        b['sales'].setdefault(sym,[e['changed'],e['reason']])
    return book

def trades(book):
    for day,b in sorted(book.items(),reverse=True):
        for i,p in enumerate(b['picks']):
            sym=p['symbol']
            bars=b['bars'][sym]
            sale,reason=b['sales'].get(sym,('',''))
            row=dict(Session=day,Stock=sym,BUY='15:00',Reference=p['ref'],Stop=p['stop'],
                     Qty=0,Entry='',SELL=sale,Exit='',Mark='',AsOf='',State='Pending entry',
                     Reason=reason,Gross='',Costs='',Net='')
            if i>=5:
                row.update(State='Skipped',Reason='Five position limit')
                yield row
                continue
            plan=[(day,'15:15','15:00'),(day,'15:30','15:15')]
            if b['next']:
                plan.extend((b['next'],end,start) for end,start in zip(
                    ['09:30','09:45','10:00','10:15','10:30'],['09:15','09:30','09:45','10:00','10:15']))
            pending=False
            for date,end,start in plan:
                k=date+' '+end
                if k not in bars:
                    if any(t>k for t in bars) or (date==day and b['next']):
                        row.update(State='Data gap',Reason='Missing '+k,Net='',Costs='',Gross='')
                    break
                op,high,low,close=bars[k]
                if not row['Qty']:
                    if op<=p['stop'] or op>100000:
                        row.update(State='Skipped',Reason='Open outside limits')
                        break
                    row.update(Entry=op,Qty=int(100000//op),State='Open')
                out=None
                when=date+' '+start
                if pending:out=op
                elif date!=day and start=='10:15':
                    out=op
                    row.update(Reason='Timed exit',SELL=when)
                elif low<=p['stop']:
                    out=min(op,p['stop'])
                    when=when if op<=p['stop'] else date+' '+start+'–'+end
                    row.update(Reason='Protective stop',SELL=when)
                elif date==day and end==sale:
                    pending=True
                    row.update(State='Exit pending')
                mark=close if out is None else out
                qty=row['Qty']
                gross=round((mark-row['Entry'])*qty,2)
                fees=round((row['Entry']+(out or 0))*qty*COST,2)
                row.update(Mark=mark,AsOf=k if out is None else when,Gross=gross,Costs=fees,Net=round(gross-fees,2))
                if out is not None:
                    row.update(Exit=out,State='Closed')
                    break
            yield row

def render(book):
    rows=list(trades(book))
    buf=io.StringIO()
    if rows:
        w=csv.DictWriter(buf,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    write(DIR/'PaperTrades.csv','\ufeff'+buf.getvalue())
    page="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>SwingScanner | Paper report</title>
<style>body{background:#091521;color:#ebf4ff;font:16px system-ui;margin:4%}a,h2,b{color:#67e5c8}section{overflow:auto;margin:18px 0}table{border-collapse:collapse;white-space:nowrap}td,th{padding:12px;border-bottom:1px solid #284054;text-align:right}th{background:#1e3449}p{max-width:980px;color:#c2d3e1;line-height:1.6}button{background:#67e5c8;padding:10px;border:none;border-radius:6px}</style>
<a href="PaperTrades.csv" download>Export all trades ↓</a>　<button onclick="location.reload()">Refresh</button>
<h1>SwingScanner · Paper report</h1><p>Yahoo • IST • INR • 14–15 Dec 2026 historical replay. Subsequent sessions reconstruct completed bars. No broker orders. Refresh after a scan.</p>"""
    if not book:page+='<p>Waiting for the 15:00 screen.</p>'
    for d in sorted(book,reverse=True):
        group=[r for r in rows if r['Session']==d]
        page+=f'<h2>{d} · {len(group)} BUY signals</h2>'
        if not group:continue
        realized=sum(r['Net'] for r in group if r['State']=='Closed')
        floating=sum(r['Net'] for r in group if r['State'] in ('Open','Exit pending'))
        page+=f'<b>Realised ₹{realized:,.2f}　 Open ₹{floating:,.2f}</b>　 Data gaps {sum(r["State"]=="Data gap" for r in group)}'
        cols='Stock State Qty Entry Mark Net Reason BUY Reference Stop SELL Exit AsOf Gross Costs'.split()
        page+='<section><table><tr>'+''.join(f'<th>{c}</th>' for c in cols)+'</tr>'
        for r in group:
            page+='<tr>'+''.join('<td>'+html.escape(f'{r[c]:,.2f}' if isinstance(r[c],float) else str(r[c]))+'</td>' for c in cols)+'</tr>'
        page+='</table></section>'
    page+="""<p>Each session starts with ₹5 lakh. Up to five stocks in alphabetical order, ₹1 lakh each before costs. BUY at the open of the 15:00–15:15 candle after the signal. Skip if open ≤ stop. Stop fills at the stop or lower gap open. A range indicates unknown stop time. Other SELL signals fill at the following open. Remaining positions exit at the next observed session’s 10:15 open, recorded after the 10:30 candle closes.</p>
<p>Net includes an illustrative 0.05% per filled side, excluding future exit costs on open positions. Prices rounded to paise. Data gaps excluded from totals. The model assumes immediate fills and can miss gaps in session coverage if the scanner is off. Check the dates. This is a simulation.</p>"""
    write(DIR/'PaperReport.html',page)

def record(s):
    book=json.loads(BOOK.read_text(encoding='utf8')) if BOOK.exists() else {}
    capture(book,s)
    write(BOOK,json.dumps(book))
    render(book)

def evidence(s):
    rows=[]
    for r in s['rows']:
        for point in r['history']:
            rows.append(dict(day=s['day'],symbol=r['symbol'],**point,
                             watch=r['start']==point['time'],hourConfirmed=r['check']==point['time']))
    if rows:
        buf=io.StringIO()
        w=csv.DictWriter(buf,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
        write(DIR/(s['day']+'-strength.csv'),'\ufeff'+buf.getvalue())
