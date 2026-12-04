"""Shared offline-qualified operator engine. No physical release in OBS1/2.
The serial backend is constructed only by a separately authorized future entry
point. It does not perform reset, ARM, pilot or replay commands.
"""
import json
import argparse
import os
import threading
import time
from pathlib import Path
from obs_runtime import ROLES, STAGES, RESETS, ACK, MAX_STREAM, MAX_EVENTS, need, sha, index_archive_v2
from obs_bound_runner import audit, COMMAND_SECONDS, NS
from obs_reopen import reopen, MAX_JOURNAL_BYTES

POLL_NS=10_000_000
IDENTITY_FIELDS={'port','vid','pid','serial','location','interface'}


def identity(meta):
    need(type(meta) is dict and set(meta)==IDENTITY_FIELDS,'device metadata schema')
    need(type(meta['port']) is str and bool(meta['port']) and type(meta['vid']) is int and 0<meta['vid']<=65535 and type(meta['pid']) is int and 0<meta['pid']<=65535,'device port/VID/PID')
    need(type(meta['location']) is str and bool(meta['location']),'stable USB topology required')
    need(all(meta[k] is None or (type(meta[k]) is str and bool(meta[k])) for k in ('serial','interface')),'device serial/interface')
    return json.dumps(meta,sort_keys=True,separators=(',',':'))


def select_device(devices,expected):
    key=identity(expected);matches=[x for x in devices if x.get('port')==expected['port']]
    need(len(matches)==1 and identity(matches[0])==key,'missing/ambiguous/substituted device')
    return dict(matches[0])


class SerialBackend:
    """Concrete nonblocking backend, dependency injected for qualification.
    Production construction below is HELD before importing pyserial. The caller
    must not use this class directly for physical admission.
    """
    def __init__(self,enumerate_devices,serial_factory,permit):
        self.enumerate_devices=enumerate_devices;self.serial_factory=serial_factory;self.permit=permit;self.handles={};self.meta={}
    def open(self,role,expected):
        self.permit();need(role not in self.handles,'serial role already open');before=select_device(self.enumerate_devices(),expected)
        s=self.serial_factory(port=None,baudrate=115200,timeout=0,write_timeout=0,exclusive=True)
        s.dtr=False;s.rts=False;s.port=before['port'];s.open()
        try:
            need(s.port==before['port'] and s.is_open and not s.dtr and not s.rts,'serial handle identity/line state')
            after=select_device(self.enumerate_devices(),expected);need(after==before,'device changed during open')
        except BaseException:s.close();raise
        self.handles[role]=s;self.meta[role]=after;return dict(after)
    def observed(self,role):
        self.permit();s=self.handles[role];need(s.is_open and s.port==self.meta[role]['port'] and not s.dtr and not s.rts,'serial handle changed');return dict(self.meta[role])
    def read(self,role,limit):self.observed(role);return self.handles[role].read(limit)
    def write(self,role,data):self.observed(role);return self.handles[role].write(data)
    def close(self,role):self.observed(role);self.handles[role].close();self.handles.pop(role);self.meta.pop(role)


def physical_entrypoint(receipt_path=None):
    # No current Owner receipt. Deny before importing any device API.
    need(receipt_path is not None,'I2/I3 PHYSICAL OPERATOR HELD: separate exact authorization required')
    return launch_physical(receipt_path)


class OperatorEngine:
    def __init__(self,backend,clock,operator,builds,expected_ports,reset_modes=None):
        need(set(expected_ports)==set(ROLES),'role device inventory');self.expected={r:dict(v) for r,v in expected_ports.items()};self.expected_keys={r:identity(v) for r,v in self.expected.items()};need(len(set(self.expected_keys.values()))==2 and len({v['port'] for v in self.expected.values()})==2,'duplicate role identity')
        self.reset_modes=dict(reset_modes or {r:'reenumerate' for r in ROLES});need(set(self.reset_modes)==set(ROLES) and all(x in ('same_handle','reenumerate') for x in self.reset_modes.values()),'reset policy');self.backend=backend;self.clock=clock;self.operator=operator;self.builds=dict(builds);self.streams={(r,d):b'' for r in ROLES for d in ('in','out')};self.events=[];self.bound=[];self.timeline=[];self.opened={};self.epoch=dict.fromkeys(ROLES,0);self.stopped=False;self.phase_name=None;self.last_ns=-1;self.cached=None;self.cached_n=-1
    def now(self):
        t=self.clock.now_ns();need(type(t) is int and t>=self.last_ns,'operator clock reversal');self.last_ns=t;return t
    def note(self,kind,**kw):
        need(len(self.timeline)<MAX_EVENTS,'operator timeline bound');self.timeline.append(dict(kind=kind,host_ns=self.now(),event_count=len(self.events),**kw))
    def check(self,complete=False,now=None):
        if complete or self.cached_n!=len(self.events):
            self.cached=index_archive_v2(self.streams,self.events,self.builds,complete);self.cached_n=len(self.events)
        result=self.cached;result['transport']=audit(self.events,result['lines'],self.bound,self.expected_keys,complete,now=now)
        # Additional host upper ceilings, never substitutes for local safety ms.
        if self.phase_name in STAGES[2:9]:
            lines=[x for x in result['lines'] if x['stage']==self.phase_name];t=self.last_ns if now is None else now
            starts=[x for x in lines if x['tag']=='COMMAND' and x['data']['command']=='bench start'];begins=[x for x in lines if x['tag']=='COMMAND' and x['data']['command']=='begin'];ready=[x for x in lines if x['tag']=='FC_OBS_LOCAL' and x['data']['event']=='ready']
            if starts:need((ready[0]['host_ns'] if ready else t)-starts[0]['host_ns']<=10*NS,'admission timeout')
            if begins:need((ready[0]['host_ns'] if ready else t)-begins[0]['host_ns']<=2*NS,'handshake timeout')
            caps=[x for x in lines if x['tag']=='FC_CAPTURE'];ends=[x for x in lines if x['tag']=='FC_END'];resets=[x for x in result['resets'] if x['stage']==self.phase_name]
            if caps:
                # Reset-side volatile capture intentionally ends at reset notice;
                # retained peer remains bounded until its actual end.
                limit=(23 if self.phase_name=='stop_timeout' else 25.5)*NS
                for cap in caps:
                    terminal=[x['host_ns'] for x in ends if x['role']==cap['role']]+[x['host_ns'] for x in resets if x['role']==cap['role']]
                    need((terminal[0] if terminal else t)-cap['host_ns']<=limit,'capture host timeout')
        return result
    def event(self,role,kind,observed=None,**kw):
        need(not self.stopped and len(self.events)<MAX_EVENTS,'terminal/event bound');t=self.now();e=dict(index=len(self.events),host_ns=t,role=role,kind=kind,**kw);self.events.append(e);self.bound.append(observed);return self.check(now=t)
    def observed(self,role):
        actual=identity(self.backend.observed(role));need(actual==self.expected_keys[role] and role in self.opened,'observed handle identity');return dict(port=actual,epoch=self.epoch[role])
    def phase(self,name):
        if self.events:
            from obs_semantic import verify_through
            result=self.check();verify_through(result,result['stage'])
        self.phase_name=name;return self.event('HOST','phase',phase=name)
    def open(self,role):
        need(not self.stopped and role not in self.opened,'already open or terminal');t=self.now();e=dict(index=len(self.events),host_ns=t,role=role,kind='open');o=dict(port=self.expected_keys[role],epoch=self.epoch[role]+1)
        r=index_archive_v2(self.streams,self.events+[e],self.builds);audit(self.events+[e],r['lines'],self.bound+[o],self.expected_keys,now=t)
        meta=self.backend.open(role,self.expected[role]);actual=identity(meta);need(actual==self.expected_keys[role],'open identity');self.epoch[role]+=1;self.opened[role]=actual;return self.event(role,'open',self.observed(role))
    def proposed_lifecycle(self,role,kind):
        # Validate safe close/live reset BEFORE the real backend/operator step.
        need(not self.stopped,'terminal operator');t=self.now();e=dict(index=len(self.events),host_ns=t,role=role,kind=kind);o=self.observed(role)
        r=index_archive_v2(self.streams,self.events+[e],self.builds);audit(self.events+[e],r['lines'],self.bound+[o],self.expected_keys,now=t);return o
    def close(self,role):
        o=self.proposed_lifecycle(role,'close');self.backend.close(role);self.opened.pop(role);return self.event(role,'close',o)
    def reset_notice(self,role):
        o=self.proposed_lifecycle(role,'reset');return self.event(role,'reset',o)
    def reset_episode(self,role,mode,timeout_s):
        need(self.reset_modes[role]==mode and RESETS.get(self.phase_name)==role,'authorized reset mode')
        self.reset_notice(role)
        if mode=='reenumerate':self.close(role)
        action='TX_NORMAL_RESET_B2_EN_RELEASE' if role=='TX' else 'RX_NORMAL_RESET'
        self.prompt(action,timeout_s)
        if mode=='reenumerate':self.open(role)
        # No backend reset call. A missing actual boot is caught by the same
        # reset-start deadline, including the operator and reopen time.
    def record(self,role,direction,raw):
        need(type(raw) is bytes and 0<len(raw)<=8192,'transport chunk bound');k=role,direction;off=len(self.streams[k]);need(off+len(raw)<=MAX_STREAM,'raw stream bound');self.streams[k]+=raw;return self.event(role,'bytes',dict(port=identity(self.backend.observed(role)),epoch=self.epoch[role]),direction=direction,offset=off,n=len(raw),sha256=sha(raw))
    def poll(self):
        need(not self.stopped,'terminal operator');self.note('poll')
        for r in ROLES:
            if r in self.opened:
                self.observed(r);raw=self.backend.read(r,8192);need(type(raw) is bytes,'read type');self.now()
                if raw:self.record(r,'in',raw)
        return self.check(now=self.now())
    def wait_until(self,until):
        need(type(until) is int and until>=self.now(),'wait deadline')
        while self.now()<until:self.poll();self.clock.wait_until(min(until,self.now()+POLL_NS))
        return self.poll()
    def until(self,predicate,ms):
        deadline=self.now()+ms*1_000_000
        while True:
            result=self.poll()
            if predicate(result):return result
            need(self.now()<deadline,'operator observation timeout');self.clock.wait_until(min(deadline,self.now()+POLL_NS))
    def wait_boot(self,role):
        return self.until(lambda r:role in r['monitor'].boots and r['monitor'].boots[role] is not None,10000)
    def wait_ready(self):
        def ready(r):
            m=r['monitor'];rx=m.view('RX','FC_OBS_LOCAL',self.now());tx=m.view('TX','FC_TX_STATE',self.now())
            return rx and tx and rx['phase']==3 and rx['mode']==tx['mode']==1 and rx['session']==tx['session']
        return self.until(ready,2000)
    def wait_capture_min(self,ms):
        r=self.check();v=[x for x in r['lines'] if x['stage']==self.phase_name and x['role']=='TX' and x['tag']=='FC_CAPTURE'];need(len(v)==1 and type(ms) is int and 10000<=ms<=15000,'capture pacing');return self.wait_until(max(self.now(),v[0]['host_ns']+ms*1_000_000))
    def wait_ms(self,ms):
        need(type(ms) is int and 0<=ms<=60000,'operator wait bound');return self.wait_until(self.now()+ms*1_000_000)
    def command(self,role,cmd):
        # Admission check on hypothetical complete command before sending any
        # bytes. Actual evidence is recorded only for bytes really written.
        need(not self.stopped and role in self.opened and cmd in ACK,'operator command');raw=(cmd+'\n').encode();k=role,'out';t=self.now();o=self.observed(role);e=dict(index=len(self.events),host_ns=t,role=role,kind='bytes',direction='out',offset=len(self.streams[k]),n=len(raw),sha256=sha(raw));ss=dict(self.streams);ss[k]+=raw
        r=index_archive_v2(ss,self.events+[e],self.builds);audit(self.events+[e],r['lines'],self.bound+[o],self.expected_keys,now=t)
        deadline=t+COMMAND_SECONDS[cmd]*NS;offset=0
        while offset<len(raw):
            need(self.now()<=deadline,'write timeout');n=self.backend.write(role,raw[offset:]);need(type(n) is int and 0<=n<=len(raw)-offset,'write progress');self.now();need(self.now()<=deadline,'write timeout')
            if n:self.record(role,'out',raw[offset:offset+n]);offset+=n
            else:self.poll();self.clock.wait_until(min(deadline+1,self.now()+POLL_NS))
        while True:
            result=self.poll()
            if role not in result['outstanding']:return result
            need(self.now()<deadline,'command timeout');self.clock.wait_until(min(deadline,self.now()+POLL_NS))
    def prompt(self,action,timeout_s):
        need(not self.stopped and type(timeout_s) is int and 0<timeout_s<=60,'operator prompt bound');deadline=self.now()+timeout_s*NS;self.note('operator_request',action=action,deadline_ns=deadline);self.operator.request(action)
        while True:
            self.poll();answer=self.operator.poll(action)
            if answer is not None:need(answer is True,'operator declined');self.note('operator_confirm',action=action);return
            need(self.now()<deadline,'operator timeout');self.clock.wait_until(min(deadline,self.now()+POLL_NS))
    def execute(self,steps):
        # Steps are held operator plan, not a source of raw input. Only backend
        # reads generate evidence; no raw injection method in the plan API.
        allowed={'phase':self.phase,'open':self.open,'close':self.close,'reset_notice':self.reset_notice,'reset_episode':self.reset_episode,'command':self.command,'wait_until':self.wait_until,'wait_ms':self.wait_ms,'wait_boot':self.wait_boot,'wait_ready':self.wait_ready,'wait_capture_min':self.wait_capture_min,'prompt':self.prompt}
        try:
            need(not self.stopped,'terminal operator')
            for method,*args in steps:need(method in allowed,'operator plan action');allowed[method](*args)
            result=self.check(True,self.now());self.note('finish');return result
        except BaseException as exc:
            self.stopped=True
            try:self.note('terminal',reason=str(exc)[:160] if isinstance(exc,ValueError) else type(exc).__name__)
            except BaseException:
                if len(self.timeline)<MAX_EVENTS:self.timeline.append(dict(kind='terminal',host_ns=self.last_ns,event_count=len(self.events),reason=type(exc).__name__,clock_valid=False))
            raise
    def save(self,folder):
        root=Path(folder);root.mkdir(parents=True,exist_ok=False);raw=root/'raw';raw.mkdir();manifest={}
        for (r,d),b in self.streams.items():
            name=r+'_'+d+'.raw';(raw/name).write_bytes(b);manifest[name]=dict(bytes=len(b),sha256=sha(b))
        journal=json.dumps(dict(streams=manifest,events=self.events,builds=self.builds,stopped=self.stopped),indent=2).encode();(raw/'journal.json').write_bytes(journal)
        transport=json.dumps(dict(schema='OBS_OPERATOR_TRANSPORT_V1',journal_sha256=sha(journal),observations=self.bound),indent=2).encode();(root/'transport.json').write_bytes(transport)
        (root/'timeline.json').write_text(json.dumps(dict(schema='OBS_OPERATOR_TIMELINE_V1',transport_sha256=sha(transport),events=self.timeline),indent=2),encoding='utf-8')


def reopen_operator(folder,builds,expected_ports,complete=True):
    root=Path(folder);need(root.is_dir() and not root.is_symlink() and set(p.name for p in root.iterdir())=={'raw','transport.json','timeline.json'},'operator archive inventory')
    def read(p):
        need(p.is_file() and not p.is_symlink() and p.stat().st_size<=MAX_JOURNAL_BYTES,'operator archive bound');return p.read_bytes()
    j=read(root/'raw/journal.json');t=read(root/'transport.json');m=json.loads(t);timeline=json.loads(read(root/'timeline.json'));need(m['schema']=='OBS_OPERATOR_TRANSPORT_V1' and m['journal_sha256']==sha(j) and timeline['schema']=='OBS_OPERATOR_TIMELINE_V1' and timeline['transport_sha256']==sha(t),'operator archive identity')
    raw=json.loads(j);events=raw['events'];last=-1;count=0;pending=None;deadline=None
    need(set(raw['streams'])=={r+'_'+d+'.raw' for r in ROLES for d in ('in','out')},'operator raw inventory')
    for name,item in raw['streams'].items():
        b=read(root/'raw'/name);need(len(b)==item['bytes'] and sha(b)==item['sha256'],'operator raw identity')
    for e in timeline['events']:
        need(e['host_ns']>=last and count<=e['event_count']<=len(events),'operator timeline order');last=e['host_ns'];count=e['event_count']
        if count:need(events[count-1]['host_ns']<=last,'operator timeline raw order')
        if e['kind']=='operator_request':need(pending is None and e['host_ns']<e['deadline_ns']<=e['host_ns']+60*NS,'operator overlap/deadline');pending=e['action'];deadline=e['deadline_ns']
        elif e['kind']=='operator_confirm':need(pending==e['action'] and e['host_ns']<=deadline,'operator confirmation/deadline');pending=None;deadline=None
        else:need(e['kind'] in ('poll','terminal','finish'),'operator timeline kind')
    if not complete:
        need(raw['stopped'] and timeline['events'] and timeline['events'][-1]['kind']=='terminal','not terminal evidence');return dict(status='TERMINAL_ARCHIVE_INTEGRITY',hardware_acceptance=False,reason=timeline['events'][-1]['reason'])
    need(not raw['stopped'] and pending is None and timeline['events'] and timeline['events'][-1]['kind']=='finish' and count==len(events),'terminal/incomplete operator archive')
    result=reopen(root/'raw',builds);keys={r:identity(v) for r,v in expected_ports.items()};result['transport']=audit(events,result['lines'],m['observations'],keys,True,now=last)
    # Recheck actual poll deadlines against the prefix observed at that poll.
    for e in timeline['events']:
        if e['kind']=='poll':
            n=e['event_count'];audit(events[:n],[x for x in result['lines'] if x['journal_index']<n],m['observations'][:n],keys,now=e['host_ns'])
    return result


# Fixed held recipe. Human prompts are not pilot commands. The final exact
# physical schedule and USB/open behavior must be independently approved at I2.
PROMPTS={
    'CAL_CENTER':'Release all buttons and center both sticks; confirm.',
    'CAL_SWEEP':'Sweep all four axes to extremes, then center and release; confirm.',
    'NEUTRAL':'Center all axes, release all buttons and keep neutral through both capture acknowledgments; confirm.',
    'NORMAL':'Neutral >=500ms, B1 hold >=1000ms and release; throttle up, steer both directions, release throttle; remain neutral; confirm.',
    'ARM_MOTION':'Neutral >=500ms, B1 hold >=1000ms and release; move throttle/steer; confirm while moving.',
    'STOP_RECOVER_REARM':'Press B4 STOP during motion, release; neutral >=500ms, then new B1 hold >=1000ms and release, move again; confirm.',
    'NEUTRAL_RESUME':'Center sticks and release all buttons; hold neutral through resume; confirm.',
    'REARM_MOTION':'Neutral >=500ms, new B1 hold >=1000ms and release, then motion; confirm.',
    'MOCK_NEUTRAL':'Center sticks and release all buttons, keep neutral; confirm.',
    'TX_NORMAL_RESET_B2_EN_RELEASE':'Reset TX normally: hold B2 during EN, release B2 after EN; do not press B4/BOOT. Leave RX connected. Confirm once reset performed.',
    'RX_NORMAL_RESET':'Perform one normal RX RESET only; leave TX connected. Confirm once reset performed.',
}


def held_plan(reset_modes):
    p=[]
    def add(*x):p.append(list(x))
    def cmd(r,c):add('command',r,c)
    def prompt(a,t):add('prompt',a,t)
    def calibrate():prompt('CAL_CENTER',10);cmd('TX','cal center');prompt('CAL_SWEEP',20);cmd('TX','cal finish')
    def begin():
        cmd('RX','bench start');cmd('TX','begin');add('wait_ready');cmd('TX','status');cmd('RX','status');prompt('NEUTRAL',3);cmd('RX','capture');cmd('TX','capture')
    def end_both():
        cmd('TX','end');cmd('RX','end')
        for r in ROLES:cmd(r,'status');cmd(r,'dump')
    add('phase','admit')
    for r in ROLES:add('open',r)
    for r in ROLES:add('wait_boot',r)
    add('phase','calibrate');calibrate()
    for phase in STAGES[2:9]:
        add('phase',phase)
        if phase=='tx_rebind':calibrate()
        begin()
        if phase=='normal':prompt('NORMAL',13);add('wait_capture_min',10500);end_both()
        elif phase=='stop_timeout':
            prompt('ARM_MOTION',5);prompt('STOP_RECOVER_REARM',6);cmd('TX','pause');prompt('NEUTRAL_RESUME',2);add('wait_ms',2100);cmd('TX','resume');prompt('REARM_MOTION',5);end_both()
        elif phase=='mock_fault':
            prompt('ARM_MOTION',5);cmd('RX','mock fault');prompt('MOCK_NEUTRAL',2);cmd('RX','mock restore');add('wait_ms',600);cmd('RX','mock clear');prompt('REARM_MOTION',5);end_both()
        elif phase in RESETS:
            r=RESETS[phase];peer='RX' if r=='TX' else 'TX';prompt('ARM_MOTION',5);cmd(peer,'status');cmd(peer,'obs witness');add('reset_episode',r,reset_modes[r],5);add('wait_boot',r);add('wait_ms',600);cmd(r,'status');cmd(peer,'obs witness end');cmd(peer,'end');cmd(peer,'status');cmd(peer,'dump')
        else:prompt('ARM_MOTION',5);end_both()
    add('phase','final');end_both()
    for r in ROLES:add('close',r)
    return p


class RealClock:
    def now_ns(self):return time.monotonic_ns()
    def wait_until(self,t):time.sleep(max(0,(t-self.now_ns())/NS))


class ConsoleOperator:
    def __init__(self):self.answers={};self.active=None
    def request(self,action):
        need(action in PROMPTS and self.active is None,'operator prompt identity');self.active=action
        def read():
            try:self.answers[action]=input(PROMPTS[action]+' Type YES: ').strip()=='YES'
            except (EOFError,OSError):self.answers[action]=False
        threading.Thread(target=read,daemon=True).start()
    def poll(self,action):
        if action not in self.answers:return None
        self.active=None;return self.answers.pop(action)


def launch_physical(receipt_path):
    # Proposed local trust contract, deliberately no receipt/approval issuer.
    # A future I2/I3 review must freeze this exact contract and actual identities.
    from obs3_production import E, common, collect_source, read_json, exclusive, sha as file_sha
    from obs3_admission import digest, hexid
    repo=Path(__file__).resolve().parents[4];root=common(repo)/'task004_private';need(root.is_dir() and not root.is_symlink(),'physical ledger root')
    receipt_path=Path(receipt_path);need(not receipt_path.is_symlink() and receipt_path.resolve()==root/'I3_RECEIPT.json','canonical physical receipt')
    release=read_json(root/'I3_EXTERNAL_RELEASE.json');receipt=read_json(receipt_path);i2=read_json(root/'I2_ARTIFACT_ACCEPTANCE.json')
    fields={'schema','scope','head','tree','source_sha256','roles','ports','reset_modes','plan_sha256','i2_sha256','os_open_behavior_accepted','sa_review','owner_go'}
    need(set(release)==fields and release['schema']=='I3_EXTERNAL_RELEASE_V1' and release['scope']=='TASK004_USB_ONLY_VIRTUAL_BENCH' and release['os_open_behavior_accepted'] is True,'physical release schema')
    core={k:v for k,v in release.items() if k!='owner_go'};need(release['owner_go']=='I3_GO '+release['head']+' '+digest(core) and bool(release['sa_review']),'exact physical Owner/SA GO')
    need(receipt==dict(schema='I3_ONE_USE_V1',status='NEW',release_sha256=digest(release),head=release['head']),'physical receipt identity')
    source=collect_source(repo,release['head']);need(source['tree']==release['tree'] and digest(source)==release['source_sha256'],'physical source identity')
    need(file_sha(root/'I2_ARTIFACT_ACCEPTANCE.json')==release['i2_sha256'] and i2.get('schema')=='I2_ARTIFACT_ACCEPTANCE_V1' and i2.get('head')==release['head'] and i2.get('status')=='I2_ACCEPTED' and i2.get('rx_single_slot_risk_accepted') is True and i2.get('roles')==release['roles'],'I2 acceptance')
    need(set(release['roles'])==set(ROLES) and set(release['ports'])==set(ROLES) and set(release['reset_modes'])==set(ROLES),'physical role inventory')
    builds={}
    for r in ROLES:
        v=release['roles'][r];need(set(v)=={'build_sha','binary_sha256'} and v['build_sha']==release['head'] and hexid(v['binary_sha256'],64),'role artifact identity');p=repo/E/'.pio/build'/('fcl_'+r.lower())/'firmware.bin';need(p.is_file() and file_sha(p)==v['binary_sha256'],'role binary identity');builds[r]=v['build_sha'];identity(release['ports'][r])
    plan=held_plan(release['reset_modes']);need(digest(plan)==release['plan_sha256'],'physical plan identity')
    # Exclusive namespace is consumed BEFORE any serial import or enumeration.
    ledger=root/'I3_ONE_USE';ledger.mkdir(exist_ok=False);exclusive(ledger/'receipt.json',receipt);engine=None
    try:
        import serial
        from serial.tools import list_ports
        def enumerate_devices():return [dict(port=p.device,vid=p.vid,pid=p.pid,serial=p.serial_number,location=p.location,interface=p.interface) for p in list_ports.comports()]
        def permit():need(not (ledger/'STOP.json').exists() and not (ledger/'COMPLETE.json').exists() and read_json(ledger/'receipt.json')==receipt,'terminal physical lease')
        backend=SerialBackend(enumerate_devices,serial.Serial,permit);engine=OperatorEngine(backend,RealClock(),ConsoleOperator(),builds,release['ports'],release['reset_modes']);result=engine.execute(plan);engine.save(ledger/'archive');exclusive(ledger/'COMPLETE.json',dict(status=result['semantic']['status'],hardware_acceptance=False));return result
    except BaseException:
        if engine is not None and not (ledger/'archive').exists():engine.save(ledger/'archive')
        exclusive(ledger/'STOP.json',dict(status='CONSUMED_STOP'));raise


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--receipt');a=p.parse_args()
    try:physical_entrypoint(a.receipt)
    except (ValueError,OSError,KeyError,TypeError):print('I2/I3 PHYSICAL OPERATOR HELD OR STOP');raise SystemExit(2)
