"""Phase-local reset witness conservation on indexed raw records, offline only."""
from obs_runtime import need, elapsed, passive_outcome
from obs_anchors import order


def verify_witness(lines, reset, new_boot, role):
    peer='RX' if role=='TX' else 'TX';kind=6 if role=='TX' else 5
    def rows(tag, who, boot):
        return [x for x in lines if x['direction']=='in' and x['tag']==tag and x['role']==who and x['boot']==boot]
    def one(tag, who, boot):
        v=rows(tag,who,boot);need(len(v)==1,'witness '+tag);return v[0]
    def diag(x):
        d=x['diagnostics'];need(d['log'] is not None and not d['log']['lost'],'witness logger');return d
    def drained(x):
        d=diag(x);need(not x['data']['pending'] and not d['auth']['pending'] and not d['emit']['pending'] and not d['emit']['stored'] and not d['emit']['active'],'witness drain');return d
    old=reset['peer_boot'];ri=reset['index'];bi=new_boot['journal_index'];nb=new_boot['boot']
    need(bi>ri and nb!=reset['old_boot'],'witness reboot identity')
    start=one('FC_OBS_WITNESS_START',peer,old);stop=one('FC_OBS_WITNESS_END',peer,old)
    end=one('FC_END',peer,old);dump=one('FC_TRACE_END',peer,old)
    need(start['journal_index']<ri<bi<stop['journal_index'] and order(stop)<order(end)<order(dump),'witness lifecycle')
    for who,boot in ((peer,old),(role,reset['old_boot'])):
        cap=one('FC_CAPTURE',who,boot);need(cap['journal_index']<ri,'capture before live reset')
        need(not any(x['journal_index']<ri for tag in ('FC_END','FC_TRACE_END') for x in rows(tag,who,boot)),'pre-reset end/dump')
    ps=rows('FC_STATUS',peer,old);before=[x for x in ps if order(x)<order(start)];after=[x for x in ps if order(x)>order(end)]
    need(before and after,'peer emission status brackets');b,a=before[-1],after[-1];bd,ad=drained(b),drained(a)
    need(b['data']['phase']==3 and a['data']['phase']==0,'peer witness binding')
    total0,total1=bd['emit']['total'],ad['emit']['total'];need(total1>=total0,'emission counter reversal')
    em=rows('FC_OBS_EMIT',peer,old)
    need(all(order(start)<order(x)<order(a) for x in em),'emission outside witness window')
    need(len(em)==total1-total0 and all(x['data']['id']==total0+i+1 for i,x in enumerate(em)),'emission conservation')
    duration=elapsed(stop['data']['ms'],start['data']['ms'])
    for x in em:
        d=x['data'];need(d['kind']==kind and d['session']==reset['session'] and elapsed(d['sent_ms'],start['data']['ms'])<=duration,'emission identity/window')
    post=[x for x in rows('FC_STATUS',role,nb) if order(x)>order(new_boot)];need(post,'new-boot status');last=post[-1];d=drained(last)
    need(last['data']['phase']==0,'new boot closed')
    counts=d['kind_values'];need(len(counts)==78 and not any(counts[i*13+j] for i in range(6) for j in (0,1)),'new boot accepted frame/STOP')
    rejects=rows('FC_OBS_REJECT',role,nb)
    expected=sum(counts[i*13+j] for i in (4,5) for j in (2,3,4))
    need(len(rejects)==expected,'rejection conservation')
    for x in rejects:
        v=x['data'];need(order(new_boot)<order(x)<order(last) and v['kind']==kind and v['phase']==0 and 0<v['id']<=d['auth']['auth'],'new boot rejection identity')
    for reason in (2,3,4):need(sum(x['data']['reason']==reason for x in rejects)==counts[(kind-1)*13+reason],'rejection reason conservation')
    prior=[x['data'] for x in em if x['journal_index']<ri and x['data']['generation']==reset['generation']]
    pairs={v['pair'] for v in prior};need(len(pairs)<=1,'ambiguous prior pair')
    if not pairs:return dict(status='INCONCLUSIVE',qualifying=0,pair=None)
    pair=next(iter(pairs));need(all(x['data']['pair']==pair for x in em),'peer pair changed')
    # Host observation order alone cannot establish send time. Require a peer-local
    # timestamp anchor observed after new boot, before the matching emission row.
    tag='FC_OBS_LOCAL' if peer=='RX' else 'FC_TX'
    anchors=[x for x in rows(tag,peer,old) if bi<x['journal_index'] and order(x)<order(stop)]
    eligible=[]
    for x in em:
        v=x['data']
        if any(order(y)<order(x) and ((v['sent_ms']-y['data']['ms'])&0xffffffff)<0x80000000 for y in anchors):eligible.append({**v,'role':peer,'boot':old})
    rej=[{**x['data'],'role':role,'boot':nb} for x in rejects]
    result=passive_outcome(rej,eligible,[],pair,role,nb)
    return dict(**result,pair=pair)
