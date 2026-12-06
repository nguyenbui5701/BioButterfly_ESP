import tempfile
import unittest
from pathlib import Path
from obs3_admission import *


def inputs():
    m=dict(schema='OBS3_HELD_V2',status='HELD_FAKE_ONLY',head='a'*40,tree='b'*40,roles={r:list(ROLE_PATHS[r]) for r in ROLES},source=dict.fromkeys(SOURCE_PATHS,'c'*40),host=dict.fromkeys(HOST_PATHS,'d'*40),gates={g:dict(status='FAKE_PASS',evidence_sha256='e'*64) for g in GATES})
    s=dict(head=m['head'],tree=m['tree'],clean=True,source=dict(m['source']),host=dict(m['host']),gate_evidence={k:v['evidence_sha256'] for k,v in m['gates'].items()},private=dict.fromkeys(PRIVATE,'f'*64))
    p=dict(private=dict(s['private']),receipt_sha256='1'*64,consumed=True)
    r=dict(schema='OBS3_FAKE_RECEIPT_V2',status='NEW',authorization='FAKE_ONLY',head=m['head'],tree=m['tree'],admission_sha256=digest(m),prior_receipt_sha256=p['receipt_sha256'],roles=list(ROLES))
    return m,s,p,r


class Tests(unittest.TestCase):
    def denied(self, edit):
        a=inputs();edit(*a);a[3]['admission_sha256']=digest(a[0]);f=FakeBuild([0,0],[True,True])
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises((ValueError,KeyError)):qualify(*a,d,f)
            self.assertEqual(f.calls,[]);self.assertFalse(list(Path(d).iterdir()))
    def test_success_and_restart_denied(self):
        with tempfile.TemporaryDirectory() as d:
            f=FakeBuild([0,0],[True,True]);self.assertTrue(qualify(*inputs(),d,f))
            self.assertEqual(f.calls,[('build','fcl_tx'),('collect','fcl_tx'),('build','fcl_rx'),('collect','fcl_rx')]);p=Path(d)/'OBS3_FAKE_ONE_USE';self.assertTrue((p/'FAKE_PASS.json').is_file())
            other=FakeBuild([0,0],[True,True])
            with self.assertRaises(FileExistsError):qualify(*inputs(),d,other)
            self.assertFalse(other.calls)
    def test_partial_consume_denied(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'OBS3_FAKE_ONE_USE').mkdir();f=FakeBuild([0,0],[True,True])
            with self.assertRaises(FileExistsError):qualify(*inputs(),d,f)
            self.assertFalse(f.calls)
    def test_missing_source_on_both_sides(self):
        def edit(m,s,p,r):m['source'].pop(SOURCE_PATHS[0]);s['source'].pop(SOURCE_PATHS[0])
        self.denied(edit)
    def test_extra_source_on_both_sides(self):
        def edit(m,s,p,r):m['source']['extra.cpp']='a'*40;s['source']['extra.cpp']='a'*40
        self.denied(edit)
    def test_missing_host_on_both_sides(self):
        def edit(m,s,p,r):m['host'].pop(HOST_PATHS[0]);s['host'].pop(HOST_PATHS[0])
        self.denied(edit)
    def test_role_closure(self):
        self.denied(lambda m,s,p,r:m['roles']['fcl_tx'].pop())
    def test_gate_and_evidence(self):
        for change in ({'status':'PARTIAL','evidence_sha256':'e'*64},{'status':'FAKE_PASS','evidence_sha256':''}):
            self.denied(lambda m,s,p,r:m['gates'].update(D01=change))
    def test_observed_evidence(self):
        self.denied(lambda m,s,p,r:s['gate_evidence'].update(D01='9'*64))
    def test_observed_identity(self):
        self.denied(lambda m,s,p,r:s['source'].update({SOURCE_PATHS[0]:'9'*40}))
        self.denied(lambda m,s,p,r:s.update(clean=False))
        self.denied(lambda m,s,p,r:s.update(tree='9'*40))
    def test_private_prior_and_owner_authority(self):
        self.denied(lambda m,s,p,r:s['private'].update({PRIVATE[0]:'9'*64}))
        self.denied(lambda m,s,p,r:p.update(consumed=False))
        self.denied(lambda m,s,p,r:r.update(authorization='OWNER_GO'))
    def test_stop_build_or_collection(self):
        for exits,collections,expected in (([1,0],[True,True],[('build','fcl_tx')]),([0,0],[False,True],[('build','fcl_tx'),('collect','fcl_tx')]),([0,1],[True,True],[('build','fcl_tx'),('collect','fcl_tx'),('build','fcl_rx')]),([0,0],[True,False],[('build','fcl_tx'),('collect','fcl_tx'),('build','fcl_rx'),('collect','fcl_rx')])):
            with self.subTest(exits=exits,collections=collections),tempfile.TemporaryDirectory() as d:
                f=FakeBuild(exits,collections);self.assertFalse(qualify(*inputs(),d,f));self.assertEqual(f.calls,expected);self.assertTrue((Path(d)/'OBS3_FAKE_ONE_USE'/'STOP.json').is_file())
                other=FakeBuild([0,0],[True,True])
                with self.assertRaises(FileExistsError):qualify(*inputs(),d,other)
                self.assertFalse(other.calls)
    def test_real_process_and_bad_fixture_denied(self):
        with tempfile.TemporaryDirectory() as d:
            for f in (object(),FakeBuild([0],[True,True]),FakeBuild([0,0],[1,1])):
                with self.assertRaises(ValueError):qualify(*inputs(),d,f)
            self.assertFalse(list(Path(d).iterdir()))
if __name__=='__main__':unittest.main(verbosity=2)
