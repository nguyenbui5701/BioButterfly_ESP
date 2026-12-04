"""Only affected source inventory/offline policy and exact gate evidence fixtures."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import obs3_offline as offline
from obs3_production import collect_source, collect_gates, common, read_json, sha, E, G, F, GATES, LocalContext
from test_obs3_production import CollectorTests as BaseCollector

class SourceTests(BaseCollector):
    def ignore(self,pattern):
        p=common(self.repo)/'info/exclude';p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('a') as f:f.write('\n'+pattern+'\n')
    def test_ignored_project_lib(self):
        self.ignore(E+'lib/');self.put(self.repo/E/'lib/local/src/shadow.cpp',b'extra');self.assertEqual(self.g('status','--porcelain'),'')
        with self.assertRaisesRegex(ValueError,'extra ignored build input'):collect_source(self.repo,self.head)
    def test_upstream_shadow_include_and_source(self):
        for root in (G+'include',F+'src'):
            with self.subTest(root=root):
                self.ignore(root+'/shadow.h');p=self.repo/root/'shadow.h';self.put(p,b'shadow');self.assertEqual(self.g('status','--porcelain'),'')
                with self.assertRaisesRegex(ValueError,'extra ignored build input'):collect_source(self.repo,self.head)
                p.unlink()
    def test_override_file(self):
        self.ignore(E+'platformio_override.ini');self.put(self.repo/E/'platformio_override.ini',b'override');self.assertEqual(self.g('status','--porcelain'),'')
        with self.assertRaisesRegex(ValueError,'PIO override'):collect_source(self.repo,self.head)
    def test_ignored_path_alias(self):
        self.ignore(E+'lib');target=self.parent/'outside';target.mkdir();p=self.repo/E/'lib'
        try:p.symlink_to(target,target_is_directory=True)
        except OSError:self.skipTest('symlink unavailable on fixture host')
        self.assertEqual(self.g('status','--porcelain'),'')
        with self.assertRaisesRegex(ValueError,'path alias'):collect_source(self.repo,self.head)
    def test_hardlink_source_alias(self):
        src=self.repo/E/'platformio.ini';os.link(src,self.parent/'alias.ini')
        with self.assertRaisesRegex(ValueError,'hardlink path alias'):collect_source(self.repo,self.head)
    def test_stale_local_libdeps(self):
        self.put(self.repo/E/'.pio/libdeps/fcl_tx/local/shadow.h',b'override');self.assertEqual(self.g('status','--porcelain'),'')
        with self.assertRaisesRegex(ValueError,'unsupported local libdeps'):collect_source(self.repo,self.head)
    def test_gate_manifest_path(self):
        rel=E+'evidence/local/OBS3_QUAL/fixture.log';p=self.repo/rel;self.put(p,b'fixture completed invocation\n');g=dict(status='PASS',command='fixture',exit=0,log=rel,sha256=sha(p));m=dict(schema='OBS3_GATE_EVIDENCE_V1',head=self.head,gates={k:dict(g) for k in GATES});f=self.parent/'gate-fixture.json';f.write_text(json.dumps(m));self.assertEqual(collect_gates(self.repo,self.head,f),m)
        m['gates']['D01']['log']=E+'test/../evidence/local/OBS3_QUAL/fixture.log';f.write_text(json.dumps(m))
        with self.assertRaisesRegex(ValueError,'gate log path'):collect_gates(self.repo,self.head,f)
    def test_actual_context_offline_missing_before_admission(self):
        ctx=LocalContext(self.repo,self.head,self.prior,self.original,self.core,self.parent/'gate-fixture.json')
        with self.assertRaisesRegex(ValueError,'installed-only prerequisite missing'):ctx.observe()

class OfflineTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name);self.core=self.root/'core';self.core.mkdir();self.head='a'*40;self.policy=self.root/'OBS3_OFFLINE_POLICY.log';self.policy.write_text(json.dumps(dict(schema='OBS3_INSTALLED_ONLY_EVIDENCE_V2',head=self.head,policy=offline.POLICY,probe_exit=0,probe_roles=['fcl_tx','fcl_rx'],probe_sha256='a'*64)));self.contract=self.root/'OBS3_OFFLINE_ENV.json';self.tools=dict(python='fixture',git='fixture',platformio='fixture',path=[str(self.root)]);self.installed={'fixture':{'sha256':'b'*64}};self.m=dict(schema='OBS3_OFFLINE_ENV_V2',head=self.head,core=str(self.core),policy=offline.POLICY,policy_evidence_sha256=sha(self.policy),tools=self.tools,installed=self.installed)
    def collect(self):return offline.collect_offline(self.root,self.head,self.core,read_json,lambda _:self.fail('unexpected real process'))
    def test_missing_contract(self):
        with self.assertRaisesRegex(ValueError,'installed-only prerequisite missing'):self.collect()
    def test_policy_and_tool_pins(self):
        self.contract.write_text(json.dumps(self.m))
        with patch.object(offline,'observe_tools',return_value=self.tools),patch.object(offline,'compatible_core'),patch.object(offline,'installed_fingerprints',return_value=self.installed):self.assertEqual(self.collect(),self.m)
        with patch.object(offline,'observe_tools',return_value=dict(self.tools,path=['changed'])):
            with self.assertRaisesRegex(ValueError,'tool environment changed'):self.collect()
        self.policy.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'policy evidence identity'):self.collect()
    def test_network_normal_and_integrity(self):
        self.contract.write_text(json.dumps(self.m))
        with patch.object(offline,'observe_tools',return_value=self.tools),patch.object(offline,'compatible_core'),patch.object(offline,'installed_fingerprints',return_value=self.installed),patch.dict(os.environ,{'HTTPS_PROXY':'http://fixture.invalid'}):self.assertEqual(self.collect(),self.m)
        with patch.object(offline,'observe_tools',return_value=self.tools),patch.object(offline,'compatible_core'),patch.object(offline,'installed_fingerprints',return_value={'changed':True}):
            with self.assertRaisesRegex(ValueError,'dependency integrity mismatch'):self.collect()
        self.contract.write_text(json.dumps(dict(self.m,policy='UNENFORCED')))
        with self.assertRaisesRegex(ValueError,'installed-only policy required'):self.collect()
    def test_installed_roots_missing_mutated(self):
        p=self.core/'platforms/espressif32';p.mkdir(parents=True);(p/'platform.json').write_text('{"packages":{}}')
        for n in offline.REQUIRED:
            q=self.core/'packages'/n;q.mkdir(parents=True);(q/'package.json').write_text('{}');(q/'input').write_bytes(b'input')
        q=self.core/'packages'/offline.REQUIRED[0];alias=self.root/'linked-input';os.link(q/'input',alias)
        a=offline.installed_fingerprints(self.core);self.assertEqual(len(a),6)
        alias.write_bytes(b'changed');self.assertNotEqual(a,offline.installed_fingerprints(self.core))
        (q/'package.json').unlink()
        with self.assertRaisesRegex(ValueError,'dependency missing'):offline.installed_fingerprints(self.core)
    def test_installed_resolver_denies_acquisition(self):
        from types import SimpleNamespace
        root=self.root/'installed';root.mkdir();outside=self.root/'outside';outside.mkdir();calls=[]
        class Manager:
            def get_package(self,spec):return {'good':SimpleNamespace(path=root),'outside':SimpleNamespace(path=outside)}.get(spec)
            def install_dependencies(self,pkg,print_header=False):calls.append(pkg.path)
        def original(*a,**kw):self.fail('original acquisition called')
        for n in ('install_from_uri','install_from_registry','install_symlink','_install_tmp_pkg','download','update','_update','uninstall'):setattr(Manager,n,original)
        class Platform(Manager):pass
        def deny(reason):raise ValueError(reason)
        offline.install_only_guard(Manager,Platform,[root],deny);m=Manager();self.assertEqual(m.install('good').path,root);self.assertEqual(m._install('good').path,root);self.assertEqual(calls,[root])
        for fn in (lambda:m.install('missing'),lambda:m.install('good',force=True),lambda:m.get_package('outside'),lambda:m.install_from_uri('url'),lambda:m.download('url'),lambda:Platform().update('good'),lambda:m.uninstall('good')):
            with self.assertRaises(ValueError):fn()
    def test_override_environment(self):
        for k in ('PLATFORMIO_EXTRA_CONFIGS','PLATFORMIO_LIB_EXTRA_DIRS','PYTHONPATH','CPATH','GIT_WORK_TREE','SCONSFLAGS','SCONS_CONFIG'):
            with patch.dict(os.environ,{k:'fixture-override'}):
                # SCONSFLAGS is also a direct SCons override, not just SCONS_.
                with self.assertRaisesRegex(ValueError,'unsupported tool override'):offline.reject_overrides(self.core)
    def test_observed_tool_package_pins(self):
        py=self.root/'bin/python.exe';git=self.root/'bin/git.exe';py.parent.mkdir();py.write_bytes(b'python');git.write_bytes(b'git');pkg=self.root/'site/platformio';pkg.mkdir(parents=True);module=pkg/'__init__.py';module.write_bytes(b'pio');(pkg/'runner.py').write_bytes(b'runner')
        for n in ('toolchain-xtensa-esp32','toolchain-riscv32-esp'):(self.core/'packages'/n/'bin').mkdir(parents=True)
        def run(args):self.assertEqual(args[1:4],['-I','-B','-c']);return json.dumps([str(module),'fixture-version'])
        alias=self.root/'git-linked.exe';os.link(git,alias);module_alias=self.root/'pio-linked.py';os.link(module,module_alias)
        with patch.object(offline.sys,'executable',str(py)),patch.object(offline.shutil,'which',return_value=str(git)):
            a=offline.observe_tools(self.core,run);self.assertEqual(a['platformio']['package_files'],2);self.assertEqual(a['git']['sha256'],sha(git))
            alias.write_bytes(b'git changed');module_alias.write_bytes(b'pio changed');b=offline.observe_tools(self.core,run);self.assertNotEqual(a['git']['sha256'],b['git']['sha256']);self.assertNotEqual(a['platformio']['package_sha256'],b['platformio']['package_sha256'])
    def test_strict_policy_pin_and_installed_symlink(self):
        alias=self.root/'policy-linked';os.link(self.policy,alias)
        with self.assertRaisesRegex(ValueError,'hardlink path alias'):offline.file_pin(self.policy)
        self.assertEqual(offline.file_pin(self.policy,allow_installed_hardlinks=True)['sha256'],sha(self.policy))
        target=self.root/'target';target.write_bytes(b'fixture');link=self.root/'symlink';link.symlink_to(target)
        with self.assertRaisesRegex(ValueError,'path alias'):offline.file_pin(link,allow_installed_hardlinks=True)
if __name__=='__main__':unittest.main(verbosity=2)
