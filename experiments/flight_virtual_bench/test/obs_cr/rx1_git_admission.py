"""One Git-delivered RX1 focused qualification + actual local admission.
No PIO run/probe, compiler, retained TX collection, receipt, lease or hardware.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import traceback
import zipfile
from pathlib import Path

TX='ae3fca660d1dcb165e7fa25c85c16bc69102da9f'
TREE='153e5ec42cc22671f3e5f0acd1ff3d80200168c9'
E='experiments/flight_virtual_bench/'
T=E+'test/obs_cr/'
DELTA={T+n for n in ('obs3_production.py','obs3_admission.py','obs3_offline.py','obs_operator.py','obs3_rx1_lineage.py','test_obs3_rx1.py','rx1_git_admission.py')}
TESTS=28
def need(x,msg):
    if not x:raise ValueError(msg)
def exists(p):return p.exists() or p.is_symlink()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def put(p,b):
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def jb(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def git(repo,*args):
    x=subprocess.run(['git','-C',str(repo),*args],capture_output=True,timeout=120,check=False)
    need(x.returncode==0,'Git command failed: '+args[0]);return x.stdout.decode('utf-8',errors='strict').strip()
SAFE={'RX1 retained TX ZIP identity','RX1 retained TX ZIP inventory','RX1 retained TX terminal hash','RX1 original memory diagnostic hash','RX1 original admission mismatch','RX1 original release identity','RX1 original receipt identity','RX1 original TX logs','RX1 artifact mutation','RX1 retained TX collection log mutation','RX1 actual TX memory diagnosis','RX1 memory artifact identity','RX1 gate mapping changed','RX1 private/prior parity','RX1 firmware compile-input mismatch','RX1 TX context identity','RX1 TX source','RX1 TX gate identity','RX1 consumed STOP identity','RX1 predecessor role boundary','RX1 TX build integrity','RX1 TX lease identity','RX1 focused host evidence','RX1 host log identity','RX1 host log status','path alias','hardlink path alias','installed dependency integrity mismatch','offline tool environment changed','source changed/dirty','extra ignored build input','prior artifact identity','prior SDK mismatch','private identity','candidate private staging incomplete','read-only tool exit','historical worktree identity','MEM1 predecessor retained failed evidence identity','successor namespace conflict','candidate worktree conflict','retained TX exact source','exact successor source delta','exact successor source ancestry','focused RX1 tests failed','historical ledger or authorization changed','new build namespace forbidden'}
def safe_failure(exc):
    m=str(exc);reason=m if m in SAFE else 'PRIVATE_DETAIL_WITHHELD'
    if re.fullmatch(r'unsupported tool override [A-Z][A-Z0-9_]{0,63}',m):reason=m
    frames=[dict(function=x.name,line=x.lineno) for x in traceback.extract_tb(exc.__traceback__) if Path(x.filename).name in ('<stdin>','rx1_git_admission.py','obs3_production.py','obs3_rx1_lineage.py','obs3_offline.py','obs3_mem1_predecessor.py','obs3_admission.py')]
    return dict(type=type(exc).__name__,predicate=reason,frames=frames[-10:])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--head',required=True);ap.add_argument('--tree',required=True);ap.add_argument('--base',default=r'D:\Vibecode\biobutterfly');a=ap.parse_args()
    head,tree=a.head,a.tree;need(all(re.fullmatch('[0-9a-f]{40}',x) for x in (head,tree)) and head!=TX,'exact successor identity required')
    base=Path(a.base).resolve();tx=base/'BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_ae3fca6';repo=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_'+head[:7])
    out=base/('OBS3_MEM1_RX1_EVIDENCE_'+head[:7]);archive=out.with_suffix('.zip');need(not exists(out) and not exists(archive),'output conflict; no automatic repeat')
    out.mkdir();status=dict(schema='OBS3_MEM1_RX1_ADMISSION_RESULT_V1',head=head,tree=tree,retained_tx_head=TX,status='STOP_RELEASE_HELD',target_builds=0,tx_collection_commands=0,hardware_operations=0,external_release_issued=False,receipt_issued=False,lease_issued=False,successor_ledger_consumed=False,observe_calls=0,rx_build='HELD',i2_i3='HELD')
    stage='SOURCE';rc=1;files=[]
    def add(name,b):
        p=out/name;put(p,b);files.append(p);return p
    try:
        need(sys.version_info[:2]==(3,10),'Python310 required')
        status['git_lfs_path_removed_process_only']='GIT_LFS_PATH' in os.environ
        os.environ.pop('GIT_LFS_PATH',None);os.environ['GIT_OPTIONAL_LOCKS']='0'
        need(all(k.upper()=='GIT_OPTIONAL_LOCKS' and v=='0' for k,v in os.environ.items() if k.upper().startswith('GIT_')),'unsupported Git environment override')
        need(git(tx,'rev-parse','HEAD')==TX and git(tx,'rev-parse','HEAD^{tree}')==TREE and not git(tx,'status','--porcelain','--untracked-files=all'),'retained TX exact source')
        remote=git(tx,'remote','get-url','origin').lower().removesuffix('.git')
        need(remote in ('https://github.com/nguyenbui5701/biobutterfly_esp','git@github.com:nguyenbui5701/biobutterfly_esp'),'repository identity')
        need(git(tx,'rev-parse',head+'^')==TX and git(tx,'rev-parse',head+'^{tree}')==tree,'exact successor source ancestry')
        need(set(git(tx,'diff','--name-only',TX,head).splitlines())==DELTA,'exact successor source delta')
        root=Path(git(tx,'rev-parse','--path-format=absolute','--git-common-dir')).resolve()/'task004_private'
        names=('OBS3_MEM1_RX1_ONE_USE','OBS3_MEM1_RX1_EXTERNAL_RELEASE.json','OBS3_MEM1_RX1_RECEIPT.json','OBS3_MEM1_RX1_ADMISSION')
        need(not any(exists(root/n) for n in names),'successor namespace conflict');need(not exists(repo),'candidate worktree conflict')
        git(tx,'-c','core.autocrlf=false','worktree','add','--detach',str(repo),head)
        need(git(repo,'rev-parse','HEAD')==head and git(repo,'rev-parse','HEAD^{tree}')==tree and not git(repo,'status','--porcelain','--untracked-files=all'),'exact new source')
        for line in git(repo,'ls-tree','-r',head,'--',E+'test').splitlines():
            meta,n=line.split('\t',1);mode,kind,pin=meta.split();f=repo/n
            need(kind=='blob' and f.is_file() and not f.is_symlink() and blob(f.read_bytes())==pin,'exact host source bytes')
        sys.path.insert(0,str(repo/T));import obs3_production as p;import obs3_rx1_lineage as rx;import obs3_offline as off
        need(p.NAMESPACE==names[0] and p.RELEASE==names[1] and p.RECEIPT==names[2] and p.ADMISSION_DIR==names[3],'fixed successor namespace')
        settings=p.read_json(root/'OBS3_MEM1_ONE_USE/context.json')
        prior=p.alias_free(Path(settings['prior']));original=p.alias_free(Path(settings['original']));core=p.alias_free(Path(settings['core']));old_gate=p.alias_free(Path(settings['gatefile']))
        off.reject_overrides(core)
        need(Path(settings['repo']).resolve()==tx and settings['head']==TX and p.sha(old_gate)==rx.TX_GATE,'retained TX context')
        status['frozen_count']=len(p.collect_source(repo,head)['frozen']);need(status['frozen_count']==132,'frozen132 identity')
        old_src=p.collect_source(tx,TX);new_src=p.collect_source(repo,head);status['compile_inputs_unchanged']=len(rx.compile_equivalence(old_src,new_src))
        status['source_delta']=sorted(DELTA)
        stage='RETAINED_TX'
        accepted=rx.read_report(base/'OBS3_MEM1_TX_COLLECTION_R1_ae3fca6.zip',p.alias_free)
        need(sha(base/'OBS3_MEM1_COLLECTION_DIAG_ae3fca6.json')==rx.TX_DIAG,'RX1 original memory diagnostic hash')
        history=('OBS3_ONE_USE','OBS3_MEM1_ONE_USE')
        auth=('OBS3_EXTERNAL_RELEASE.json','OBS3_RECEIPT.json','OBS3_MEM1_EXTERNAL_RELEASE.json','OBS3_MEM1_RECEIPT.json')
        before={n:rx.inventory(root/n,p) for n in history};auth_before={n:rx.file_identity(root/n,p) for n in auth}
        oldg=p.collect_gates(tx,TX,old_gate);need(not exists(repo/E/'.pio'),'new build namespace forbidden')
        stage='FOCUSED_HOST'
        log=out/'RX1_HOST_FOCUSED.log';files.append(log);argv=[sys.executable,'-I','-B','-X','utf8',str(repo/T/'test_obs3_rx1.py')]
        with log.open('xb') as f:
            f.write(('COMMAND='+json.dumps(argv)+'\n').encode());f.flush()
            result=subprocess.run(argv,cwd=out,stdout=f,stderr=subprocess.STDOUT,timeout=240,check=False)
            f.write(('\nEXEC_EXIT='+str(result.returncode)+'\n').encode())
        data=log.read_bytes()
        need(result.returncode==0 and ('RX1_TESTS='+str(TESTS)).encode() in data and b'RX1_FOCUSED_EXIT=0' in data,'focused RX1 tests failed')
        status['focused_tests']=TESTS;status['focused_exit']=0
        stage='STAGING'
        # Reuse the original installed-only policy and actual accepted resolver
        # evidence in place. Observe() will rehash current installed identities;
        # no new resolver run or relabeled old probe.
        p.collect_private(repo,prior,original,core,allow_unstaged=True)
        for n in p.PRIVATE:
            src=p.alias_free(tx/E/n);old=p.alias_free(prior/E/n);dest=repo/E/n
            need(src.read_bytes()==old.read_bytes() and not exists(dest),'private staging identity');put(dest,src.read_bytes())
        q=repo/E/'evidence/local/OBS3_QUAL';q.mkdir(parents=True,exist_ok=False)
        for item in oldg['gates'].values():
            src=p.alias_free(tx/item['log']);dest=repo/item['log'];need(p.sha(src)==item['sha256'],'old gate log identity')
            if not exists(dest):put(dest,src.read_bytes())
            else:need(p.sha(dest)==item['sha256'],'duplicate gate log mismatch')
        need(not any(exists(root/n) for n in names),'successor namespace conflict')
        adm=root/p.ADMISSION_DIR;adm.mkdir(exist_ok=False)
        gates=dict(oldg,head=head);gf=adm/'OBS3_GATE_EVIDENCE.json';put(gf,jb(gates));add(gf.name,gf.read_bytes())
        host=dict(schema='OBS3_MEM1_RX1_HOST_V1',head=head,tree=tree,command='python -I -B -X utf8 test_obs3_rx1.py',exit=0,tests=TESTS,log_sha256=sha(log))
        put(adm/'RX1_HOST_FOCUSED.log',log.read_bytes());put(adm/'RX1_HOST_EVIDENCE.json',jb(host));add('RX1_HOST_EVIDENCE.json',jb(host))
        stage='ACTUAL_RX_ADMISSION'
        ctx=p.LocalContext(repo,head,prior,original,core,gf);status['observe_calls']+=1;obs=ctx.observe()
        lin=obs['tx_lineage']
        need(lin['ledgers']==before and lin['authorizations']==auth_before and {n:rx.inventory(root/n,p) for n in history}==before and {n:rx.file_identity(root/n,p) for n in auth}==auth_before,'historical ledger or authorization changed')
        need(obs['source']['tree']==tree and obs['rx1_host']==host and not exists(repo/E/'.pio') and not any(exists(root/n) for n in names[:3]),'new build namespace forbidden')
        # Only sanitized, previously approved artifact and log identity fields.
        handoff={k:lin[k] for k in ('head','tree','admission_sha256','gatefile_sha256','zip_sha256','terminal_sha256','diagnostic_sha256','sa_acceptance','artifacts','collection','collection_logs','memory','compile_inputs')}
        add('retained_tx_lineage.json',jb(handoff))
        status.update(status='PASS_RELEASE_HELD',admission_sha256=p.digest(obs),gatefile_sha256=p.sha(gf),installed_input_fingerprint_sha256=p.digest(obs['offline']['installed']),installed_policy='RETAINED_MEM1_ACTUAL_RESOLVER_PROOF_REHASHED',old_admission_sha256=rx.TX_ADMISSION,old_ledgers_preserved=True,retained_tx_artifacts=6,retained_tx_collection_logs=7,retained_tx_memory_reserve=lin['memory']['margin_bytes'],rx_banner=head,tx_banner=TX)
        rc=0
    except BaseException as exc:
        status.update(stop_stage=stage,failure=safe_failure(exc))
    finally:
        status['outer_exit']=rc
        add('terminal.json',jb(status))
        manifest={p.name:dict(bytes=p.stat().st_size,sha256=sha(p)) for p in files if p.is_file()}
        mp=out/'handoff_sha256.json';put(mp,jb(manifest));files.append(mp)
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for f in files:
                if f.is_file():z.write(f,out.name+'/'+f.name)
        print('RX1_ADMISSION_STATUS='+status['status'],flush=True)
        if rc:print('STOP_STAGE='+stage+'; PREDICATE='+status['failure']['predicate'],flush=True)
        else:
            print('RX1_ADMISSION_SHA256='+status['admission_sha256'],flush=True);print('GATEFILE_SHA256='+status['gatefile_sha256'],flush=True)
        print('TARGET_BUILDS=0; TX_COLLECTION_COMMANDS=0; HARDWARE_OPERATIONS=0; RX_BUILD=HELD',flush=True)
        print('HANDOFF_ZIP='+str(archive),flush=True)
    return rc
if __name__=='__main__':raise SystemExit(main())
