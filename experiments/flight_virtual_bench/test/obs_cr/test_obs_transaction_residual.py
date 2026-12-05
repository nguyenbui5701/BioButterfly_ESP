"""Focused command and monitor residual qualification; no device API."""
import copy
import json
import tempfile
import threading
import unittest
from pathlib import Path
from obs_operator import OperatorEngine, reopen_operator
from obs_transactions import audit_transactions
from obs_display import LatestDisplay, read_view, file_writer
from obs_runtime import Monitor, parse, banner, sha
from obs_bound_runner import NS
from test_obs_runtime import BUILDS, startup, active, local, remote, BOOTS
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
            p=Path(d)/'monitor.txt';self.assertIn('UNKNOWN',read_view(p,0));p.write_text('Observed monotonic_ns=100; expires_monotonic_ns=450000100; READ ONLY\nBENCH_ONLY | MOCK HEALTH | VIRTUAL OUTPUT ONLY\nRX LOCAL ACTUAL ACTIVE\n');self.assertIn('ACTIVE',read_view(p,100));self.assertNotIn('ACTIVE',read_view(p,450_000_100));self.assertIn('UNKNOWN',read_view(p,450_000_100))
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
    def test_monitor_source_expiry_at_render_400ms(self):
        m=Monitor();m.boot('RX',BOOTS['RX']);m.feed('RX','FC_OBS_LOCAL',parse(active(),'RX')[1],0)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'monitor.txt';write=file_writer(p)
            for now in (0,200_000_000,400_000_000):
                body,expiry=m.render_with_expiry(now);self.assertEqual(expiry,450_000_000);self.assertEqual(body,m.render(now));write(f'Observed monotonic_ns={now}; expires_monotonic_ns={expiry}; READ ONLY\n'+body)
            self.assertIn('RX LOCAL ACTUAL ACTIVE',read_view(p,449_999_999))
            for now in (450_000_000,500_000_000,849_999_999):self.assertNotIn('ACTIVE',read_view(p,now));self.assertIn('UNKNOWN',read_view(p,now))
            self.assertEqual(m.render_with_expiry(450_000_000)[1],450_000_000);self.assertNotIn('ACTIVE',m.render(450_000_000))
    def test_monitor_reported_age_and_independent_rows(self):
        for mode in (2,3):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                m=Monitor();m.boot('RX',BOOTS['RX']);m.boot('TX',BOOTS['TX']);m.feed('RX','FC_OBS_LOCAL',parse(active(),'RX')[1],100_000_000)
                row=remote().replace('age=0','age=430')
                if mode==2:row=row.replace('mode=3','mode=2').replace('enable=1','enable=0').replace('effective=600,-20','effective=0,0')
                m.feed('TX','FC_TX_STATE',parse(row,'TX')[1],110_000_000);body,expiry=m.render_with_expiry(120_000_000);self.assertEqual(expiry,130_000_000)
                label='TX REMOTE STATE '+('ARMED_IDLE' if mode==2 else 'ACTIVE');self.assertIn(label,body)
                p=Path(d)/'monitor.txt';file_writer(p)(f'Observed monotonic_ns=120000000; expires_monotonic_ns={expiry}; READ ONLY\n'+body)
                self.assertIn(label,read_view(p,129_999_999));self.assertNotIn(label,read_view(p,130_000_000));self.assertIn('UNKNOWN',read_view(p,130_000_000))
                body,expiry=m.render_with_expiry(130_000_000);self.assertIn('RX LOCAL ACTUAL ACTIVE',body);self.assertIn('TX REMOTE STATE UNKNOWN',body);self.assertEqual(expiry,550_000_000)
    def test_monitor_metadata_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'monitor.txt';body='\nBENCH_ONLY | MOCK HEALTH | VIRTUAL OUTPUT ONLY\nRX LOCAL ACTUAL ACTIVE\n'
            for meta in ('Observed monotonic_ns=100; READ ONLY','Observed monotonic_ns=-1; expires_monotonic_ns=200; READ ONLY','Observed monotonic_ns=101; expires_monotonic_ns=200; READ ONLY','Observed monotonic_ns=100; expires_monotonic_ns=-1; READ ONLY','Observed monotonic_ns=100; expires_monotonic_ns=99; READ ONLY','Observed monotonic_ns=100; expires_monotonic_ns=450000101; READ ONLY','Observed monotonic_ns=100; expires_monotonic_ns=NaN; READ ONLY','Observed monotonic_ns=100; expires_monotonic_ns=200; expires_monotonic_ns=300; READ ONLY'):
                with self.subTest(meta=meta):
                    p.write_text(meta+body);self.assertIn('UNKNOWN',read_view(p,100));self.assertNotIn('ACTIVE',read_view(p,100))
    def test_monitor_stalled_publish_keeps_expiry(self):
        entered=threading.Event();release=threading.Event();published=threading.Event()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'monitor.txt';write=file_writer(p)
            def slow(text):entered.set();release.wait(2);write(text);published.set()
            c=Clock(400_000_000);b=Replay(c);sink=LatestDisplay(slow);e=OperatorEngine(b,c,Operator(),BUILDS,PORTS,display=sink);m=Monitor();m.boot('RX',BOOTS['RX']);m.feed('RX','FC_OBS_LOCAL',parse(active(),'RX')[1],0)
            try:
                e.display_poll({'monitor':m},c.t);self.assertTrue(entered.wait(1));self.assertIn('UNKNOWN',read_view(p,c.t));c.t=500_000_000
                release.set();self.assertTrue(published.wait(1));self.assertIn('expires_monotonic_ns=450000000',p.read_text());self.assertNotIn('ACTIVE',read_view(p,c.t));self.assertIn('UNKNOWN',read_view(p,c.t));self.assertFalse(e.stopped)
            finally:release.set()
    def test_monitor_engine_poll_file_integration(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'monitor.txt';write=file_writer(p);done=threading.Event();seen=[]
            def publish(text):write(text);seen.append(text);done.set()
            c=Clock();b=Replay(c);sink=LatestDisplay(publish);e=OperatorEngine(b,c,Operator(),BUILDS,PORTS,display=sink)
            e.phase('admit');e.open('RX');b.schedule=[(0,'RX',startup('RX')+(local()+'\n').encode())]
            for t in (0,200_000_000,400_000_000):
                c.t=t;done.clear();e.poll();self.assertTrue(done.wait(1));self.assertIn('expires_monotonic_ns=450000000',seen[-1]);self.assertIn('RX LOCAL ACTUAL BOOTING',read_view(p,t))
                c.t=t+100_000_000;e.poll();self.assertEqual(e.display_at,t)
            self.assertEqual(len(seen),3);self.assertIn('BOOTING',read_view(p,449_999_999));self.assertNotIn('BOOTING',read_view(p,450_000_000));self.assertIn('UNKNOWN',read_view(p,450_000_000));self.assertFalse(e.stopped);self.assertFalse(e.display_failed);self.assertEqual(b.calls,[('open','RX')])
if __name__=='__main__':unittest.main(verbosity=2)
