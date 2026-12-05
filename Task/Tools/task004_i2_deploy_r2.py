"""Owner R2: direct manual ROM admission; offline preparation only by default."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

RX='ded169f05c45ddfba8af470239d025de0beb489e'
TX='ae3fca660d1dcb165e7fa25c85c16bc69102da9f'
R1_BLOB='e67d35ab047c89cfefd631dcaae2cfb21994c643'
BASE_BLOB='4228e42ec1b923879b3d3e621596b20cccb8182c'
OFFLINE_BLOB='1ce9ae578479189cd6169ac3a140418e3567cc7c'
R1_DIGEST='6d5cafdcb64f6c8da1c851a0a1b33d8de14a7eb3e894184ba11fac9618bcda76'
R1_NS='TASK004_I2_DEPLOY_R1_ONE_USE'
R1_OUT='TASK004_I2_DEPLOY_R1_EVIDENCE_ded169f'
NS='TASK004_I2_DEPLOY_R2_ONE_USE'
OUT='TASK004_I2_DEPLOY_R2_EVIDENCE_ded169f'
PATH='Task/Tools/task004_i2_deploy_r2.py'
PREP='TASK004_I2_DEPLOY_R2_PREPARATION_ded169f.json'
E='experiments/flight_virtual_bench/'
ROLE_PINS={'RX':dict(build_sha=RX,binary_sha256='6045dcecb5a82d502c195ff225d3fd92dc9405faf7b16e05da4bdcd65dfd8233'),'TX':dict(build_sha=TX,binary_sha256='244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f')}

def need(ok,why):
    if not ok:raise ValueError(why)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def ident(p):
    b=p.read_bytes();return dict(bytes=len(b),sha256=sha(b))
def exists(p):return p.exists() or p.is_symlink()
def read(p):return json.loads(p.read_bytes())
def namespace(root):
    need(not any(exists(root/n) for n in (NS,'I2_ARTIFACT_ACCEPTANCE.json','I3_EXTERNAL_RELEASE.json','I3_RECEIPT.json','I3_ONE_USE')),'R2_NAMESPACE_CONFLICT')

def direct_entry(role,snapshot,validate,prompt,save,rx_port=None):
    # No baseline, unplug, polling, or pre/post ROM comparison. The actual
    # selected port is rechecked by the original identity/prewrite guard.
    print('Put '+role+' in download mode manually; close competing monitors. Do not reset the other board.',flush=True)
    port=prompt('Current '+role+' COM port (after download mode; no default): ').strip().upper()
    need(re.fullmatch(r'COM[1-9][0-9]{0,3}',port) is not None,'R2_EXPLICIT_CURRENT_PORT')
    rows=snapshot();matches=[x for x in rows if x['port'].upper()==port]
    need(len(matches)==1,'R2_PORT_NOT_UNIQUE');dev=matches[0];validate(dev)
    need(not rx_port or port!=rx_port.upper(),'R2_RX_TX_COLLISION')
    need(len([x for x in rows if x['location']==dev['location']])==1,'R2_CURRENT_TOPOLOGY_AMBIGUOUS')
    save('current',dev);return dev

def r1_bind(base,root,alias,r1,original):
    old=alias(root/R1_NS);need(old.is_dir(),'R2_R1_NAMESPACE')
    mandatory={'R1.release.json','R1.STOP.json'}
    optional={'RX.R1.usb.before.private.json','RX.R1.usb.absent.private.json','RX.R1.usb.after.private.json','RX.device.private.json','RX.identity.private.log'}
    names={p.name for p in old.iterdir()}
    need(mandatory<=names<=mandatory|optional,'R2_R1_WRITE_OR_TX_OR_UNKNOWN_MARKER')
    files={n:ident(alias(old/n)) for n in sorted(names)}
    release=dict(schema='TASK004_I2_DEPLOY_R1_RELEASE_V1',owner_go=r1['token'](R1_BLOB),proposal_sha256=r1['BASE_PROPOSAL'],sa_review=r1['SA'],roles=ROLE_PINS,order=['RX','TX'],rx_single_slot_risk_accepted=True,usb_only=True,max_write_launches_per_role=1,i3='HELD',r1_proposal_sha256=R1_DIGEST,r1_wrapper_blob=R1_BLOB,predecessor=original)
    need(read(old/'R1.release.json')==release,'R2_R1_RELEASE')
    zpath=alias(base/(R1_OUT+'.zip'));zid=ident(zpath)
    need(zid['bytes']<=1048576,'R2_R1_ZIP_BOUND')
    prefix=R1_OUT+'/'
    with zipfile.ZipFile(zpath) as z:
        need(len(z.namelist())==2 and set(z.namelist())=={prefix+'terminal.json',prefix+'handoff_sha256.json'} and all(x.file_size<=1048576 for x in z.infolist()) and z.testzip() is None,'R2_R1_ZIP_INVENTORY')
        b=z.read(prefix+'terminal.json');m=z.read(prefix+'handoff_sha256.json')
    tid=dict(bytes=len(b),sha256=sha(b));need(json.loads(m)=={'terminal.json':tid},'R2_R1_MANIFEST')
    for n,data in (('terminal.json',b),('handoff_sha256.json',m)):
        need(alias(base/R1_OUT/n).read_bytes()==data,'R2_R1_LOCAL_COPY')
    v=json.loads(b);stage=v.get('stop_stage');row=v.get('roles',{}).get('RX',{})
    need(v.get('schema')=='TASK004_I2_DEPLOY_R1_HANDOFF_V1' and v.get('head')==RX and v.get('owner_go')==release['owner_go'] and v.get('proposal_sha256')==r1['BASE_PROPOSAL'] and v.get('admission_sha256')==r1['PROPOSAL']['admission'] and v.get('sa')==r1['SA'] and v.get('r1_proposal_sha256')==R1_DIGEST and v.get('r1_wrapper_blob')==R1_BLOB and v.get('predecessor')==original,'R2_R1_TERMINAL_LINEAGE')
    need(v.get('status')=='STOP' and v.get('outer_exit')==1 and v.get('ledger_status')=='CONSUMED_STOP' and v.get('release_issued') is True and v.get('historical_preservation')=='MATCH' and v.get('i3')=='HELD' and v.get('target_builds')==v.get('collection_reruns')==v.get('write_launches')==0 and set(v['roles'])=={'RX'} and row.get('status')=='STOP' and row.get('write_launches')==0 and stage in ('RX_USB_ENUMERATION','RX_DEVICE_IDENTITY','RX_PREWRITE'),'R2_R1_TERMINAL_NOT_ZERO_WRITE_STOP')
    need(read(old/'R1.STOP.json')==dict(status='CONSUMED_STOP',stage=stage),'R2_R1_STOP')
    predicate=v.get('failure',{}).get('predicate');need(isinstance(predicate,str) and re.fullmatch(r'[A-Z0-9_]{3,90}',predicate),'R2_R1_PREDICATE')
    log=files.get('RX.identity.private.log');need(log==row.get('identity_log'),'R2_R1_IDENTITY_LOG')
    return dict(zip=zid,terminal=tid,manifest=dict(bytes=len(m),sha256=sha(m)),files=files,stage=stage,predicate=predicate,identity_exit=row.get('identity_exit'),write_launches=0,tx='NOT_RUN',status='CONSUMED_STOP')

def proposal(r1,previous):
    # The exact actual predecessor identities are part of the token, not
    # guessed or dynamically accepted from an unapproved deployment run.
    p=dict(r1['PROPOSAL']);p.update(schema='TASK004_I2_DEPLOY_R2_PROPOSAL_V1',namespace=NS,rx_entry='OWNER_MANUAL_DOWNLOAD_MODE',tx_entry='OWNER_MANUAL_DOWNLOAD_MODE',port_admission='ONE_EXPLICIT_CURRENT_COM_SNAPSHOT_THEN_EXACT_IDENTITY',r1_wrapper=R1_BLOB,r1_proposal=R1_DIGEST,r1_stop=previous,sa_preparation='R2_OWNER_DIRECTIVE_SA_REVIEW_REQUIRED')
    for k in ('enumeration_timeout_s','poll_s','stable_samples'):p.pop(k,None)
    return p

def token(digest,wrapper):return 'TASK004_I2_DEPLOY_R2_GO '+RX+' '+digest+' '+wrapper

def patch(r1,s):
    # Use accepted R1 patch to preserve original device, write and runtime
    # guards. Only rename R1 successor literals in the derived main source;
    # historical R1 evidence parser is not transformed.
    s=r1['patch'](s)
    for a,b in ((R1_NS,NS),(R1_OUT,OUT),('TASK004_I2_DEPLOY_R1_RELEASE_V1','TASK004_I2_DEPLOY_R2_RELEASE_V1'),('TASK004_I2_DEPLOY_R1_HANDOFF_V1','TASK004_I2_DEPLOY_R2_HANDOFF_V1'),('TASK004_I2_DEPLOY_R1_ROLE_ONE_USE_V1','TASK004_I2_DEPLOY_R2_ROLE_ONE_USE_V1'),('R1.release.json','R2.release.json'),('.R1.receipt.json','.R2.receipt.json'),('.R1.consumed.json','.R2.consumed.json'),('R1.PASS.json','R2.PASS.json'),('R1.STOP.json','R2.STOP.json'),('.R1.usb.','.R2.usb.'),('r1_proposal_sha256','r2_proposal_sha256'),('r1_wrapper_blob','r2_wrapper_blob'),('r1_fixtures','r2_fixtures'),('_USB_ENUMERATION','_DEVICE_ADMISSION'),('R1_PREDECESSOR_CHANGED','R2_PREDECESSOR_CHANGED')):
        need(a in s,'R2_PATCH_ANCHOR');s=s.replace(a,b)
    a='report["focused_parser_fixtures"]=self_test();report["r2_fixtures"]=r1_test()'
    need(s.count(a)==1,'R2_TEST_ANCHOR');s=s.replace(a,'report["r2_fixtures"]=r1_test()')
    return s

def tests(r1):
    import contextlib,io,tempfile
    n=0
    def good(v):
        nonlocal n;need(v,'R2_FIXTURE');n+=1
    def bad(fn):
        nonlocal n
        try:fn()
        except (ValueError,TimeoutError,FileNotFoundError):n+=1;return
        raise ValueError('R2_NEGATIVE_FIXTURE')
    p=dict(port='COM7',vid=0x303a,pid=0x1001,location='1-2',interface=None,serial='fake')
    q=dict(p,port='COM5',location='1-3');validate=lambda x:need(bool(x['location']),'META')
    def entry(rows,answer,collision=None):
        calls=[];saved=[]
        with contextlib.redirect_stdout(io.StringIO()):
            out=direct_entry('RX',lambda:(calls.append(1) or rows),validate,lambda _:answer,lambda tag,val:saved.append((tag,val)),collision)
        return out,calls,saved
    good(entry([p,q],'com7')==(p,[1],[('current',p)]))
    for rows,answer,collision in (([p],'',None),([p],'COM3',None),([p,p],'COM7',None),([p],'COM7','COM7'),([p,dict(q,location=p['location'])],'COM7',None),([dict(p,location='')],'COM7',None)):
        bad(lambda:entry(rows,answer,collision))
    for fail in ('sync','timeout','mac','chip','flash','port'):
        f=r1['Flow']();f.begin('RX');calls=[]
        def call():
            calls.append(1)
            if fail=='sync':raise ValueError('NO_SYNC')
            if fail=='timeout':raise TimeoutError()
            return b'fake'
        bad(lambda:f.identity('RX',call,lambda _:need(fail not in ('mac','chip','flash'),'BAD_ID'),lambda:need(fail!='port','PORT_CHANGED')))
        good(calls==[1]);bad(lambda:f.before_receipt('RX'));bad(lambda:f.begin('TX'));bad(lambda:f.identity('RX',call,lambda _:None,lambda:None))
    f=r1['Flow']();f.begin('RX');f.identity('RX',lambda:b'ok',lambda _:None,lambda:None);f.consumed('RX');bad(lambda:f.begin('TX'));f.runtime_pass('RX');f.begin('TX');f.identity('TX',lambda:b'ok',lambda _:None,lambda:None);f.consumed('TX');f.runtime_pass('TX');good(f.state=={'RX':'PASS','TX':'PASS'})
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);namespace(root);good(True);(root/NS).mkdir();bad(lambda:namespace(root));(root/NS).rmdir();(root/'I3_ONE_USE').mkdir();bad(lambda:namespace(root))
        old=root/R1_NS;old.mkdir();(old/'RX.R1.receipt.json').touch();bad(lambda:r1_bind(root,root,lambda p:p,r1,{}));(old/'RX.R1.receipt.json').unlink()
        rel=dict(schema='TASK004_I2_DEPLOY_R1_RELEASE_V1',owner_go=r1['token'](R1_BLOB),proposal_sha256=r1['BASE_PROPOSAL'],sa_review=r1['SA'],roles=ROLE_PINS,order=['RX','TX'],rx_single_slot_risk_accepted=True,usb_only=True,max_write_launches_per_role=1,i3='HELD',r1_proposal_sha256=R1_DIGEST,r1_wrapper_blob=R1_BLOB,predecessor={})
        (old/'R1.release.json').write_bytes(canonical(rel));(old/'R1.STOP.json').write_bytes(canonical(dict(status='CONSUMED_STOP',stage='RX_USB_ENUMERATION')))
        term=dict(schema='TASK004_I2_DEPLOY_R1_HANDOFF_V1',head=RX,owner_go=rel['owner_go'],proposal_sha256=r1['BASE_PROPOSAL'],admission_sha256=r1['PROPOSAL']['admission'],sa=r1['SA'],r1_proposal_sha256=R1_DIGEST,r1_wrapper_blob=R1_BLOB,predecessor={},status='STOP',outer_exit=1,ledger_status='CONSUMED_STOP',release_issued=True,historical_preservation='MATCH',i3='HELD',target_builds=0,collection_reruns=0,write_launches=0,roles={'RX':dict(status='STOP',write_launches=0)},stop_stage='RX_USB_ENUMERATION',failure=dict(predicate='R1_USB_ENUMERATION_TIMEOUT'))
        d=root/R1_OUT;d.mkdir()
        def archive(v):
            b=canonical(v);m=canonical({'terminal.json':dict(bytes=len(b),sha256=sha(b))});(d/'terminal.json').write_bytes(b);(d/'handoff_sha256.json').write_bytes(m)
            with zipfile.ZipFile(root/(R1_OUT+'.zip'),'w') as z:z.writestr(R1_OUT+'/terminal.json',b);z.writestr(R1_OUT+'/handoff_sha256.json',m)
        archive(term);prev=r1_bind(root,root,lambda p:p,r1,{});good(prev['write_launches']==0 and prev['stage']=='RX_USB_ENUMERATION')
        archive(dict(term,write_launches=1));bad(lambda:r1_bind(root,root,lambda p:p,r1,{}));archive(term)
        (d/'terminal.json').write_bytes(b'changed');bad(lambda:r1_bind(root,root,lambda p:p,r1,{}));archive(term)
        (old/'RX.R1.consumed.json').touch();bad(lambda:r1_bind(root,root,lambda p:p,r1,{}))
    good(token('a'*64,'b'*40)!=r1['token'](R1_BLOB));return n

def main():
    a=argparse.ArgumentParser();a.add_argument('--management',required=True);a.add_argument('--wrapper-blob',required=True);a.add_argument('--base',default=r'D:\Vibecode\biobutterfly');a.add_argument('--owner-go',default='');a.add_argument('--sa-review',default='');q=a.parse_args()
    need(all(re.fullmatch(r'[0-9a-f]{40}',x) for x in (q.management,q.wrapper_blob)),'R2_GIT_PIN')
    base=Path(q.base).resolve();repo=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_'+RX[:7])
    def git(*args):return subprocess.run(['git','-C',str(repo),*args],capture_output=True,check=True,timeout=120).stdout
    need(blob(git('show',q.management+':'+PATH))==q.wrapper_blob,'R2_WRAPPER_PIN')
    def load(pin):
        b=git('cat-file','blob',pin);need(blob(b)==pin,'R2_DEPENDENCY_PIN');return b
    r1=dict(__name__='r1_retained');exec(compile(load(R1_BLOB),'<retained_r1>','exec'),r1);need(r1['DIGEST']==R1_DIGEST,'R2_R1_PROPOSAL_PIN')
    original=load(BASE_BLOB);load(OFFLINE_BLOB);derived=patch(r1,original.decode('utf-8'));compiled=compile(derived,'<task004_i2_deploy_once>','exec')
    need(git('rev-parse','HEAD').decode().strip()==RX and git('rev-parse','HEAD^{tree}').decode().strip()=='77698d6b11e55c59022a87cd550c4882724accac','R2_RX_SOURCE')
    for line in git('ls-tree','-r',RX,'--',E+'test').decode().splitlines():
        meta,n=line.split('\t',1);_,kind,pin=meta.split();f=repo/n;need(kind=='blob' and f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(repo) and blob(f.read_bytes())==pin,'R2_HOST_BYTES')
    os.environ.pop('GIT_LFS_PATH',None);os.environ['GIT_OPTIONAL_LOCKS']='0'
    sys.dont_write_bytecode=True;sys.path.insert(0,str(repo/E/'test/obs_cr'));import obs3_production as prod
    root=prod.alias_free(prod.common(repo)/'task004_private');namespace(root)
    def combined(b,r,alias,roles):
        need(roles==ROLE_PINS,'R2_ROLE_PINS');first=r1['old_bind'](b,r,alias,roles);second=r1_bind(b,r,alias,r1,first);return dict(original=first,r1=second)
    previous=combined(base,root,prod.alias_free,ROLE_PINS);p=proposal(r1,previous);digest=sha(canonical(p));expected=token(digest,q.wrapper_blob)
    receipt=dict(schema='R2_PREPARATION_ONLY',proposal=p,proposal_sha256=digest,wrapper_blob=q.wrapper_blob,management=q.management,proposed_owner_go=expected,focused_tests=tests(r1),status='R1_ZERO_WRITE_STOP_VERIFIED_R2_OWNER_GO_HELD')
    if not q.owner_go:
        with (base/PREP).open('x',encoding='utf-8') as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write('\n')
        print('R2_PREPARATION_ONLY=PASS');print('R1_STOP_STAGE='+previous['r1']['stage']);print('R1_STOP_PREDICATE='+previous['r1']['predicate']);print('PROPOSED_OWNER_GO='+expected);print('HANDOFF='+str(base/PREP));print('ZERO_HARDWARE=1 ZERO_FLASH=1 ZERO_BUILD=1');return 0
    need(q.owner_go==expected,'EXACT_R2_OWNER_GO_REQUIRED');need(read(prod.alias_free(base/PREP))==receipt,'R2_PREPARATION_BINDING')
    need(re.fullmatch(r'https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-[0-9]+',q.sa_review) and q.sa_review not in (r1['SA'],r1['OLD_SA'],'https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7438496986'),'R2_SEPARATE_SA_REVIEW_REQUIRED')
    def bound(b,r,alias,roles):
        current=combined(b,r,alias,roles);need(current==previous,'R2_PREDECESSOR_MUTATION');return current
    ns=dict(__name__='r2_pinned_deployment',R1_DIGEST=digest,R1_BLOB=q.wrapper_blob,R1Flow=r1['Flow'],r1_old_bind=bound,r1_namespace=namespace,r1_entry=direct_entry,r1_test=lambda:tests(r1))
    exec(compiled,ns);ns['OWNER']=expected;ns['SA']=q.sa_review
    sys.argv=[sys.argv[0],'--base',q.base,'--owner-go',q.owner_go];return ns['main']()
if __name__=='__main__':raise SystemExit(main())
