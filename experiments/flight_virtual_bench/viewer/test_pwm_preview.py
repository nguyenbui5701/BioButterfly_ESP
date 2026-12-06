import unittest
from pwm_preview import Preview, PERIOD_US


def sample(**kw):
    d=dict(phase=3,mode=3,valid=1,radio=1,enable=1,fault=0,exhausted=0,age=10,et=1000,es=0,boot='a',build='b',session=1,generation=1)
    d.update(kw)
    return d


class Tests(unittest.TestCase):
    def test_unknown(self):
        self.assertIsNone(Preview().update(None,0)['sim_left_us'])
    def test_disabled(self):
        for k,value in [('phase',1),('mode',1),('mode',2),('mode',4),('mode',5),('valid',0),('radio',0),('enable',0),('fault',1),('exhausted',1),('age',450),('et',0),('et',1001),('es',1001)]:
            self.assertEqual(Preview().update(sample(**{k:value}),0)['sim_pwm_state'],'DISABLED')
    def test_bound_and_mirror(self):
        p=Preview()
        for n in range(101):
            v=p.update(sample(),n/100)
            l,r=v['sim_left_us'],v['sim_right_us']
            self.assertEqual(l+r,3040)
            self.assertTrue(1320<=l<=1720<PERIOD_US)
            self.assertTrue(1320<=r<=1720)
    def test_steering(self):
        for es,k in [(-1000,'sim_left_us'),(1000,'sim_right_us')]:
            p=Preview();p.update(sample(es=es),0)
            v=p.update(sample(es=es),.0625)
            self.assertEqual(v[k],1520)
            self.assertNotEqual(v['sim_right_us' if es<0 else 'sim_left_us'],1520)
    def test_throttle(self):
        p=Preview();self.assertEqual(p.update(sample(et=500),0)['sim_flap_hz'],2.5)
        self.assertEqual(p.update(sample(et=1000),.1)['sim_flap_hz'],4)
    def test_reset_and_gap(self):
        p=Preview();p.update(sample(),0);p.update(sample(),.06)
        self.assertIsNone(p.update(None,.07)['sim_right_us'])
        self.assertEqual(p.update(sample(),.1)['sim_left_us'],1520)
        self.assertEqual(p.update(sample(generation=2),.15)['sim_left_us'],1520)
        self.assertEqual(p.update(sample(generation=2),1)['sim_left_us'],1520)


if __name__=='__main__': unittest.main(verbosity=2)
