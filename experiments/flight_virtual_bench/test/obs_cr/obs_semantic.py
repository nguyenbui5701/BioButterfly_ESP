"""Phase-local semantic layer. No device operations. A valid fake archive is never physical I3 PASS."""
from pathlib import Path
import sys
from obs_runtime import STAGES, RESETS, need, prefix, elapsed, MASK, uint
from obs_witness import verify_witness
from obs_order import verify_slots, verify_order
from obs_anchors import reconcile_anchors, locate, order, verify_generation

FORMAL=('normal','stop_timeout','mock_fault','tx_rebind','rx_rebind')

def _old():
    # Reuse the exact accepted parser/reconciler; no edits to its historical file.
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'i2'))
    import i3_verify
    return i3_verify

def rows(lines,tag,role=None):
    return [x for x in lines if x['direction']=='in' and x['tag']==tag and (role is None or x['role']==role)]

def one(lines,tag,role=None):
    v=rows(lines,tag,role);need(len(v)==1,'missing/duplicate '+tag);return v[0]

def clean_status(x):
    d=x['diagnostics'];need(d['log'] is not None and not d['log']['lost'],'new logger evidence required');need(d.get('ingress') is not None,'independent ingress evidence required');return d

def local_safe(row):
    return row['enable']==0 and row['effective']==(0,0) and row['mode'] not in (2,3)

def calibration(lines):
    center=one(lines,'CAL_CENTER','TX');finish=one(lines,'CAL_RESULT','TX');axes=rows(lines,'CAL','TX')
    values=tuple(uint(x,4095) for x in center['data']['raw'].split(','))
    need(len(values)==4 and all(200<=v<=3895 for v in values),'calibration center range')
    need(len(axes)==4 and center['boot']==finish['boot'] and center['journal_index']<finish['journal_index'],'calibration lifecycle')
    # Axis rows may share the same serial chunk as CAL_RESULT; raw offsets break ties.
    for x in axes:
        d=x['data'];need(x['boot']==center['boot'] and center['end']<=x['start']<finish['start'] and uint(d['center'],4095)==values[uint(d['axis'],3)],'calibration center identity')
    if rows(lines,'FC_BEGIN','TX'):
        begin=one(lines,'FC_BEGIN','TX');need(finish['end']<=begin['start'] and finish['boot']==begin['boot'],'calibration before binding')

def formal(lines,phase):
    if phase=='tx_rebind':calibration(lines)
    old=_old();streams=[];anchors=[]
    for role in ('TX','RX'):
        start=one(lines,'FC_CAPTURE',role);end=one(lines,'FC_END',role);one(lines,'FC_TRACE_END',role);one(lines,'FC_BEGIN',role)
        need(start['boot']==end['boot'] and start['journal_index']<=end['journal_index'],'capture identity/order')
        status=rows(lines,'FC_STATUS',role)
        pre=[x for x in status if x['journal_index']<start['journal_index']];post=[x for x in status if x['journal_index']>end['journal_index']]
        need(pre and post,'phase-local status brackets');b,a=pre[-1],post[-1];bd,ad=clean_status(b),clean_status(a)
        need(b['boot']==a['boot']==start['boot'] and b['data']['phase']==3 and a['data']['phase']==0 and not a['data']['pending'] and not ad['auth']['pending'] and not ad['emit']['pending'] and not ad['emit']['stored'] and not ad['ingress']['pending'],'formal drain/identity')
        raw='\n'.join(x['line'] for x in lines if x['role']==role and x['direction']=='in' and not x['tag'].startswith('FC_OBS_') and x['tag']!='ROLE=')+'\n'
        stream=old.capture(raw.encode('ascii'),role);anchors.append(reconcile_anchors(lines,role,start,end,b,a,stream));streams.append(stream)
    tx,rx=streams;v=old.reconcile(tx,rx,phase=='normal');g=old.gestures(rx,v)
    # All scheduled slots, including pre-capture boundary gap, remain in denominator.
    total=verify_slots(tx,v,phase=='normal')
    need(all(a['session']==v['session'] for a in anchors),'anchor trace session')
    need(one(lines,'FC_CAPTURE','RX')['journal_index']<one(lines,'FC_CAPTURE','TX')['journal_index'] and one(lines,'FC_END','TX')['journal_index']<one(lines,'FC_END','RX')['journal_index'],'formal capture/end role order')
    local=rows(lines,'FC_OBS_LOCAL','RX');ready=[x for x in local if x['data']['event']=='ready'];ends=[x for x in local if x['data']['event']=='end'];pre=[x for x in local if x['data']['event']=='pre_ready']
    need(len(ready)==len(ends)==1 and pre and all(local_safe(x['data']) for x in ready+ends+pre),'fresh actual lifecycle')
    need(ready[0]['data']['session']==v['session'] and ready[0]['journal_index']<one(lines,'FC_CAPTURE','RX')['journal_index'],'ready/session')
    need(g['ARM_gestures']>=1,'explicit ARM proof')
    rx_start=lines.index(one(lines,'FC_CAPTURE','RX'));rx_end=lines.index(one(lines,'FC_END','RX'))
    captured=lines[rx_start+1:rx_end]
    # End invalidation is logged before FC_END, but is outside the bound trace.
    actual=[];closing=False
    for x in rows(captured,'FC_OBS_LOCAL','RX'):
        d=x['data']
        if d['phase']==3 and d['session']==v['session']:
            need(not closing,'local binding resumed after end');actual.append(d)
        else:
            need(d['phase']==0 and not d['session'] and local_safe(d) and d['event'] in ('transition','end'),'foreign local capture state');closing=True
    markers=[m for m in rx['events'].get('FC_TRANSITION',[]) if m['session']==v['session']]
    order=verify_order(actual,markers,v,phase,rx['events'])
    need(order['ARM_gestures']==g['ARM_gestures'] and order['recovery_gestures']==g['recovery_gestures'],'gesture proof conservation')
    if phase=='stop_timeout':old.safety(tx,rx,v)
    if phase=='mock_fault':
        marks=[one(lines,k,'RX') for k in ('FC_MOCK_FAULT','FC_MOCK_RESTORED','FC_MOCK_CLEAR')];need(marks[0]['journal_index']<marks[1]['journal_index']<marks[2]['journal_index'],'mock order')
        need(any(x['data']['mode']==5 and local_safe(x['data']) for x in local) and any(x['data']['mode']==1 and x['data']['reason']==13 for x in local),'mock fault/clear actual state')
        need(g['ARM_gestures']>=2,'mock rearm')
    return dict(status='SEMANTIC_PASS',session=v['session'],pair=v['nonce_pair'],slots=total,exact_R=v['exact_R'],exact_B=v['exact_B'],gestures=g,actual_order=order,anchors=dict(zip(('TX','RX'),anchors)))

def challenge(lines,phase,resets):
    role=RESETS[phase];peer='RX' if role=='TX' else 'TX';matches=[r for r in resets if r['stage']==phase];need(len(matches)==1,'reset phase');r=matches[0]
    boot=one(lines,'FC_OBS_BOOT',role);need(boot['boot']!=r['old_boot'] and boot['journal_index']>r['index'],'actual new boot')
    for who in ('TX','RX'):
        start=one(lines,'FC_CAPTURE',who);anchor=locate(lines,who,'start')
        need(anchor['boot']==start['boot'] and anchor['data']['session']==r['session'] and anchor['data']['ms']==start['data']['ms'] and order(anchor)<order(start) and start['journal_index']<r['index'],'reset capture start anchor')
        verify_generation(lines,who,anchor)
    need(not [x for x in rows(lines,'FC_OBS_ANCHOR',role) if x['data']['edge']=='close'],'reset-side volatile capture not closed')
    start=one(lines,'FC_CAPTURE',peer);end=one(lines,'FC_END',peer);status=rows(lines,'FC_STATUS',peer)
    pre=[x for x in status if x['journal_index']<start['journal_index']];post=[x for x in status if x['journal_index']>end['journal_index']]
    need(pre and post,'reset peer status brackets')
    raw='\n'.join(x['line'] for x in lines if x['role']==peer and x['direction']=='in' and not x['tag'].startswith('FC_OBS_') and x['tag']!='ROLE=')+'\n'
    peer_trace=_old().capture(raw.encode('ascii'),peer)
    reconcile_anchors(lines,peer,start,end,pre[-1],post[-1],peer_trace)
    outcome=verify_witness(lines,r,boot,role)
    em=[x['data'] for x in rows(lines,'FC_OBS_EMIT',peer) if x['boot']==r['peer_boot']]
    # Retained peer dump must independently bind the contemporaneous RX acceptance.
    trace=rows(lines,'FC_TRACE',peer);proof=[];sent=set()
    for x in trace:
        d=x['data'];need(x['boot']==r['peer_boot'],'reset peer trace boot')
        if d['outcome'] in ('R','S'):
            p=prefix(d['prefix'],5);need(p['session']==r['session'],'reset peer trace session')
            if p['seq']==r['last_seq'] and p['generation']==r['generation']:proof.append(p)
            if d['outcome']=='S':sent.add((p['prefix'],uint(d['ms'])))
    need(len(proof)==1,'reset peer missing active CONTROL trace')
    if peer=='TX':need(all((x['prefix'],x['sent_ms']) in sent for x in em),'peer CONTROL emission absent from trace')
    if role=='TX':
        need(any(x['journal_index']>r['index'] for x in rows(lines,'FC_STALE','RX')) and any(x['journal_index']>r['index'] and x['data']['mode']==4 and local_safe(x['data']) for x in rows(lines,'FC_OBS_LOCAL','RX')),'RX stale actual safe evidence')
    else:
        need(any(x['boot']==boot['boot'] and x['data']['event']=='boot' and local_safe(x['data']) for x in rows(lines,'FC_OBS_LOCAL','RX')),'RX reboot actual safe state')
        unknown=[x for x in rows(lines,'FC_TX_STATE','TX') if x['journal_index']>r['index'] and not x['data']['known']];need(unknown,'TX remote UNKNOWN')
        ms=unknown[0]['data']['ms']
        for x in em:
            if ((x['sent_ms']-ms)&MASK)<0x80000000:
                need(int.from_bytes(bytes.fromhex(x['prefix'])[72:74],'little')&8,'ordinary CONTROL after UNKNOWN')
    lost=locate(lines,role,'start');identity=dict(role=role,boot=lost['boot'],id=lost['data']['id'],session=lost['data']['session'])
    need(r.get('lost_capture')==identity,'reset lost capture identity')
    # Reset notice is a raw lifecycle event, not an invented capture close.
    for who in ('TX','RX'):
        verify_generation(lines,who,dict(boot=r['old_boot'] if who==role else r['peer_boot'],journal_index=r['index'],start=0,data=dict(session=r['session'],gen=r['generation'])))
    if role=='TX':need(not any(x['tag']=='FC_OBS_TX_GEN' and x['journal_index']>r['index'] for x in lines),'reset TX authority after volatile loss')
    return dict(**outcome,session=r['session'],lost_capture=identity)

def verify_through(archive,last):
    need(last in STAGES,'phase identity');out={};pairs=set();sessions=set();capture_ids={};active={}
    for phase in STAGES[:STAGES.index(last)+1]:
        lines=[x for x in archive['lines'] if x['stage']==phase];need(lines,'empty mandatory phase '+phase)
        for status in rows(lines,'FC_STATUS'):clean_status(status)
        anchors=rows(lines,'FC_OBS_ANCHOR');need(not (anchors or rows(lines,'FC_OBS_TX_GEN')) or phase in FORMAL or phase in RESETS,'capture outside formal phase')
        for anchor in anchors:
            d=anchor['data'];key=anchor['role'],anchor['boot']
            if d['edge']=='start':
                need(key not in active and d['id']==capture_ids.get(key,0)+1,'capture ID sequence');capture_ids[key]=d['id'];active[key]=(d['id'],d['session'])
            else:
                need(active.pop(key,None)==(d['id'],d['session']),'capture ID close')

        if phase=='admit':
            for role in ('TX','RX'):one(lines,'FC_OBS_BOOT',role)
            b=[x for x in rows(lines,'FC_OBS_LOCAL','RX') if x['data']['event']=='boot'];need(len(b)==1 and local_safe(b[0]['data']),'boot state');v={'status':'SEMANTIC_PASS'}
        elif phase=='calibrate':calibration(lines);v={'status':'SEMANTIC_PASS'}
        elif phase in FORMAL:
            v=formal(lines,phase);need(v['session'] not in sessions and v['pair'] not in pairs,'reused session evidence');sessions.add(v['session']);pairs.add(v['pair'])
        elif phase in RESETS:
            v=challenge(lines,phase,archive['resets']);r=next(x for x in archive['resets'] if x['stage']==phase);need(active.pop((r['role'],r['old_boot']),None)==(v['lost_capture']['id'],r['session']),'reset lost capture identity');need(v['session'] not in sessions and (v['pair'] is None or v['pair'] not in pairs),'reused challenge session');sessions.add(v['session']);pairs.add(v['pair']) if v['pair'] else None
        else:
            for role in ('TX','RX'):
                one(lines,'FC_END',role);one(lines,'FC_TRACE_END',role);need(any(x['data']['phase']==0 and clean_status(x) for x in rows(lines,'FC_STATUS',role)),'final status')
            need(any(x['data']['event']=='end' and local_safe(x['data']) for x in rows(lines,'FC_OBS_LOCAL','RX')),'final actual safe end');v={'status':'SEMANTIC_PASS'}
        need(not active,'unclosed capture anchor');out[phase]=v
    return out

def verify_all(archive):
    v=verify_through(archive,'final');return {'status':'INCONCLUSIVE' if any(x['status']=='INCONCLUSIVE' for x in v.values()) else 'SEMANTIC_FIXTURE_PASS','phase_results':v,'hardware_acceptance':False}
