"""Focused conformance and host lifecycle fixtures; no hardware."""
import math, unittest
from dataclasses import replace
from flutter import *
from test_v3 import sample

class FlutterTests(unittest.TestCase):
    def test_frequency(self):
        for u,f in [(0,0),(.05,0),(.525,2.5),(1,4)]:self.assertAlmostEqual(frequency(u,4),f)
        self.assertEqual(frequency(1,6),6)
    def test_phase_wave(self):
        for kind in ('triangle','sine'):
            for ph,v in [(0,-1),(.25,0),(.5,1),(.75,0),(1,-1)]:self.assertAlmostEqual(wave(ph,kind),v)
        m=FlutterModel(FlutterProfile());m.update(sample(),0,True);m.update(sample(2),.01,True)
        self.assertEqual(m.phase,.75);self.assertAlmostEqual(m.targets[0],0.)
        m.update(sample(3),.02,True);self.assertAlmostEqual(m.phase,.75+10*DT*frequency(.8,4))
    def test_authority(self):
        self.assertEqual(authority(0,'Cruise'),10)
        self.assertAlmostEqual(authority(.5,'Cruise'),22.5)
        self.assertEqual(authority(1,'Sport'),70)
        self.assertEqual(authority(1,'Hover'),54)
    def test_mixer(self):
        p=preset('Cruise','reference')
        raw,n=mix(p,.5,1,0);self.assertEqual(raw,[75,-75]);self.assertEqual(n,0)
        raw,n=mix(p,.5,1,70);self.assertAlmostEqual(raw[0],105);self.assertAlmostEqual(raw[1],-63)
        raw,n=mix(p,.5,1,-70);self.assertAlmostEqual(raw[0],63);self.assertAlmostEqual(raw[1],-105)
        p=replace(p,upper=50,lower=75,pitch=96,left=Servo(trim=2),right=Servo(trim=-3))
        self.assertEqual(mix(p,0,1,0)[0],[-54,53])
        self.assertEqual(mix(p,.5,1,0)[0],[71,-72])
        self.assertAlmostEqual(mix(replace(p,fixed=False),.5,.2,0)[0][0],-4+75*50/90)
    def test_mapping(self):
        for e,(lo,hi,a,b,c,hz) in ENVELOPES.items():
            self.assertEqual([encode(x,e) for x in (lo,0,hi)],[a,b,c])
            for us in range(a,c+1):self.assertEqual(encode(decode(us,e),e),us)
    def test_deadband_and_clamp(self):
        m=FlutterModel(preset('Sport','full'));m.update(sample(),0,True);m.update(sample(2),.01,True)
        m.phase=.5;m.pilot=60;m.plan(sample(2),DT);self.assertTrue(m.travel_limited[0]);self.assertEqual(m.targets[0],90)
        before=m.write_count;m.plan(sample(2),DT);self.assertEqual(m.write_count,before)
    def test_lifecycle(self):
        for bad in [None,sample(3,et=50),sample(3,mode=4,enable=0,et=0),sample(3,generation=3),sample(3,age=450),sample(3,fault=1)]:
            m=FlutterModel(FlutterProfile());m.update(sample(),0,True);m.update(sample(2),.01,True);self.assertTrue(m.active)
            angle=m.plants[0].angle;r=m.update(bad,.02,True);self.assertIsNone(r['left_pwm_us']);self.assertEqual(r['left_angle_deg'],angle)
            self.assertIsNone(m.update(sample(2),.03,True)['left_pwm_us'])
        m=FlutterModel(FlutterProfile());m.update(sample(),0,True);m.update(sample(2),.01,True);self.assertIsNone(m.update(sample(3),.2,True)['left_pwm_us'])
    def test_carrier_and_plant(self):
        for e in ENVELOPES:
            m=FlutterModel(preset('Sport',e));m.update(sample(),0,True);m.update(sample(2),.01,True)
            for _ in range(1000):
                m.step(sample(2));self.assertTrue(all(ENVELOPES[e][2]<=v<=ENVELOPES[e][4] for v in m.pulses));self.assertTrue(all(abs(p.velocity)<=750.000001 for p in m.plants))
            self.assertEqual(m.frame_count,1+ENVELOPES[e][-1])
    def test_steering_first_then_active(self):
        m=FlutterModel(preset('Sport'));m.update(sample(1,es=1000),0,True);m.update(sample(2,es=1000),.01,True)
        self.assertEqual(m.pilot,15);m.update(sample(3,es=1000),.02,True);self.assertAlmostEqual(m.pilot,56.7);m.update(sample(4,es=1000,et=1000),.03,True);self.assertEqual(m.pilot,60)
    def test_determinism(self):
        def run():
            m=FlutterModel(FlutterProfile());return [m.update(sample(i//100+1,es=1000 if i>400 else -1000),i*DT,i%100==0) for i in range(1000)]
        self.assertEqual(run(),run())

if __name__=='__main__':unittest.main(verbosity=2)
