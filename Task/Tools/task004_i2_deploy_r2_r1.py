"""Minimal R2-R1 successor. No preparation mode or historical tests."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

RX='ded169f05c45ddfba8af470239d025de0beb489e'
R2='abb97af508509437741140fc8ed445e831ccb1e0'
R2_DIGEST='00d4d36f48e538f6d8ec4b51a192bd95b7a70bd21bd9f43c84db36193e7314af'
R2_PREP='e781d298f2ca32baaed5351116b245d634693d2487466926f8e394da33ea6be3'
R2_ZIP='09854eb58eada38240a378f33ffddedda113f089d3da290baa1c803330f8fd74'
R2_TERM='9395e5a8618995d4c9fdd1a5cd4b0d15a4e6231b71073c52813d2dc1e36e8ad7'
R2_SA='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7439102793'
SA='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7439202398'
NS='TASK004_I2_DEPLOY_R2_R1_ONE_USE'
OUT='TASK004_I2_DEPLOY_R2_R1_EVIDENCE_ded169f'
PATH='Task/Tools/task004_i2_deploy_r2_r1.py'
CONSENT='USB_ONLY_RX_RISK_ACCEPTED'
CONTRACT=dict(schema='TASK004_I2_DEPLOY_R2_R1_CONTRACT_V1',rx_head=RX,retained_r2_wrapper=R2,retained_r2_proposal=R2_DIGEST,retained_preparation=R2_PREP,r2_stop_zip=R2_ZIP,r2_stop_terminal=R2_TERM,namespace=NS,output=OUT,sa=SA,usb_only=True,rx_risk='Single app slot; no full backup or guaranteed rollback/restore; current eFuse/OTA/security/layout unknown; normal boot metadata effects not proven absent',order=['RX','TX'],max_identity_per_role=1,max_write_per_role=1,i3='HELD')

def need(ok,why):
    if not ok:raise ValueError(why)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(b):return dict(bytes=len(b),sha256=sha(b))
DIGEST=sha(canonical(CONTRACT))
def token(pin):return 'TASK004_I2_DEPLOY_R2_R1_GO '+RX+' '+DIGEST+' '+pin+' '+CONSENT
def progress(s):print('[R2-R1] '+s,flush=True)
def exists(p):return p.exists() or p.is_symlink()

def validate_terminal(v,prep,r2):
    need(v.get('schema')=='TASK004_I2_DEPLOY_R2_HANDOFF_V1' and v.get('head')==RX and v.get('owner_go')==r2['token'](R2_DIGEST,R2) and v.get('sa')==R2_SA and v.get('proposal_sha256')==prep['proposal']['base_proposal'] and v.get('admission_sha256')==prep['proposal']['admission'] and v.get('r2_proposal_sha256')==R2_DIGEST and v.get('r2_wrapper_blob')==R2 and v.get('predecessor')==prep['proposal']['r1_stop'],'R2_R1_STOP_LINEAGE')
    need(v.get('status')=='STOP' and v.get('outer_exit')==1 and v.get('stop_stage')=='LOCAL_BENCH_CONFIRM' and v.get('failure',{}).get('predicate')=='BENCH_CONFIRMATION' and v.get('roles')=={} and v.get('write_launches')==v.get('target_builds')==v.get('collection_reruns')==0 and v.get('historical_preservation')=='MATCH' and v.get('r2_fixtures')==48 and v.get('i3')=='HELD' and 'release_issued' not in v and 'ledger_status' not in v,'R2_R1_PRE_RELEASE_STOP_REQUIRED')

def bind_stop(base,root,alias,prep,r2):
    # No R2 namespace of any kind: predecessor stopped before release.
    need(not exists(root/r2['NS']),'R2_R1_OLD_NAMESPACE_PRESENT')
    old=r2['OUT'];zp=alias(base/(old+'.zip'));zb=zp.read_bytes()
    need(ident(zb)==dict(bytes=2012,sha256=R2_ZIP),'R2_R1_STOP_ZIP')
    with zipfile.ZipFile(zp) as z:
        names={old+'/terminal.json',old+'/handoff_sha256.json'}
        need(len(z.namelist())==2 and set(z.namelist())==names and z.testzip() is None,'R2_R1_STOP_ZIP_INVENTORY')
        b=z.read(old+'/terminal.json');m=z.read(old+'/handoff_sha256.json')
    need(ident(b)==dict(bytes=3584,sha256=R2_TERM) and json.loads(m)=={'terminal.json':ident(b)},'R2_R1_STOP_MANIFEST')
    for n,data in (('terminal.json',b),('handoff_sha256.json',m)):
        need(alias(base/old/n).read_bytes()==data,'R2_R1_STOP_LOCAL_COPY')
    validate_terminal(json.loads(b),prep,r2)
    return dict(zip=ident(zb),terminal=ident(b),manifest=ident(m),status='PRE_RELEASE_STOP',device_identity_attempts=0,write_launches=0,r2_namespace_absent=True)

def patch(r2,r1,original):
    s=r2['patch'](r1,original)
    def replace(a,b):
        nonlocal s
        need(s.count(a)==1,'R2_R1_EXACT_ANCHOR');s=s.replace(a,b)
    replace('        need(input("Type USB_ONLY_RX_RISK_ACCEPTED to start this one deployment: ").strip()=="USB_ONLY_RX_RISK_ACCEPTED","BENCH_CONFIRMATION")','        need(a.owner_go==OWNER and OWNER.endswith(" USB_ONLY_RX_RISK_ACCEPTED"),"R2_R1_EXACT_CONSENT_REQUIRED")\n        progress("Owner GO includes USB-only and RX risk acceptance; isolated bench required")')
    replace('report["r2_fixtures"]=r1_test()','report["retained_r2_fixtures"]=48;progress("Checking retained source, artifacts, tools and prior STOP evidence")')
    replace('        tools_check()\n        txorigin=', '        progress("Checking admitted deployment tools")\n        tools_check()\n        txorigin=')
    replace('        artifacts_check()\n        private_pins=', '        progress("Checking exact retained artifact identities")\n        artifacts_check()\n        private_pins=')
    replace('        report["release_issued"]=True','        report["release_issued"]=True;progress("Exclusive deployment authorization consumed; RX first")')
    replace('            stage=role+"_DEVICE_IDENTITY"','            stage=role+"_DEVICE_IDENTITY"\n            progress(role+" exact device identity (one attempt)")')
    replace('            stage=role+"_PREWRITE"','            stage=role+"_PREWRITE"\n            progress(role+" prewrite integrity and same-loader gate")')
    replace('            stage=role+"_NORMAL_RUNTIME"','            stage=role+"_NORMAL_RUNTIME"\n            progress(role+" normal reset and exact safe runtime acceptance")')
    replace('        stage="FINAL_PRESERVATION"','        stage="FINAL_PRESERVATION"\n        progress("Final evidence preservation")')
    for a,b in ((r2['NS'],NS),(r2['OUT'],OUT),('TASK004_I2_DEPLOY_R2_RELEASE_V1','TASK004_I2_DEPLOY_R2_R1_RELEASE_V1'),('TASK004_I2_DEPLOY_R2_HANDOFF_V1','TASK004_I2_DEPLOY_R2_R1_HANDOFF_V1'),('TASK004_I2_DEPLOY_R2_ROLE_ONE_USE_V1','TASK004_I2_DEPLOY_R2_R1_ROLE_ONE_USE_V1'),('R2.release.json','R2_R1.release.json'),('.R2.receipt.json','.R2_R1.receipt.json'),('.R2.consumed.json','.R2_R1.consumed.json'),('R2.PASS.json','R2_R1.PASS.json'),('R2.STOP.json','R2_R1.STOP.json'),('.R2.usb.','.R2_R1.usb.'),('r2_proposal_sha256','r2_r1_contract_sha256'),('r2_wrapper_blob','r2_r1_wrapper_blob')):
        need(a in s,'R2_R1_NAMESPACE_ANCHOR');s=s.replace(a,b)
    return s

def main():
    a=argparse.ArgumentParser();a.add_argument('--management',required=True);a.add_argument('--wrapper-blob',required=True);a.add_argument('--owner-go',required=True);a.add_argument('--base',default=r'D:\Vibecode\biobutterfly');q=a.parse_args()
    need(len(q.wrapper_blob)==40 and all(c in '0123456789abcdef' for c in q.wrapper_blob) and q.owner_go==token(q.wrapper_blob),'EXACT_R2_R1_OWNER_GO_REQUIRED')
    need(os.name=='nt' and sys.version_info[:2]==(3,10) and sys.stdin.isatty(),'ADMITTED_WINDOWS_CONSOLE_REQUIRED')
    base=Path(q.base).resolve();repo=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_'+RX[:7])
    def git(*args):return subprocess.run(['git','-C',str(repo),*args],capture_output=True,check=True,timeout=120).stdout
    def load(pin):
        b=git('cat-file','blob',pin);need(blob(b)==pin,'R2_R1_DEPENDENCY_PIN');return b
    progress('Verifying exact management source and Owner GO')
    need(blob(git('show',q.management+':'+PATH))==q.wrapper_blob,'R2_R1_WRAPPER_PIN')
    r2={'__name__':'r2_retained'};exec(compile(load(R2),'<retained_r2>','exec'),r2)
    r1={'__name__':'r1_retained'};exec(compile(load(r2['R1_BLOB']),'<retained_r1>','exec'),r1);need(r1['DIGEST']==r2['R1_DIGEST'],'R1_DIGEST_PIN')
    original=load(r2['BASE_BLOB']);load(r2['OFFLINE_BLOB']);derived=patch(r2,r1,original.decode('utf-8'));compiled=compile(derived,'<r2_r1_deploy>','exec')
    need(git('rev-parse','HEAD').decode().strip()==RX and git('rev-parse','HEAD^{tree}').decode().strip()=='77698d6b11e55c59022a87cd550c4882724accac','R2_R1_RX_SOURCE')
    for line in git('ls-tree','-r',RX,'--',r2['E']+'test').decode().splitlines():
        meta,n=line.split('\t',1);_,kind,pin=meta.split();f=repo/n;need(kind=='blob' and f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(repo) and blob(f.read_bytes())==pin,'R2_R1_HOST_BYTES')
    os.environ.pop('GIT_LFS_PATH',None);os.environ['GIT_OPTIONAL_LOCKS']='0';sys.dont_write_bytecode=True
    sys.path.insert(0,str(repo/r2['E']/'test/obs_cr'));import obs3_production as prod
    root=prod.alias_free(prod.common(repo)/'task004_private')
    def namespace(r):
        r2['namespace'](r);need(not exists(r/NS),'R2_R1_NAMESPACE_CONFLICT')
    namespace(root)
    progress('Binding accepted preparation and both earlier STOPs plus R2 pre-release STOP')
    def combined(b,r,alias,roles):
        need(roles==r2['ROLE_PINS'],'R2_R1_ROLE_PINS')
        raw=alias(b/r2['PREP']).read_bytes();need(ident(raw)==dict(bytes=5174,sha256=R2_PREP),'R2_R1_PREPARATION_PIN');prep=json.loads(raw)
        first=r1['old_bind'](b,r,alias,roles);second=r2['r1_bind'](b,r,alias,r1,first);prev=dict(original=first,r1=second)
        p=r2['proposal'](r1,prev);need(sha(canonical(p))==R2_DIGEST and prep==dict(schema='R2_PREPARATION_ONLY',proposal=p,proposal_sha256=R2_DIGEST,wrapper_blob=R2,management='95edd5085a5fc4a54e5b1f34363ca870f6928aff',proposed_owner_go=r2['token'](R2_DIGEST,R2),focused_tests=48,status='R1_ZERO_WRITE_STOP_VERIFIED_R2_OWNER_GO_HELD'),'R2_R1_PREPARATION_BINDING')
        return dict(original=first,r1=second,r2=bind_stop(b,r,alias,prep,r2),r2_preparation=ident(raw))
    previous=combined(base,root,prod.alias_free,r2['ROLE_PINS'])
    def bound(b,r,alias,roles):
        current=combined(b,r,alias,roles);need(current==previous,'R2_R1_PREDECESSOR_MUTATION');return current
    ns=dict(__name__='r2_r1_deployment',R1_DIGEST=DIGEST,R1_BLOB=q.wrapper_blob,R1Flow=r1['Flow'],r1_old_bind=bound,r1_namespace=namespace,r1_entry=r2['direct_entry'],progress=progress)
    exec(compiled,ns);ns['OWNER']=q.owner_go;ns['SA']=SA
    progress('Predecessor binding PASS; starting existing guarded deployment')
    sys.argv=[sys.argv[0],'--base',q.base,'--owner-go',q.owner_go];return ns['main']()
if __name__=='__main__':raise SystemExit(main())
