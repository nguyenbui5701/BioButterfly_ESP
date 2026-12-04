"""Focused command and monitor residual qualification; no device API."""
import copy
import json
import tempfile
import threading
import unittest
from pathlib import Path
from obs_operator import OperatorEngine, reopen_operator
from obs_transactions import audit_transactions
from obs_display import LatestDisplay, read_view
from obs_runtime import Monitor, parse, banner, sha
from obs_bound_runner import NS
from test_obs_runtime import BUILDS, startup, active, local, BOOTS
from test_obs_operator import Clock, Replay, Operator, PORTS


class Timed(Replay):
    def __init__(self,clock,parts,ack=None):
        super().__init__(clock);self.parts=list(parts);self.ack=ack;self.start=None;self.written=b'';self.done=False
    def write(self,r,b):
        if self.start is None:self.start=self.clock.t
        n,delta=self.parts.pop(0);self.clock.t+=delta
        if n is None:raise OSError('unknown write extent')
        self.written+=b[:n];self.done=self.written==b'info\n';return n
    def read(self,r,limit):
        if self.done and self.ack is not None:
            self.clock.t=max(self.clock.t,self.start+self.ack);self.ack=None;return (banner(r,BUILDS[r])+'\n').encode()
        return super().read(r,limit)


class Tests(unittest.TestCase):
    def setup_tx(self,parts,ack=None):
        c=Clock();b=Timed(c,parts,ack);b.schedule=[(1,'TX',startup('TX'))];e=OperatorEngine(b,c,Operator(),BUILDS,PORTS);e.phase('admit');e.open('TX');e.wait_until(1);return e,b
    def terminal(self,e,reason):
        with self.assertRaisesRegex((ValueError,OSError),reason):e.execute([('command','TX','info')])
        self.assertTrue(e.stopped)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive';e.save(p);v=reopen_operator(p,BUILDS,PORTS,False);self.assertEqual(v['status'],'TERMINAL_ARCHIVE_INTEGRITY');self.assertTrue(v['command_transactions']['terminal'])
            self.assertEqual((p/'raw/TX_out.raw').read_bytes(),e.streams['TX','out'])
            # Rehashed raw bytes are insufficient to hide a missing write result.
            m=json.loads((p/'timeline.json').read_text());m['events']=[x for x in m['events'] if x['kind']!='write_result'];(p/'timeline.json').write_text(json.dumps(m))
            if e.streams['TX','out']:
                with self.assertRaises(ValueError):reopen_operator(p,BUILDS,PORTS,False)
    def test_late_partial_write_preserved(self):
        e,b=self.setup_tx([(2,5*NS+1)]);self.terminal(e,'write timeout');self.assertEqual(e.streams['TX','out'],b'in');self.assertEqual(b.written,b'in')
    def test_late_full_write_preserved(self):
        e,b=self.setup_tx([(5,5*NS+1)]);self.terminal(e,'write timeout');self.assertEqual(e.streams['TX','out'],b'info\n')
    def test_late_ack_after_partial_write(self):
        e,b=self.setup_tx([(2,2*NS),(3,2*NS)],5*NS+1);self.terminal(e,'command timeout');self.assertEqual(e.streams['TX','out'],b'info\n');self.assertFalse(next(x for x in e.timeline if x['kind']=='command_ack')['accepted'])
    def test_exact_absolute_deadline(self):
        e,b=self.setup_tx([(2,2*NS),(3,2*NS)],5*NS);e.command('TX','info');a=next(x for x in e.timeline if x['kind']=='command_ack');i=next(x for x in e.timeline if x['kind']=='command_intent');self.assertTrue(a['accepted']);self.assertEqual(a['host_ns'],i['deadline_ns']);self.assertEqual(audit_transactions(e.events,e.streams,e.timeline,False)['transactions'],1)
        m=copy.deepcopy(e.timeline);next(x for x in m if x['kind']=='command_intent')['deadline_ns']+=1
        with self.assertRaisesRegex(ValueError,'absolute deadline'):audit_transactions(e.events,e.streams,m,False)
    def test_unknown_extent(self):
        e,b=self.setup_tx([(2,1),(None,1)]);self.terminal(e,'unknown write extent');self.assertEqual(e.streams['TX','out'],b'in');self.assertTrue(any(x['kind']=='write_unknown' for x in e.timeline))
    def test_silent_ack(self):
        e,b=self.setup_tx([(5,0)]);self.terminal(e,'command timeout');self.assertEqual(e.streams['TX','out'],b'info\n')
    def test_zero_write_deadline(self):
        e,b=self.setup_tx([(0,5*NS)]);self.terminal(e,'write timeout');self.assertEqual(e.streams['TX','out'],b'')
    def test_monitor_fresh_stale_boot_end(self):
        seen=[];ready=threading.Event()
        def write(s):seen.append(s);ready.set()
        display=LatestDisplay(write);c=Clock();b=Replay(c);e=OperatorEngine(b,c,Operator(),BUILDS,PORTS,display=display);m=Monitor();m.boot('RX',BOOTS['RX']);m.feed('RX','FC_OBS_LOCAL',parse(active(),'RX')[1],0)
        def show(t):
            c.t=t;ready.clear();e.display_poll({'monitor':m},t);self.assertTrue(ready.wait(1));return seen[-1]
        self.assertIn('RX LOCAL ACTUAL ACTIVE',show(0));self.assertIn('RX LOCAL ACTUAL UNKNOWN',show(450_000_000));m.boot('RX',BOOTS['RX']);m.feed('RX','FC_OBS_LOCAL',parse(local(),'RX')[1],700_000_000);self.assertIn('RX LOCAL ACTUAL BOOTING',show(700_000_000));m.feed('RX','FC_OBS_LOCAL',parse(local(i=2,event='end',ms=1,gen=1,mode=1),'RX')[1],950_000_000);m.lifecycle('RX','FC_END');self.assertIn('RX LOCAL ACTUAL DISARMED',show(950_000_000))
    def test_viewer_stale_file_is_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'monitor.txt';self.assertIn('UNKNOWN',read_view(p,0));p.write_text('Observed monotonic_ns=100; view stale if not refreshed (450ms). READ ONLY\nBENCH_ONLY | MOCK HEALTH | VIRTUAL OUTPUT ONLY\nRX LOCAL ACTUAL ACTIVE\n');self.assertIn('ACTIVE',read_view(p,100));self.assertNotIn('ACTIVE',read_view(p,450_000_100));self.assertIn('UNKNOWN',read_view(p,450_000_100))
    def test_monitor_slow_writer_bounded(self):
        entered=threading.Event();release=threading.Event();d=LatestDisplay(lambda _: (entered.set(),release.wait(2)))
        try:
            self.assertTrue(d.offer('first'));self.assertTrue(entered.wait(1))
            for i in range(20):self.assertTrue(d.offer(str(i)))
            self.assertEqual(d.pending.qsize(),1);self.assertGreater(d.dropped,0)
        finally:release.set()
    def test_monitor_fault_does_not_stop(self):
        called=threading.Event()
        def fail(_):called.set();raise OSError('display')
        d=LatestDisplay(fail);c=Clock();b=Replay(c);e=OperatorEngine(b,c,Operator(),BUILDS,PORTS,display=d);e.phase('admit');e.open('TX');b.schedule=[(1,'TX',startup('TX'))];e.wait_until(1);self.assertTrue(called.wait(1));d.thread.join(1);e.poll();self.assertTrue(e.display_failed);self.assertFalse(e.stopped);self.assertTrue(any(x['kind']=='monitor_fault' for x in e.timeline))
if __name__=='__main__':unittest.main(verbosity=2)
