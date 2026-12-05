"""Deterministic fake serial campaign. No hardware, keys, HMAC tags or live injection."""
import copy
import tempfile
import unittest
from pathlib import Path
from obs_runtime import FakeRunner, FakeTransport, STAGES, MASK, banner, index_archive_v2, sha
from obs_reopen import reopen
from test_obs_runtime import BUILDS, local

ROLES=('TX','RX')

def wire(kind,sid,gen,seq,axes=(0,0,0,0),bits=0):
    w=bytearray(80);w[:4]=bytes((0x7e,0xb3,1,kind));w[4:20]=bytes([sid])*16;w[20:36]=bytes([sid+32])*16
    def put(i,n,v):w[i:i+n]=v.to_bytes(n,'little',signed=v<0)
    put(36,8,gen);put(44,4,seq)
    if kind==5:
        w[48:52]=b'\x7e\xb2\x01\x01';put(52,4,sid);put(56,4,seq);w[60:64]=b'\x04\x06\x03\x00'
        for i,v in enumerate(axes):put(64+2*i,2,v)
        put(72,2,bits)
    elif kind==4:put(48,4,sid)
    else:put(48,4,sid);put(56,4,MASK);w[63]=1
    return w.hex()

class Campaign:
    def __init__(self,exposure=True,leading=0):
        self.exposure=exposure;self.leading=leading;self.t=0;self.host=0;self.actions=[];self.script=[];self.boot_n=0;self.boot={};self.origin={};self.capture_id={};self.capturing={};self.tx_gen=0;self.state_seq=0;self.counts={};self.emit={};self.sent={};self.skip={};self.pause={};self.trace={};self.slots={};self.gen=0;self.lid=0;self.sid=0
    def h(self):self.host=max(self.host+1_000_000,self.t*1_000_000);return self.host
    def ms(self,r):return self.t-self.origin[r]+(123 if r=='TX' else 10123)
    def event(self,method,*args):self.actions.append((method,*args,self.h()))
    def raw(self,r,*lines):self.event('bytes',r,'in',('\n'.join(lines)+'\n').encode())
    def cmd(self,r,c,*lines):
        self.event('command',r,c);self.script.append((r,c,[(self.h(),r,('\n'.join(lines)+'\n').encode())]))
    def startup(self,r):
        self.capture_id[r]=0;self.capturing[r]=False;self.boot_n+=1;self.boot[r]=f'{self.boot_n:016x}';self.origin[r]=self.t;self.counts[r]=[0]*78;self.emit[r]=self.sent[r]=self.skip[r]=self.pause[r]=self.slots[r]=0;self.trace[r]=[]
        self.raw(r,banner(r,BUILDS[r]),f'FC_OBS_BOOT role={r} boot={self.boot[r]} ms={self.ms(r)}')
        if r=='RX':self.gen=self.lid=0;self.row('boot',0,0,0,0,MASK)
    def row(self,event,phase,mode,reason,last,age=0,req=(0,0)):
        self.lid+=1;eff=req if mode==3 else (0,0)
        return self.raw('RX',self.local_line(event,phase,mode,reason,last,age,req,eff))
    def local_line(self,event,phase,mode,reason,last,age,req=(0,0),eff=(0,0)):
        return local(boot=self.boot['RX'],i=self.lid,event=event,ms=self.ms('RX'),phase=phase,sid=self.sid if phase==3 else 0,gen=self.gen,last=last,age=age,mode=mode,reason=reason,enable=int(mode==3),flags=7 if phase==3 else 1,req=','.join(map(str,req)),eff=','.join(map(str,eff)))
    def state(self,r,mode,reason,last,age=0,req=(0,0),known=True):
        eff=req if mode==3 else (0,0);sid=self.sid if known else 0;gen=self.gen if known else 0
        return f'FC_{r}_STATE ms={self.ms(r)} known={int(known)} session={sid:08X} generation={gen} last_seq={last} age={age} mode={mode} reason={reason} enable={int(mode==3)} flags={7 if known else 1} requested={req[0]},{req[1]} effective={eff[0]},{eff[1]}'
    def tx_authority(self,kind):
        if kind==4:self.state_seq=0
        else:self.state_seq+=1
        self.raw('TX',f'FC_OBS_TX_GEN boot={self.boot["TX"]} ms={self.ms("TX")} prefix={wire(kind,self.sid,self.gen,self.state_seq)}')
    def transition(self,mode,reason,age=0,req=(0,0),remote=True):
        self.mode=mode;self.reason=reason;self.row('transition',3,mode,reason,self.last,age,req)
        t=self.ms('RX');self.raw('RX',f'FC_TRANSITION ms={t} safe_ms={t} session={self.sid:08X} gen={self.gen} mode={mode} reason={reason} last_seq={self.last} age={age}',self.state('RX',mode,reason,self.last,age,req))
        if remote:
            if self.tx_gen!=self.gen:self.tx_authority(6)
            self.tx_gen=self.gen;self.raw('TX',self.state('TX',mode,reason,self.last,age,req))
    def status(self,r,phase,active=0):
        b=self.boot[r];c=self.counts[r];total=sum(c);lines=[f'FC_OBS_LOG boot={b} high=12 lost=0 zero=0 partial=0 deferred=0',f'FC_OBS_INGRESS boot={b} received={total} enqueued={total} dropped=0 drained={total} pending=0 saturated=0']
        if r=='RX':
            calls=self.ms(r)+1;lines.append(f'FC_OBS_TICK boot={b} calls={calls} max_us=1000 over=0 reversal=0 terminal=0 kinds={calls:x},0,0,0,0,0,0')
        lines.extend([f'FC_OBS_EMIT_STATUS boot={b} total={self.emit[r]} pending=0 stored=0 active={active} overflow=0',f'FC_OBS_AUTH boot={b} phase={phase} examined={total} auth={total} open_failed=0 unexamined=0 drop=0 pending=0 saturated=0'])
        for k in range(6):lines.append(f'FC_OBS_KIND boot={b} kind={k+1} values='+','.join(f'{v:x}' for v in c[13*k:13*k+13]))
        lines.append(f'FC_STATUS role={r} phase={phase} scheduled={self.slots[r]} skipped={self.skip[r]} sent={self.sent[r]} mac_ok={self.sent[r]} invalid=0 pause={self.pause[r]} max_loop=1 trace_overflow=0 fault=0 pending=0');self.cmd(r,'status',*lines)
    def calibrate(self):
        self.cmd('TX','cal center','CAL_CENTER ok=1 raw=2048,2048,2048,2048');self.t+=1000;self.cmd('TX','cal finish',*[f'CAL axis={i} low=500 center=2048 high=3500 complete=1' for i in range(4)],'CAL_RESULT ok=1')
    def anchor(self,r,edge):
        c=self.counts[r];total=sum(c);k=(4 if r=='RX' else 5)*13
        values=(total,total,c[k],c[k+1],self.slots[r],self.sent[r],self.skip[r],self.pause[r],0)
        if edge=='start':self.capture_id[r]+=1;self.capturing[r]=True
        else:self.capturing[r]=False
        gen=self.tx_gen if r=='TX' else self.gen
        return f'FC_OBS_ANCHOR role={r} boot={self.boot[r]} id={self.capture_id[r]:x} edge={edge} ms={self.ms(r):x} session={self.sid:x} gen={gen:x} counts='+','.join(f'{v:x}' for v in values)
    def begin(self):
        self.t+=100;self.sid+=1;self.slots=dict.fromkeys(ROLES,0);self.trace={r:[] for r in ROLES};self.last=0;self.seq=0;self.mode=1;self.reason=1
        self.cmd('RX','bench start','FC_BEGIN role=RX BENCH_ONLY=1');self.gen+=1;self.row('pre_ready',1,1,2,0,MASK);self.cmd('TX','begin','FC_BEGIN role=TX');self.t+=10;self.gen+=1;self.tx_gen=self.gen;self.row('ready',3,1,1,0,MASK);self.tx_authority(4)
        for r in ROLES:self.status(r,3)
        self.cmd('RX','capture',self.anchor('RX','start'),f'FC_CAPTURE role=RX ms={self.ms("RX")}')
        for _ in range(self.leading if self.sid==1 else 0):self.frame()
        self.trace['TX']=[]
        self.cmd('TX','capture',self.anchor('TX','start'),f'FC_CAPTURE role=TX ms={self.ms("TX")}')
    def frame(self,bits=0,axes=(0,0,0,0),skip=False):
        self.t+=50;self.slots['TX']+=1;slot=self.slots['TX'];txms=self.ms('TX');rxms=self.ms('RX')
        if skip:
            self.skip['TX']+=1;self.pause['TX']+=1;self.trace['TX'].append((slot,txms,'P',''));return
        self.seq+=1;p=wire(5,self.sid,self.gen,self.seq,axes,bits);self.sent['TX']+=1;self.trace['TX'].append((slot,txms,'S',p));self.trace['RX'].append((self.seq,rxms,'B' if bits&8 else 'R',p))
        self.counts['RX'][52+int(bool(bits&8))]+=1
        if not bits&8:self.last=self.seq;self.last_rx=rxms
        return p
    def neutral(self,n=11):
        for _ in range(n):self.frame()
    def arm(self):
        self.neutral()
        for _ in range(21):self.frame(1)
        self.frame();self.transition(2,4)
    def motion(self,steer=20):
        self.frame(axes=(0,-600,steer,0));self.transition(3,5,req=(600,-steer))
    def release(self):self.frame();self.transition(2,5)
    def recover(self):self.neutral();self.gen+=1;self.transition(1,14);self.arm();self.motion()
    def dump(self,r):
        rows=self.trace[r];self.cmd(r,'dump',f'FC_TRACE_BEGIN role={r} count={len(rows)} overflow=0',*[f'FC_TRACE role={r} slot={slot} count=1 ms={t} outcome={out} prefix={p}' for slot,t,out,p in rows],f'FC_TRACE_END role={r} count={len(rows)} overflow=0')
    def end(self,r,collect=True):
        self.t+=1;t=self.ms(r);anchor=[self.anchor(r,'close')] if self.capturing[r] else []
        if r=='RX':
            self.gen+=1;self.lid+=1;self.cmd(r,'end',*anchor,self.local_line('end',0,1,2,0,MASK),f'FC_END role=RX ms={t}')
        else:self.cmd(r,'end',*anchor,f'FC_END role=TX ms={t}')
        if collect:self.status(r,0);self.dump(r)
    def formal(self,phase):
        self.begin();self.arm();self.motion()
        if phase=='normal':
            self.release();self.motion(-20);self.release()
            while self.slots['TX']<201+self.leading:self.frame()
        elif phase=='stop_timeout':
            self.frame(8);self.gen+=1;self.transition(4,6,age=50);t=self.ms('RX');self.raw('RX',f'FC_STOP rx_ms={t} safe_ms={t} latency=0');self.recover()
            t=self.ms('TX');self.cmd('TX','pause',f'FC_PAUSE ms={t}')
            for i in range(40):
                self.frame(skip=True)
                if i==8:
                    self.gen+=1;self.transition(4,7,450);t=self.ms('RX');self.raw('RX',f'FC_STALE last_valid={self.last_rx} safe_ms={t} age=450')
            self.cmd('TX','resume',f'FC_RESUME ms={self.ms("TX")}');self.recover()
        elif phase=='mock_fault':
            self.t+=1;t=self.ms('RX');self.cmd('RX','mock fault',f'FC_MOCK_FAULT ms={t}');self.gen+=1;self.transition(5,9,age=1)
            self.t+=1;self.cmd('RX','mock restore',f'FC_MOCK_RESTORED ms={self.ms("RX")}');self.frame();self.t+=1;self.cmd('RX','mock clear',f'FC_MOCK_CLEAR ok=1 ms={self.ms("RX")}');self.gen+=1;self.transition(1,13,age=1);self.arm();self.motion()
        self.end('TX',False);self.end('RX',False)
        for r in ROLES:self.status(r,0);self.dump(r)
    def witness(self,r,p):
        self.emit[r]+=1;self.sent[r]+=1 if r=='RX' else 0;t=self.ms(r);self.raw(r,f'FC_OBS_EMIT boot={self.boot[r]} id={self.emit[r]} sent_ms={t} mac_ms={t} prefix={p}')
    def reset(self,r):
        peer='RX' if r=='TX' else 'TX';kind=6 if r=='TX' else 5;self.begin();self.arm();self.motion();self.status(peer,3);self.cmd(peer,'obs witness',f'FC_OBS_WITNESS_START boot={self.boot[peer]} ms={self.ms(peer)}')
        old_gen=self.gen
        if peer=='TX':prior=self.frame(axes=(0,-600,20,0))
        else:self.t+=1;prior=wire(kind,self.sid,old_gen,250)
        self.witness(peer,prior);self.event('lifecycle',r,'reset');self.event('lifecycle',r,'close');self.event('lifecycle',r,'open');self.startup(r)
        self.t+=10
        if peer=='RX':self.row('heartbeat',3,3,5,self.last,11,(600,-20))
        else:self.raw('TX',f'FC_TX ms={self.ms("TX")} valid=1 axes=0,-600,20,0 buttons=0000 slot={self.slots["TX"]}')
        self.t+=1
        if peer=='TX':
            self.t+=39;self.slots['TX']+=1;self.seq+=1;post=wire(kind,self.sid,old_gen,self.seq,axes=(0,-600,20,0))
            if self.exposure:self.sent['TX']+=1;self.trace['TX'].append((self.slots['TX'],self.ms('TX'),'S',post))
            else:self.slots['TX']-=1;self.seq-=1
        else:post=wire(kind,self.sid,old_gen,251)
        if self.exposure:
            self.witness(peer,post);self.counts[r][(kind-1)*13+2]+=1;t=self.ms(r);self.raw(r,f'FC_OBS_REJECT boot={self.boot[r]} id=1 arrival={t} decision_ms={t} phase=0 kind={kind} reason=2 prefix={post}')
        self.t+=438
        if r=='TX':
            self.gen+=1;self.transition(4,7,450,remote=False);t=self.ms('RX');self.raw('RX',f'FC_STALE last_valid={self.last_rx} safe_ms={t} age=450')
        else:self.raw('TX',self.state('TX',0,0,0,MASK,known=False))
        self.status(r,0);self.cmd(peer,'obs witness end',f'FC_OBS_WITNESS_END boot={self.boot[peer]} ms={self.ms(peer)}');self.end(peer)
    def build(self):
        self.event('phase','admit')
        for r in ROLES:self.event('lifecycle',r,'open');self.startup(r)
        self.event('phase','calibrate');self.calibrate()
        for phase in STAGES[2:9]:
            self.event('phase',phase)
            if phase=='tx_rebind':self.calibrate()
            if phase in ('tx_live_reset','rx_live_reset'):self.reset('TX' if phase.startswith('tx') else 'RX')
            else:self.formal(phase)
        self.event('phase','final');self.end('TX');self.end('RX')
        for r in ROLES:self.event('lifecycle',r,'close')
        return self
    def replay(self):
        f=FakeRunner(FakeTransport(self.script),BUILDS,strict=True)
        for method,*args in self.actions:getattr(f,method)(*args)
        return f,f.finish()

def mutate_archive(f,phase,role,marker,edit):
    """Recompute byte hashes/offsets, so semantic checks must catch validly rehashed changes."""
    streams={k:b'' for k in f.streams};events=copy.deepcopy(f.events);stage=None;changed=False
    for e in events:
        if e['kind']=='phase':stage=e['phase']
        if e['kind']!='bytes':continue
        k=e['role'],e['direction'];raw=f.streams[k][e['offset']:e['offset']+e['n']]
        if not changed and stage==phase and k==(role,'in') and marker in raw:
            raw=edit(raw);changed=True
        e.update(offset=len(streams[k]),n=len(raw),sha256=sha(raw));streams[k]+=raw
    if not changed:raise AssertionError('mutation missing')
    return streams,events

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f,cls.result=Campaign().build().replay()
    def test_complete(self):
        f,r=self.f,self.result;self.assertEqual(r['semantic']['status'],'SEMANTIC_FIXTURE_PASS');self.assertFalse(r['hardware_acceptance']);self.assertFalse(f.transport.script);self.assertEqual(tuple(r['semantic']['phase_results']),STAGES);self.assertEqual(len(r['resets']),2)
        self.assertEqual(r['semantic']['phase_results']['normal']['slots'],201)
        self.assertEqual(r['semantic']['phase_results']['stop_timeout']['gestures'],dict(ARM_gestures=3,recovery_gestures=2))
        self.assertEqual(r['semantic']['phase_results']['mock_fault']['gestures']['ARM_gestures'],2)
        for phase in ('tx_live_reset','rx_live_reset'):self.assertEqual(r['semantic']['phase_results'][phase]['qualifying'],1)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'archive';f.save_private_archive(root);self.assertEqual(reopen(root,BUILDS)['semantic'],r['semantic'])
    def test_no_exposure(self):
        _,r=Campaign(False).build().replay();self.assertEqual(r['semantic']['status'],'INCONCLUSIVE');self.assertFalse(r['hardware_acceptance'])
    def rejected(self,phase,role,marker,edit,why):
        streams,events=mutate_archive(self.f,phase,role,marker,edit)
        with self.assertRaisesRegex(ValueError,why):index_archive_v2(streams,events,BUILDS,True)
    def test_wrong_control_prefix(self):
        def edit(raw):
            lines=raw.splitlines(keepends=True)
            for i,line in enumerate(lines):
                if line.startswith(b'FC_TRACE role=RX '):
                    p=line.index(b'prefix=')+7;w=bytearray.fromhex(line[p:].strip().decode());w[64]=1;lines[i]=line[:p]+w.hex().encode()+b'\n';break
            return b''.join(lines)
        self.rejected('normal','RX',b'FC_TRACE role=RX ',edit,'unmatched RX/payload')
    def test_missing_arm_transition(self):
        self.rejected('normal','RX',b'event=transition',lambda b:b.replace(b'event=transition',b'event=heartbeat',1),'transition count')
    def test_bad_deadline(self):
        self.rejected('stop_timeout','RX',b'FC_STOP ',lambda b:b.replace(b'latency=0',b'latency=51',1),'safety deadline')
    def test_bad_build(self):
        self.rejected('admit','TX',b'ROLE=TX',lambda b:b.replace(b'a'*40,b'c'*40,1),'exact role build banner')
    def test_wrong_reject_counter(self):
        self.rejected('tx_live_reset','TX',b'FC_OBS_REJECT ',lambda b:b.replace(b'reason=2',b'reason=3',1),'rejection reason conservation')
    def test_bad_recalibration(self):
        self.rejected('tx_rebind','TX',b'CAL_RESULT ',lambda b:b.replace(b'center=2048',b'center=2049',1),'calibration center identity')
    def test_missing_recalibration(self):
        f=copy.copy(self.f);f.events=copy.deepcopy(f.events);f.streams={k:b'' for k in self.f.streams};kept=[];stage=None
        for e in f.events:
            if e['kind']=='phase':stage=e['phase']
            if e['kind']=='bytes':
                k=e['role'],e['direction'];raw=self.f.streams[k][e['offset']:e['offset']+e['n']]
                if stage=='tx_rebind' and k[0]=='TX' and (raw.startswith(b'cal ') or raw.startswith(b'CAL')):continue
                e.update(offset=len(f.streams[k]),n=len(raw),sha256=sha(raw));f.streams[k]+=raw
            e['index']=len(kept);kept.append(e)
        with self.assertRaisesRegex(ValueError,'missing/duplicate CAL_CENTER'):index_archive_v2(f.streams,kept,BUILDS,True)
    def test_peer_emission_missing_from_dump(self):
        def edit(raw):
            lines=raw.splitlines(keepends=True)
            for i,line in enumerate(lines):
                if line.startswith(b'FC_TRACE role=TX ') and b'outcome=S' in line:
                    last=i
            line=lines[last];p=line.index(b'prefix=')+7;w=bytearray.fromhex(line[p:].strip().decode());w[64]=1;lines[last]=line[:p]+w.hex().encode()+b'\n';return b''.join(lines)
        self.rejected('rx_live_reset','TX',b'FC_TRACE role=TX ',edit,'peer CONTROL emission absent')
    def test_ingress_drop(self):
        self.rejected('normal','RX',b'FC_OBS_INGRESS ',lambda b:b.replace(b'dropped=0',b'dropped=1',1),'ingress conservation/overflow')
    def test_ingress_independent_drained(self):
        def edit(raw):
            import re
            return re.sub(rb'(received|enqueued|drained)=([0-9]+)',lambda m:m[1]+b'='+str(int(m[2])+1).encode(),raw,count=3)
        self.rejected('normal','RX',b'FC_OBS_INGRESS ',edit,'independent drained/auth conservation')
    def test_missing_ingress(self):
        self.rejected('normal','RX',b'FC_OBS_INGRESS ',lambda b:b''.join(x for x in b.splitlines(keepends=True) if not x.startswith(b'FC_OBS_INGRESS ')),'independent ingress evidence required')
    def test_anchor_missing(self):
        self.rejected('normal','RX',b'FC_OBS_ANCHOR ',lambda b:b''.join(x for x in b.splitlines(keepends=True) if not x.startswith(b'FC_OBS_ANCHOR ')),'missing/duplicate capture anchor|capture ID close|missing capture start anchor')
    def test_anchor_counter_mutation(self):
        def edit(b):
            lines=b.splitlines(keepends=True)
            for i,line in enumerate(lines):
                if line.startswith(b'FC_OBS_ANCHOR '):
                    p=line.index(b'counts=')+7;v=line[p:].strip().split(b',');v[2]=format(int(v[2],16)+1,'x').encode();lines[i]=line[:p]+b','.join(v)+b'\n';break
            return b''.join(lines)
        self.rejected('normal','RX',b'edge=close',edit,'capture counter reversal|anchor accepted/STOP conservation')
    def test_anchor_clock_mutation(self):
        import re
        self.rejected('normal','TX',b'FC_OBS_ANCHOR ',lambda b:re.sub(rb' ms=([a-f0-9]+) session=',lambda m:b' ms='+format(int(m[1],16)+1,'x').encode()+b' session=',b,count=1),'capture anchor clock')
    def test_four_leading_boundary(self):
        _,r=Campaign(leading=4).build().replay();v=r['semantic']['phase_results']['normal'];self.assertEqual(v['slots'],201);self.assertEqual(v['anchors']['TX']['pre_window']['scheduled'],4);self.assertEqual(v['exact_R'],201)
    def test_five_leading_boundary_rejected(self):
        with self.assertRaisesRegex(ValueError,'unclassified leading RX'):Campaign(leading=5).build().replay()
    def test_unconsumed_script(self):
        f=FakeRunner(FakeTransport([('TX','info',[])]),BUILDS,strict=True)
        with self.assertRaisesRegex(ValueError,'unconsumed fake script'):f.finish()
        self.assertTrue(f.stopped)
if __name__=='__main__':unittest.main(verbosity=2)
