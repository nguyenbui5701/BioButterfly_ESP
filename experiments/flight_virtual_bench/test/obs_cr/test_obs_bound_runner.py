import copy
import tempfile
import unittest
from pathlib import Path
from obs_bound_runner import BoundRunner, audit, reopen_bound, NS
from obs_runtime import FakeTransport, ROLES, banner
from test_obs_campaign import Campaign
from test_obs_runtime import BUILDS, startup

PORTS={'TX':'fake-TX-device','RX':'fake-RX-device'}


def observations(c):
    # Independent fake transport schedule, one entry per raw journal event.
    epochs=dict.fromkeys(ROLES,0);out=[];script=iter(c.script)
    def obs(r):return dict(port=PORTS[r],epoch=epochs[r])
    for method,*args in c.actions:
        if method=='phase':out.append(None);continue
        role=args[0]
        if method=='lifecycle' and args[1]=='open':epochs[role]+=1
        out.append(obs(role))
        if method=='command':
            _,_,chunks=next(script)
            for _,r,_ in chunks:out.append(obs(r))
    return out


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c=Campaign().build();f=BoundRunner(FakeTransport(c.script),BUILDS,PORTS,observations(c))
        for method,*args in c.actions:getattr(f,method)(*args)
        cls.f=f;cls.result=f.finish()
    def test_complete_bound_campaign(self):
        self.assertEqual(self.result['semantic']['status'],'SEMANTIC_FIXTURE_PASS');self.assertEqual(self.result['transport']['epochs'],{'TX':2,'RX':2})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bound';self.f.save_bound_archive(p);r=reopen_bound(p,BUILDS,PORTS);self.assertEqual(r['semantic'],self.result['semantic']);self.assertEqual(r['transport'],self.result['transport'])
            with self.assertRaisesRegex(ValueError,'port identity'):reopen_bound(p,BUILDS,{'TX':PORTS['RX'],'RX':PORTS['TX']})
    def mutate(self,edit,why):
        j=copy.deepcopy(self.f.events);o=copy.deepcopy(self.f.bound);edit(j,o)
        with self.assertRaisesRegex(ValueError,why):audit(j,self.result['lines'],o,PORTS,True)
    def test_wrong_port(self):self.mutate(lambda j,o:o[1].update(port=PORTS['RX']),'port identity')
    def test_wrong_epoch(self):self.mutate(lambda j,o:o[1].update(epoch=2),'connection epoch')
    def test_missing_port_observation(self):self.mutate(lambda j,o:o.pop(),'observation coverage')
    def test_stale_epoch_after_reset(self):
        def edit(j,o):
            i=next(i for i,e in enumerate(j) if e['kind']=='open' and o[i]['epoch']==2);o[i]['epoch']=1
        self.mutate(edit,'connection epoch')
    def test_phase_timeout(self):
        def edit(j,o):
            i=next(i for i,e in enumerate(j) if e['kind']=='phase' and e['phase']=='calibrate');j[i+1]['host_ns']=j[i]['host_ns']+61*NS
        self.mutate(edit,'phase timeout')
    def test_command_timeout(self):
        def edit(j,o):
            i=next(i for i,e in enumerate(j) if e['kind']=='bytes' and e.get('direction')=='out');j[i+1]['host_ns']=j[i]['host_ns']+6*NS
        self.mutate(edit,'command timeout')
    def test_boot_timeout_poll_is_terminal(self):
        f=BoundRunner(FakeTransport([]),BUILDS,PORTS,[None,dict(port=PORTS['TX'],epoch=1)]);f.phase('admit',0);f.lifecycle('TX','open',1)
        with self.assertRaisesRegex(ValueError,'boot timeout'):f.poll(11*NS)
        self.assertTrue(f.stopped)
        with self.assertRaises(ValueError):f.poll(12*NS)
    def test_bad_port_stops_online(self):
        f=BoundRunner(FakeTransport([]),BUILDS,PORTS,[None,dict(port=PORTS['RX'],epoch=1)]);f.phase('admit',0)
        with self.assertRaisesRegex(ValueError,'port identity'):f.lifecycle('TX','open',1)
        self.assertTrue(f.stopped)
    def test_reset_timeout_includes_reopen_delay(self):
        j=[dict(index=0,role='HOST',kind='phase',phase='tx_live_reset',host_ns=0),dict(index=1,role='TX',kind='open',host_ns=1),dict(index=2,role='TX',kind='bytes',host_ns=2),dict(index=3,role='TX',kind='reset',host_ns=3),dict(index=4,role='TX',kind='close',host_ns=4),dict(index=5,role='TX',kind='open',host_ns=9*NS),dict(index=6,role='TX',kind='bytes',host_ns=11*NS)]
        lines=[dict(journal_index=i,role='TX',tag='FC_OBS_BOOT') for i in (2,6)]
        obs=[None]+[dict(port=PORTS['TX'],epoch=n) for n in (1,1,1,1,2,2)]
        with self.assertRaisesRegex(ValueError,'boot timeout'):audit(j,lines,obs,PORTS)
    def test_poll_clock_reversal(self):
        f=BoundRunner(FakeTransport([]),BUILDS,PORTS,[None,dict(port=PORTS['TX'],epoch=1)]);f.phase('admit',0);f.poll(NS)
        with self.assertRaisesRegex(ValueError,'event clock reversal'):f.lifecycle('TX','open',1)
        self.assertTrue(f.stopped)
    def test_no_real_transport(self):
        with self.assertRaises(ValueError):BoundRunner(object(),BUILDS,PORTS,[])
if __name__=='__main__':unittest.main(verbosity=2)
