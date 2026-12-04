import copy
import unittest
from run_obs3 import *

class GuardTests(unittest.TestCase):
    def inputs(self):
        m=dict(schema='OBS3_TEST_ADMISSION_V1',status='HELD_FAKE_ONLY',head='a'*40,tree='b'*40,gates=dict.fromkeys(GATES,'PASS'),blobs={'src/fc_session.cpp':'c'*40})
        s=dict(head=m['head'],tree=m['tree'],clean=True,blobs=dict(m['blobs']),private=dict.fromkeys(PRIVATE,'d'*64))
        p=dict(private=dict(s['private']),receipt_sha256='e'*64,consumed=True)
        r=dict(schema='OBS3_FAKE_RECEIPT_V1',head=m['head'],tree=m['tree'],admission_sha256=digest(m),prior_receipt_sha256=p['receipt_sha256'],roles=list(ROLES),authorization='FAKE_ONLY',status='NEW')
        return m,r,s,p,{}
    def test_fake_success(self):
        a=self.inputs();f=FakeProcesses([0,0]);self.assertTrue(qualify_fake(*a,f));self.assertEqual(f.calls,list(ROLES));self.assertEqual(a[-1]['status'],'CONSUMED_FAKE_PASS')
        with self.assertRaises(ValueError):qualify_fake(*a,f)
    def test_first_failure_no_rx(self):
        a=self.inputs();f=FakeProcesses([1,0]);self.assertFalse(qualify_fake(*a,f));self.assertEqual(f.calls,['fcl_tx']);self.assertEqual(a[-1]['status'],'CONSUMED_STOP')
    def test_second_failure_no_retry(self):
        a=self.inputs();f=FakeProcesses([0,2]);self.assertFalse(qualify_fake(*a,f));self.assertEqual(f.calls,list(ROLES));self.assertEqual(a[-1]['status'],'CONSUMED_STOP')
    def test_mutations(self):
        cases=[(0,'gates',dict.fromkeys(GATES,'PARTIAL')),(1,'authorization','OWNER_GO'),(1,'admission_sha256','f'*64),(2,'head','f'*40),(2,'tree','f'*40),(2,'clean',False),(2,'blobs',{}),(2,'private',{}),(3,'consumed',False),(4,'status','CONSUMED')]
        for i,k,v in cases:
            a=self.inputs();a[i][k]=v;f=FakeProcesses([0,0]);
            with self.subTest(k=k),self.assertRaises(ValueError):qualify_fake(*a,f)
            self.assertFalse(f.calls)
    def test_real_process_denied(self):
        with self.assertRaises(ValueError):qualify_fake(*self.inputs(),object())
if __name__=='__main__':unittest.main(verbosity=2)
