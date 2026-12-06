"""R2 source-bound, Owner-gated offline build admission. No device APIs."""
import json
from i1_guard import ROOT, REPO, sha, git
import hashlib, subprocess
from pathlib import Path
LOCAL=ROOT/'evidence/local/I1_R2'
PARENT='04558e92f84db163ceee30b16bd33db06eab5b00'
STATUS='SOURCE_GO_OWNER_BUILD_GO_PENDING'
def require(ok,why):
    if not ok: raise RuntimeError(why)
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def approval(head): return 'I1_R2_BUILD_GO '+head
def check_admission():
    p=ROOT/'evidence/r2/admission.json';m=json.loads(p.read_text())
    require(m['status']==STATUS and m['parent']==PARENT,'R2 source not admitted')
    require(not git('status','--porcelain','--untracked-files=all'),'dirty checkout')
    for name,h in m['git_blobs'].items(): require(blob(ROOT/name)==h,'R2 identity mismatch: '+name)
    for name in ('include/local_config.h','include/fc_app_key.h','evidence/local/I1_R2/receipt.json'):
        require(subprocess.run(['git','-C',str(ROOT),'check-ignore','-q',name]).returncode==0,'private path not ignored')
    return git('rev-parse','HEAD'),sha(p)
def ledger_dir(): return Path(git('rev-parse','--path-format=absolute','--git-common-dir'))/'task004_private'
def admit_role(role):
    head,manifest=check_admission();r=json.loads((LOCAL/'receipt.json').read_text());l=json.loads((ledger_dir()/'I1_R2_ONE_USE.json').read_text())
    require(role in ('fcl_tx','fcl_rx') and r['head']==head and r['admission_sha256']==manifest and r['status']=='BUILD_IN_PROGRESS' and r['next_role']==role,'R2 receipt/role mismatch')
    require(r['owner_approval']==approval(head) and l=={'head':head,'owner_approval':approval(head),'scope':'I1_R2 offline build only'},'new Owner authorization/ledger missing')
    require(set(r['private_hashes'])=={'include/local_config.h','include/fc_app_key.h'},'private receipt fields')
    for p,h in r['private_hashes'].items(): require(sha(ROOT/p)==h,'private bytes changed')
    sdk=r['sdk_symbol_preflight'];require(set(sdk)=={'tx','rx'},'SDK preflight missing')
    for v in sdk.values():require(v['defined_external_c_symbol'] is True and sha(Path(v['header']))==v['header_sha256'] and sha(Path(v['archive']))==v['archive_sha256'],'SDK preflight identity mismatch')
    require(role!='fcl_rx' or ((LOCAL/'fcl_tx.consumed').is_file() and r.get('tx_collection_pass') is True),'TX not collected')
    with (LOCAL/(role+'.consumed')).open('x') as f:f.write(head+'\n')
    return head
