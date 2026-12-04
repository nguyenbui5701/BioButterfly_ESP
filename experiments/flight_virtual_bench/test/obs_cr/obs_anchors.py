"""Strict local capture anchor reconciliation, without rewriting raw evidence."""
from obs_runtime import need, elapsed
COUNTERS=('received','drained','accepted','stop','scheduled','sent','skipped','pause','invalid')
def locate(lines,role,edge):
    a=[x for x in lines if x['role']==role and x['tag']=='FC_OBS_ANCHOR' and x['data']['edge']==edge]
    need(len(a)==1,'missing/duplicate capture anchor '+role+' '+edge);return a[0]
def order(x):return x['journal_index'],x['start']
def status_values(x,role):
    d=x['diagnostics'];i=d['ingress'];k=(4 if role=='RX' else 5)*13
    return dict(received=i['received'],drained=i['drained'],accepted=d['kind_values'][k],stop=d['kind_values'][k+1],**{k:x['data'][k] for k in ('scheduled','sent','skipped','pause','invalid')})
def reconcile_anchors(lines,role,start,end,pre,post,stream):
    b,c=locate(lines,role,'start'),locate(lines,role,'close');x,y=b['data'],c['data']
    need(b['boot']==c['boot']==start['boot']==end['boot'] and x['id']==y['id'] and x['session']==y['session'] and x['gen']<=y['gen'],'capture anchor identity')
    need(order(pre)<order(b)<order(start)<order(c)<order(end)<order(post),'capture anchor order')
    need(x['ms']==start['data']['ms'] and y['ms']==end['data']['ms'] and elapsed(y['ms'],x['ms'])<=25500,'capture anchor clock')
    prior,later=status_values(pre,role),status_values(post,role)
    before={k:x[k]-prior[k] for k in COUNTERS};within={k:y[k]-x[k] for k in COUNTERS};after={k:later[k]-y[k] for k in COUNTERS}
    need(all(v>=0 for d in (before,within,after) for v in d.values()),'capture counter reversal')
    need(x['received']==x['drained'] and y['received']==y['drained'],'capture pending ingress')
    need(not after['accepted'] and not after['stop'],'accepted after capture close')
    if role=='RX':
        need(within['accepted']==sum(r['out']=='R' for r in stream['rows']) and within['stop']==sum(r['out']=='B' for r in stream['rows']),'anchor accepted/STOP conservation')
    else:
        need(not after['scheduled'] and not after['sent'] and not after['skipped'] and not after['pause'] and not after['invalid'],'TX ordinary work after close')
        rows=stream['rows'];need(rows and rows[0]['slot']==x['scheduled']+1 and sum(r['n'] for r in rows)==within['scheduled'],'anchor all-slot conservation')
        need(within['sent']==sum(r['out']=='S' for r in rows) and within['skipped']==sum(r['n'] for r in rows if r['out']!='S') and within['pause']==sum(r['n'] for r in rows if r['out']=='P') and within['invalid']==sum(r['n'] for r in rows if r['out']=='I'),'anchor TX outcome conservation')
    for k in ('scheduled','sent','skipped','pause','invalid'):
        stream['before'][k]=x[k];stream['after'][k]=y[k]
    return dict(id=x['id'],session=x['session'],start_gen=x['gen'],close_gen=y['gen'],pre_window=before,capture=within,late_closed=after)
