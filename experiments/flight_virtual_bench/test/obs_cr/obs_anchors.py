"""Strict local capture anchor reconciliation, without rewriting raw evidence."""
from obs_runtime import need, elapsed, prefix, uint, MASK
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
    verify_packet_generations(lines,role,b,c,stream)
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


def verify_generation(lines,role,anchor,stream=None):
    """Independent boot/session authority, never compare clocks across roles."""
    a=anchor['data'];sid=a['session'];boot=anchor['boot'];g=a['gen']
    local=[x for x in lines if x['tag']=='FC_OBS_LOCAL' and x['data']['session']==sid and x['data']['phase']==3]
    need(local and len({x['boot'] for x in local})==1,'anchor RX authority identity')
    auth={x['data']['generation'] for x in local}
    if role=='RX':
        prior=[x for x in local if x['boot']==boot and order(x)<order(anchor)]
        need(prior and prior[-1]['data']['generation']==g,'RX anchor generation authority')
    else:
        events=[x for x in lines if x['tag']=='FC_OBS_TX_GEN' and x['boot']==boot and order(x)<order(anchor)]
        need(events and events[0]['data']['kind']==4 and all(x['data']['session']==sid and x['data']['generation'] in auth for x in events),'TX anchor generation authority')
        d=[x['data'] for x in events];need(all(x['kind']==6 and x['pair']==d[0]['pair'] and x['generation']>y['generation'] and x['seq']>y['seq'] for y,x in zip(d,d[1:])),'TX generation transition identity')
        ready=[x for x in local if x['data']['event']=='ready'];need(len(ready)==1 and d[0]['generation']==ready[0]['data']['generation'],'TX READY generation authority')
        need(d[-1]['generation']==g,'TX anchor generation authority')
        for prev,nxt in zip(d,d[1:]):elapsed(nxt['ms'],prev['ms'])
        if 'ms' in a:elapsed(a['ms'],d[-1]['ms'])
        # Independently observed remote STATE cannot claim an unobserved generation.
        for x in lines:
            if x['tag']=='FC_TX_STATE' and x['boot']==boot and order(x)<order(anchor) and x['data']['known']:
                earlier=[v for v in events if order(v)<order(x)]
                need(earlier and x['data']['session']==sid and x['data']['generation']==earlier[-1]['data']['generation'],'TX STATE generation authority')
    return auth


def verify_packet_generations(lines,role,b,c,stream):
    auth=verify_generation(lines,role,b);auth|=verify_generation(lines,role,c)
    x,y=b['data'],c['data'];last=x['gen']
    authorities=[v['data'] for v in lines if v['tag']=='FC_OBS_TX_GEN' and v['data']['session']==x['session']]
    need(authorities and authorities[0]['kind']==4,'capture packet pair authority')
    pair=authorities[0]['pair'];need(all(v['pair']==pair for v in authorities),'capture TX pair change')
    tx_events=[v['data'] for v in lines if v['tag']=='FC_OBS_TX_GEN' and v['boot']==b['boot'] and order(b)<order(v)<order(c)]
    rx_events=[v['data'] for v in lines if v['tag']=='FC_OBS_LOCAL' and v['data']['session']==x['session'] and v['data']['phase']==3 and order(b)<order(v)<order(c)]
    if role=='TX':need(not any(v['tag']=='FC_OBS_TX_GEN' and v['boot']==b['boot'] and order(v)>order(c) for v in lines),'TX authority after close')
    for row in stream['rows']:
        if row['out'] not in ('S','R','B'):continue
        p=prefix(row['p']['prefix'],5);g=p['generation'];need(p['session']==x['session'] and p['pair']==pair and g in auth and g<=y['gen'],'capture packet generation authority')
        if role=='TX':
            # Generation changes are logged at actual admission; same-ms order
            # is ambiguous only for the delayed dump, so allow both adjacent values.
            at=row['ms'];possible={x['gen']};current=x['gen']
            for v in tx_events:
                delta=(at-v['ms'])&MASK
                if delta<0x80000000:
                    if delta:possible={v['generation']}
                    else:possible.update((current,v['generation']))
                    current=v['generation']
            need(g in possible and g>=last and g>=x['gen'],'TX CONTROL generation order');last=g
        elif row['out']=='R':
            possible={x['gen']};current=x['gen']
            for v in rx_events:
                delta=(row['ms']-v['ms'])&MASK
                if delta<0x80000000:
                    if delta:possible={v['generation']}
                    else:possible.update((current,v['generation']))
                    current=v['generation']
            need(g in possible and g>=x['gen'],'RX accepted generation order')
        # STOP may carry old generation: never require current-generation STOP.
