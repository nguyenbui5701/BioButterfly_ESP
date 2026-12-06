import tempfile, csv, json, zipfile, zlib, unittest
from pathlib import Path
import virtual_butterfly_v2 as v

def wire(n, **kw):
    d=dict(boot='1234567890123456',build=v.BUILD,sample=n,ms=n*100,phase=3,session=123,generation=1,seq=n*2,age=10,mode=1,reason=3,flags=7,valid=1,lx=0,ly=0,rx=0,ry=0,buttons=0,rt=0,rs=0,et=0,es=0,enable=0,fault=0,exhausted=0,drops=0,radio=1)
    d.update(kw); b=('VCO1,'+','.join(str(d[k]) for k in v.FIELDS)).encode();return b+b',%08x\n'%zlib.crc32(b)
class Tests(unittest.TestCase):
    def test_freshness_duplicate(self):
        o=v.Observation();self.assertEqual(o.read(wire(1),.1),(None,False));self.assertTrue(o.read(wire(2),.2)[1]);self.assertFalse(o.read(b'',.25)[1]);self.assertEqual(o.read(b'',.8),(None,False))
    def test_build(self):
        o=v.Observation();o.read(wire(1,build='a'*40),.1);self.assertEqual(o.read(wire(2,build='a'*40),.2),(None,False))
    def test_crc(self):
        o=v.Observation();o.read(wire(1),.1);o.read(wire(2),.2);self.assertEqual(o.read(wire(3)[:-2]+b'x\n',.3),(None,False))
    def test_boot_change(self):
        o=v.Observation();o.read(wire(1),.1);o.read(wire(2),.2);self.assertEqual(o.read(wire(3,boot='2234567890123456'),.3),(None,False));self.assertTrue(o.read(wire(4,boot='2234567890123456'),.4)[1])
    def test_arm_advisory(self):
        o=v.Observation()
        for n in range(1,10):o.read(wire(n),n*.1)
        self.assertTrue(o.qualified)
        for n in range(10,22):o.read(wire(n,buttons=1),n*.1)
        self.assertAlmostEqual(o.progress,1.5)
        o.read(wire(22,buttons=1,lx=4),2.2);self.assertFalse(o.qualified);self.assertEqual(o.progress,0)
    def test_arm_held_start(self):
        o=v.Observation()
        for n in range(1,25):o.read(wire(n,buttons=1),n*.1)
        self.assertFalse(o.qualified);self.assertEqual(o.progress,0)
    def test_stale_and_invalid_resets(self):
        o=v.Observation()
        for n in range(1,10):o.read(wire(n),n*.1)
        self.assertTrue(o.qualified);o.read(b'',2);self.assertFalse(o.qualified)
    def test_record(self):
        with tempfile.TemporaryDirectory() as p:
            r=v.Recorder(Path(p),'COM3');o=v.Observation();o.read(wire(1),.1);d,new=o.read(wire(2),.2);r.observe('LIVE',d,new);r.observe('LIVE',d,False);r.observe('UNKNOWN / STALE',None,False);z=r.finish()
            with zipfile.ZipFile(z) as f:
                self.assertIsNone(f.testzip());s=json.loads(f.read('summary.json'));rows=list(csv.DictReader(f.read('observations.csv').decode().splitlines()));self.assertEqual(s['samples'],1);self.assertEqual(len(rows),4);self.assertEqual(rows[-1]['lx'],'');self.assertEqual(rows[2]['seq'],'4');self.assertIn('not RF delivery',s['limitation'])
    def test_explicit_build(self):
        o=v.Observation('a'*40);o.read(wire(1,build='a'*40),.1);self.assertTrue(o.read(wire(2,build='a'*40),.2)[1]);self.assertEqual(o.read(wire(3),.3),(None,False))
    def test_lifecycle_events(self):
        with tempfile.TemporaryDirectory() as p:
            r=v.Recorder(Path(p),'COM3','a'*40);o=v.Observation('a'*40)
            for n,kw in enumerate(({}, {}, {'mode':4,'reason':6,'valid':0}, {'mode':4,'reason':6,'valid':0}, {'mode':1,'reason':14}, {'session':0,'phase':1,'seq':0,'age':4294967295,'valid':0,'reason':2}, {'session':456,'reason':1}),1):
                d,new=o.read(wire(n,build='a'*40,**kw),n*.1);r.observe('LIVE' if d else 'UNKNOWN / STALE',d,new)
            with zipfile.ZipFile(r.finish()) as f:
                s=json.loads(f.read('summary.json'));self.assertEqual(s['expected_build'],'a'*40);self.assertEqual(s['events']['RX_STOP_REASON_STOP'],1);self.assertEqual(s['events']['RX_RECOVERED'],1);self.assertEqual(s['events']['SESSION_CLOSED'],1);self.assertEqual(s['events']['SESSION_BOUND'],1);self.assertEqual(s['samples'],6)
    def test_reset(self):
        o=v.Observation();o.read(wire(1),.1);o.read(wire(2),.2);o.reset();self.assertEqual(o.read(b'',.3),(None,False))
    def test_cap(self):
        with tempfile.TemporaryDirectory() as p:
            r=v.Recorder(Path(p),'COM3');r.rows=v.LIMIT;r.record('LIVE');z=r.finish()
            with zipfile.ZipFile(z) as f:self.assertTrue(json.loads(f.read('summary.json'))['truncated'])
if __name__=='__main__':unittest.main(verbosity=2)
