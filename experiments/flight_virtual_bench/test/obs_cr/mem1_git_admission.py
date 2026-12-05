"""Git-delivered MEM1-R1 continuation. No target build or authorization issuance."""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

R1='9dc58a9720bf5d39b94088130043c53e8c0d5036'
R1_TREE='d59955102c8a975c0cb72902ea86a311ce198280'
PREV='ed90a1e9c376d134df6e9fe133ad9416cf0d4608'
PREV_TREE='ec0956d9f7809a2ba5378f478ef6141a8a635499'
OLD='f0baaaa9aea85fbafc191b99147a27ecb3e45937'
OLD_TREE='e2aaae7d36ca45029bce7c90073acae591970d0d'
E='experiments/flight_virtual_bench/'
T=E+'test/obs_cr/'
SELF=T+'mem1_git_admission.py'
ZIP_SHA='3bfd923678276367a573b681331f325d91b72e50f114a72cc6c4d233d324d841'
HOST_NAMES=('OBS3_MEM1_M01_f0baaaa.json','candidate_final_positive.log','candidate_final_duplicate_stop.log','reference_final_positive.log','reference_final_duplicate_stop.log','linked_final.log','linked_qualification.log','mem1_focused.log','successor_focused.log')
EXTRA_NAMES=('mem1_sanitized.log','mem1_anchor_focused.log','mem1_strict_trace.log')
PYTHON_INPUTS=('test_obs_campaign.py','test_obs_anchor_residual.py','test_obs_runtime.py','obs_reopen.py','obs_semantic.py','obs_witness.py','obs_archive.py','obs_runtime.py','obs_order.py','obs_anchors.py','obs3_production.py','obs3_admission.py','obs3_offline.py','obs3_preflight.py','obs3_mem1_predecessor.py','test_obs_mem1_predecessor.py','test_obs3_production.py','run_obs3.py','mem1_git_admission.py')
PRODUCTION_TESTS=('test_legacy_receipt_rejected','test_legacy_lease_rejected','test_arbitrary_namespace_rejected','test_dual_and_reentry','test_missing_or_forged_receipt','test_missing_external_release','test_mutation','test_direct_hook_denied','test_role_lease_and_wrong_order','test_build_failure_blocks_rx','test_collection_failure_blocks_rx','test_post_tx_integrity_blocks_collection_and_rx','test_post_collection_integrity_blocks_rx','test_crash_consumes','test_partial_directory_consumed','test_concurrency')

def need(ok,msg):
    if not ok:raise ValueError(msg)
def exists(p):return p.exists() or p.is_symlink()
def h(b):return hashlib.sha256(b).hexdigest()
def sha(p):return h(p.read_bytes())
def put(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def jb(d):return (json.dumps(d,sort_keys=True,indent=2)+'\n').encode()
def git(repo,*args):
    a=subprocess.run(['git','-C',str(repo),*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120,check=False)
    need(a.returncode==0,'Git command failed: '+args[0]);return a.stdout.decode('utf-8',errors='strict').strip()

def retained_archive(p):
    need(p.is_file() and not p.is_symlink() and sha(p)==ZIP_SHA,'retained STOP archive identity')
    with zipfile.ZipFile(p) as z:
        names=z.namelist();need(len(names)==13 and len(set(names))==13 and z.testzip() is None,'retained archive integrity')
        raw={}
        for n in names:
            q=Path(n);need(q.parent.as_posix()=='OBS3_MEM1_EVIDENCE_ed90a1e' and q.name not in raw,'archive member identity')
            raw[q.name]=z.read(n)
    manifest=json.loads(raw.pop('handoff_sha256.json'))
    need(set(raw)==set(manifest)==set(HOST_NAMES+EXTRA_NAMES),'retained inventory')
    need(all(len(b)==manifest[n]['bytes'] and h(b)==manifest[n]['sha256'] for n,b in raw.items()),'retained handoff hashes')
    pins={'OBS3_MEM1_M01_f0baaaa.json':'95d0638679dce918a77f98cb2277ab84a70700d7d08ac02c451dab90dd1a2876','candidate_final_positive.log':'168cd444a6b704498134b071bf713dab365e6cb717a3a7a0d21b6af4262128b9','candidate_final_duplicate_stop.log':'5884f6414179db316aacc0f02aefa7f5d3fecb79ea577f5f7c54800ac0bfc8e4','mem1_strict_trace.log':'2b371fe177f197ec8061a961509d7af7e37aae9213b600f8f076c8e3c8560aa2'}
    need(all(h(raw[n])==v for n,v in pins.items()),'retained actual evidence pins')
    m=json.loads(raw['OBS3_MEM1_M01_f0baaaa.json'])
    need(m['head']==OLD and m['tx']['trace_object_bytes']==61464 and m['tx']['trace_stride_bytes']==120 and m['reported_overflow_bytes']==9632,'M01 identity')
    for name in ('positive','duplicate_stop'):
        need(raw['candidate_final_'+name+'.log']==raw['reference_final_'+name+'.log'],'linked differential mismatch')
    s=dict(x.split('=',1) for x in raw['mem1_sanitized.log'].decode().splitlines() if '=' in x)
    expected={'EXACT_HEAD':PREV,'EXACT_TREE':PREV_TREE,'STOP_STAGE':'C_STRICT_HOST','OBSERVE_CALLS':'0','SUCCESSOR_LEDGER_CONSUMED':'false','MEM1_STRICT_TRACE_LOG_EXIT':'0','MEM1_ANCHOR_FOCUSED_LOG_EXIT':'1'}
    need(all(s.get(k)==v for k,v in expected.items()),'retained STOP status')
    return raw

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--head',required=True);a.add_argument('--tree',required=True)
    a.add_argument('--base',default=r'D:\Vibecode\biobutterfly');a.add_argument('--core',default=r'D:\PlatformIO')
    args=a.parse_args()
    head,tree=args.head,args.tree
    need(all(re.fullmatch('[0-9a-f]{40}',v) for v in (head,tree)),'exact SHA required')
    base=Path(args.base).resolve();core=Path(args.core).resolve()
    old=base/'BioButterfly_ESP_TASK004_OBS3_ADMISSION_f0baaaa'
    candidate=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_'+head[:7])
    out=base/('OBS3_MEM1_EVIDENCE_'+head[:7]);bundle=out.with_suffix('.zip')
    need(not exists(out) and not exists(bundle),'output conflict; preserve existing evidence')
    out.mkdir();log=out/'mem1_sanitized.log';files=[];stage='A_RETAINED_EVIDENCE';calls=0;rc=1
    def emit(s):
        print(s,flush=True)
        with log.open('a',encoding='utf-8') as f:f.write(s+'\n')
    def add(name,b):
        p=out/name;put(p,b);files.append(p);return p
    def command_log(name,argv,cwd,timeout=240):
        p=out/name;files.append(p)
        with p.open('xb') as f:
            f.write(('COMMAND='+json.dumps([str(x) for x in argv])+'\n').encode());f.flush()
            r=subprocess.run([str(x) for x in argv],cwd=cwd,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,check=False)
            f.write(('\nEXEC_EXIT='+str(r.returncode)+'\n').encode())
        emit(name.upper().replace('.','_')+'_EXIT='+str(r.returncode))
        need(r.returncode==0,'focused command failed: '+name);return p
    try:
        raw=retained_archive(base/'OBS3_MEM1_EVIDENCE_ed90a1e.zip')
        for n in HOST_NAMES:add(n,raw[n])
        strict=add('mem1_strict_trace.log',raw['mem1_strict_trace.log'])
        add('ed90a1e_STOP_sanitized.log',raw['mem1_sanitized.log'])
        add('ed90a1e_anchor_SyntaxError.log',raw['mem1_anchor_focused.log'])
        emit('RETAINED_M01_NATIVE_STRICT_EVIDENCE=VERIFIED')
        stage='B_SOURCE';os.environ.pop('GIT_LFS_PATH',None)
        need(all(k.upper()=='GIT_OPTIONAL_LOCKS' and v=='0' for k,v in os.environ.items() if k.upper().startswith('GIT_')),'unsupported Git environment override')
        os.environ['GIT_OPTIONAL_LOCKS']='0'
        need(git(old,'rev-parse','HEAD')==OLD and git(old,'rev-parse','HEAD^{tree}')==OLD_TREE,'failed predecessor identity')
        remote=git(old,'remote','get-url','origin').lower().removesuffix('.git')
        need(remote in ('https://github.com/nguyenbui5701/biobutterfly_esp','git@github.com:nguyenbui5701/biobutterfly_esp'),'repository identity')
        need(git(old,'rev-parse',head+'^{tree}')==tree and git(old,'rev-parse',head+'^')==R1 and git(old,'rev-parse',R1+'^{tree}')==R1_TREE and git(old,'rev-parse',R1+'^')==PREV and git(old,'rev-parse',PREV+'^{tree}')==PREV_TREE and git(old,'rev-parse',PREV+'^')==OLD,'exact source ancestry')
        need(git(old,'diff','--name-only',R1,head)==SELF and git(old,'diff','--name-only',PREV,R1)==T+'test_obs_campaign.py','unexpected source delta')
        root=Path(git(old,'rev-parse','--path-format=absolute','--git-common-dir')).resolve()/'task004_private';adm=root/'OBS3_MEM1_ADMISSION'
        need(not any(exists(root/n) for n in ('OBS3_MEM1_ONE_USE','OBS3_MEM1_EXTERNAL_RELEASE.json','OBS3_MEM1_RECEIPT.json','OBS3_MEM1_ADMISSION')),'successor namespace conflict')
        need(not exists(candidate),'candidate worktree conflict')
        git(old,'-c','core.autocrlf=false','worktree','add','--detach',str(candidate),head)
        need(git(candidate,'rev-parse','HEAD')==head and git(candidate,'rev-parse','HEAD^{tree}')==tree and not git(candidate,'status','--porcelain','--untracked-files=all'),'candidate identity')
        mod=candidate/T;sys.path.insert(0,str(mod));import obs3_production as prod;import obs3_offline as off
        off.reject_overrides(core)
        # Verify every tracked build/host input and frozen132 before tests.
        src=prod.collect_source(candidate,head);need(src['tree']==tree and len(src['frozen'])==132,'source closure')
        emit('EXACT_HEAD='+head);emit('EXACT_TREE='+tree);emit('FROZEN132=VERIFIED')
        pred=prod.collect_predecessor(root,read_json=prod.read_json,sha=prod.sha,digest=prod.digest,git=prod.git,common=prod.common,alias_free=off.alias_free,need=prod.need,hexid=prod.hexid)
        ctx0=prod.read_json(root/'OBS3_ONE_USE/context.json')
        need(Path(ctx0['repo']).resolve()==old and Path(ctx0['core']).resolve()==core,'predecessor context')
        prior=Path(ctx0['prior']);original=Path(ctx0['original']);origg=prod.collect_gates(old,OLD,Path(ctx0['gatefile']))
        emit('PREDECESSOR=CONSUMED_STOP_VERIFIED_LOCAL');emit('ORIGINAL_GATE_MAPPING=VERIFIED_11_OF_11')
        stage='C_STRICT_HOST'
        code='import sys;from pathlib import Path;root=Path(sys.argv[1]);files=sys.argv[2:];[(compile((root/f).read_bytes(),f,"exec")) for f in files];print("PYTHON_SYNTAX_PASS="+str(len(files)))'
        command_log('mem1_python_syntax.log',[sys.executable,'-I','-B','-c',code,candidate,*[T+n for n in PYTHON_INPUTS],E+'test/i2/i3_verify.py'],out)
        def unit(name,names):
            code='import sys,unittest;sys.path.insert(0,sys.argv[1]);s=unittest.defaultTestLoader.loadTestsFromNames(sys.argv[2:]);r=unittest.TextTestRunner(verbosity=2).run(s);raise SystemExit(0 if r.wasSuccessful() else 1)'
            return command_log(name,[sys.executable,'-I','-B','-c',code,mod,*names],out)
        anchor=unit('mem1_anchor_focused.log',['test_obs_anchor_residual.Tests'])
        guard=unit('mem1_successor_integration.log',['test_obs3_production.ProductionTests.'+n for n in PRODUCTION_TESTS])
        emit('FOCUSED_HOST_STATUS=PASS');emit('FULL_I3_PHASE=NOT_RUN')
        stage='D_INSTALLED_ONLY'
        retained=off.collect_offline(root,OLD,core,prod.read_json,prod.command)
        tools,installed=retained['tools'],retained['installed'];off.compatible_core(tools)
        need(not exists(candidate/E/'.pio'),'candidate build namespace conflict')
        cache=out/'guard_pycache';cache.mkdir();env=off.clean_env(tools['path'])
        env.update(PLATFORMIO_CORE_DIR=str(core),PYTHONDONTWRITEBYTECODE='1',PLATFORMIO_SETTING_ENABLE_TELEMETRY='no',PLATFORMIO_SETTING_CHECK_PLATFORMIO_INTERVAL='0',OBS3_GUARD_CACHE=str(cache))
        probe=subprocess.run([sys.executable,'-I','-B','-X','pycache_prefix='+str(cache),str(mod/'obs3_offline.py'),'probe',str(core),str(candidate/E)],cwd=candidate/E,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180,check=False)
        pp=out/'OBS3_INSTALLED_RESOLVER_PROBE.log';put(pp,probe.stdout)
        expected=[b'OBS3_INSTALLED_ONLY_GUARD_ACTIVE=probe',b'OBS3_INSTALLED_RESOLUTION_PASS=fcl_tx',b'OBS3_INSTALLED_RESOLUTION_PASS=fcl_rx']
        need(probe.returncode==0 and probe.stdout.splitlines()==expected,'actual installed resolver probe failure')
        files.append(pp);need(not exists(candidate/E/'.pio'),'unexpected build namespace')
        emit('RESOLVER_PROBE_EXIT=0');emit('NETWORK_POLICY=NORMAL_HOST_NETWORK_ALLOWED');emit('SDK_ACL_CHANGE_REQUIRED=false')
        stage='E_STAGE'
        prod.collect_private(candidate,prior,original,core,allow_unstaged=True)
        for name in prod.PRIVATE:
            s=off.alias_free(prior/E/name);o=off.alias_free(old/E/name);d=candidate/E/name
            need(s.read_bytes()==o.read_bytes() and not exists(d),'private staging identity');put(d,s.read_bytes())
        q=candidate/E/'evidence/local/OBS3_QUAL';q.mkdir(parents=True,exist_ok=False)
        for item in origg['gates'].values():
            s=old/item['log'];d=candidate/item['log'];need(prod.sha(s)==item['sha256'],'original gate log changed')
            if not exists(d):put(d,s.read_bytes())
            else:need(prod.sha(d)==item['sha256'],'original duplicate log mismatch')
        gates=json.loads(json.dumps(origg));gates['head']=head
        for n,s in [('mem1_linked_final.log',out/'linked_final.log'),('mem1_storage_focused.log',out/'mem1_focused.log'),('mem1_strict_trace.log',strict),('mem1_anchor_focused.log',anchor),('mem1_successor_integration.log',guard)]:put(q/n,s.read_bytes())
        for g,n,cmd in [('D07','mem1_linked_final.log','Actual MEM1 linked native differential; retained command/exits'),('D08','mem1_anchor_focused.log','Actual focused anchor tests; command/exits in log'),('D10','mem1_anchor_focused.log','Actual focused anchor tests; command/exits in log'),('D11','mem1_strict_trace.log','Retained ed90a1e actual strict trace; verifier and input unchanged; original held-plan evidence retained')]:
            p=q/n;gates['gates'][g]=dict(status='PASS',command=cmd,exit=0,log=p.relative_to(candidate).as_posix(),sha256=sha(p))
        need(not exists(adm),'admission namespace conflict');adm.mkdir()
        policy=dict(schema='OBS3_INSTALLED_ONLY_EVIDENCE_V2',head=head,observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),policy=off.POLICY,probe_exit=0,probe_roles=['fcl_tx','fcl_rx'],probe_sha256=sha(pp),platformio_core_version=tools['platformio']['version'],installed_inventory_sha256=prod.digest(installed),installed_roots=len(installed),network_policy='NORMAL_HOST_NETWORK_ALLOWED',sdk_acl_policy='NO_MANDATORY_ACL_CHANGE',limitation='Actual local resolver probe, no build. Process-local guard, not OS sandbox.')
        p=adm/'OBS3_OFFLINE_POLICY.log';put(p,jb(policy));add('OBS3_OFFLINE_POLICY.log',p.read_bytes())
        put(adm/'OBS3_OFFLINE_ENV.json',jb(dict(schema='OBS3_OFFLINE_ENV_V2',head=head,core=str(core),policy=off.POLICY,policy_evidence_sha256=sha(p),tools=tools,installed=installed)))
        gf=adm/'OBS3_GATE_EVIDENCE.json';put(gf,jb(gates));add(gf.name,gf.read_bytes())
        emit('GATEFILE_SHA256='+sha(gf));stage='F_OBSERVE'
        need(not any(exists(root/n) for n in (prod.NAMESPACE,prod.RELEASE,prod.RECEIPT)),'successor conflict')
        ctx=prod.LocalContext(candidate,head,prior,original,core,gf);calls+=1;obs=ctx.observe()
        need(obs['predecessor']==pred and obs['source']['tree']==tree and len(obs['source']['frozen'])==132 and obs['offline']['installed']==installed and obs['offline']['tools']==tools,'final admission identity')
        emit('PRIVATE_PRIOR_ARTIFACTS_12_OF_12=VERIFIED');emit('INSTALLED_INPUT_FINGERPRINT_SHA256='+prod.digest(obs['offline']['installed']));emit('ADMISSION_SHA256='+prod.digest(obs))
        emit('ADMISSION_STATUS=PASS_RELEASE_HELD');rc=0
    except BaseException as exc:
        emit('STOP_STAGE='+stage);emit('STOP_TYPE='+type(exc).__name__);emit('ADMISSION_STATUS=STOP_RELEASE_HELD')
    finally:
        for k,v in [('OBSERVE_CALLS',calls),('TARGET_BUILDS',0),('HARDWARE_OPERATIONS',0),('EXTERNAL_RELEASE_ISSUED','false'),('RECEIPT_ISSUED','false'),('LEASE_CREATED','false'),('SUCCESSOR_LEDGER_CONSUMED','false'),('NEW_BUILD','HELD'),('OUTER_EXIT',rc)]:emit(str(k)+'='+str(v))
        files.append(log);files=[p for p in files if p.is_file()]
        manifest=out/'handoff_sha256.json';put(manifest,jb({p.name:dict(bytes=p.stat().st_size,sha256=sha(p)) for p in files}));files.append(manifest)
        with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
            for p in files:z.write(p,out.name+'/'+p.name)
        print('HANDOFF_ZIP='+str(bundle),flush=True)
    return rc

if __name__=='__main__':raise SystemExit(main())
