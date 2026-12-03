"""Offline build admission; no hardware APIs. Importable by PlatformIO pre-script."""
import hashlib, json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
LOCAL=ROOT/'evidence/local/I1_R1'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args):
    p=subprocess.run(['git','-C',str(REPO),*args],capture_output=True,text=True,check=True)
    return p.stdout.strip()
def check_admission():
    m=json.loads((ROOT/'evidence/r1/admission.json').read_text())
    if m['status']!='I0_R1_HOST_PASS_I1_LOCAL_BUILD_CONDITIONAL': raise RuntimeError('I0 not admitted')
    if git('status','--porcelain','--untracked-files=all'): raise RuntimeError('dirty checkout')
    for p,h in m['sha256'].items():
        if sha(ROOT/p)!=h: raise RuntimeError('source/evidence identity mismatch: '+p)
    for p,h in m['frozen_git_blobs'].items():
        b=(ROOT/p).read_bytes()
        if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=h: raise RuntimeError('frozen source mismatch: '+p)
    for p in ('include/local_config.h','include/fc_app_key.h','evidence/local/I1_R1/receipt.json'):
        if subprocess.run(['git','-C',str(ROOT),'check-ignore','-q',p]).returncode: raise RuntimeError('private path not ignored: '+p)
    return git('rev-parse','HEAD'),sha(ROOT/'evidence/r1/admission.json')
def admit_role(role):
    head,manifest=check_admission()
    r=json.loads((LOCAL/'receipt.json').read_text())
    if r['head']!=head or r['admission_sha256']!=manifest or r['status']!='BUILD_IN_PROGRESS' or r['next_role']!=role: raise RuntimeError('I1 receipt mismatch')
    if set(r['private_hashes'])!={'include/local_config.h','include/fc_app_key.h'}: raise RuntimeError('private identity fields missing')
    for p,h in r['private_hashes'].items():
        if sha(ROOT/p)!=h: raise RuntimeError('private config changed')
    # Exclusive marker: no second build invocation of either role, even after failure.
    with (LOCAL/(role+'.consumed')).open('x') as f: f.write(head+'\n')
    return head
