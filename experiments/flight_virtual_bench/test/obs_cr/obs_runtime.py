"""OBS1 raw evidence decoder and fake-only operator boundary.
No serial library, live pilot, device reset API, build or hardware authorization.
Strict evidence admission is separate from a parsed archive.
"""
import re
from obs_archive import ROLES, MAX_STREAM, MAX_LINE, MAX_EVENTS, banner, need, sha

MASK = 0xffffffff
STAGES = ('admit','calibrate','normal','stop_timeout','mock_fault','tx_live_reset','tx_rebind','rx_live_reset','rx_rebind','final')
RESETS = {'tx_live_reset':'TX','rx_live_reset':'RX'}
ACK = {'info':'ROLE=', 'status':'FC_STATUS', 'cal center':'CAL_CENTER', 'cal finish':'CAL_RESULT', 'begin':'FC_BEGIN', 'bench start':'FC_BEGIN', 'capture':'FC_CAPTURE', 'end':'FC_END', 'dump':'FC_TRACE_END', 'pause':'FC_PAUSE', 'resume':'FC_RESUME', 'mock fault':'FC_MOCK_FAULT', 'mock restore':'FC_MOCK_RESTORED', 'mock clear':'FC_MOCK_CLEAR', 'obs witness':'FC_OBS_WITNESS_START', 'obs witness end':'FC_OBS_WITNESS_END'}
COMMON = {'info','status','capture','end','dump','obs witness','obs witness end'}
COMMANDS = {'TX':COMMON|{'cal center','cal finish','begin','pause','resume'}, 'RX':COMMON|{'bench start','mock fault','mock restore','mock clear'}}
SCHEMAS = {
 'FC_OBS_ANCHOR':'role boot id edge ms session gen counts',
 'FC_OBS_TX_GEN':'boot ms prefix',
 'FC_OBS_LOG':'boot high lost zero partial deferred',
 'FC_OBS_INGRESS':'boot received enqueued dropped drained pending saturated',
 'FC_OBS_BOOT':'role boot ms', 'FC_OBS_LOCAL':'boot id event ms phase session generation last_seq age mode reason enable flags requested effective',
 'FC_OBS_AUTH':'boot phase examined auth open_failed unexamined drop pending saturated', 'FC_OBS_KIND':'boot kind values',
 'FC_OBS_TICK':'boot calls max_us over reversal terminal kinds', 'FC_OBS_REJECT':'boot id arrival decision_ms phase kind reason prefix',
 'FC_OBS_EMIT':'boot id sent_ms mac_ms prefix', 'FC_OBS_EMIT_STATUS':'boot total pending stored active overflow',
 'FC_OBS_WITNESS_START':'boot ms', 'FC_OBS_WITNESS_END':'boot ms',
 'FC_STATUS':'role phase scheduled skipped sent mac_ok invalid pause max_loop trace_overflow fault pending',
 'FC_TX_STATE':'ms known session generation last_seq age mode reason enable flags requested effective',
 'FC_RX_STATE':'ms known session generation last_seq age mode reason enable flags requested effective',
 'FC_TX':'ms valid axes buttons slot', 'FC_RX_INPUT':'ms valid axes buttons last_seq',
 'FC_CAPTURE':'role ms', 'FC_END':'role ms', 'FC_TRACE_BEGIN':'role count overflow', 'FC_TRACE_END':'role count overflow',
 'FC_TRACE':'role slot count ms outcome prefix', 'FC_STOP':'rx_ms safe_ms latency', 'FC_STALE':'last_valid safe_ms age',
 'FC_TRANSITION':'ms safe_ms session gen mode reason last_seq age', 'FC_MOCK_FAULT':'ms','FC_MOCK_RESTORED':'ms','FC_MOCK_CLEAR':'ok ms',
 'FC_PAUSE':'ms','FC_RESUME':'ms','CAL_CENTER':'ok raw','CAL':'axis low center high complete','CAL_RESULT':'ok',
}
LOCAL_EVENTS = {'boot','pre_ready','ready','transition','fault','end','heartbeat'}
MODES = ('BOOTING','DISARMED','ARMED_IDLE','ACTIVE','FAILSAFE_STOP','FAULT_LATCHED')

def uint(v, limit=MASK, base=10):
    need(isinstance(v,str) and re.fullmatch(r'[0-9]+' if base==10 else r'[0-9a-fA-F]+',v), 'unsigned field')
    n=int(v,base);need(n<=limit,'field range');return n

def elapsed(a,b):
    d=(a-b)&MASK;need(d<0x80000000,'device clock reversal');return d

def vec(v,n):
    items=v.split(',');need(len(items)==n and all(re.fullmatch(r'-?[0-9]+',x) for x in items),'vector')
    a=tuple(map(int,items));need(all(abs(x)<=1000 for x in a),'axis range');return a

def boot_id(v):
    need(re.fullmatch('[0-9a-f]{16}',v) and int(v,16)>0,'boot identity');return v

def fields(line, schema):
    tokens=line.split(' ');ks=schema.split();need(len(tokens)==len(ks)+1,'grammar '+tokens[0])
    out={}
    for k,t in zip(ks,tokens[1:]):
        need(t.startswith(k+'='),'field order '+k);out[k]=t[len(k)+1:]
    return out

def state(d,local=False):
    s={k:uint(d[k],(1<<64)-1 if k=='generation' else MASK) for k in ('ms','generation','last_seq','age','mode','reason','enable','flags')}
    s['session']=uint(d['session'],base=16);s['requested']=vec(d['requested'],2);s['effective']=vec(d['effective'],2)
    need(s['mode']<=5 and s['reason']<=14 and s['enable']<=1 and s['flags']<=7 and s['flags']&1 and min(s['requested'][0],s['effective'][0])>=0,'state range')
    need((s['last_seq']==0)==(s['age']==MASK),'state age')
    if local:
        s.update(boot=boot_id(d['boot']),id=uint(d['id'],(1<<64)-1),phase=uint(d['phase'],3),event=d['event'])
        need(s['id']>0 and s['event'] in LOCAL_EVENTS,'local identity')
        if not s['generation']:need(s['mode']==0 and not s['session'],'zero generation only unbound BOOTING')
        if not s['session']:need(s['phase']!=3 and s['mode'] not in (2,3) and not s['last_seq'] and s['requested']==(0,0),'unbound local state')
        if s['event']=='boot':need(s['mode']==0 and s['phase']==0 and s['generation']==s['session']==0,'initial actual state')
        if s['event']=='pre_ready':need(s['phase'] in (1,2) and not s['session'] and s['mode'] not in (2,3),'pre-ready state')
        if s['event']=='ready':need(s['phase']==3 and s['session'] and s['mode']==1,'READY safe state')
        if s['event']=='end':need(s['phase']==0 and not s['session'] and s['mode'] not in (2,3),'actual end')
        if s['event']=='fault':need(s['mode']==5,'actual fault')
        s['known']=True
    else:
        s['known']=bool(uint(d['known'],1))
        if not s['known']:
            need(not s['session'] and not s['generation'] and not s['enable'] and s['effective']==(0,0) and s['mode'] not in (2,3),'unknown state')
            return s
        need(s['session'] and s['generation'],'wire state identity')
    if s['mode']==3:need(s['session'] and s['generation'] and s['enable'] and s['flags']&6==6 and s['age']<450 and s['last_seq'] and s['effective']==s['requested'] and s['effective'][0]>0,'ACTIVE invariant')
    else:need(not s['enable'] and s['effective']==(0,0),'safe invariant')
    if s['mode']==2:need(s['session'] and s['generation'] and s['age']<450 and s['last_seq'] and s['flags']&6==6,'ARMED_IDLE invariant')
    return s

def prefix(v, kind=None):
    need(re.fullmatch('[0-9a-f]{160}',v),'exact private prefix');p=bytes.fromhex(v)
    need(p[:3]==b'\x7e\xb3\x01' and p[3] in (5,6) and (kind is None or p[3]==kind) and any(p[4:20]) and any(p[20:36]),'prefix identity')
    get=lambda a,b:int.from_bytes(p[a:b],'little');g=get(36,44);seq=get(44,48);sid=get(52,56) if p[3]==5 else get(48,52)
    need(g and seq and sid,'bound prefix')
    if p[3]==5:need(p[48:52]==b'\x7e\xb2\x01\x01' and seq==get(56,60) and p[60:64]==b'\x04\x06\x03\x00' and p[74:]==b'\0'*6 and get(72,74)<=63 and all(abs(int.from_bytes(p[i:i+2],'little',signed=True))<=1000 for i in range(64,72,2)),'CONTROL shape')
    else:
        need(p[72:]==b'\0'*8,'STATE reserved')
        a,b,c,d=p[60:64];req=(get(64,66),int.from_bytes(p[66:68],'little',signed=True));eff=(get(68,70),int.from_bytes(p[70:72],'little',signed=True));age=get(56,60);last=get(52,56)
        need(a<=5 and b<=14 and c<=1 and d<=7 and d&1 and 0<=req[0]<=1000 and 0<=eff[0]<=1000 and abs(req[1])<=1000 and abs(eff[1])<=1000 and (last==0)==(age==MASK),'STATE shape')
        if a==3:need(c and d&6==6 and last and age<450 and eff==req and eff[0]>0,'STATE ACTIVE')
        else:need(not c and eff==(0,0),'STATE safe')
        if a==2:need(last and age<450 and d&6==6,'STATE idle')
    return {'prefix':v,'kind':p[3],'pair':p[4:36].hex(),'generation':g,'seq':seq,'session':sid}

def parse(line,role):
    if line.startswith('ROLE='):return 'ROLE=',{}
    tag=line.split(' ')[0]
    if tag=='FC_BEGIN':need(line==('FC_BEGIN role=TX' if role=='TX' else 'FC_BEGIN role=RX BENCH_ONLY=1'),'begin role');return tag,{}
    need(tag not in ('FC_FAULT','FC_COMMAND_BLOCKED'),'terminal target fault or blocked command')
    need(tag in SCHEMAS,'unknown target grammar');d=fields(line,SCHEMAS[tag])
    if 'role' in d:need(d['role']==role,'record role')
    if 'boot' in d:boot_id(d['boot'])
    if tag=='FC_OBS_LOCAL':need(role=='RX','local state role');d=state(d,True)
    elif tag in ('FC_TX_STATE','FC_RX_STATE'):need(tag=='FC_'+role+'_STATE','wire state role');d=state(d)
    elif tag=='FC_OBS_TX_GEN':
        need(role=='TX','TX generation authority role');d['ms']=uint(d['ms']);v=d['prefix'];need(re.fullmatch('[0-9a-f]{160}',v),'TX generation prefix');w=bytes.fromhex(v)
        if w[3]==4:
            need(w[:4]==b'\x7e\xb3\x01\x04' and any(w[4:20]) and any(w[20:36]) and any(w[36:44]) and not any(w[44:48]) and any(w[48:52]) and not any(w[52:]),'READY generation prefix')
            d.update(kind=4,pair=w[4:36].hex(),generation=int.from_bytes(w[36:44],'little'),session=int.from_bytes(w[48:52],'little'),seq=0)
        else:d.update(prefix(v,6))
    elif tag=='FC_OBS_ANCHOR':
        d.update({k:uint(d[k],MASK if k in ('ms','session') else (1<<64)-1,16) for k in ('id','ms','session','gen')});need(d['id'] and d['session'] and d['gen'] and d['edge'] in ('start','close'),'capture anchor identity')
        v=tuple(uint(x,(1<<64)-1,16) for x in d.pop('counts').split(','));need(len(v)==9,'capture anchor counters');d.update(zip(('received','drained','accepted','stop','scheduled','sent','skipped','pause','invalid'),v));need(d['received']==d['drained'],'capture pending ingress')
    elif tag=='FC_OBS_LOG':
        d.update({k:uint(d[k],(1<<64)-1) for k in ('high','lost','zero','partial','deferred')});need(d['high']<=16 and not d['lost'],'logger loss')
    elif tag=='FC_OBS_INGRESS':
        d.update({k:uint(d[k],(1<<64)-1) for k in ('received','enqueued','dropped','drained','pending','saturated')});need(not d['saturated'] and not d['dropped'] and d['received']==d['enqueued']+d['dropped'] and d['enqueued']==d['drained']+d['pending'] and d['pending']<=32,'ingress conservation/overflow')
    elif tag=='FC_OBS_TICK':
        need(role=='RX','tick role');d.update({k:uint(d[k],(1<<64)-1) for k in ('calls','max_us','over','reversal','terminal')});d['kinds']=tuple(uint(v,(1<<64)-1,16) for v in d['kinds'].split(','));need(len(d['kinds'])==7 and sum(d['kinds'])==d['calls'],'actual call accounting')
        need(d['max_us']<=10000 and not d['over'] and not d['reversal'] and not d['terminal'],'service deadline')
    elif tag=='FC_OBS_AUTH':
        d.update({k:uint(d[k],(1<<64)-1) for k in ('phase','examined','auth','open_failed','unexamined','drop','pending','saturated')});need(d['phase']<=3 and d['examined']==d['auth']+d['open_failed'] and d['pending']<=64 and not d['drop'] and not d['saturated'],'auth accounting/overflow')
    elif tag=='FC_OBS_KIND':
        d['kind']=uint(d['kind'],6);d['values']=tuple(uint(v,(1<<64)-1,16) for v in d['values'].split(','));need(d['kind'] and len(d['values'])==13,'kind accounting')
    elif tag=='FC_OBS_REJECT':
        d.update({k:uint(d[k],(1<<64)-1 if k=='id' else MASK) for k in ('id','arrival','decision_ms','phase','kind','reason')});need(d['id'] and d['phase']<=3 and d['kind']==(5 if role=='RX' else 6) and d['reason'] in (2,3,4),'authenticated rejection classification');elapsed(d['decision_ms'],d['arrival']);d.update(prefix(d['prefix'],d['kind']))
    elif tag=='FC_OBS_EMIT':
        d.update({k:uint(d[k],(1<<64)-1 if k=='id' else MASK) for k in ('id','sent_ms','mac_ms')});need(d['id'] and elapsed(d['mac_ms'],d['sent_ms'])<500,'callback identity');d.update(prefix(d['prefix'],5 if role=='TX' else 6))
    elif tag=='FC_OBS_EMIT_STATUS':
        d.update({k:uint(d[k],(1<<64)-1) for k in ('total','pending','stored','active','overflow')});need(d['pending']<=1 and d['stored']<=64 and d['active']<=1 and not d['overflow'],'emission overflow')
    elif tag in ('FC_TX','FC_RX_INPUT'):
        need(tag==('FC_TX' if role=='TX' else 'FC_RX_INPUT'),'input role');d['ms']=uint(d['ms']);d['valid']=uint(d['valid'],1);d['axes']=vec(d['axes'],4);d['buttons']=uint(d['buttons'],63,16);k='slot' if role=='TX' else 'last_seq';d[k]=uint(d[k],(1<<64)-1 if role=='TX' else MASK);need(d['valid'] or (not any(d['axes']) and not d['buttons']),'invalid input output')
    elif tag=='FC_STATUS':
        d.update({k:uint(v,(1<<64)-1) for k,v in d.items() if k!='role'});need(d['phase']<=3 and d['max_loop']<=10 and not d['fault'] and not d['trace_overflow'] and d['pending']<=1 and d['mac_ok']<=d['sent'],'legacy status')
    elif tag in ('FC_TRACE_BEGIN','FC_TRACE_END'):need(uint(d['count'],512)<=512 and uint(d['overflow'])==0,'trace bound')
    elif tag=='FC_TRACE':
        need(d['outcome'] in ('S','K','P','I','E') if role=='TX' else d['outcome'] in ('R','B'),'trace role outcome');need(uint(d['slot'],(1<<64)-1) and uint(d['count']) and d['outcome']!='E','trace identity');uint(d['ms']);
        if d['outcome'] in ('S','R','B'):prefix(d['prefix'],5)
        else:need(not d['prefix'],'skip prefix')
    elif tag in ('FC_STOP','FC_STALE'):
        need(role=='RX','safety marker role');k='rx_ms' if tag=='FC_STOP' else 'last_valid';v='latency' if tag=='FC_STOP' else 'age';need(elapsed(uint(d['safe_ms']),uint(d[k]))==uint(d[v])<=(50 if tag=='FC_STOP' else 500),'safety deadline')
    elif tag in ('FC_PAUSE','FC_RESUME'):need(role=='TX','pause role');uint(d['ms'])
    elif tag in ('FC_MOCK_FAULT','FC_MOCK_RESTORED','FC_MOCK_CLEAR','FC_TRANSITION'):need(role=='RX','RX marker role');uint(d['ms']);need(d.get('ok','1')=='1','mock clear')
    elif tag.startswith('CAL'):need(role=='TX' and d.get('ok','1')=='1' and d.get('complete','1')=='1','calibration')
    elif 'ms' in d:d['ms']=uint(d['ms'])
    return tag,d

class Monitor:
    """Independent local RX authority, TX remote STATE and actual input freshness."""
    def __init__(self):self.boots={};self.rows={};self.clocks={};self.high={};self.binding={};self.watermarks={}
    def boot(self,role,identity):
        self.boots[role]=identity
        self.binding.pop(role,None)
        for store in (self.rows,self.clocks,self.high,self.watermarks):
            for k in list(store):
                if k[0]==role:store.pop(k)
    def lifecycle(self,role,tag):
        if tag not in ('FC_BEGIN','FC_END'):return
        self.binding.pop(role,None)
        # Preserve boot clock and local event-ID high water across sessions.
        for store in (self.rows,self.watermarks):
            for k in list(store):
                if k[0]==role and not (tag=='FC_END' and k[1]=='FC_OBS_LOCAL' and k in self.rows and self.rows[k][0].get('event')=='end'):store.pop(k)
    def feed(self,role,tag,row,host_ns):
        if tag not in ('FC_OBS_LOCAL','FC_TX_STATE','FC_RX_STATE','FC_TX','FC_RX_INPUT'):return
        need(role in self.boots and row.get('boot',self.boots[role])==self.boots[role],'monitor boot')
        key=role,tag;old=self.clocks.get(key)
        if old:
            need(host_ns>=old[1],'monitor host clock');dt=elapsed(row['ms'],old[0]);
            if not dt and tag!='FC_OBS_LOCAL':return
        if 'mode' in row and row.get('known') and row.get('session'):
            sid=row['session'];need(self.binding.get(role,sid)==sid,'unexpected monitor session');self.binding[role]=sid
            prev=self.watermarks.get(key)
            need(prev is None or (row['generation']>=prev[0] and row['last_seq']>=prev[1]),'state rollback')
            self.watermarks[key]=(row['generation'],row['last_seq'])
        if tag=='FC_OBS_LOCAL':
            prior=self.high.get(key);need(prior is None or row['id']>prior,'local event order');self.high[key]=row['id']
        anchor=old[1] if old and row['ms']==old[0] else host_ns
        self.clocks[key]=(row['ms'],anchor);self.rows[key]=(dict(row),anchor)
    def view(self,role,tag,host_ns):
        if (role,tag) not in self.rows:return None
        row,t=self.rows[role,tag];dt=(host_ns-t)//1_000_000
        if dt<0 or dt>=450 or not row.get('known',row.get('valid',True)) or (row.get('mode') in (2,3) and row['age']+dt>=450):return None
        return dict(row,**({'age':min(MASK,row['age']+dt)} if 'age' in row else {}))
    def render(self,host_ns):
        return self.render_with_expiry(host_ns)[0]
    def render_with_expiry(self,host_ns):
        # Conservative snapshot horizon: the earliest displayed known row.
        # Source observation time and original reported age, never render time.
        lines=['BENCH_ONLY | MOCK HEALTH | VIRTUAL OUTPUT ONLY'];expiries=[]
        for role,tag,label in [('RX','FC_OBS_LOCAL','RX LOCAL ACTUAL'),('TX','FC_TX_STATE','TX REMOTE STATE'),('TX','FC_TX','TX PHYSICAL INPUT'),('RX','FC_RX_INPUT','RX ACCEPTED INPUT')]:
            r=self.view(role,tag,host_ns)
            if r is not None:
                source,t=self.rows[role,tag]
                budget=450-source['age'] if source.get('mode') in (2,3) else 450
                expiries.append(t+budget*1_000_000)
            if r is None:lines.append(label+' UNKNOWN (not observed zero)')
            elif 'mode' in r:lines.append(f"{label} {MODES[r['mode']]} reason={r['reason']} boot={self.boots[role]} session={r['session']:08x} generation={r['generation']} age={r['age']} requested={r['requested']} effective={r['effective']} enable={r['enable']} flags={r['flags']}")
            else:
                axes=' '.join(f'{k}={v:+5}' for k,v in zip(('LX','LY','RX','RY'),r['axes']))
                buttons=' '.join(k+('=ON' if r['buttons']&(1<<i) else '=OFF') for i,k in enumerate(('B1','B2','B3','B4','LSW','RSW')))
                lines.append(f'{label} {axes} | {buttons} | '+(f"slot={r['slot']}" if role=='TX' else f"accepted_seq={r['last_seq']}"))
        return '\n'.join(lines),min(expiries,default=host_ns)

def passive_outcome(rejects, emissions, accepted, old_pair, reset_role, boot):
    """Exact matched prefix, not counter-only or absence-of-acceptance proof.
    Inputs must already be raw-indexed observations within the challenge phase.
    """
    need(reset_role in ROLES and re.fullmatch('[0-9a-f]{64}',old_pair),'challenge identity')
    peer='RX' if reset_role=='TX' else 'TX';k=6 if reset_role=='TX' else 5
    sent={e['prefix'] for e in emissions if e['role']==peer and e['kind']==k and e['pair']==old_pair}
    need(not any(e['role']==reset_role and e['boot']==boot and e['pair']==old_pair for e in accepted),'accepted old frame')
    matches={e['prefix'] for e in rejects if e['role']==reset_role and e['boot']==boot and e['kind']==k and e['pair']==old_pair and e['reason'] in (2,3,4) and e['prefix'] in sent}
    return {'status':'PASS' if matches else 'INCONCLUSIVE','qualifying':len(matches)}


def command_stage(role,cmd,stage,reset_done):
    need(cmd in COMMANDS[role],'command allowlist')
    if cmd.startswith('cal '):need(role=='TX' and stage in ('calibrate','tx_rebind'),'calibration phase')
    if cmd in ('pause','resume'):need(stage=='stop_timeout','pause phase')
    if cmd.startswith('mock '):need(stage=='mock_fault','mock phase')
    if cmd.startswith('obs witness'):need(stage in RESETS and role!=RESETS[stage],'witness peer only')
    if stage in RESETS and not reset_done:need(cmd not in ('end','dump'),'pre-reset end/dump forbidden')
    if cmd in ('begin','bench start','capture'):need(stage in STAGES[2:9],'session phase')


def index_archive_v2(streams,journal,builds,complete=False):
    """Exact raw spans + command acknowledgements + role/boot/phase lifecycle.
    A parsed archive is not by itself an I3 acceptance result.
    """
    keys={(r,d) for r in ROLES for d in ('in','out')}
    need(set(streams)==keys and set(builds)==set(ROLES),'stream identity')
    need(all(type(b) is bytes and len(b)<=MAX_STREAM for b in streams.values()),'stream bound')
    need(type(journal) is list and 0<len(journal)<=MAX_EVENTS,'journal bound')
    for r in ROLES:banner(r,builds[r])
    pos=dict.fromkeys(keys,0);start=dict.fromkeys(keys,0);buf=dict.fromkeys(keys,b'')
    opened=dict.fromkeys(ROLES,False);boot={};boot_seen=set();banner_seen=set();reset_pending=set();resets=[];losses=[];lines=[]
    outstanding={};status_parts={};status_high={};trace={};safe={};local_end={};witness=set();last_ids={};cal_axes={};capture_serial={};capture_active={};monitor=Monitor();last=-1;si=-1
    def stage():return STAGES[si] if si>=0 else None
    def append(r,d,off,end,host,i,line,tag,parsed):
        item={'role':r,'direction':d,'start':off,'end':end,'host_ns':host,'journal_index':i,'stage':stage(),'boot':boot.get(r),'line':line,'tag':tag,'data':parsed};lines.append(item);return item
    for i,e in enumerate(journal):
        need(type(e) is dict and type(e.get('index')) is int and e['index']==i and type(e.get('host_ns')) is int and e['host_ns']>=last>=-1,'journal order')
        last=e['host_ns'];r=e.get('role');kind=e.get('kind')
        if kind=='phase':
            need(r=='HOST' and set(e)=={'index','host_ns','role','kind','phase'} and si+1<len(STAGES) and e['phase']==STAGES[si+1] and not outstanding and not reset_pending and not capture_active,'phase order/pending');si+=1;safe.clear();local_end.clear();continue
        need(r in ROLES and si>=0,'role/phase')
        if kind in ('open','close','reset'):
            need(set(e)=={'index','host_ns','role','kind'},'lifecycle fields')
            if kind=='open':need(not opened[r] and (r not in boot or r in reset_pending),'unexpected reopen');opened[r]=True
            elif kind=='close':
                need(opened[r] and (r in reset_pending or (stage()=='final' and safe.get(r)==(True,True,True) and r not in outstanding)),'unsafe close');opened[r]=False
            else:
                peer='RX' if r=='TX' else 'TX';need(stage() in RESETS and RESETS[stage()]==r and opened[r] and opened[peer] and r not in [x['role'] for x in resets] and not outstanding and not reset_pending and peer in witness,'reset admission')
                rx=monitor.view('RX','FC_OBS_LOCAL',last);tx=monitor.view('TX','FC_TX_STATE',last)
                need(rx and tx and rx['mode']==tx['mode']==3 and rx['phase']==3 and rx['session']==tx['session'] and rx['generation']==tx['generation'],'contemporaneous raw active peer evidence')
                need(r in boot and peer in boot,'reset boot identity');lost=capture_active.pop(r,None)
                if lost is not None:need(lost['edge']=='open' and lost['session']==rx['session'],'reset lost capture lifecycle')
                resets.append(dict(role=r,stage=stage(),old_boot=boot[r],peer_boot=boot[peer],session=rx['session'],generation=rx['generation'],last_seq=rx['last_seq'],host_ns=last,index=i,lost_capture=None if lost is None else dict(role=r,boot=boot[r],id=lost['id'],session=lost['session'])));reset_pending.add(r);banner_seen.discard(r);monitor.boot(r,None);safe.pop(r,None)
                for d in ('in','out'):
                    k=r,d
                    if buf[k]:need(d=='in','partial outbound command at reset');losses.append(dict(role=r,start=start[k],end=pos[k],sha256=sha(buf[k]),stage=stage()));buf[k]=b'';start[k]=pos[k]
            continue
        need(kind=='bytes' and set(e)=={'index','host_ns','role','kind','direction','offset','n','sha256'},'byte fields')
        k=r,e['direction'];need(k in keys and opened[r] and type(e['offset']) is int and e['offset']==pos[k] and type(e['n']) is int and e['n']>0,'byte offset')
        end=pos[k]+e['n'];b=streams[k][pos[k]:end];need(len(b)==e['n'] and sha(b)==e['sha256'],'chunk identity');pos[k]=end;buf[k]+=b
        while b'\n' in buf[k]:
            raw,buf[k]=buf[k].split(b'\n',1);off=start[k];start[k]+=len(raw)+1;raw=raw.removesuffix(b'\r')
            printable=0<len(raw)<=MAX_LINE and all(32<=x<=126 for x in raw)
            line=raw.decode('ascii') if printable else None
            if k[1]=='in' and r in reset_pending and r not in banner_seen and (line is None or not line.startswith('ROLE=')):
                need(len(raw)<=MAX_LINE,'reset noise bound');losses.append(dict(role=r,start=off,end=start[k],sha256=sha(streams[k][off:start[k]]),stage=stage()));continue
            need(printable,'line encoding/limit')
            if k[1]=='out':
                need(r in boot and r not in reset_pending and r not in outstanding,'command lifecycle');command_stage(r,line,stage(),any(x['stage']==stage() for x in resets));outstanding[r]=line
                if line=='status':status_parts[r]={}
                if line=='cal finish':cal_axes[r]=set()
                append(r,'out',off,start[k],last,i,line,'COMMAND',{'command':line});continue
            tag,d=parse(line,r)
            if tag=='ROLE=':
                need(line==banner(r,builds[r]),'exact role build banner')
                if r in banner_seen:need(outstanding.get(r)=='info','unsolicited repeated banner');outstanding.pop(r)
                else:banner_seen.add(r)
                append(r,'in',off,start[k],last,i,line,tag,d);continue
            if tag=='FC_OBS_BOOT':
                need(r in banner_seen and (r not in boot or r in reset_pending) and d['boot'] not in boot_seen,'unexpected/reused boot');boot[r]=d['boot'];boot_seen.add(d['boot']);reset_pending.discard(r);monitor.boot(r,d['boot']);capture_serial.pop(r,None)
                for z in (status_high,last_ids):
                    for key in list(z):
                        if key[0]==r:z.pop(key)
                append(r,'in',off,start[k],last,i,line,tag,d);continue
            need(r in boot and r not in reset_pending and d.get('boot',boot[r])==boot[r],'raw boot binding')
            item=append(r,'in',off,start[k],last,i,line,tag,d);monitor.lifecycle(r,tag);monitor.feed(r,tag,d,last)
            if tag=='FC_OBS_ANCHOR':
                need(outstanding.get(r)==('capture' if d['edge']=='start' else 'end'),'unmatched capture anchor')
                if d['edge']=='start':
                    need(r not in capture_active and d['id']==capture_serial.get(r,0)+1,'capture ID sequence');capture_serial[r]=d['id'];capture_active[r]=dict(id=d['id'],session=d['session'],ms=d['ms'],edge='start')
                else:
                    v=capture_active.get(r);need(v is not None and v['edge']=='open' and (v['id'],v['session'])==(d['id'],d['session']),'capture ID close');v.update(ms=d['ms'],edge='close')
            if tag=='FC_BEGIN':need(r not in capture_active,'begin during capture')
            if tag in ('FC_OBS_REJECT','FC_OBS_EMIT'):
                q=r,tag;need(d['id']>last_ids.get(q,0),'duplicate/reverse witness');last_ids[q]=d['id']
            if tag=='FC_BEGIN' or (tag=='FC_OBS_LOCAL' and (d['phase']!=0 or d['session'])) or (tag=='FC_TX_STATE' and d['known']) or (tag=='FC_STATUS' and d['phase']!=0):
                safe.pop(r,None);local_end.pop(r,None)
            if tag in ('FC_OBS_AUTH','FC_OBS_KIND','FC_OBS_TICK','FC_OBS_EMIT_STATUS','FC_OBS_LOG','FC_OBS_INGRESS'):
                need(outstanding.get(r)=='status','unmatched diagnostic status');parts=status_parts[r];key=(tag,d.get('kind',0));need(key not in parts,'duplicate status part');parts[key]=d
            if tag=='FC_STATUS':
                need(outstanding.get(r)=='status','unmatched status');parts=status_parts.pop(r)
                req={('FC_OBS_AUTH',0),('FC_OBS_EMIT_STATUS',0)}|{('FC_OBS_KIND',j) for j in range(1,7)}|({('FC_OBS_TICK',0)} if r=='RX' else set());need(set(parts) in (req,req|{('FC_OBS_LOG',0)},req|{('FC_OBS_LOG',0),('FC_OBS_INGRESS',0)}),'incomplete diagnostic status')
                a=parts['FC_OBS_AUTH',0];vals=tuple(v for j in range(1,7) for v in parts['FC_OBS_KIND',j]['values']);need(sum(vals)==a['auth'] and a['phase']==d['phase'],'terminal outcome conservation')
                ingress=parts.get(('FC_OBS_INGRESS',0));previous=status_high.get((r,'ingress'))
                if ingress is not None:
                    need(ingress['drained']==a['examined']+a['unexamined'],'independent drained/auth conservation')
                    iv=tuple(ingress[k] for k in ('received','enqueued','dropped','drained'));need(previous is None or all(x<=y for x,y in zip(previous,iv)),'ingress counter reversal');status_high[r,'ingress']=iv
                else:need(previous is None,'ingress evidence removed')
                epart=parts['FC_OBS_EMIT_STATUS',0];tpart=parts.get(('FC_OBS_TICK',0));counters=(a['examined'],a['auth'],a['open_failed'],a['unexamined'],*vals,epart['total'],*((tpart['calls'],tpart['max_us'],*tpart['kinds']) if tpart else ()))
                old=status_high.get((r,'counters'));need(old is None or all(x<=y for x,y in zip(old,counters)),'boot counter reversal');status_high[r,'counters']=counters;item['diagnostics']=dict(auth=a,kind_values=vals,emit=epart,tick=tpart,log=parts.get(('FC_OBS_LOG',0)),ingress=ingress)
                if safe.get(r,(False,False,False))[0] and d['phase']==0 and not d['pending'] and not epart['pending'] and not a['pending'] and not epart['stored'] and (ingress is None or not ingress['pending']):safe[r]=(True,True,safe[r][2])
            if tag=='FC_OBS_LOCAL' and d['event']=='end':
                need(outstanding.get(r)=='end','unsolicited local end');local_end[r]=item['journal_index']
            if tag=='FC_CAPTURE':
                if r in capture_active:
                    v=capture_active[r];need(v['edge']=='start' and v['ms']==d['ms'],'capture anchor clock/lifecycle');v['edge']='open'
                else:need(r not in capture_serial,'missing capture start anchor')
                safe[r]=(False,False,False)
            if tag=='FC_END':
                if r in capture_active:
                    v=capture_active.pop(r);need(v['edge']=='close' and v['ms']==d['ms'],'capture anchor clock/close lifecycle')
                need(r=='TX' or r in local_end,'missing actual RX end snapshot');safe[r]=(True,False,False);local_end.pop(r,None);witness.discard(r)
            if tag=='FC_TRACE_BEGIN':need(outstanding.get(r)=='dump' and r not in trace,'trace begin lifecycle');trace[r]=[uint(d['count']),0]
            if tag=='FC_TRACE':need(r in trace and trace[r][1]<trace[r][0],'trace record overflow');trace[r][1]+=1
            if tag=='FC_TRACE_END':need(r in trace and trace[r][0]==trace[r][1]==uint(d['count']),'trace count reconciliation');trace.pop(r);need(safe.get(r,(False,False,False))[0],'dump before end');safe[r]=(True,safe[r][1],True)
            if tag=='FC_OBS_WITNESS_START':witness.add(r)
            if tag=='FC_OBS_WITNESS_END':witness.discard(r)
            if tag=='CAL':
                need(outstanding.get(r)=='cal finish','unmatched calibration axis');axis=uint(d['axis'],3);need(axis not in cal_axes[r] and uint(d['low'],4095)<uint(d['center'],4095)<uint(d['high'],4095),'calibration axis');cal_axes[r].add(axis)
            if tag=='CAL_RESULT':need(cal_axes.get(r)==set(range(4)),'incomplete calibration');cal_axes.pop(r)
            if tag in set(ACK.values())-{'ROLE='}:
                need(r in outstanding and ACK[outstanding[r]]==tag,'unmatched command acknowledgment '+tag);outstanding.pop(r)
        need(len(buf[k])<=MAX_LINE+1,'partial line bound')
    need(all(pos[k]==len(streams[k]) for k in keys),'uncovered bytes')
    if complete:
        need(si==len(STAGES)-1 and len(resets)==2 and not outstanding and not reset_pending and not capture_active and not trace and not any(opened.values()) and not any(buf.values()),'incomplete lifecycle')
    result=dict(status='HOLD',hardware_acceptance=False,lines=lines,resets=resets,losses=losses,outstanding=outstanding,stage=stage(),monitor=monitor)
    if complete:
        from obs_semantic import verify_all
        result['semantic']=verify_all(result)
    return result


class FakeTransport:
    """Offline scripted transport; no serial port or real reset methods."""
    def __init__(self,script):self.script=list(script);self.writes=[]
    def exchange(self,role,command):
        need(self.script and self.script[0][:2]==(role,command),'unexpected fake transport command')
        _,_,chunks=self.script.pop(0);self.writes.append((role,command));return chunks

class FakeRunner:
    """Continuous journal across phases. Every command is acknowledged from raw bytes.
    Production physical transport is intentionally not released by this source GO.
    """
    def __init__(self,transport,builds,strict=False):
        need(type(transport) is FakeTransport,'fake transport only');self.transport=transport;self.builds=builds;self.streams={(r,d):b'' for r in ROLES for d in ('in','out')};self.events=[];self.stopped=False;self.strict=strict
    def _event(self,role,kind,host_ns,**kw):
        need(not self.stopped,'terminal runner');self.events.append(dict(index=len(self.events),host_ns=host_ns,role=role,kind=kind,**kw))
    def _check(self,complete=False):
        try:return index_archive_v2(self.streams,self.events,self.builds,complete)
        except (ValueError,KeyError,TypeError):self.stopped=True;raise
    def phase(self,name,host_ns):
        try:
            if self.strict and self.events:
                from obs_semantic import verify_through
                previous=self._check();verify_through(previous,previous['stage'])
            self._event('HOST','phase',host_ns,phase=name);self._check()
        except (ValueError,KeyError,TypeError):self.stopped=True;raise
    def lifecycle(self,role,kind,host_ns):self._event(role,kind,host_ns);self._check()
    def bytes(self,role,direction,raw,host_ns):
        k=role,direction;self._event(role,'bytes',host_ns,direction=direction,offset=len(self.streams[k]),n=len(raw),sha256=sha(raw));self.streams[k]+=raw;return self._check()
    def command(self,role,command,host_ns):
        try:
            self.bytes(role,'out',(command+'\n').encode(),host_ns)
            chunks=self.transport.exchange(role,command);need(len(chunks)<=128,'bounded fake response')
            for t,r,b in chunks:self.bytes(r,'in',b,t)
            result=self._check();need(role not in result['outstanding'],'missing command ack');return result
        except (ValueError,KeyError,TypeError):self.stopped=True;raise
    def finish(self):
        try:
            need(not self.stopped and not self.transport.script,'unconsumed fake script or terminal runner');return self._check(True)
        except (ValueError,KeyError,TypeError):self.stopped=True;raise
    def save_private_archive(self,folder):
        import json
        from pathlib import Path
        root=Path(folder);root.mkdir(parents=True,exist_ok=False)
        manifest={}
        for (r,d),raw in self.streams.items():
            name=r+'_'+d+'.raw';(root/name).write_bytes(raw);manifest[name]={'bytes':len(raw),'sha256':sha(raw)}
        (root/'journal.json').write_text(json.dumps({'streams':manifest,'events':self.events,'builds':self.builds,'stopped':self.stopped},indent=2),encoding='utf-8')

if __name__=='__main__':
    print('OBS1 HELD: offline parser/fake transport only; no physical launcher or build authorization')
    raise SystemExit(2)
