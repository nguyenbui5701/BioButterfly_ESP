"""FCF-specific local build lease; the old OBS3 build hook remains unchanged."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def need(ok,reason):
    if not ok:raise RuntimeError(reason)


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(repo,*args):return subprocess.check_output(['git','-C',str(repo),*args],timeout=30).decode().strip()


def hook(project,role):
    repo=Path(project).resolve().parents[1]
    head=os.environ.get('FCF_V1_BUILD_HEAD','')
    lease=Path(os.environ.get('FCF_V1_BUILD_RECEIPT',''))
    need(role in ('fcl_tx','fcl_rx') and lease.is_file() and not lease.is_symlink(),'FCF local build lease required')
    r=json.loads(lease.read_bytes())
    need(r['schema']=='FCF_V1_LOCAL_BUILD' and r['state']=='ACTIVE' and r['role']==role and r['head']==head and r['repo']==str(repo),'FCF lease binding')
    need(len(head)==40 and git(repo,'rev-parse','HEAD')==head and not git(repo,'status','--porcelain','--untracked-files=all'),'FCF source identity')
    need(sha(lease.parent/'host.log')==r['host_log_sha256'],'FCF host test evidence')
    for name,pin in r['private_hashes'].items():
        f=Path(project)/name
        need(f.is_file() and not f.is_symlink() and sha(f)==pin,'FCF private input identity')
    return head
