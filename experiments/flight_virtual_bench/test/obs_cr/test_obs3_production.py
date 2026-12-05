import copy
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from obs3_production import *

class Context:
    def __init__(self,root):
        self.root=Path(root);self.snapshot=dict(source=dict(head='a'*40,tree='b'*40,source={'file':'c'*40}),sdk={'sdk':'d'*64},private={'prior_receipt_sha256':'e'*64},gates={g:'PASS' for g in GATES},predecessor=dict(head=OLD_HEAD,tree=OLD_TREE,admission_sha256=OLD_ADMISSION,status='CONSUMED_STOP',tx_lease_sha256=hashlib.sha256(('f'*64).encode('ascii')).hexdigest()))
    def observe(self):return copy.deepcopy(self.snapshot)
    def settings(self):return {'repo':'fixture','head':'a'*40}
    def authorize(self):
        a=approval_schema(self.snapshot);a['sa_review_url']='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-1';exclusive(self.root/RELEASE,a)
        return dict(schema='OBS3_ONE_USE_V1',status='NEW',scope='OBS3_OFFLINE_DUAL_BUILD_ONLY',head='a'*40,tree='b'*40,admission_sha256=digest(self.snapshot),release_sha256=digest(a),roles=list(ROLES),prior_receipt_sha256='e'*64)

class Driver:
    def __init__(self,ctx,exits=(0,0),collection=(True,True),crash=False):self.ctx=ctx;self.exits=list(exits);self.collection=list(collection);self.calls=[];self.crash=crash
    def build(self,role,lease,root):
        self.calls.append(('build',role));prehook(self.ctx,role,lease)
        if self.crash:raise KeyboardInterrupt()
        return self.exits.pop(0)
    def collect(self,role,root):self.calls.append(('collect',role));return {'ok':self.collection.pop(0)}

class ProductionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.ctx=Context(self.tmp.name);self.r=self.ctx.authorize();self.p=self.ctx.root/NAMESPACE
    def test_dual_and_reentry(self):
        d=Driver(self.ctx);self.assertTrue(launch(self.ctx,self.r,d));self.assertEqual(d.calls,[('build','fcl_tx'),('collect','fcl_tx'),('build','fcl_rx'),('collect','fcl_rx')]);self.assertTrue((self.p/'PASS.json').is_file())
        with self.assertRaises(FileExistsError):launch(self.ctx,self.r,Driver(self.ctx))
    def test_missing_or_forged_receipt(self):
        for r in ({},dict(self.r,status='CONSUMED'),dict(self.r,admission_sha256='f'*64),dict(self.r,schema='I1_R2')):
            d=Driver(self.ctx)
            with self.assertRaises(ValueError):launch(self.ctx,r,d)
            self.assertFalse(d.calls);self.assertFalse(self.p.exists())
    def test_missing_external_release(self):
        (self.ctx.root/RELEASE).unlink();d=Driver(self.ctx)
        with self.assertRaises(ValueError):launch(self.ctx,self.r,d)
        self.assertFalse(d.calls)
    def test_mutation(self):
        for key in ('source','sdk','private','gates','predecessor'):
            old=copy.deepcopy(self.ctx.snapshot);self.ctx.snapshot[key]['mutation']='changed';d=Driver(self.ctx)
            with self.assertRaises(ValueError):launch(self.ctx,self.r,d)
            self.assertFalse(d.calls);self.ctx.snapshot=old
    def test_direct_hook_denied(self):
        with self.assertRaises(ValueError):prehook(self.ctx,'fcl_tx','a'*64)
    def test_role_lease_and_wrong_order(self):
        self.p.mkdir();exclusive(self.p/'receipt.json',self.r);exclusive(self.p/'context.json',self.ctx.settings());exclusive(self.p/'fcl_tx.lease',dict(role='fcl_tx',head='a'*40,lease='a'*64));exclusive(self.p/'fcl_rx.lease',dict(role='fcl_rx',head='a'*40,lease='b'*64))
        with self.assertRaises(ValueError):prehook(self.ctx,'fcl_tx','b'*64)
        with self.assertRaises(ValueError):prehook(self.ctx,'fcl_rx','b'*64)
        self.assertEqual(prehook(self.ctx,'fcl_tx','a'*64),'a'*40)
        with self.assertRaises(FileExistsError):prehook(self.ctx,'fcl_tx','a'*64)
    def test_legacy_receipt_rejected(self):
        d=Driver(self.ctx)
        with self.assertRaises(ValueError):launch(self.ctx,dict(self.r,head=OLD_HEAD,admission_sha256=OLD_ADMISSION),d)
        self.assertFalse(d.calls);self.assertFalse(self.p.exists())
    def test_legacy_lease_rejected(self):
        self.p.mkdir();exclusive(self.p/'receipt.json',self.r);exclusive(self.p/'context.json',self.ctx.settings());exclusive(self.p/'fcl_tx.lease',dict(role='fcl_tx',head='a'*40,lease='f'*64))
        with self.assertRaisesRegex(ValueError,'predecessor lease reuse'):prehook(self.ctx,'fcl_tx','f'*64)
        self.assertFalse((self.p/'fcl_tx.consumed').exists())
    def test_arbitrary_namespace_rejected(self):
        (self.ctx.root/'OBS3_ONE_USE').mkdir()
        with self.assertRaises(ValueError):prehook(self.ctx,'fcl_tx','a'*64)
        self.assertFalse(self.p.exists())
    def test_build_failure_blocks_rx(self):
        d=Driver(self.ctx,exits=(1,0))
        with self.assertRaises(ValueError):launch(self.ctx,self.r,d)
        self.assertEqual(d.calls,[('build','fcl_tx')]);self.assertTrue((self.p/'STOP.json').is_file())
    def test_collection_failure_blocks_rx(self):
        d=Driver(self.ctx,collection=(False,True))
        with self.assertRaises(ValueError):launch(self.ctx,self.r,d)
        self.assertEqual(d.calls,[('build','fcl_tx'),('collect','fcl_tx')]);self.assertTrue((self.p/'STOP.json').is_file())
    def test_post_tx_integrity_blocks_collection_and_rx(self):
        d=Driver(self.ctx);orig=d.build
        def mutate(role,lease,root):
            rc=orig(role,lease,root);self.ctx.snapshot['sdk']['changed']=True;return rc
        d.build=mutate
        with self.assertRaisesRegex(ValueError,'identity changed after role build'):launch(self.ctx,self.r,d)
        self.assertEqual(d.calls,[('build','fcl_tx')]);self.assertTrue((self.p/'STOP.json').is_file());self.assertTrue((self.p/'fcl_tx.consumed').is_file());self.assertFalse((self.p/'fcl_rx.lease').exists())
    def test_post_collection_integrity_blocks_rx(self):
        d=Driver(self.ctx);orig=d.collect
        def mutate(role,root):
            r=orig(role,root);self.ctx.snapshot['sdk']['changed']=True;return r
        d.collect=mutate
        with self.assertRaisesRegex(ValueError,'identity changed during role collection'):launch(self.ctx,self.r,d)
        self.assertEqual(d.calls,[('build','fcl_tx'),('collect','fcl_tx')]);self.assertTrue((self.p/'STOP.json').is_file());self.assertFalse((self.p/'fcl_tx.collection').exists())
    def test_crash_consumes(self):
        d=Driver(self.ctx,crash=True)
        with self.assertRaises(KeyboardInterrupt):launch(self.ctx,self.r,d)
        self.assertTrue((self.p/'fcl_tx.consumed').is_file())
        with self.assertRaises(FileExistsError):launch(self.ctx,self.r,Driver(self.ctx))
    def test_partial_directory_consumed(self):
        self.p.mkdir()
        with self.assertRaises(FileExistsError):launch(self.ctx,self.r,Driver(self.ctx))
    def test_concurrency(self):
        barrier=threading.Barrier(2);results=[];drivers=[Driver(self.ctx),Driver(self.ctx)]
        def run(d):
            barrier.wait()
            try:launch(self.ctx,self.r,d);results.append('PASS')
            except FileExistsError:results.append('DENIED')
        ts=[threading.Thread(target=run,args=(d,)) for d in drivers]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertCountEqual(results,['PASS','DENIED']);self.assertEqual(sum(len(d.calls) for d in drivers),4)
    def test_symlink_namespace_denied(self):
        target=self.ctx.root/'other';target.mkdir();self.p.symlink_to(target,target_is_directory=True)
        with self.assertRaises(FileExistsError):launch(self.ctx,self.r,Driver(self.ctx))

class SdkTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);self.calls=[]
        def put(p,b):p=self.root/p;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        put(Path('platforms/espressif32/platform.json'),b'{"version":"6.9.0"}')
        for n,v in PKGS.items():put(Path('packages')/n/'package.json',json.dumps({'version':v}).encode())
        for role,(chip,tool,prefix) in CHIPS.items():
            sdk=Path('packages/framework-arduinoespressif32/tools/sdk')/chip
            put(sdk/'include/mbedtls/mbedtls/include/mbedtls/constant_time.h',b'int mbedtls_ct_memcmp(const void *a, const void *b, size_t n);')
            put(sdk/'lib/libmbedcrypto.a',b'fake archive');put(sdk/'include/esp_common/include/esp_idf_version.h',b'#define ESP_IDF_VERSION_MAJOR 4\n#define ESP_IDF_VERSION_MINOR 4\n#define ESP_IDF_VERSION_PATCH 7\n')
            for suffix in ('-nm','-g++'):put(Path('packages')/tool/'bin'/(prefix+suffix+('.exe' if os.name=='nt' else '')),b'fake tool')
    def run_tool(self,a):
        self.calls.append(a)
        if str(a[0])==sys.executable:return 'PlatformIO Core, version 6.1.18'
        if '-nm' in str(a[0]):return '00000000 T mbedtls_ct_memcmp\n'
        return 'fixture 8.4.0'
    def test_both_roles(self):
        x=collect_sdk(self.root,self.run_tool);self.assertTrue(all(r in x for r in ROLES));self.assertEqual(len(self.calls),5)
    def test_wrong_symbol(self):
        with self.assertRaisesRegex(ValueError,'SDK C symbol'):collect_sdk(self.root,lambda a:' U mbedtls_ct_memcmp' if '-nm' in str(a[0]) else self.run_tool(a))
    def test_wrong_package(self):
        (self.root/'packages/tool-scons/package.json').write_text('{"version":"0"}')
        with self.assertRaisesRegex(ValueError,'package version'):collect_sdk(self.root,self.run_tool)
class CollectorTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        import obs3_production as prod
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.parent=Path(t.name);self.repo=self.parent/'candidate';self.repo.mkdir()
        def g(*a):return subprocess.check_output(['git','-C',str(self.repo),*a],text=True,stderr=subprocess.DEVNULL).strip()
        self.g=g;g('init','-q');g('config','user.name','fixture');g('config','user.email','fixture@example.invalid');g('config','core.autocrlf','false');g('remote','add','origin','https://github.com/nguyenbui5701/BioButterfly_ESP.git')
        def put(p,b):p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
        self.put=put;paths=set(SOURCE_PATHS+HOST_PATHS);other={p for p in paths if not p.startswith(E)}
        paths.update('experiments/frozen_fixture/%03d.txt'%i for i in range(129-len(other)))
        paths.add(E+'evidence/r2/admission.json')
        for path in paths:put(self.repo/path,(path+'\n').encode())
        put(self.repo/'.gitignore',b'**/.pio/\n**/evidence/local/\n**/include/local_config.h\n**/include/fc_app_key.h\n**/include/*.ignored\n')
        g('add','.');g('commit','-qm','fixture');self.head=g('rev-parse','HEAD');self.addCleanup(patch.stopall);patch.object(prod,'BASE',self.head).start()
        self.prior=self.parent/'prior';self.original=self.parent/'original';g('worktree','add','--detach',str(self.prior),self.head);g('worktree','add','--detach',str(self.original),self.head)
        self.core=self.parent/'core';boot=self.core/'packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin';put(boot,b'fixture-boot')
        def arr(k,n,v):return ('unsigned char '+k+'['+str(n)+']={'+','.join([str(v)]*n)+'};\n').encode()
        config=b''.join(arr(k,n,v) for k,n,v in (('tx_mac',6,1),('rx_mac',6,2),('pmk',16,3),('lmk',16,4)));key=arr('fc_app_key',32,5)
        for base in (self.repo,self.prior):
            for p,b in zip(PRIVATE,(config,key)):put(base/E/p,b)
        put(self.original/G/'include/local_config.h',config)
        old=self.prior/E;local=old/'evidence/local/I1_R2';local.mkdir(parents=True);root=common(self.repo)/'task004_private';root.mkdir();self.local=local
        receipt=dict(head=self.head,status='CONSUMED_BUILD_EXIT_ZERO',next_role=None,tx_collection_pass=True,owner_approval='I1_R2_BUILD_GO '+self.head,admission_sha256=sha(old/'evidence/r2/admission.json'),private_hashes={p:sha(old/p) for p in PRIVATE},sdk_symbol_preflight={})
        exclusive(local/'receipt.json',receipt);exclusive(root/'I1_R2_ONE_USE.json',dict(head=self.head,owner_approval=receipt['owner_approval'],scope='I1_R2 offline build only'))
        roles={};apps={}
        for r in ('tx','rx'):
            put(local/('fcl_'+r+'.consumed'),(self.head+'\n').encode());files={}
            for n in ('firmware.bin','bootloader.bin','partitions.bin','firmware.elf','firmware.map','boot_app0.bin'):
                p=boot if n=='boot_app0.bin' else old/'.pio/build'/('fcl_'+r)/n
                if n!='boot_app0.bin':put(p,(r+n).encode())
                files[n]=dict(bytes=p.stat().st_size,sha256=sha(p))
            roles[r]=dict(build_exit=0,artifacts=files);apps[r]=(files['firmware.bin']['bytes'],files['firmware.bin']['sha256'])
        exclusive(local/'manifest.json',dict(head=self.head,status='DUAL_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED',hardware_actions=0,roles=roles));patch.object(prod,'MANIFEST_SHA',sha(local/'manifest.json')).start();patch.object(prod,'PRIOR_APPS',apps).start()
    def test_actual_git_frozen132(self):
        v=collect_source(self.repo,self.head);self.assertEqual(len(v['frozen']),132);self.assertEqual(v['head'],self.head)
    def test_ignored_compile_extra(self):
        self.put(self.repo/E/'include/extra.ignored',b'extra')
        with self.assertRaisesRegex(ValueError,'extra ignored build input'):collect_source(self.repo,self.head)
    def test_actual_private_prior_collection(self):
        v=collect_private(self.repo,self.prior,self.original,self.core);self.assertEqual(set(v['private']),set(PRIVATE));self.assertEqual(v['prior_receipt_sha256'],sha(self.local/'receipt.json'))
    def test_private_mutation_denied(self):
        self.put(self.repo/E/PRIVATE[1],b'mutated')
        with self.assertRaisesRegex(ValueError,'private identity'):collect_private(self.repo,self.prior,self.original,self.core)
    def test_readonly_unstaged_private(self):
        for p in PRIVATE:(self.repo/E/p).unlink()
        v=collect_private(self.repo,self.prior,self.original,self.core,allow_unstaged=True);self.assertFalse(v['candidate_private_staged']);self.assertFalse(any((self.repo/E/p).exists() for p in PRIVATE))
        with self.assertRaisesRegex(ValueError,'staging incomplete'):collect_private(self.repo,self.prior,self.original,self.core)
    def test_partial_private_staging_denied(self):
        (self.repo/E/PRIVATE[1]).unlink()
        with self.assertRaisesRegex(ValueError,'staging incomplete'):collect_private(self.repo,self.prior,self.original,self.core,allow_unstaged=True)
    def test_readonly_without_gate_manifest(self):
        from unittest.mock import patch
        import obs3_production as prod
        r=read_json(self.local/'receipt.json');r['sdk_symbol_preflight']={k[4:]:dict(defined_external_c_symbol=True,header_sha256='a'*64,archive_sha256='b'*64) for k in ROLES};(self.local/'receipt.json').write_text(json.dumps(r))
        sdk={k:dict(files=dict(header=dict(sha256='a'*64),archive=dict(sha256='b'*64))) for k in ROLES}
        with patch.object(prod,'collect_sdk',return_value=sdk):
            ctx=LocalContext(self.repo,self.head,self.prior,self.original,self.core);v=ctx.review();self.assertEqual(v['status'],'COLLECTOR_PASS_RELEASE_HELD');self.assertEqual(v['gates'],'NOT_SUPPLIED_RELEASE_HELD');self.assertEqual(v['frozen'],132);self.assertTrue(v['candidate_private_staged']);self.assertFalse(v['receipt_issued']);self.assertNotIn('private_hashes',json.dumps(v));self.assertFalse((ctx.root/NAMESPACE).exists())
            with self.assertRaisesRegex(ValueError,'release gate evidence required'):ctx.observe()
    def test_prior_artifact_mutation_denied(self):
        self.put(self.prior/E/'.pio/build/fcl_rx/firmware.bin',b'mutated')
        with self.assertRaisesRegex(ValueError,'prior artifact identity'):collect_private(self.repo,self.prior,self.original,self.core)
class OfflineDriverTests(unittest.TestCase):
    def test_guard_denial_and_missing_child(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ctx=SimpleNamespace(repo=root/'repo',core=root/'core',offline=lambda:dict(tools=dict(path=[str(root)])))
            for i,msg in enumerate((b'OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli\nOBS3_ACQUISITION_DENIED=download',b'OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli')):
                ledger=root/str(i);ledger.mkdir()
                def process(args,**kw):kw['stdout'].write(msg);return SimpleNamespace(returncode=0)
                with self.assertRaisesRegex(ValueError,'guard evidence'):OfflineDriver(ctx,process).build('fcl_tx','a'*64,ledger)
    def test_actual_driver_fake_subprocess(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ctx=SimpleNamespace(repo=root/'repo',core=root/'core',offline=lambda:dict(tools=dict(path=[str(root)]))); ledger=root/'ledger';ledger.mkdir();p=ctx.repo/E/'.pio/build/fcl_tx';p.mkdir(parents=True)
            for n in ('firmware.bin','bootloader.bin','partitions.bin','firmware.elf','firmware.map'):(p/n).write_bytes(b'fixture')
            chip,tool,prefix=CHIPS['fcl_tx'];packages=ctx.core/'packages';framework=packages/'framework-arduinoespressif32';exe='.exe' if os.name=='nt' else ''
            for f in (packages/'tool-esptoolpy/esptool.py',framework/'tools/gen_esp32part.py',framework/'tools/partitions/boot_app0.bin',packages/tool/'bin'/(prefix+'-nm'+exe),packages/tool/'bin'/(prefix+'-size'+exe)):f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b'fixture')
            calls=[]
            def process(args,**kw):
                calls.append((args,kw['env']));kw['stdout'].write(b'OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli\nOBS3_INSTALLED_ONLY_GUARD_ACTIVE=scons\n00000000 T mbedtls_ct_memcmp\n');return SimpleNamespace(returncode=0)
            driver=OfflineDriver(ctx,process);self.assertEqual(driver.build('fcl_tx','a'*64,ledger),0);v=driver.collect('fcl_tx',ledger);self.assertTrue(v['ok']);self.assertEqual(len(v['artifacts']),6);self.assertEqual(len(v['logs']),7);self.assertEqual(calls[0][0][-4:],['run','-v','-e','fcl_tx']);self.assertEqual(calls[0][1]['OBS3_LEASE'],'a'*64);self.assertEqual(calls[0][1]['PATH'],str(root));self.assertEqual(calls[0][0][1:4],['-I','-B','-X']);self.assertEqual(calls[0][0][6],'cli');self.assertTrue(all('upload' not in a for a,_ in calls));self.assertTrue(all('OBS3_LEASE' not in env for _,env in calls[1:]))
if __name__=='__main__':unittest.main(verbosity=2)
