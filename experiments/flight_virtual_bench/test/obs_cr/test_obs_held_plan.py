"""Exact HELD recipe, synthetic backend only. No OS/device API or real pilot."""
import tempfile
import threading
import unittest
from pathlib import Path
from obs_operator import OperatorEngine, held_plan, reopen_operator, NS
from obs_display import LatestDisplay
from obs_bound_runner import audit
from test_obs_campaign import Campaign, wire, ROLES, MASK
from test_obs_operator import Clock, Replay, PORTS
from test_obs_runtime import BUILDS

class Scenario(Campaign):
    """Independent synthetic device responses and human-confirmation schedule.
    Local device timestamps come from this scenario, not the runner's journal.
    The executable step list is exclusively held_plan(), not this scenario.
    """
    def __init__(self, exposure=True):
        super().__init__(exposure);self.prompts=[]
    def human(self, action, run=lambda:None):
        run();self.prompts.append((action,self.h()))
    def calibrate(self):
        self.human('CAL_CENTER');self.cmd('TX','cal center','CAL_CENTER ok=1 raw=2048,2048,2048,2048')
        self.human('CAL_SWEEP',lambda:setattr(self,'t',self.t+1000))
        self.cmd('TX','cal finish',*[f'CAL axis={i} low=500 center=2048 high=3500 complete=1' for i in range(4)],'CAL_RESULT ok=1')
    def begin(self):
        self.t+=100;self.sid+=1;self.slots=dict.fromkeys(ROLES,0);self.trace={r:[] for r in ROLES};self.last=0;self.seq=0;self.mode=1;self.reason=1
        self.cmd('RX','bench start','FC_BEGIN role=RX BENCH_ONLY=1');self.gen+=1;self.row('pre_ready',1,1,2,0,MASK)
        self.cmd('TX','begin','FC_BEGIN role=TX');self.t+=10;self.gen+=1;self.tx_gen=self.gen;self.row('ready',3,1,1,0,MASK);self.tx_authority(4);self.raw('TX',self.state('TX',1,1,0,MASK))
        for r in ROLES:self.status(r,3)
        self.human('NEUTRAL');self.cmd('RX','capture',self.anchor('RX','start'),f'FC_CAPTURE role=RX ms={self.ms("RX")}');self.cmd('TX','capture',self.anchor('TX','start'),f'FC_CAPTURE role=TX ms={self.ms("TX")}')
    def arm_motion(self):self.arm();self.motion()
    def end_both(self):
        self.end('TX',False);self.end('RX',False)
        for r in ROLES:self.status(r,0);self.dump(r)
    def formal(self,phase):
        self.begin()
        if phase=='normal':
            def normal():
                self.arm_motion();self.release();self.motion(-20);self.release()
                while self.slots['TX']<212:self.frame()
            self.human('NORMAL',normal)
        else:self.human('ARM_MOTION',self.arm_motion)
        if phase=='stop_timeout':
            def stop():
                self.frame(8);self.gen+=1;self.transition(4,6,age=50);t=self.ms('RX');self.raw('RX',f'FC_STOP rx_ms={t} safe_ms={t} latency=0');self.recover()
            self.human('STOP_RECOVER_REARM',stop);self.cmd('TX','pause',f'FC_PAUSE ms={self.ms("TX")}');self.human('NEUTRAL_RESUME')
            for i in range(43):
                self.frame(skip=True)
                if i==8:
                    self.gen+=1;self.transition(4,7,450);t=self.ms('RX');self.raw('RX',f'FC_STALE last_valid={self.last_rx} safe_ms={t} age=450')
            self.cmd('TX','resume',f'FC_RESUME ms={self.ms("TX")}');self.human('REARM_MOTION',self.recover)
        elif phase=='mock_fault':
            self.t+=1;self.cmd('RX','mock fault',f'FC_MOCK_FAULT ms={self.ms("RX")}');self.gen+=1;self.transition(5,9,age=1)
            self.human('MOCK_NEUTRAL');self.t+=1;self.cmd('RX','mock restore',f'FC_MOCK_RESTORED ms={self.ms("RX")}')
            self.neutral(13);self.t+=1;self.cmd('RX','mock clear',f'FC_MOCK_CLEAR ok=1 ms={self.ms("RX")}');self.gen+=1;self.transition(1,13,age=1);self.human('REARM_MOTION',self.arm_motion)
        self.end_both()
    def reset(self,r):
        peer='RX' if r=='TX' else 'TX';kind=6 if r=='TX' else 5
        self.begin();self.human('ARM_MOTION',self.arm_motion);self.status(peer,3);self.cmd(peer,'obs witness',f'FC_OBS_WITNESS_START boot={self.boot[peer]} ms={self.ms(peer)}')
        old_gen=self.gen
        if peer=='TX':prior=self.frame(axes=(0,-600,20,0))
        else:self.t+=1;prior=wire(kind,self.sid,old_gen,250)
        self.witness(peer,prior)
        self.event('lifecycle',r,'reset');self.event('lifecycle',r,'close');self.human('TX_NORMAL_RESET_B2_EN_RELEASE' if r=='TX' else 'RX_NORMAL_RESET');self.event('lifecycle',r,'open');self.startup(r)
        # Distinct poll windows for reboot banner and peer-local anchor.
        self.t+=10 if peer=='RX' else 30
        if peer=='RX':self.row('heartbeat',3,3,5,self.last,11,(600,-20))
        else:self.raw('TX',f'FC_TX ms={self.ms("TX")} valid=1 axes=0,-600,20,0 buttons=0000 slot={self.slots["TX"]}')
        self.t+=1
        if peer=='TX':
            self.t+=19;self.slots['TX']+=1;self.seq+=1;post=wire(kind,self.sid,old_gen,self.seq,axes=(0,-600,20,0))
            if self.exposure:self.sent['TX']+=1;self.trace['TX'].append((self.slots['TX'],self.ms('TX'),'S',post))
            else:self.slots['TX']-=1;self.seq-=1
        else:post=wire(kind,self.sid,old_gen,251)
        if self.exposure:
            self.witness(peer,post);self.counts[r][(kind-1)*13+2]+=1;t=self.ms(r);self.raw(r,f'FC_OBS_REJECT boot={self.boot[r]} id=1 arrival={t} decision_ms={t} phase=0 kind={kind} reason=2 prefix={post}')
        self.t+=438
        if r=='TX':
            self.gen+=1;self.transition(4,7,450,remote=False);t=self.ms('RX');self.raw('RX',f'FC_STALE last_valid={self.last_rx} safe_ms={t} age=450')
        else:self.raw('TX',self.state('TX',0,0,0,MASK,known=False))
        self.t+=200;self.status(r,0);self.cmd(peer,'obs witness end',f'FC_OBS_WITNESS_END boot={self.boot[peer]} ms={self.ms(peer)}');self.end(peer)
    def build(self):
        self.event('phase','admit')
        for r in ROLES:self.event('lifecycle',r,'open');self.startup(r)
        self.event('phase','calibrate');self.calibrate()
        for phase in ('normal','stop_timeout','mock_fault','tx_live_reset','tx_rebind','rx_live_reset','rx_rebind'):
            self.event('phase',phase)
            if phase=='tx_rebind':self.calibrate()
            if phase in ('tx_live_reset','rx_live_reset'):self.reset('TX' if phase.startswith('tx') else 'RX')
            else:self.formal(phase)
        self.event('phase','final');self.end_both()
        for r in ROLES:self.event('lifecycle',r,'close')
        return self

class PlanReplay(Replay):
    # Spontaneous bytes are released only after their causal fake command and
    # reset confirmation. Never expose the future boot to the pre-reset poll.
    def __init__(self,clock,c):
        super().__init__(clock);self.script=list(c.script);self.deferred=[];self.commands=0;self.resets=0;cnum=rnum=0
        for method,*a in c.actions:
            if method=='command':cnum+=1
            elif method=='lifecycle' and a[1]=='reset':rnum+=1
            elif method=='bytes':self.deferred.append((cnum,rnum,a[-1],a[0],a[2]))
        self.release()
    def release(self):
        keep=[]
        for c,r,t,role,b in self.deferred:
            if c<=self.commands and r<=self.resets:self.schedule.append((t,role,b))
            else:keep.append((c,r,t,role,b))
        self.deferred=keep;self.schedule.sort(key=lambda x:x[0])
    def write(self,r,b):
        before=len(self.script);n=super().write(r,b);self.commands+=before-len(self.script);self.release();return n
    def reset_confirmed(self):self.resets+=1;self.release()

class Human:
    def __init__(self, clock, prompts, backend):self.clock=clock;self.prompts=list(prompts);self.active=None;self.backend=backend
    def request(self, action):
        if not self.prompts or self.prompts[0][0]!=action:raise ValueError('unexpected human action')
        self.active=self.prompts.pop(0)
    def poll(self, action):
        if self.active[0]!=action:raise ValueError('human action identity')
        if self.clock.t>=self.active[1]:
            if action in ('TX_NORMAL_RESET_B2_EN_RELEASE','RX_NORMAL_RESET'):self.backend.reset_confirmed()
            self.active=None;return True
        return None

class Tests(unittest.TestCase):
    def run_plan(self,exposure):
        c=Scenario(exposure).build();clock=Clock(c.actions[0][-1]);backend=PlanReplay(clock,c);human=Human(clock,c.prompts,backend)
        modes={'TX':'same_handle','RX':'reenumerate'};seen=threading.Event();display=LatestDisplay(lambda text:seen.set() if 'BENCH_ONLY' in text else None);e=OperatorEngine(backend,clock,human,BUILDS,PORTS,modes,display=display)
        try:r=e.execute(held_plan(modes))
        except Exception:
            print('phase',e.phase_name,'clock',clock.t,'last',e.timeline[-5:],'next',backend.script[:1] and backend.script[0][:2]);raise
        self.assertEqual(r['semantic']['status'],'SEMANTIC_FIXTURE_PASS' if exposure else 'INCONCLUSIVE');self.assertEqual(r['transport']['epochs'],{'TX':1,'RX':2});self.assertFalse(backend.script);self.assertFalse(backend.schedule);self.assertFalse(backend.deferred);self.assertFalse(human.prompts);self.assertTrue(seen.wait(1));self.assertFalse(e.display_failed)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive';e.save(p);self.assertEqual(reopen_operator(p,BUILDS,PORTS)['semantic'],r['semantic'])
    def test_exact_held_plan(self):self.run_plan(True)
    def test_exact_held_plan_no_exposure(self):self.run_plan(False)
    def test_rx_banner_without_safe_boot(self):
        from test_obs_runtime import startup
        c=Clock();b=Replay(c);b.schedule=[(1,'RX',startup('RX'))];e=OperatorEngine(b,c,Human(c,[],b),BUILDS,PORTS)
        with self.assertRaisesRegex(ValueError,'RX safe boot timeout|operator observation timeout'):e.execute([('phase','admit'),('open','RX'),('wait_boot','RX')])
        self.assertTrue(e.stopped)
    def test_poll_prefix_deadline(self):
        ports={'TX':'tx','RX':'rx'};events=[dict(index=0,role='HOST',kind='phase',phase='admit',host_ns=0),dict(index=1,role='TX',kind='open',host_ns=1)];obs=[None,dict(port='tx',epoch=1)]
        with self.assertRaisesRegex(ValueError,'boot timeout'):audit(events,[],obs,ports,polls=[(2,11*NS)])
        with self.assertRaisesRegex(ValueError,'poll prefix clock reversal'):audit(events,[],obs,ports,polls=[(1,2)])
        with self.assertRaisesRegex(ValueError,'poll prefix coverage'):audit(events,[],obs,ports,polls=[(3,2)])
if __name__=='__main__':unittest.main(verbosity=2)
