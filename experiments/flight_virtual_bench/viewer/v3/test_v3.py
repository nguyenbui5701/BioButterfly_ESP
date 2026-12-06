import csv, io, json, math, tempfile, unittest, zipfile, zlib
from pathlib import Path
from model import *
from app import replay, live, FIELDS, Observation, decode_row


def sample(n=1,**kw):
    d=dict(boot='1234567890abcdef',build=BUILD,sample=n,ms=n*100,phase=3,session=42,generation=2,seq=n,age=10,mode=3,reason=5,flags=7,valid=1,lx=0,ly=-800,rx=0,ry=0,buttons=0,rt=800,rs=0,et=800,es=0,enable=1,fault=0,exhausted=0,drops=0,radio=1)
    d.update(kw);return d


def wire(n,**kw):
    d=sample(n,**kw);b=('VCO1,'+','.join(str(d[k]) for k in FIELDS)).encode();return b+b','+format(zlib.crc32(b),'08x').encode()+b'\n'


def trajectory(profile=Profile(),steer=0):
    m=Model(profile);rows=[]
    for n in range(1001):
        d=sample(n//100+1,es=steer,rs=steer,rx=-steer)
        rows.append(m.update(d,n*.001,n%100==0))
    return rows


class Tests(unittest.TestCase):
    def test_wave(self):
        for kind in ('sine','triangle'):
            for ph,expect in [(0,0),(.25,1),(.5,0),(.75,-1),(1,0)]:self.assertAlmostEqual(waveform(ph,kind),expect)
    def test_pulse(self):
        self.assertEqual([pulse(x) for x in (LO,0,HI)],[1320,1520,1720])
        for us in range(1320,1721):self.assertEqual(pulse(angle_from_pulse(us)),us)
    def test_profile(self):
        for p in [lambda:Servo(tau=float('nan')),lambda:Servo(speed=751),lambda:Profile(gain=.3),lambda:Profile(upper=27)]:
            with self.assertRaises(ValueError):p()
    def test_rate_and_delay(self):
        p=Plant(Servo(tau=.001,delay_ms=10,speed=200,deadband=0))
        for _ in range(10):p.step(20);self.assertEqual(p.angle,0)
        p.step(20);self.assertAlmostEqual(p.angle,.2)
        for _ in range(200):p.step(20);self.assertLessEqual(abs(p.velocity),200.000001)
    def test_lag(self):
        p=Plant(Servo(tau=.05,delay_ms=0,deadband=0))
        for _ in range(50):p.step(5)
        self.assertAlmostEqual(p.angle,5*(1-math.exp(-1)),places=10)
    def test_determinism(self):
        self.assertEqual(trajectory(),trajectory())
    def test_bounds(self):
        for kind in ('triangle','sine'):
            for row in trajectory(Profile(kind,True,26,26,.25,Servo(trim=5),Servo(trim=-5)),1000):
                for k in ('left','right'):
                    if row[k+'_pwm_us'] is not None:self.assertTrue(1320<=row[k+'_pwm_us']<=1720)
                    self.assertTrue(LO<=row[k+'_angle_deg']<=HI)
                    self.assertLessEqual(abs(row[k+'_speed_deg_s']),750.000001)
    def test_mirror_and_steer(self):
        rows=trajectory();r=next(x for x in rows[300:] if abs(x['left_target_deg'])>5)
        self.assertAlmostEqual(r['left_target_deg'],-r['right_target_deg'])
        r=next(x for x in trajectory(steer=1000)[300:] if abs(x['left_target_deg'])>5)
        self.assertGreater(abs(r['left_target_deg']),abs(r['right_target_deg']))
    def test_invalid_and_identity(self):
        for invalid in [None,sample(mode=4,enable=0,et=0),sample(fault=1),sample(age=450),sample(generation=3),sample(build='a'*40),sample(valid=0)]:
            m=Model();m.update(sample(),0,True);m.update(sample(2),.01,True);self.assertTrue(m.active)
            before=m.plants[0].angle;r=m.update(invalid,.02,True)
            self.assertIsNone(r['left_pwm_us']);self.assertEqual(r['left_angle_deg'],before)
    def test_scheduler(self):
        m=Model();m.update(sample(),0,True);m.update(sample(2),.01,True);self.assertTrue(m.active)
        self.assertIsNone(m.update(sample(2),.2)['left_pwm_us']);self.assertIsNone(m.update(sample(2),.21)['left_pwm_us']);self.assertIsNotNone(m.update(sample(3),.22,True)['left_pwm_us'])
    def test_carrier_exact_count(self):
        m=Model();m.update(sample(),0,True);m.update(sample(2),.001,True)
        self.assertEqual(m.frame_count,1)
        for n in range(1,1001):
            m.step(sample(2))
            self.assertEqual(m.frame_count,1+n*333//1000)
        self.assertEqual(m.model_steps,1000)

    def test_no_synthetic_time_and_stale(self):
        m=Model();m.update(sample(),0,True);r=m.update(sample(2,age=400),.01,True)
        self.assertEqual(r['model_elapsed_s'],0)
        self.assertIsNotNone(r['left_pwm_us'])
        self.assertIsNone(m.update(sample(2,age=400),.061)['left_pwm_us'])
        self.assertIsNone(m.update(sample(2,age=400),.07,True)['left_pwm_us'])
        self.assertIsNotNone(m.update(sample(3),.08,True)['left_pwm_us'])

    def test_duplicate_cannot_refresh_clock(self):
        m=Model();m.update(sample(),0,True);m.update(sample(2),.01,True)
        for n in range(1,5): m.update(sample(2),.01+n*.09,True)
        self.assertIsNone(m.update(sample(2),.46,True)['left_pwm_us'])

    def test_phase_continuity_and_transient_demand(self):
        m=Model(Profile(fixed=False));m.update(sample(),0,True);m.update(sample(2),.01,True)
        for n in range(1,151): m.step(sample(2))
        old=m.phase
        m.step(sample(3,et=1000,es=1000))
        self.assertAlmostEqual((m.phase-old)%1,4*DT)
        self.assertTrue(all(math.isfinite(v) for v in m.demand))

    def test_pwm_latch_is_causal(self):
        m=Model(Profile(left=Servo(tau=.001,delay_ms=0,deadband=0),right=Servo(tau=.001,delay_ms=0,deadband=0)))
        m.update(sample(),0,True);m.update(sample(2),.001,True)
        m.ramp=1.;m.phase=.20
        for _ in range(3):m.step(sample(2))
        self.assertEqual(m.plants[0].angle,0)
        m.step(sample(2));self.assertNotEqual(m.pulses[0],1520);self.assertEqual(m.plants[0].angle,0)
        m.step(sample(2));self.assertGreater(m.plants[0].angle,0)

    def test_old_sample_after_stop(self):
        m=Model();m.update(sample(),0,True);m.update(sample(2),.01,True)
        self.assertIsNone(m.update(sample(3,mode=4,valid=0,enable=0,et=0),.02,True)['left_pwm_us'])
        self.assertIsNone(m.update(sample(2),.03,True)['left_pwm_us'])
        self.assertIsNone(m.update(sample(3),.04,True)['left_pwm_us'])
        self.assertIsNotNone(m.update(sample(4),.05,True)['left_pwm_us'])

    def test_observation(self):
        o=Observation(BUILD);self.assertIsNone(o.read(wire(1),0)[0]);self.assertTrue(o.read(wire(2),.1)[1]);self.assertIsNone(o.read(b'',.6)[0]);self.assertIsNone(o.read(wire(3,build='a'*40),.7)[0])
    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'input.csv'
            with p.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=['elapsed_s','event',*FIELDS]);w.writeheader()
                for i in range(1,8):w.writerow(dict(elapsed_s=i*.1,event='SAMPLE',**sample(i)))
                w.writerow(dict(elapsed_s=.8,event='SAMPLE',**sample(8,mode=4,reason=6,enable=0,valid=0,et=0)))
            zpath=replay(p,Path(tmp)/'out',Profile())
            with zipfile.ZipFile(zpath) as z:
                self.assertIsNone(z.testzip());s=json.loads(z.read('summary.json'));self.assertEqual(s['sessions'],1);self.assertEqual(s['modes']['FAILSAFE_STOP'],1);rows=list(csv.DictReader(io.StringIO(z.read('observations.csv').decode())));self.assertEqual(rows[-1]['left_pwm_us'],'');self.assertGreater(s['model_active_rows'],0)


if __name__=='__main__':unittest.main(verbosity=2)
