"""Supplemental formal trace checks against actual RX local transitions, offline only."""
from obs_runtime import need, elapsed


def verify_slots(tx, result, normal):
    """Validate the 50ms scheduler grid including compressed missed-slot records."""
    rows=tx['rows'];need(rows,'missing TX slots')
    # Each scheduler invocation emits optional compressed K followed by its last slot.
    # Use the last slot of that invocation, not the time of every compressed skip.
    base=None;last=None;pending=False
    for row in rows:
        slot,n,t=row['slot'],row['n'],row['ms']
        if pending:need(t==last[1] and slot==last[0]+1 and n==1,'compressed slot tail')
        if n>1:
            need(row['out']=='K' and not pending,'compressed slot shape');pending=True;last=(slot+n-1,t);continue
        pending=False
        if base is None:base=(slot,t)
        else:
            # A due slot may be serviced anywhere within its 50ms cell. Relative
            # deviation from the first observation is strictly less than one period.
            need(abs(elapsed(t,base[1])-50*(slot-base[0]))<50,'20Hz scheduler grid')
        last=(slot,t)
    need(not pending,'missing compressed slot tail')
    total=tx['after']['scheduled']-tx['before']['scheduled']
    need(total>=result['slots']>0,'all slot denominator')
    if normal:need(total>=200 and result['exact_R']*100>=95*total,'all-slot match ratio')
    return total


def verify_order(local, transitions, result, phase, safety):
    """Match each actual local transition to its exact marker and accepted trace.

    The older reconciler verifies hold durations; this layer makes sure the
    resulting proof is consumed exactly once by the actual RX state sequence.
    Inputs are phase-local, in raw RX stream order, within capture boundaries.
    """
    matched=result['matched'];sid=result['session'];events=[x for x in local if x['event']=='transition']
    need(len(events)==len(transitions),'local/marker transition count')
    for d,m in zip(events,transitions):
        need((d['ms'],d['session'],d['generation'],d['mode'],d['reason'],d['last_seq'],d['age'])==(m['safe_ms'],m['session'],m['gen'],m['mode'],m['reason'],m['last_seq'],m['age']),'local/marker transition identity')
        need(elapsed(m['safe_ms'],m['ms'])<=10,'transition service timing')
    stops=[m for m in transitions if m['mode']==4 and m['reason']==6]
    stale=[m for m in transitions if m['mode']==4 and m['reason']==7]
    stop_marks=safety.get('FC_STOP',[]);stale_marks=safety.get('FC_STALE',[])
    need(len(stops)==len(stop_marks) and len(stale)==len(stale_marks),'STOP/stale transition conservation')
    for m,v in zip(stops,stop_marks):
        need(m['safe_ms']==v['safe_ms'] and elapsed(v['safe_ms'],v['rx_ms'])==v['latency']<=50,'STOP actual transition deadline')
    for m,v in zip(stale,stale_marks):
        need(m['safe_ms']==v['safe_ms'] and elapsed(m['ms'],v['last_valid'])==m['age'] and elapsed(v['safe_ms'],v['last_valid'])==v['age']<=500,'stale actual transition deadline')
    armed=False;active=False;arms=0;recoveries=0;consumed=set();sequence=[];last_mode=1
    for d in local:
        need(d['session']==sid and d['phase']==3,'captured local binding')
        mode,reason=d['mode'],d['reason'];transition=d['event']=='transition'
        if mode!=last_mode:need(transition,'unobserved mode transition')
        if transition and reason in (4,14):
            seq=d['last_seq'];v=matched.get(seq);need(seq not in consumed and v and v['out']=='R' and not any(v['p']['axes']) and not v['p']['bits'],'transition accepted release identity');consumed.add(seq)
            if reason==4:
                need(mode==2 and last_mode==1 and not armed,'ARM transition order');armed=True;arms+=1;sequence.append('arm')
            else:
                need(mode==1 and last_mode==4 and not armed,'recovery transition order');recoveries+=1;sequence.append('recover')
        if mode==3:
            need(armed,'motion without new ARM');v=matched.get(d['last_seq']);need(v and v['out']=='R','local ACTIVE without exact CONTROL')
            p=v['p'];need(p['gen']==d['generation'] and d['effective']==(max(0,-p['axes'][1]),-p['axes'][2]),'local ACTIVE mapping')
            if last_mode!=3:sequence.append('active')
            active=True
        elif mode in (0,1,4,5):
            armed=False
            if transition and mode==4 and last_mode!=4:sequence.append('stop' if reason==6 else 'stale' if reason==7 else 'failsafe')
            if transition and mode==5 and last_mode!=5:sequence.append('fault')
            if transition and mode==1 and reason==13:sequence.append('clear')
        elif mode==2:need(armed,'idle without new ARM')
        last_mode=mode
    need(active and arms,'actual motion and ARM proof')
    def ordered(required):
        pos=0
        for item in sequence:
            if pos<len(required) and item==required[pos]:pos+=1
        need(pos==len(required),'ordered phase recovery')
    disruptive=[x for x in sequence if x in ('stop','stale','failsafe','fault','clear')]
    if phase=='stop_timeout':
        need(disruptive==['stop','stale'],'ordered phase safety episodes')
        ordered(('arm','active','stop','recover','arm','active','stale','recover','arm','active'))
    elif phase=='mock_fault':
        need(disruptive==['fault','clear'],'ordered phase safety episodes')
        ordered(('arm','active','fault','clear','arm','active'))
        fault=[m for m in transitions if m['mode']==5 and m['reason']==9]
        clear=[m for m in transitions if m['mode']==1 and m['reason']==13]
        marks=[safety.get(k,[]) for k in ('FC_MOCK_FAULT','FC_MOCK_RESTORED','FC_MOCK_CLEAR')]
        need(len(fault)==len(clear)==1 and all(len(x)==1 for x in marks),'mock transition conservation')
        f,r,c=[x[0] for x in marks]
        need(c['ok']==1 and elapsed(fault[0]['safe_ms'],f['ms'])<=10 and elapsed(clear[0]['safe_ms'],c['ms'])<=10 and elapsed(r['ms'],fault[0]['safe_ms'])>0 and elapsed(c['ms'],r['ms'])>0,'mock transition/command order')
    else:need(not disruptive and not stop_marks and not stale_marks,'unexpected safety episode')
    return dict(ARM_gestures=arms,recovery_gestures=recoveries,sequence=sequence)
