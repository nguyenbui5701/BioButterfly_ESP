"""Phase-local semantic layer. No device operations. A valid fake archive is never physical I3 PASS."""
from pathlib import Path
import sys
from obs_runtime import STAGES, RESETS, need, prefix, passive_outcome, elapsed, MASK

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
    d=x['diagnostics'];need(d['log'] is not None and not d['log']['lost'],'new logger evidence required');return d

def local_safe(row):
    return row['enable']==0 and row['effective']==(0,0) and row['mode'] not in (2,3)

def formal(lines,phase):
    old=_old();streams=[];brackets=[]
    for role in ('TX','RX'):
        start=one(lines,'FC_CAPTURE',role);end=one(lines,'FC_END',role);one(lines,'FC_TRACE_END',role);one(lines,'FC_BEGIN',role)
        need(start['boot']==end['boot'] and start['journal_index']<=end['journal_index'],'capture identity/order')
        status=rows(lines,'FC_STATUS',role)
        pre=[x for x in status if x['journal_index']<start['journal_index']];post=[x for x in status if x['journal_index']>end['journal_index']]
        need(pre and post,'phase-local status brackets');b,a=pre[-1],post[-1];bd,ad=clean_status(b),clean_status(a)
        need(b['boot']==a['boot']==start['boot'] and b['data']['phase']==3 and a['data']['phase']==0 and not a['data']['pending'] and not ad['auth']['pending'] and not ad['emit']['pending'] and not ad['emit']['stored'],'formal drain/identity')
        brackets.append((bd,ad))
        raw='\n'.join(x['line'] for x in lines if x['role']==role and x['direction']=='in' and not x['tag'].startswith('FC_OBS_') and x['tag']!='ROLE=')+'\n'
        streams.append(old.capture(raw.encode('ascii'),role))
    tx,rx=streams;v=old.reconcile(tx,rx,phase=='normal');g=old.gestures(rx,v)
    # All scheduled slots, including pre-capture boundary gap, remain in denominator.
    total=tx['after']['scheduled']-tx['before']['scheduled'];need(total>=v['slots']>0,'all slot denominator')
    if phase=='normal':need(v['exact_R']*100>=95*total,'all-slot match ratio')
    b,a=brackets[1];counts=[y-x for x,y in zip(b['kind_values'],a['kind_values'])];need(all(x>=0 for x in counts),'phase counter reversal')
    # Strict trace reconciliation: any unobserved accepted frame is HOLD, not silently credited.
    need(counts[4*13]==sum(x['out']=='R' for x in rx['rows']) and counts[4*13+1]==sum(x['out']=='B' for x in rx['rows']),'phase-local accepted/STOP conservation')
    local=rows(lines,'FC_OBS_LOCAL','RX');ready=[x for x in local if x['data']['event']=='ready'];ends=[x for x in local if x['data']['event']=='end'];pre=[x for x in local if x['data']['event']=='pre_ready']
    need(len(ready)==len(ends)==1 and pre and all(local_safe(x['data']) for x in ready+ends+pre),'fresh actual lifecycle')
    need(ready[0]['data']['session']==v['session'] and ready[0]['journal_index']<one(lines,'FC_CAPTURE','RX')['journal_index'],'ready/session')
    need(g['ARM_gestures']>=1,'explicit ARM proof')
    # Every entry to ARMED_IDLE from a safe state needs a trace-backed ARM transition.
    armed=False;seen_active=False
    for x in local:
        d=x['data'];mode=d['mode']
        if mode in (0,1,4,5):armed=False
        elif mode==2 and d['reason']==4:armed=True
        elif mode==3:need(armed,'motion without new ARM');seen_active=True
    need(seen_active,'actual motion evidence')
    if phase=='stop_timeout':old.safety(tx,rx,v)
    if phase=='mock_fault':
        marks=[one(lines,k,'RX') for k in ('FC_MOCK_FAULT','FC_MOCK_RESTORED','FC_MOCK_CLEAR')];need(marks[0]['journal_index']<marks[1]['journal_index']<marks[2]['journal_index'],'mock order')
        need(any(x['data']['mode']==5 and local_safe(x['data']) for x in local) and any(x['data']['mode']==1 and x['data']['reason']==13 for x in local),'mock fault/clear actual state')
        need(g['ARM_gestures']>=2,'mock rearm')
    return dict(status='SEMANTIC_PASS',session=v['session'],pair=v['nonce_pair'],slots=total,exact_R=v['exact_R'],exact_B=v['exact_B'],gestures=g)

def challenge(lines,phase,resets):
    role=RESETS[phase];peer='RX' if role=='TX' else 'TX';matches=[r for r in resets if r['stage']==phase];need(len(matches)==1,'reset phase');r=matches[0]
    boot=one(lines,'FC_OBS_BOOT',role);need(boot['boot']!=r['old_boot'] and boot['journal_index']>r['index'],'actual new boot')
    post=[x for x in rows(lines,'FC_STATUS',role) if x['boot']==boot['boot'] and x['journal_index']>boot['journal_index']];need(post,'new-boot status')
    diag=clean_status(post[-1]);kind=6 if role=='TX' else 5
    need(post[-1]['data']['phase']==0 and diag['kind_values'][(kind-1)*13]==0 and not diag['auth']['pending'],'old receiver acceptance/closed evidence')
    em=[{**x['data'],'role':peer,'boot':x['boot'],'index':x['journal_index']} for x in rows(lines,'FC_OBS_EMIT',peer) if x['boot']==r['peer_boot'] and x['data']['session']==r['session']]
    before=[x for x in em if x['index']<r['index'] and x['generation']==r['generation']];pairs={x['pair'] for x in before};need(len(pairs)<=1,'ambiguous prior pair')
    rej=[{**x['data'],'role':role,'boot':x['boot']} for x in rows(lines,'FC_OBS_REJECT',role) if x['boot']==boot['boot'] and x['journal_index']>boot['journal_index']]
    if role=='TX':
        need(any(x['journal_index']>r['index'] for x in rows(lines,'FC_STALE','RX')) and any(x['journal_index']>r['index'] and x['data']['mode']==4 and local_safe(x['data']) for x in rows(lines,'FC_OBS_LOCAL','RX')),'RX stale actual safe evidence')
    else:
        need(any(x['boot']==boot['boot'] and x['data']['event']=='boot' and local_safe(x['data']) for x in rows(lines,'FC_OBS_LOCAL','RX')),'RX reboot actual safe state')
        unknown=[x for x in rows(lines,'FC_TX_STATE','TX') if x['journal_index']>r['index'] and not x['data']['known']];need(unknown,'TX remote UNKNOWN')
        ms=unknown[0]['data']['ms']
        for x in em:
            if ((x['sent_ms']-ms)&MASK)<0x80000000:
                need(int.from_bytes(bytes.fromhex(x['prefix'])[72:74],'little')&8,'ordinary CONTROL after UNKNOWN')
    # New boot has zero accepted frames of the challenged kind, per reconciled counter.
    outcome=passive_outcome(rej,em,[],next(iter(pairs)),role,boot['boot']) if pairs else {'status':'INCONCLUSIVE','qualifying':0}
    return dict(status=outcome['status'],qualifying=outcome['qualifying'],session=r['session'],pair=next(iter(pairs)) if pairs else None)

def verify_through(archive,last):
    need(last in STAGES,'phase identity');out={};pairs=set();sessions=set()
    for phase in STAGES[:STAGES.index(last)+1]:
        lines=[x for x in archive['lines'] if x['stage']==phase];need(lines,'empty mandatory phase '+phase)
        if phase=='admit':
            for role in ('TX','RX'):one(lines,'FC_OBS_BOOT',role)
            b=[x for x in rows(lines,'FC_OBS_LOCAL','RX') if x['data']['event']=='boot'];need(len(b)==1 and local_safe(b[0]['data']),'boot state');v={'status':'SEMANTIC_PASS'}
        elif phase=='calibrate':one(lines,'CAL_RESULT','TX');v={'status':'SEMANTIC_PASS'}
        elif phase in FORMAL:
            v=formal(lines,phase);need(v['session'] not in sessions and v['pair'] not in pairs,'reused session evidence');sessions.add(v['session']);pairs.add(v['pair'])
        elif phase in RESETS:
            v=challenge(lines,phase,archive['resets']);need(v['session'] not in sessions and (v['pair'] is None or v['pair'] not in pairs),'reused challenge session');sessions.add(v['session']);pairs.add(v['pair']) if v['pair'] else None
        else:
            for role in ('TX','RX'):
                one(lines,'FC_END',role);one(lines,'FC_TRACE_END',role);need(any(x['data']['phase']==0 and clean_status(x) for x in rows(lines,'FC_STATUS',role)),'final status')
            need(any(x['data']['event']=='end' and local_safe(x['data']) for x in rows(lines,'FC_OBS_LOCAL','RX')),'final actual safe end');v={'status':'SEMANTIC_PASS'}
        out[phase]=v
    return out

def verify_all(archive):
    v=verify_through(archive,'final');return {'status':'INCONCLUSIVE' if any(x['status']=='INCONCLUSIVE' for x in v.values()) else 'SEMANTIC_FIXTURE_PASS','phase_results':v,'hardware_acceptance':False}
