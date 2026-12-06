"""Fixed MEM1 successor binding. Read-only predecessor; no release issuance."""
import hashlib
from pathlib import Path

NAMESPACE='OBS3_MEM1_ONE_USE'
RELEASE='OBS3_MEM1_EXTERNAL_RELEASE.json'
RECEIPT='OBS3_MEM1_RECEIPT.json'
ADMISSION_DIR='OBS3_MEM1_ADMISSION'
OLD_HEAD='f0baaaa9aea85fbafc191b99147a27ecb3e45937'
OLD_TREE='e2aaae7d36ca45029bce7c90073acae591970d0d'
OLD_ADMISSION='75f01cb79804b9d002f34c578814fb3b6a0c839378d156a561b149c6a8f6534e'
OLD_GATE='3b491fe2398f1363f89928aac355c1b94155f20d6f174e5eee93a88c1551d156'
OLD_LOG='be0794241029edd6c7a9cb3787b57953c41b4f17c7d0d68dacd7f34e5e1ddaab'
OLD_MAP='26a483413bd441d4614f35b542ea33f1718afb123daa85acd35015b41617974a'
SCOPE='OBS3_OFFLINE_DUAL_BUILD_ONLY'
E='experiments/flight_virtual_bench/'

def collect_predecessor(root, *, read_json, sha, digest, git, common, alias_free, need, hexid):
    root=alias_free(root);p=alias_free(root/'OBS3_ONE_USE')
    need(p.is_dir() and p.parent==root,'MEM1 predecessor canonical ledger')
    def path(base,name):
        f=alias_free(base/name);need(f.is_file(),'MEM1 predecessor missing '+name);return f
    def read(base,name):return read_json(path(base,name))
    approval=read(root,'OBS3_EXTERNAL_RELEASE.json');receipt=read(root,'OBS3_RECEIPT.json')
    expected=dict(schema='OBS3_EXTERNAL_RELEASE_V1',scope=SCOPE,head=OLD_HEAD,tree=OLD_TREE,admission_sha256=OLD_ADMISSION,sa_disposition='D01_D11_B1_B2_B3_ACCEPTED',owner_go='OBS3_BUILD_GO '+OLD_HEAD+' '+OLD_ADMISSION,sa_review_url='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7433631475')
    need(approval==expected,'MEM1 predecessor release identity')
    prior=receipt.get('prior_receipt_sha256');need(hexid(prior,64),'MEM1 predecessor prior receipt identity')
    expected=dict(schema='OBS3_ONE_USE_V1',status='NEW',scope=SCOPE,head=OLD_HEAD,tree=OLD_TREE,admission_sha256=OLD_ADMISSION,release_sha256=digest(approval),roles=['fcl_tx','fcl_rx'],prior_receipt_sha256=prior)
    need(receipt==expected and read(p,'receipt.json')==receipt,'MEM1 predecessor receipt identity')
    need(read(p,'STOP.json')=={'status':'CONSUMED_STOP'} and read(p,'fcl_tx.exit')=={'exit':1},'MEM1 predecessor terminal identity')
    need(read(p,'fcl_tx.integrity_before_build')=={'admission_sha256':OLD_ADMISSION},'MEM1 predecessor build integrity')
    need(not any(x.name.startswith('fcl_rx.') or x.name in ('PASS.json','fcl_tx.collection','fcl_tx.integrity_after_build','fcl_tx.integrity_after_collection') for x in p.iterdir()),'MEM1 predecessor role boundary')
    lease=read(p,'fcl_tx.lease');need(set(lease)=={'role','head','lease'} and lease['role']=='fcl_tx' and lease['head']==OLD_HEAD and hexid(lease['lease'],64) and read(p,'fcl_tx.consumed')==lease,'MEM1 predecessor lease identity')
    ctx=read(p,'context.json');need(set(ctx)=={'repo','head','prior','original','core','gatefile'} and ctx['head']==OLD_HEAD,'MEM1 predecessor context')
    repo=alias_free(Path(ctx['repo']));need(common(repo)/'task004_private'==root and git(repo,'rev-parse','HEAD')==OLD_HEAD and git(repo,'rev-parse','HEAD^{tree}')==OLD_TREE,'MEM1 predecessor source identity')
    gate=alias_free(Path(ctx['gatefile']));need(gate.is_file() and sha(gate)==OLD_GATE,'MEM1 predecessor gate identity')
    log=path(p,'fcl_tx.build.log');m=path(repo/E/'.pio/build/fcl_tx','firmware.map')
    need(log.stat().st_size==1396819 and sha(log)==OLD_LOG and m.stat().st_size==10134835 and sha(m)==OLD_MAP,'MEM1 predecessor retained failed evidence identity')
    pins={n:sha(path(root,n)) for n in ('OBS3_EXTERNAL_RELEASE.json','OBS3_RECEIPT.json')}
    pins.update({'OBS3_ONE_USE/'+n:sha(path(p,n)) for n in ('receipt.json','STOP.json','context.json','fcl_tx.exit','fcl_tx.integrity_before_build','fcl_tx.lease','fcl_tx.consumed','fcl_tx.build.log')})
    return dict(head=OLD_HEAD,tree=OLD_TREE,admission_sha256=OLD_ADMISSION,status='CONSUMED_STOP',prior_receipt_sha256=prior,gatefile_sha256=OLD_GATE,failed_map_sha256=OLD_MAP,files=pins,tx_lease_sha256=hashlib.sha256(lease['lease'].encode('ascii')).hexdigest())

def reject_old_lease(snapshot,lease,need):
    need(hashlib.sha256(lease.encode('ascii')).hexdigest()!=snapshot['predecessor']['tx_lease_sha256'],'MEM1 predecessor lease reuse')
