"""OBS3 source-bound HELD admission model. No process/target/device launcher.
Only exact FakeProcesses can be invoked; CLI is unconditionally held.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROLES=('fcl_tx','fcl_rx')
GATES=tuple(f'D{i:02}' for i in range(1,12))
PRIVATE=('include/local_config.h','include/fc_app_key.h')

def need(ok,msg):
    if not ok:raise ValueError(msg)

def hexid(v,n):return type(v) is str and bool(re.fullmatch('[0-9a-f]{%d}'%n,v))
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def check(manifest, receipt, source, prior, ledger):
    """Pure check, source and prior private identities supplied by offline collector.
    A successful fake check is NOT Owner approval or a production receipt.
    """
    need(type(manifest) is dict and manifest.get('schema')=='OBS3_TEST_ADMISSION_V1','fixture schema')
    need(manifest.get('status')=='HELD_FAKE_ONLY','not held')
    need(set(manifest['gates'])==set(GATES) and all(x=='PASS' for x in manifest['gates'].values()),'D01-D11 incomplete')
    need(hexid(manifest['head'],40) and hexid(manifest['tree'],40),'source identity')
    need(source['head']==manifest['head'] and source['tree']==manifest['tree'] and source['clean'] is True,'source changed')
    need(type(manifest['blobs']) is dict and manifest['blobs'] and manifest['blobs']==source['blobs'] and all(hexid(v,40) for v in manifest['blobs'].values()),'blob closure')
    need(set(source['private'])==set(PRIVATE) and source['private']==prior['private'] and all(hexid(v,64) for v in source['private'].values()),'private identity')
    need(hexid(prior['receipt_sha256'],64) and prior['consumed'] is True,'prior identity')
    need(receipt=={'schema':'OBS3_FAKE_RECEIPT_V1','head':manifest['head'],'tree':manifest['tree'],'admission_sha256':digest(manifest),'prior_receipt_sha256':prior['receipt_sha256'],'roles':list(ROLES),'authorization':'FAKE_ONLY','status':'NEW'},'receipt mismatch')
    need(type(ledger) is dict and not ledger,'already consumed')
    return True

class FakeProcesses:
    def __init__(self,exits):self.exits=list(exits);self.calls=[]
    def run(self,role):
        need(self.exits and role in ROLES,'fake process')
        self.calls.append(role);return self.exits.pop(0)

def qualify_fake(manifest,receipt,source,prior,ledger,process):
    need(type(process) is FakeProcesses,'real process prohibited')
    check(manifest,receipt,source,prior,ledger)
    ledger.update(status='CONSUMED_IN_PROGRESS',head=manifest['head'],roles={})
    for role in ROLES:
        ledger['roles'][role]={'status':'CONSUMED'}
        rc=process.run(role);ledger['roles'][role].update(exit=rc)
        if rc!=0:
            ledger['status']='CONSUMED_STOP';return False
    ledger['status']='CONSUMED_FAKE_PASS';return True

def main():
    print('OBS3_BUILD_HELD: no real process launcher, no authorized receipt, no target build')
    return 2
if __name__=='__main__':sys.exit(main())
