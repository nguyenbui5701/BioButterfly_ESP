"""Independent raw write/ACK transaction audit, including terminal archives."""
from obs_runtime import ROLES, ACK, MAX_EVENTS, MAX_STREAM, need, sha, parse
from obs_bound_runner import COMMAND_SECONDS, NS

TX_KINDS={'command_intent','write_attempt','write_result','write_unknown','command_ack','command_timeout','command_abort'}


def raw_spans(events,streams):
    need(type(events) is list and 0<len(events)<=MAX_EVENTS,'transaction event bound')
    pos=dict.fromkeys(streams,0);last=-1
    for i,e in enumerate(events):
        need(e['index']==i and type(e['host_ns']) is int and e['host_ns']>=last,'transaction journal clock');last=e['host_ns']
        if e['kind']!='bytes':continue
        k=e['role'],e['direction'];n=e['n'];off=e['offset']
        need(k in pos and type(n) is int and 0<n<=8192 and off==pos[k],'transaction raw span')
        b=streams[k][off:off+n];need(len(b)==n and sha(b)==e['sha256'],'transaction chunk digest');pos[k]+=n
    need(all(pos[k]==len(v)<=MAX_STREAM for k,v in streams.items()),'transaction raw coverage')


def audit_transactions(events,streams,timeline,complete,lines=()):
    raw_spans(events,streams);tx=None;last_id=0;writes=set();commands=set();acks=set();failed=False
    for e in timeline:
        kind=e['kind'];t=e['host_ns'];count=e['event_count']
        if kind not in TX_KINDS:continue
        need(not failed,'transaction after failure')
        if kind=='command_intent':
            need(tx is None and e['id']==last_id+1 and e['role'] in ROLES and e['command'] in ACK,'command intent identity')
            need(e['deadline_ns']==t+COMMAND_SECONDS[e['command']]*NS,'command absolute deadline')
            raw=(e['command']+'\n').encode();off=e['offset'];role=e['role']
            need(type(off) is int and off>=0 and off==sum(x['n'] for x in events[:count] if x['kind']=='bytes' and x['role']==role and x['direction']=='out'),'command intent raw offset')
            tx=dict(id=e['id'],role=role,cmd=e['command'],raw=raw,offset=off,n=0,deadline=e['deadline_ns'],attempt=None,last_write=-1,unknown=False,late_ack=False)
            last_id=e['id'];continue
        need(tx is not None and e['id']==tx['id'],'command transaction identity')
        role=tx['role'];raw=tx['raw'];offset=tx['offset']+tx['n'];deadline=tx['deadline']
        if kind=='write_attempt':
            need(tx['attempt'] is None and not tx['unknown'] and tx['n']<len(raw) and t<=deadline and e['offset']==offset and e['offered']==len(raw)-tx['n'] and e['sha256']==sha(raw[tx['n']:]),'write attempt identity/deadline')
            tx['attempt']=e
        elif kind in ('write_result','write_unknown'):
            a=tx['attempt'];need(a is not None and e['offset']==offset,'write result without attempt');tx['attempt']=None
            if kind=='write_unknown':
                need(count==a['event_count'] and isinstance(e['reason'],str) and e['reason'],'unknown write extent');tx['unknown']=True;continue
            n=e['n'];need(type(n) is int and 0<=n<=a['offered'],'write result extent')
            if n:
                i=e['journal_index'];need(type(i) is int and i==a['event_count'] and count==i+1 and i not in writes,'positive write journal identity')
                v=events[i];need(v['kind']=='bytes' and v['role']==role and v['direction']=='out' and v['offset']==offset and v['n']==n and v['host_ns']==t and streams[role,'out'][offset:offset+n]==raw[tx['n']:tx['n']+n],'positive write raw identity')
                writes.add(i);tx['last_write']=i
            else:need(e['journal_index'] is None and count==a['event_count'],'zero write journal')
            tx['n']+=n
            if t>deadline:tx['late_write']=True
        elif kind=='command_ack':
            need(tx['attempt'] is None and not tx['unknown'] and not tx.get('late_write') and tx['n']==len(raw) and not tx['late_ack'],'ACK before complete write')
            i=e['journal_index'];start,end=e['start'],e['end'];need(type(i) is int and tx['last_write']<i<count and 0<=start<end<=len(streams[role,'in']),'ACK raw position')
            v=events[i];need(v['kind']=='bytes' and v['role']==role and v['direction']=='in' and v['offset']<end<=v['offset']+v['n'] and v['host_ns']<=t,'ACK observed identity')
            b=streams[role,'in'][start:end];need(b.endswith(b'\n') and (not start or streams[role,'in'][start-1:start]==b'\n'),'ACK line boundary')
            tag,_=parse(b.rstrip(b'\r\n').decode('ascii'),role);need(tag==ACK[tx['cmd']] and e['tag']==tag,'ACK grammar identity')
            need(type(e['accepted']) is bool and e['accepted']==(t<=deadline),'ACK absolute deadline')
            if complete:
                key=role,tx['offset'],offset;commands.add(key);acks.add((role,i,start,end,tag))
            if e['accepted']:tx=None
            else:tx['late_ack']=True
        elif kind=='command_timeout':
            need(not complete and tx['attempt'] is None and t>=deadline and e['deadline_ns']==deadline,'command timeout identity');failed=True;tx=None
        elif kind=='command_abort':
            need(not complete and tx['attempt'] is None and isinstance(e['reason'],str) and e['reason'],'command abort identity');failed=True;tx=None
    need(tx is None,'unterminated command transaction')
    need(writes=={i for i,x in enumerate(events) if x['kind']=='bytes' and x['direction']=='out'},'unaccounted outbound bytes')
    if complete:
        need(not failed,'terminal transaction cannot qualify')
        need(commands=={(x['role'],x['start'],x['end']) for x in lines if x['tag']=='COMMAND'},'parsed command coverage')
        # Only command ACK rows, not spontaneous initial banners, are checked.
        actual={(x['role'],x['journal_index'],x['start'],x['end'],x['tag']) for x in lines if x['tag'] in set(ACK.values())-{'ROLE='}}
        need(actual=={x for x in acks if x[-1]!='ROLE='},'parsed ACK coverage')
    return dict(transactions=last_id,terminal=failed)
