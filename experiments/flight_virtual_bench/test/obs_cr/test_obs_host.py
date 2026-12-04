import hashlib, unittest
from obs_host import *

class Tests(unittest.TestCase):
    def test_raw(self):
        raw=b'a\nb\n';e=dict(role='RX',offset=0,n=4,host_ns=1,sha256=hashlib.sha256(raw).hexdigest())
        self.assertTrue(exact_bytes(raw,[e],'RX'))
        for change in (dict(offset=1),dict(n=3),dict(sha256='x'),dict(role='TX')):
            with self.assertRaises(ValueError):exact_bytes(raw,[dict(e,**change)],'RX')
    def test_cursor(self):
        p=PhaseCursor();p.complete('admit',True)
        with self.assertRaises(ValueError):p.complete('normal',True)
        with self.assertRaises(ValueError):p.complete('calibrate',True)
    def test_freshness(self):
        a=Authority();a.admit('b',1);r=dict(boot='b',session=1,mode=3,generation=1,last_seq=1,age=100,enable=1,effective=[600,-20],requested=[600,-20],healthy=True,calibrated=True,ms=MASK-2)
        for mode in (3,2):
            a.admit('b',1);s=r if mode==3 else dict(r,mode=2,enable=0,effective=[0,0]);self.assertTrue(a.feed(s,0));self.assertFalse(a.feed(s,349));self.assertEqual(a.view(349)['age'],449);self.assertIsNone(a.view(350));self.assertTrue(a.feed(dict(s,ms=1),351))
            with self.assertRaises(ValueError):a.feed(dict(s,ms=0),352)
    def test_unknown(self):
        a=Authority();a.admit('b',0);self.assertIsNone(a.view(0))
    def test_diagnostics(self):
        a=dict(boot='b',ms=MASK-1,tick_max_us=1000);a.update({k:0 for k in ('auth_valid','accepted','stop','auth_failed','diag_drop','tick_count','tick_over10')+REASONS});b=dict(a,ms=2,tick_count=4,tick_max_us=10000,auth_valid=3,accepted=1,stop=1,nonce=1)
        self.assertEqual(diagnostics(a,b)['nonce'],1)
        for change in (dict(boot='c'),dict(auth_valid=4),dict(tick_max_us=10001),dict(diag_drop=1),dict(tick_over10=1),dict(tick_count=1)):
            with self.assertRaises(ValueError):diagnostics(a,dict(b,**change))
    def test_replay(self):
        e=dict(boot='new',role='RX',host_ns=2,pair='old',authenticated=True,kind='CONTROL',decision='reject',reason='closed')
        f=lambda events:old_session_outcome(events,'old','new','RX',1,3)
        self.assertEqual(f([])['status'],'INCONCLUSIVE');self.assertEqual(f([e])['status'],'PASS');self.assertEqual(f([dict(e,host_ns=4)])['status'],'INCONCLUSIVE')
        for change in (dict(authenticated=False),dict(decision='accept'),dict(reason='duplicate')):
            with self.assertRaises(ValueError):f([dict(e,**change)])
    def test_reboot(self):
        for role,peer in (('TX','RX'),('RX','TX')):
            e=[dict(type=t,role=r,host_ns=i) for i,(t,r) in enumerate([('bound',role),('bound',peer),('reset',role),('boot',role),('bound',peer)])]
            self.assertTrue(live_reset(e,role))
            with self.assertRaises(ValueError):live_reset(e[:2]+[dict(type='end',role=role,host_ns=1)]+e[2:],role)
            with self.assertRaises(ValueError):live_reset(e[:-1],role)
            with self.assertRaises(ValueError):live_reset(e+[dict(type='close',role=peer,host_ns=5)],role)
if __name__=='__main__':unittest.main(verbosity=2)
