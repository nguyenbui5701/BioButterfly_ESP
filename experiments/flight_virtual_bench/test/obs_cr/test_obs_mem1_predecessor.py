"""Focused fixture for the actual read-only predecessor module; no build/device API."""
import hashlib,json,re,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import obs3_mem1_predecessor as m

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(d):return hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def alias(p):
    need(not p.is_symlink(),'alias');return p.resolve()
def hexid(s,n):return isinstance(s,str) and re.fullmatch('[0-9a-f]{'+str(n)+'}',s) is not None
class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.base=Path(t.name);self.root=self.base/'task004_private';self.p=self.root/'OBS3_ONE_USE';self.repo=self.base/'old';self.p.mkdir(parents=True);self.repo.mkdir();self.old_token='a'*64
        def put(p,d):p.write_text(json.dumps(d,sort_keys=True)+'\n')
        self.put=put
        a=dict(schema='OBS3_EXTERNAL_RELEASE_V1',scope=m.SCOPE,head=m.OLD_HEAD,tree=m.OLD_TREE,admission_sha256=m.OLD_ADMISSION,sa_disposition='D01_D11_B1_B2_B3_ACCEPTED',owner_go='OBS3_BUILD_GO '+m.OLD_HEAD+' '+m.OLD_ADMISSION,sa_review_url='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7433631475')
        r=dict(schema='OBS3_ONE_USE_V1',status='NEW',scope=m.SCOPE,head=m.OLD_HEAD,tree=m.OLD_TREE,admission_sha256=m.OLD_ADMISSION,release_sha256=digest(a),roles=['fcl_tx','fcl_rx'],prior_receipt_sha256='b'*64)
        put(self.root/'OBS3_EXTERNAL_RELEASE.json',a);put(self.root/'OBS3_RECEIPT.json',r);put(self.p/'receipt.json',r);put(self.p/'STOP.json',{'status':'CONSUMED_STOP'});put(self.p/'fcl_tx.exit',{'exit':1});put(self.p/'fcl_tx.integrity_before_build',{'admission_sha256':m.OLD_ADMISSION});lease=dict(role='fcl_tx',head=m.OLD_HEAD,lease=self.old_token);put(self.p/'fcl_tx.lease',lease);put(self.p/'fcl_tx.consumed',lease)
        gate=self.base/'old_gate.json';gate.write_text('{}');put(self.p/'context.json',dict(repo=str(self.repo),head=m.OLD_HEAD,prior='prior',original='original',core='core',gatefile=str(gate)))
        log=self.p/'fcl_tx.build.log';log.write_bytes(b'x'*1396819);mp=self.repo/m.E/'.pio/build/fcl_tx/firmware.map';mp.parent.mkdir(parents=True);mp.write_bytes(b'y'*10134835);self.map=mp
        for k,v in [('OLD_GATE',sha(gate)),('OLD_LOG',sha(log)),('OLD_MAP',sha(mp))]:p=patch.object(m,k,v);p.start();self.addCleanup(p.stop)
    def collect(self):return m.collect_predecessor(self.root,read_json=read,sha=sha,digest=digest,git=lambda p,*a:m.OLD_TREE if a[-1]=='HEAD^{tree}' else m.OLD_HEAD,common=lambda p:self.base,alias_free=alias,need=need,hexid=hexid)
    def test_bind_and_preserve(self):
        before={str(p):sha(p) for p in self.p.iterdir()};v=self.collect();self.assertEqual(v['status'],'CONSUMED_STOP');self.assertEqual(before,{str(p):sha(p) for p in self.p.iterdir()});self.assertEqual(m.NAMESPACE,'OBS3_MEM1_ONE_USE');self.assertNotEqual(m.NAMESPACE,self.p.name)
    def test_receipt_mutation(self):
        d=read(self.root/'OBS3_RECEIPT.json');d['head']='c'*40;self.put(self.root/'OBS3_RECEIPT.json',d)
        with self.assertRaisesRegex(ValueError,'receipt identity'):self.collect()
    def test_missing_stop(self):
        (self.p/'STOP.json').unlink()
        with self.assertRaises(ValueError):self.collect()
    def test_rx_marker_denied(self):
        self.put(self.p/'fcl_rx.lease',{})
        with self.assertRaisesRegex(ValueError,'role boundary'):self.collect()
    def test_old_lease_denied(self):
        v={'predecessor':self.collect()}
        with self.assertRaisesRegex(ValueError,'lease reuse'):m.reject_old_lease(v,self.old_token,need)
        m.reject_old_lease(v,'c'*64,need)
    def test_map_mutation(self):
        with self.map.open('r+b') as f:f.write(b'z')
        with self.assertRaisesRegex(ValueError,'failed evidence identity'):self.collect()
    def test_stop_mutation(self):
        self.put(self.p/'STOP.json',{'status':'PASS'})
        with self.assertRaisesRegex(ValueError,'terminal identity'):self.collect()
    def test_arbitrary_namespace_not_consulted(self):
        self.p.rename(self.root/'arbitrary')
        with self.assertRaises(ValueError):self.collect()
if __name__=='__main__':unittest.main(verbosity=2)
