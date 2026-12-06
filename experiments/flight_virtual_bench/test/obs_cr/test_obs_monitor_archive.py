import json
import tempfile
import unittest
from pathlib import Path
from obs_runtime import Monitor, parse, MASK, FakeRunner, FakeTransport
from obs_reopen import reopen
from test_obs_runtime import BUILDS, BOOTS, startup, local, remote, active

class MonitorArchiveTests(unittest.TestCase):
    def monitor(self):
        m=Monitor();m.boot('RX',BOOTS['RX']);m.boot('TX',BOOTS['TX']);return m
    def feed(self,m,role,line,t):
        tag,row=parse(line,role);m.feed(role,tag,row,t)
    def test_unknown_does_not_clear_watermark(self):
        m=self.monitor();self.feed(m,'TX',remote(),0)
        unknown='FC_TX_STATE ms=11 known=0 session=00000000 generation=0 last_seq=0 age=4294967295 mode=0 reason=0 enable=0 flags=1 requested=0,0 effective=0,0'
        self.feed(m,'TX',unknown,1_000_000);self.assertIsNone(m.view('TX','FC_TX_STATE',1_000_000))
        with self.assertRaisesRegex(ValueError,'state rollback'):self.feed(m,'TX',remote(12).replace('generation=2','generation=1'),2_000_000)
    def test_new_binding_invalidates_only_own_role(self):
        m=self.monitor();self.feed(m,'TX',remote(),0);self.feed(m,'RX',active(),0)
        m.lifecycle('TX','FC_END');self.assertIsNone(m.view('TX','FC_TX_STATE',1));self.assertIsNotNone(m.view('RX','FC_OBS_LOCAL',1))
        m.lifecycle('TX','FC_BEGIN');self.feed(m,'TX',remote(20).replace('00000001','00000002').replace('last_seq=3','last_seq=1'),2)
        self.assertEqual(m.view('TX','FC_TX_STATE',2)['session'],2)
    def test_session_change_without_lifecycle_rejected(self):
        m=self.monitor();self.feed(m,'TX',remote(),0)
        with self.assertRaisesRegex(ValueError,'unexpected monitor session'):self.feed(m,'TX',remote(20).replace('00000001','00000002'),1)
    def test_render_axes_and_buttons(self):
        m=self.monitor();self.feed(m,'TX','FC_TX ms=10 valid=1 axes=1,-2,3,-4 buttons=0009 slot=7',0)
        s=m.render(1);self.assertIn('B1=ON',s);self.assertIn('B4=ON',s);self.assertIn('LSW=OFF',s);self.assertIn('slot=7',s);self.assertIn('RX LOCAL ACTUAL UNKNOWN',s)
        with self.assertRaises(ValueError):parse('FC_TX ms=10 valid=1 axes=1,-2,3,-4 buttons=0009 slot=NaN','TX')
    def test_end_keeps_actual_zero(self):
        m=self.monitor();self.feed(m,'RX',active(),0);self.feed(m,'RX',local(i=3,event='end',ms=11,mode=1,reason=2,gen=3),1)
        m.lifecycle('RX','FC_END');self.assertEqual(m.view('RX','FC_OBS_LOCAL',1)['effective'],(0,0));self.assertIn('RX LOCAL ACTUAL DISARMED',m.render(1))
    def archive(self,root):
        f=FakeRunner(FakeTransport([]),BUILDS);f.phase('admit',0);f.lifecycle('TX','open',1);f.lifecycle('RX','open',2);f.bytes('TX','in',startup('TX'),3);f.bytes('RX','in',startup('RX'),4);f.bytes('RX','in',(local()+'\n').encode(),5);f.save_private_archive(root)
    def test_reopen_incomplete_never_qualifies(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive';self.archive(p);self.assertEqual(reopen(p,BUILDS,False)['status'],'HOLD')
            with self.assertRaises(ValueError):reopen(p,BUILDS)
    def test_mutated_archive_and_wrong_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive';self.archive(p)
            with self.assertRaises(ValueError):reopen(p,dict.fromkeys(BUILDS,'c'*40),False)
            q=p/'RX_in.raw';q.write_bytes(q.read_bytes()+b'x')
            with self.assertRaisesRegex(ValueError,'stream identity'):reopen(p,BUILDS,False)
    def test_stop_cannot_be_qualified(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive';self.archive(p);q=p/'journal.json';m=json.loads(q.read_text());m['stopped']=True;q.write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError,'terminal archive'):reopen(p,BUILDS)
            self.assertTrue(reopen(p,BUILDS,False)['archived_stop'])
if __name__=='__main__':unittest.main(verbosity=2)
