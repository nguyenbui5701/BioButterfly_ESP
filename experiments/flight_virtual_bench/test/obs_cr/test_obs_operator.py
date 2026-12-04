import copy
import tempfile
import unittest
from pathlib import Path
from obs_operator import *
from test_obs_campaign import Campaign
from test_obs_runtime import BUILDS

PORTS={'TX':dict(port='fixture-TX',vid=1,pid=2,serial='TX',location='1-1',interface=None),'RX':dict(port='fixture-RX',vid=1,pid=3,serial='RX',location='1-2',interface=None)}
class Clock:
    def __init__(self,t=0):self.t=t;self.backend=None
    def now_ns(self):return self.t
    def wait_until(self,t):
        next_time=self.backend.next_time() if self.backend else None
        self.t=max(self.t,min(t,next_time if next_time is not None else t))
class Operator:
    def __init__(self,answer=True):self.answer=answer;self.requests=[]
    def request(self,a):self.requests.append(a)
    def poll(self,a):return self.answer
class Replay:
    def __init__(self,clock,c=None):
        self.clock=clock;clock.backend=self;self.handles={};self.schedule=[];self.script=[];self.out={r:b'' for r in ROLES};self.calls=[];self.zero_write=False;self.silent=False;self.wrong=False
        if c:
            self.script=list(c.script)
            for method,*a in c.actions:
                if method=='bytes':self.schedule.append((a[-1],a[0],a[2]))
    def next_time(self):
        due=[t for t,r,b in self.schedule if r in self.handles and not self.silent];return min(due) if due else None
    def open(self,r,expected):self.calls.append(('open',r));self.handles[r]=dict(PORTS[r]);return self.observed(r)
    def observed(self,r):return dict(PORTS['RX' if r=='TX' else 'TX']) if self.wrong else dict(self.handles[r])
    def close(self,r):self.calls.append(('close',r));self.handles.pop(r)
    def read(self,r,limit):
        if self.silent:return b''
        for i,(t,role,b) in enumerate(self.schedule):
            if role==r and t<=self.clock.t:
                raw=b[:limit];tail=b[limit:]
                if tail:self.schedule[i]=(t,role,tail)
                else:self.schedule.pop(i)
                return raw
        return b''
    def write(self,r,b):
        if self.zero_write:return 0
        self.out[r]+=b
        if self.out[r].endswith(b'\n'):
            cmd=self.out[r][:-1].decode();self.out[r]=b'';need(self.script and self.script[0][:2]==(r,cmd),'unexpected fake wire command');_,_,chunks=self.script.pop(0);self.schedule.extend(chunks);self.schedule.sort(key=lambda x:x[0])
        return len(b)

def fixture(exposure=True,reset_modes=None):
    c=Campaign(exposure).build();clock=Clock(c.actions[0][-1]);backend=Replay(clock,c);op=Operator();engine=OperatorEngine(backend,clock,op,BUILDS,PORTS,reset_modes);steps=[];skip=set()
    for i,(method,*a) in enumerate(c.actions):
        t=a[-1];a=a[:-1]
        if i:steps.append(('wait_until',t))
        if method=='phase':steps.append(('phase',a[0]))
        elif method=='lifecycle':
            if i in skip:continue
            if a[1]=='reset':
                steps.append(('reset_episode',a[0],engine.reset_modes[a[0]],5));skip.update((i+1,i+2))
            else:steps.append((a[1],a[0]))
        elif method=='command':
            if a==['RX','capture']:steps.append(('prompt','NEUTRAL',3))
            steps.append(('command',*a))
        elif method=='bytes':pass # raw bytes can only arrive from backend.read
    return engine,backend,steps

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e,cls.b,steps=fixture();cls.result=cls.e.execute(steps)
    def test_full_campaign(self):
        e,r=self.e,self.result;self.assertEqual(r['semantic']['status'],'SEMANTIC_FIXTURE_PASS');self.assertEqual(r['transport']['epochs'],{'TX':2,'RX':2});self.assertFalse(self.b.script);self.assertFalse(self.b.schedule)
        self.assertEqual([x for x in self.b.calls if x[0]=='open'],[('open','TX'),('open','RX'),('open','TX'),('open','RX')]);self.assertTrue(any(x['kind']=='poll' for x in e.timeline))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive';e.save(p);self.assertEqual(reopen_operator(p,BUILDS,PORTS)['semantic'],r['semantic'])
    def test_same_handle_and_no_exposure(self):
        e,b,steps=fixture(False,{'TX':'same_handle','RX':'same_handle'});r=e.execute(steps);self.assertEqual(r['semantic']['status'],'INCONCLUSIVE');self.assertEqual(r['transport']['epochs'],{'TX':1,'RX':1});self.assertEqual([x for x in b.calls if x[0]=='open'],[('open','TX'),('open','RX')]);self.assertIn('TX_NORMAL_RESET_B2_EN_RELEASE',e.operator.requests);self.assertIn('RX_NORMAL_RESET',e.operator.requests)
    def test_held_recipe(self):
        p=held_plan({'TX':'same_handle','RX':'reenumerate'});self.assertEqual(tuple(x[1] for x in p if x[0]=='phase'),STAGES);self.assertEqual([x for x in p if x[0]=='reset_episode'],[['reset_episode','TX','same_handle',5],['reset_episode','RX','reenumerate',5]])
        for i,x in enumerate(p):
            if x==['command','RX','capture']:self.assertEqual(p[i-1],['prompt','NEUTRAL',3]);self.assertEqual(p[i+1],['command','TX','capture'])
        self.assertFalse(any(x[0]=='command' and x[-1] not in ACK for x in p))
    def test_identity_missing_duplicate(self):
        with self.assertRaisesRegex(ValueError,'ambiguous'):select_device([],PORTS['TX'])
        with self.assertRaisesRegex(ValueError,'ambiguous'):select_device([PORTS['TX'],PORTS['TX']],PORTS['TX'])
        with self.assertRaisesRegex(ValueError,'topology'):identity(dict(PORTS['TX'],location=None))
    def test_held_before_os(self):
        with self.assertRaisesRegex(ValueError,'HELD'):physical_entrypoint()
    def setup_small(self,answer=True):
        c=Clock();b=Replay(c);e=OperatorEngine(b,c,Operator(answer),BUILDS,PORTS);return e,b,c
    def test_silent_boot_terminal(self):
        e,b,c=self.setup_small();b.silent=True
        with self.assertRaisesRegex(ValueError,'boot timeout'):e.execute([('phase','admit'),('open','TX'),('wait_until',11*NS)])
        self.assertTrue(e.stopped);self.assertEqual(e.timeline[-1]['kind'],'terminal')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'stop';e.save(p);self.assertTrue((p/'timeline.json').exists());self.assertEqual(reopen_operator(p,BUILDS,PORTS,False)['status'],'TERMINAL_ARCHIVE_INTEGRITY')
    def test_wrong_port_terminal(self):
        e,b,c=self.setup_small();b.wrong=True
        with self.assertRaisesRegex(ValueError,'open identity'):e.execute([('phase','admit'),('open','TX')])
        self.assertTrue(e.stopped)
    def test_peer_reopen_denied_before_backend(self):
        e,b,c=self.setup_small();e.phase('admit');e.open('TX');n=len(b.calls)
        with self.assertRaises(ValueError):e.execute([('open','TX')])
        self.assertEqual(len(b.calls),n)
    def test_operator_timeout(self):
        e,b,c=self.setup_small(None)
        with self.assertRaisesRegex(ValueError,'operator timeout'):e.execute([('phase','admit'),('prompt','neutral',1)])
        self.assertTrue(e.stopped);self.assertEqual(e.timeline[-1]['kind'],'terminal')
    def test_silent_ack_timeout(self):
        from test_obs_runtime import startup
        e,b,c=self.setup_small();b.schedule=[(1,'TX',startup('TX'))];b.script=[('TX','info',[])]
        with self.assertRaisesRegex(ValueError,'command timeout'):e.execute([('phase','admit'),('open','TX'),('wait_until',1),('command','TX','info')])
        self.assertTrue(e.stopped)
    def test_write_timeout(self):
        from test_obs_runtime import startup
        e,b,c=self.setup_small();b.schedule=[(1,'TX',startup('TX'))];b.zero_write=True
        with self.assertRaisesRegex(ValueError,'write timeout'):e.execute([('phase','admit'),('open','TX'),('wait_until',1),('command','TX','info')])
        self.assertTrue(e.stopped)
if __name__=='__main__':unittest.main(verbosity=2)
