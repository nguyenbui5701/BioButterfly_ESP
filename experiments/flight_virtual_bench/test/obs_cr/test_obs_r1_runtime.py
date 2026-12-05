import tempfile
import unittest
from pathlib import Path
from obs_runtime import *
from obs_semantic import verify_through
from test_obs_runtime import BUILDS, BOOTS, startup, local, active

class R1Tests(unittest.TestCase):
    def base(self,strict=False):
        f=FakeRunner(FakeTransport([]),BUILDS,strict=strict);f.phase('admit',0)
        f.lifecycle('TX','open',1);f.lifecycle('RX','open',2);f.bytes('TX','in',startup('TX'),3);f.bytes('RX','in',startup('RX'),4);f.bytes('RX','in',(local()+'\n').encode(),5);return f
    def test_strict_phase_no_calibration(self):
        f=self.base(True);f.phase('calibrate',6)
        with self.assertRaisesRegex(ValueError,'mandatory phase'):f.phase('normal',7)
        self.assertTrue(f.stopped)
    def test_missing_admission(self):
        f=FakeRunner(FakeTransport([]),BUILDS,strict=True);f.phase('admit',0)
        with self.assertRaises(ValueError):f.phase('calibrate',1)
        self.assertTrue(f.stopped)
    def test_same_ms_no_refresh(self):
        m=Monitor();m.boot('RX',BOOTS['RX']);_,r=parse(local(),'RX');m.feed('RX','FC_OBS_LOCAL',r,0);m.feed('RX','FC_OBS_LOCAL',dict(r,id=2),300_000_000)
        self.assertIsNone(m.view('RX','FC_OBS_LOCAL',450_000_000))
    def test_logger_schema(self):
        b=BOOTS['RX'];line=f'FC_OBS_LOG boot={b} high=16 lost=0 zero=2 partial=3 deferred=4';self.assertEqual(parse(line,'RX')[1]['partial'],3)
        for bad in (line.replace('high=16','high=17'),line.replace('lost=0','lost=1')):
            with self.assertRaises(ValueError):parse(bad,'RX')
    def test_preserve_failure_archive(self):
        f=self.base();bad=b'FC_COMMAND_BLOCKED\n'
        with self.assertRaises(ValueError):f.bytes('RX','in',bad,6)
        self.assertTrue(f.stopped)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'private';f.save_private_archive(p);self.assertTrue((p/'RX_in.raw').read_bytes().endswith(bad));self.assertTrue((p/'journal.json').is_file())
            with self.assertRaises(FileExistsError):f.save_private_archive(p)
    def test_empty_mandatory_phase(self):
        f=self.base();f.phase('calibrate',6);f.phase('normal',7)
        with self.assertRaises(ValueError):verify_through(f._check(),'normal')
    def test_stale_safe_flags_phase(self):
        f=self.base();f.phase('calibrate',6);f.phase('normal',7)
        def write(cmd,reply,t):
            f.bytes('TX','out',(cmd+'\n').encode(),t);f.bytes('TX','in',reply.encode(),t+1)
        write('end','FC_END role=TX ms=0\n',8)
        b=BOOTS['TX'];status=f'FC_OBS_LOG boot={b} high=1 lost=0 zero=0 partial=0 deferred=0\nFC_OBS_EMIT_STATUS boot={b} total=0 pending=0 stored=0 active=0 overflow=0\nFC_OBS_AUTH boot={b} phase=0 examined=0 auth=0 open_failed=0 unexamined=0 drop=0 pending=0 saturated=0\n'
        status+=''.join(f'FC_OBS_KIND boot={b} kind={k} values='+','.join(['0']*13)+'\n' for k in range(1,7));status+='FC_STATUS role=TX phase=0 scheduled=0 skipped=0 sent=0 mac_ok=0 invalid=0 pause=0 max_loop=0 trace_overflow=0 fault=0 pending=0\n'
        write('status',status,10);write('dump','FC_TRACE_BEGIN role=TX count=0 overflow=0\nFC_TRACE_END role=TX count=0 overflow=0\n',12)
        write('begin','FC_BEGIN role=TX\n',14)
        for t,s in enumerate(STAGES[3:],16):f.phase(s,t)
        with self.assertRaisesRegex(ValueError,'unsafe close'):f.lifecycle('TX','close',30)
if __name__=='__main__':unittest.main(verbosity=2)
