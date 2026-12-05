"""RX1 affected-only fake guard and lineage tests; no target or serial API."""
import copy
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import obs3_rx1_lineage as rx
import obs3_production as p

MAP_FIXTURE=b'Memory Configuration\n\n dram0_0_seg 0x1000 0x10000 rw\n\nLinker script and memory map\n.dram0.data 0x1000 0x100\n.dram0.bss 0x1100 0x9000\n'
SYMBOL_FIXTURE=b'00001100 00008260 b (anonymous namespace)::trace\n'

def report():
    logs={n:dict(exit=0,sha256=rx.hash_bytes(n.encode())) for n in rx.LOGS}
    detail={'fcl_tx.'+n+'.log':dict(**v,bytes=len(n),unicode_error=False,guard=n=='packages',acquisition_denied=False) for n,v in logs.items()}
    return dict(schema='OBS3_MEM1_RETAINED_TX_COLLECTION_V1',head=rx.TX_HEAD,tree=rx.TX_TREE,admission_sha256=rx.TX_ADMISSION,gatefile_sha256=rx.TX_GATE,status='RETAINED_TX_COLLECTION_PASS_RX_HELD',outer_exit=0,target_builds=0,hardware_operations=0,old_ledgers_preserved=True,release_issued=False,receipt_issued=False,lease_issued=False,integrity_before_collection=rx.TX_ADMISSION,integrity_after_collection=rx.TX_ADMISSION,memory_prior_diagnostic=copy.deepcopy(rx.MEMORY),collection=dict(ok=True,artifact_review='I2_F01_F02_HELD',artifacts=rx.artifact_pins(),logs=logs),logs=detail)

class Context:
    def __init__(self,root):
        self.root=Path(root);self.repo=self.root/'repo';self.repo.mkdir();self.core=self.root/'core';self.head='a'*40
        self.snapshot=dict(source=dict(head=self.head,tree='b'*40),private=dict(prior_receipt_sha256='c'*64),predecessor=dict(head=p.OLD_HEAD,tree=p.OLD_TREE,admission_sha256=p.OLD_ADMISSION,status='CONSUMED_STOP',tx_lease_sha256=rx.hash_bytes(b'e'*64)),tx_lineage=dict(head=rx.TX_HEAD,tree=rx.TX_TREE,admission_sha256=rx.TX_ADMISSION,terminal_sha256=rx.TX_TERMINAL,artifacts=rx.artifact_pins(),memory=copy.deepcopy(rx.MEMORY),collection=dict(ok=True),tx_lease_sha256=rx.hash_bytes(b'f'*64)),rx1_host=dict(exit=0),offline=dict(tools=dict(path=[])))
    def observe(self):return copy.deepcopy(self.snapshot)
    def settings(self):return dict(repo=str(self.repo),head=self.head)
    def offline(self):return self.snapshot['offline']
    def authorize(self):
        a=p.approval_schema(self.snapshot);a['sa_review_url']='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-1'
        r=dict(schema='OBS3_ONE_USE_V1',status='NEW',scope=rx.SCOPE,head=self.head,tree='b'*40,admission_sha256=p.digest(self.snapshot),release_sha256=p.digest(a),roles=['fcl_rx'],prior_receipt_sha256='c'*64)
        p.exclusive(self.root/p.RELEASE,a);p.exclusive(self.root/p.RECEIPT,r);return r

class Driver:
    def __init__(self,ctx,exit=0,ok=True,crash=False):self.ctx=ctx;self.exit=exit;self.ok=ok;self.crash=crash;self.calls=[]
    def build(self,role,lease,root):
        self.calls.append(('build',role));p.prehook(self.ctx,role,lease)
        if self.crash:raise KeyboardInterrupt()
        return self.exit
    def collect(self,role,root):self.calls.append(('collect',role));return dict(ok=self.ok)

class Guard(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);root=Path(t.name)/'task004_private';root.mkdir();self.ctx=Context(root);self.r=self.ctx.authorize();self.ld=self.ctx.root/p.NAMESPACE
    def test_rx_only_success_and_reentry(self):
        d=Driver(self.ctx);self.assertTrue(p.launch(self.ctx,self.r,d));self.assertEqual(d.calls,[('build','fcl_rx'),('collect','fcl_rx')]);self.assertEqual(p.read_json(self.ld/'PASS.json'),{'status':'RX1_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED'});self.assertFalse(any(x.name.startswith('fcl_tx.') for x in self.ld.iterdir()))
        with self.assertRaises(FileExistsError):p.launch(self.ctx,self.r,Driver(self.ctx))
    def test_tx_dispatch_denied(self):
        with self.assertRaisesRegex(ValueError,'TX dispatch denied'):p.prehook(self.ctx,'fcl_tx','a'*64)
        d=p.OfflineDriver(self.ctx,process=lambda *a,**k:self.fail('real process'))
        for fn in (lambda:d.build('fcl_tx','a'*64,self.ld),lambda:d.collect('fcl_tx',self.ld)):
            with self.assertRaisesRegex(ValueError,'TX dispatch denied'):fn()
    def test_old_receipt_denied(self):
        for head in (rx.TX_HEAD,p.OLD_HEAD):
            d=Driver(self.ctx);bad=dict(self.r,head=head,roles=['fcl_tx','fcl_rx'])
            with self.assertRaises(ValueError):p.launch(self.ctx,bad,d)
            self.assertEqual(d.calls,[]);self.assertFalse(self.ld.exists())
    def test_wrong_scope_and_role_receipt(self):
        for bad in (dict(self.r,scope='OBS3_OFFLINE_DUAL_BUILD_ONLY'),dict(self.r,roles=['fcl_tx','fcl_rx'])):
            # Even if placed at the canonical filename, validate must reject.
            (self.ctx.root/p.RECEIPT).unlink();p.exclusive(self.ctx.root/p.RECEIPT,bad)
            with self.assertRaisesRegex(ValueError,'receipt mismatch'):p.launch(self.ctx,bad,Driver(self.ctx))
            self.assertFalse(self.ld.exists())
    def test_missing_release_or_receipt(self):
        for n in (p.RELEASE,p.RECEIPT):
            f=self.ctx.root/n;raw=f.read_bytes();f.unlink();d=Driver(self.ctx)
            with self.assertRaises(ValueError):p.launch(self.ctx,self.r,d)
            self.assertFalse(d.calls);self.assertFalse(self.ld.exists());f.write_bytes(raw)
    def issue(self,lease):
        self.ld.mkdir();p.exclusive(self.ld/'receipt.json',self.r);p.exclusive(self.ld/'context.json',self.ctx.settings());p.exclusive(self.ld/'fcl_rx.lease',dict(role='fcl_rx',head=self.ctx.head,lease=lease))
    def test_old_lease_first(self):
        self.issue('e'*64)
        with self.assertRaisesRegex(ValueError,'legacy lease denied'):p.prehook(self.ctx,'fcl_rx','e'*64)
        self.assertFalse((self.ld/'fcl_rx.consumed').exists())
    def test_old_lease_second(self):
        self.issue('f'*64)
        with self.assertRaisesRegex(ValueError,'legacy lease denied'):p.prehook(self.ctx,'fcl_rx','f'*64)
        self.assertFalse((self.ld/'fcl_rx.consumed').exists())
    def test_wrong_lease_and_exclusive_consume(self):
        self.issue('1'*64)
        with self.assertRaisesRegex(ValueError,'wrong role/lease'):p.prehook(self.ctx,'fcl_rx','2'*64)
        self.assertEqual(p.prehook(self.ctx,'fcl_rx','1'*64),self.ctx.head)
        with self.assertRaises(FileExistsError):p.prehook(self.ctx,'fcl_rx','1'*64)
    def test_old_namespace_cannot_dispatch(self):
        (self.ctx.root/'OBS3_ONE_USE').mkdir();(self.ctx.root/'OBS3_MEM1_ONE_USE').mkdir()
        with self.assertRaises(ValueError):p.prehook(self.ctx,'fcl_rx','a'*64)
        self.assertFalse(self.ld.exists())
    def test_tx_marker_rejected(self):
        self.issue('1'*64);p.exclusive(self.ld/'fcl_tx.lease',{})
        with self.assertRaisesRegex(ValueError,'TX dispatch forbidden'):p.prehook(self.ctx,'fcl_rx','1'*64)
    def test_lineage_mutation_denies_launch(self):
        self.ctx.snapshot['tx_lineage']['artifacts']['firmware.bin']['bytes']+=1
        d=Driver(self.ctx)
        with self.assertRaises(ValueError):p.launch(self.ctx,self.r,d)
        self.assertFalse(d.calls);self.assertFalse(self.ld.exists())
    def test_build_failure_stop(self):
        d=Driver(self.ctx,exit=1)
        with self.assertRaises(ValueError):p.launch(self.ctx,self.r,d)
        self.assertEqual(d.calls,[('build','fcl_rx')]);self.assertEqual(p.read_json(self.ld/'STOP.json'),{'status':'CONSUMED_STOP'})
    def test_collection_failure_stop(self):
        d=Driver(self.ctx,ok=False)
        with self.assertRaises(ValueError):p.launch(self.ctx,self.r,d)
        self.assertEqual(d.calls,[('build','fcl_rx'),('collect','fcl_rx')]);self.assertTrue((self.ld/'STOP.json').is_file())
    def test_post_build_lineage_mutation_stop(self):
        d=Driver(self.ctx);build=d.build
        def changed(*a):
            rc=build(*a);self.ctx.snapshot['tx_lineage']['changed']=True;return rc
        d.build=changed
        with self.assertRaisesRegex(ValueError,'identity changed after role build'):p.launch(self.ctx,self.r,d)
        self.assertEqual(d.calls,[('build','fcl_rx')]);self.assertTrue((self.ld/'STOP.json').is_file())
    def test_post_collection_lineage_mutation_stop(self):
        d=Driver(self.ctx);collect=d.collect
        def changed(*a):
            rc=collect(*a);self.ctx.snapshot['tx_lineage']['changed']=True;return rc
        d.collect=changed
        with self.assertRaisesRegex(ValueError,'identity changed during role collection'):p.launch(self.ctx,self.r,d)
        self.assertTrue((self.ld/'STOP.json').is_file());self.assertFalse((self.ld/'fcl_rx.collection').exists())
    def test_crash_and_partial_namespace(self):
        with self.assertRaises(KeyboardInterrupt):p.launch(self.ctx,self.r,Driver(self.ctx,crash=True))
        self.assertTrue((self.ld/'fcl_rx.consumed').is_file());self.assertTrue((self.ld/'STOP.json').is_file())
        with self.assertRaises(FileExistsError):p.launch(self.ctx,self.r,Driver(self.ctx))
    def test_utf8_guarded_collection_process(self):
        calls=[]
        def process(args,**kw):
            calls.append((args,kw));kw['stdout'].write(b'OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli\n');return subprocess.CompletedProcess(args,0)
        d=p.OfflineDriver(self.ctx,process=process);log=self.ctx.root/'packages.log'
        with patch.dict(os.environ,{'GIT_LFS_PATH':'fixture'},clear=True):
            self.assertTrue(rx.normalize_process());self.assertNotIn('GIT_LFS_PATH',os.environ)
            self.assertEqual(d.run(log,[sys.executable,'-I','-B','-m','platformio','pkg','list','-e','fcl_rx']),0)
        args,kw=calls[0];self.assertEqual(args[1:3],['-X','utf8']);self.assertEqual(args[-4:],['pkg','list','-e','fcl_rx']);self.assertEqual(kw['timeout'],60);self.assertNotIn('OBS3_LEASE',kw['env']);self.assertNotIn('GIT_LFS_PATH',kw['env'])
    def test_role_specific_artifact_identity(self):
        d=Driver(self.ctx)
        def collect(role,ld):
            folder=self.ctx.repo/p.E/'.pio/build'/role;folder.mkdir(parents=True)
            paths={n:folder/n for n in rx.PINS};paths['boot_app0.bin']=self.ctx.core/'packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin';paths['boot_app0.bin'].parent.mkdir(parents=True)
            for n,path in paths.items():path.write_bytes(n.encode())
            paths['firmware.map'].write_bytes(MAP_FIXTURE);ml=ld/'fcl_rx.mem1_nm_size.log';ml.write_bytes(SYMBOL_FIXTURE)
            logs={}
            for n in rx.LOGS:
                path=ld/('fcl_rx.'+n+'.log');path.write_bytes(n.encode());logs[n]=dict(exit=0,sha256=p.sha(path))
            return dict(ok=True,artifact_review='I2_F01_F02_HELD',artifacts={n:rx.file_identity(v,p) for n,v in paths.items()},logs=logs,memory=rx.memory_qualification(paths['firmware.map'],paths['firmware.elf'],ml,p))
        d.collect=collect;p.launch(self.ctx,self.r,d)
        # Use the actual role identity admission with a synthetic observed context.
        with patch.object(p,'common',return_value=self.ctx.root.parent),patch.object(p,'LocalContext',return_value=self.ctx),patch.object(p,'alias_free',side_effect=lambda x,**kw:Path(x).absolute()),patch.object(rx,'normalize_process',return_value=False):
            actual=p.role_artifact_identities(self.ctx.repo,self.ctx.head)
            self.assertEqual(actual,{'TX':{'build_sha':rx.TX_HEAD,'binary_sha256':rx.PINS['firmware.bin'][1]},'RX':{'build_sha':self.ctx.head,'binary_sha256':rx.hash_bytes(b'firmware.bin')}})
            (self.ctx.repo/p.E/'.pio/build/fcl_rx/firmware.bin').write_bytes(b'mutated')
            with self.assertRaisesRegex(ValueError,'artifact mutation'):p.role_artifact_identities(self.ctx.repo,self.ctx.head)

class Lineage(unittest.TestCase):
    def test_accepted_report(self):self.assertEqual(rx.validate_report(report())['artifacts'],rx.artifact_pins())
    def test_artifact_hash_mutation(self):
        v=report();v['collection']['artifacts']['firmware.bin']['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'artifacts'):rx.validate_report(v)
    def test_log_inventory_and_hash_mutation(self):
        v=report();v['logs'].pop('fcl_tx.size.log')
        with self.assertRaisesRegex(ValueError,'log inventory'):rx.validate_report(v)
        v=report();v['logs']['fcl_tx.size.log']['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'collection status'):rx.validate_report(v)
    def test_unicode_guard_and_acquisition_mutation(self):
        for k,v in [('guard',False),('unicode_error',True),('acquisition_denied',True)]:
            d=report();d['logs']['fcl_tx.packages.log'][k]=v
            with self.assertRaises(ValueError):rx.validate_report(d)
    def test_admission_memory_and_authority_mutation(self):
        for k,v in [('integrity_after_collection','0'*64),('lease_issued',True),('old_ledgers_preserved',False)]:
            d=report();d[k]=v
            with self.assertRaises(ValueError):rx.validate_report(d)
        d=report();d['memory_prior_diagnostic']['margin_bytes']=0
        with self.assertRaises(ValueError):rx.validate_report(d)
    def test_compile_equivalence_and_change(self):
        a=dict(source={p.E+'src/target.cpp':'1'*40,p.E+'test/build_meta.py':'2'*40,p.E+'test/obs_cr/obs3_production.py':'3'*40},frozen={'f':'4'*40})
        b=copy.deepcopy(a);b['source'][p.E+'test/obs_cr/obs3_production.py']='5'*40
        self.assertEqual(len(rx.compile_equivalence(a,b)),2)
        b['source'][p.E+'src/target.cpp']='6'*40
        with self.assertRaisesRegex(ValueError,'compile-input mismatch'):rx.compile_equivalence(a,b)
    def test_raw_artifact_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);core=root/'core';repo=root/'repo';folder=repo/p.E/'.pio/build/fcl_rx';folder.mkdir(parents=True)
            paths={n:folder/n for n in rx.PINS};paths['boot_app0.bin']=core/'packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin';paths['boot_app0.bin'].parent.mkdir(parents=True)
            for n,f in paths.items():f.write_bytes(n.encode())
            pins={n:rx.file_identity(f,p) for n,f in paths.items()};rx.verify_artifacts(repo,core,'fcl_rx',pins,p)
            paths['firmware.bin'].write_bytes(b'mutated')
            with self.assertRaisesRegex(ValueError,'artifact mutation'):rx.verify_artifacts(repo,core,'fcl_rx',pins,p)
    def test_historical_ledger_inventory_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);f=root/'STOP.json';f.write_bytes(b'old');a=rx.inventory(root,p);f.write_bytes(b'new');self.assertNotEqual(a,rx.inventory(root,p))
    def test_actual_memory_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);m=root/'map';e=root/'elf';s=root/'nm';m.write_bytes(MAP_FIXTURE);e.write_bytes(b'fixture');s.write_bytes(SYMBOL_FIXTURE)
            result=rx.memory_qualification(m,e,s,p);self.assertGreaterEqual(result['margin_bytes'],8192);self.assertEqual(result['trace_bytes'],33376)
            s.write_bytes(b'00001100 00009000 b (anonymous namespace)::trace\n')
            with self.assertRaisesRegex(ValueError,'static memory budget'):rx.memory_qualification(m,e,s,p)
    def test_zip_missing_or_wrong_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            pth=Path(tmp)/'bad.zip';pth.write_bytes(b'x')
            with self.assertRaisesRegex(ValueError,'ZIP identity'):rx.read_report(pth,p.alias_free)

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    print('RX1_TESTS='+str(result.testsRun),flush=True)
    print('RX1_FOCUSED_EXIT='+str(0 if result.wasSuccessful() else 1),flush=True)
    raise SystemExit(0 if result.wasSuccessful() else 1)
