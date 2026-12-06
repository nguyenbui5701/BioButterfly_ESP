"""Read-only, fixed TX lineage for the RX1 successor. No build or collection."""
import hashlib
import json
import os
import re
import zipfile
from pathlib import Path

TX_HEAD='ae3fca660d1dcb165e7fa25c85c16bc69102da9f'
TX_TREE='153e5ec42cc22671f3e5f0acd1ff3d80200168c9'
TX_ADMISSION='907626948c908dbd0c16c7db3917a1c4d36c4759b0ea0bfff7bb1f5d10fcf4ef'
TX_GATE='56abf956a0639dda64ac075a78e0356ed067c9ac1e5ab31966544f2fefd84bb5'
TX_ZIP='bb52b1e30e1913b5c2080df5c63332a4c68aac0e8502bdfa458e3cd180cd2b27'
TX_TERMINAL='099795fb057182c867b188bad16971e2b1dc24c8034c1b1d18f68860d0fa5917'
TX_DIAG='d79666c2e337446a6382c47fd0728e6940ac82a7c01a292d95ca49a34465e338'
TX_BUILD_LOG='84416a6fd0ee17a2a19e35d728fd53cc806a0ac9496a2db5eb058ddbd4ba091a'
TX_FAILED_PKG='1217cc56929dd3eef81ff3e50fed0d055d4d325926c3b32d4278fb19f71197a3'
TX_SA='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7435399839'
TX_ACCEPTANCE='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7436142523'
NAMESPACE='OBS3_MEM1_RX1_ONE_USE'
RELEASE='OBS3_MEM1_RX1_EXTERNAL_RELEASE.json'
RECEIPT='OBS3_MEM1_RX1_RECEIPT.json'
ADMISSION_DIR='OBS3_MEM1_RX1_ADMISSION'
SCOPE='OBS3_OFFLINE_RX1_BUILD_ONLY'
OWNER_PREFIX='OBS3_MEM1_RX1_BUILD_GO '
RX_ROLE='fcl_rx'
E='experiments/flight_virtual_bench/'
PINS={
 'boot_app0.bin':(8192,'f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0'),
 'bootloader.bin':(17536,'3d234a7471f67b013686dabd4dee7c1fa915c9928463616a94bc9297acf1abf8'),
 'firmware.bin':(766768,'244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f'),
 'firmware.elf':(11596512,'4b7ac7509b229b18ce6dff49d970cd85b1c83d8667250405fcfcf53c511b955a'),
 'firmware.map':(10136049,'0d349e16e3b26cca79ad1fac3c4ef0b33d0e6982bd77e76d010b3359504d62bd'),
 'partitions.bin':(3072,'148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1'),
}
LOGS=('packages','app_image','boot_image','partition','nm','nm_demangled','size')
MEMORY=dict(capacity_bytes=124580,span_bytes=106124,margin_bytes=18456,trace_bytes=33376,trace_in_bss=True,map_sha256=PINS['firmware.map'][1],elf_sha256=PINS['firmware.elf'][1])
def need(ok,msg):
    if not ok:raise ValueError(msg)
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def artifact_pins():return {n:dict(bytes=v[0],sha256=v[1]) for n,v in PINS.items()}
def require_rx(role):need(role==RX_ROLE,'RX1 only; TX dispatch denied')
def normalize_process():
    removed='GIT_LFS_PATH' in os.environ
    os.environ.pop('GIT_LFS_PATH',None)
    os.environ['GIT_OPTIONAL_LOCKS']='0'
    return removed
def utf8_argv(args,python,lease,timeout):
    args=list(args)
    if lease is None and timeout==60 and Path(args[0]).resolve()==Path(python).resolve():
        args[1:1]=['-X','utf8']
    return args
def reject_legacy_lease(snapshot,lease):
    token=hash_bytes(lease.encode('ascii'))
    need(token not in (snapshot['predecessor']['tx_lease_sha256'],snapshot['tx_lineage']['tx_lease_sha256']),'RX1 legacy lease denied')
def validate_report(v):
    need(v['schema']=='OBS3_MEM1_RETAINED_TX_COLLECTION_V1' and v['head']==TX_HEAD and v['tree']==TX_TREE and v['admission_sha256']==TX_ADMISSION and v['gatefile_sha256']==TX_GATE,'RX1 retained TX identity')
    need(v['status']=='RETAINED_TX_COLLECTION_PASS_RX_HELD' and v['outer_exit']==0 and v['target_builds']==v['hardware_operations']==0 and v['old_ledgers_preserved'] is True,'RX1 retained TX terminal')
    need(all(v[k] is False for k in ('release_issued','receipt_issued','lease_issued')),'RX1 retained TX authorization')
    need(v['integrity_before_collection']==v['integrity_after_collection']==TX_ADMISSION and v['memory_prior_diagnostic']==MEMORY,'RX1 retained TX integrity/memory')
    c=v['collection'];need(c['ok'] is True and c['artifact_review']=='I2_F01_F02_HELD' and c['artifacts']==artifact_pins(),'RX1 retained TX artifacts')
    need(set(c['logs'])==set(LOGS) and set(v['logs'])=={'fcl_tx.'+n+'.log' for n in LOGS},'RX1 retained TX log inventory')
    for n in LOGS:
        x=v['logs']['fcl_tx.'+n+'.log'];y=c['logs'][n]
        need(x['exit']==y['exit']==0 and x['sha256']==y['sha256'] and type(x['bytes']) is int and x['bytes']>0 and x['unicode_error'] is False and x['acquisition_denied'] is False,'RX1 retained TX collection status')
        need(isinstance(x['sha256'],str) and len(x['sha256'])==64 and all(k in '0123456789abcdef' for k in x['sha256']),'RX1 retained TX log hash')
    need(v['logs']['fcl_tx.packages.log']['guard'] is True,'RX1 retained TX guard')
    return c
def read_report(archive,alias_free):
    p=alias_free(archive);need(p.is_file() and p.stat().st_size==1923 and hash_bytes(p.read_bytes())==TX_ZIP,'RX1 retained TX ZIP identity')
    with zipfile.ZipFile(p) as z:
        names=z.namelist();prefix='OBS3_MEM1_TX_COLLECTION_R1_ae3fca6/'
        need(set(names)=={prefix+'terminal.json',prefix+'handoff_sha256.json'} and len(names)==2 and z.testzip() is None,'RX1 retained TX ZIP inventory')
        b=z.read(prefix+'terminal.json');m=json.loads(z.read(prefix+'handoff_sha256.json'))
    need(len(b)==4944 and hash_bytes(b)==TX_TERMINAL and m=={'terminal.json':dict(bytes=len(b),sha256=TX_TERMINAL)},'RX1 retained TX terminal hash')
    v=json.loads(b);validate_report(v);return v
def file_identity(p,api):
    p=api.alias_free(p);need(p.is_file(),'RX1 retained file missing')
    return dict(bytes=p.stat().st_size,sha256=api.sha(p))
def inventory(folder,api):
    folder=api.alias_free(folder);need(folder.is_dir(),'RX1 consumed ledger missing')
    result={}
    for p in sorted(folder.rglob('*')):
        api.alias_free(p)
        if p.is_file():result[p.relative_to(folder).as_posix()]=file_identity(p,api)
    return result
def verify_artifacts(repo,core,role,pins,api):
    need(set(pins)==set(PINS),'RX1 artifact inventory')
    folder=repo/E/'.pio/build'/role
    paths={n:folder/n for n in PINS}
    paths['boot_app0.bin']=core/'packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin'
    need({n:file_identity(p,api) for n,p in paths.items()}==pins,'RX1 artifact mutation')
def compile_equivalence(old,current):
    # All frozen firmware inputs, experiment include/src, PIO config and build
    # metadata script are byte-identical. Host admission modules may change;
    # the unchanged build_meta.py derives FC_BUILD_SHA from the role prehook.
    def select(s):
        return {k:v for k,v in s['source'].items() if k.startswith((E+'src/',E+'include/','experiments/gamepad_input/','experiments/flight_command_safety/')) or k in (E+'platformio.ini',E+'test/build_meta.py')}
    a,b=select(old),select(current);need(a and a==b and old['frozen']==current['frozen'],'RX1 firmware compile-input mismatch')
    return a
def collect_tx(ctx,inputs,gates,offline,predecessor,api):
    root=api.alias_free(ctx.root);ld=api.alias_free(root/'OBS3_MEM1_ONE_USE')
    old=root/'OBS3_ONE_USE';need(ld.is_dir() and old.is_dir(),'RX1 consumed ledgers missing')
    def read(p):return api.read_json(api.alias_free(p))
    need(read(old/'STOP.json')==read(ld/'STOP.json')=={'status':'CONSUMED_STOP'} and not (ld/'PASS.json').exists(),'RX1 consumed STOP identity')
    need(not any(p.name.startswith('fcl_rx.') or p.name in ('fcl_tx.collection','fcl_tx.integrity_after_collection') for p in ld.iterdir()),'RX1 predecessor role boundary')
    settings=read(ld/'context.json');need(set(settings)=={'repo','head','prior','original','core','gatefile'} and settings['head']==TX_HEAD,'RX1 TX context')
    tx=api.alias_free(Path(settings['repo']))
    need(tx!=ctx.repo and api.common(tx)==api.common(ctx.repo) and Path(settings['prior']).resolve()==ctx.prior and Path(settings['original']).resolve()==ctx.original and Path(settings['core']).resolve()==ctx.core,'RX1 TX context identity')
    need(api.git(tx,'rev-parse','HEAD')==TX_HEAD and api.git(tx,'rev-parse','HEAD^{tree}')==TX_TREE,'RX1 TX source')
    gate=api.alias_free(Path(settings['gatefile']));need(gate==root/'OBS3_MEM1_ADMISSION/OBS3_GATE_EVIDENCE.json' and api.sha(gate)==TX_GATE,'RX1 TX gate identity')
    old_source=api.collect_source(tx,TX_HEAD);old_gates=api.collect_gates(tx,TX_HEAD,gate)
    need(gates['gates']==old_gates['gates'],'RX1 gate mapping changed')
    old_private=api.collect_private(tx,ctx.prior,ctx.original,ctx.core)
    need(old_private==inputs['private'],'RX1 private/prior parity')
    old_snapshot=dict(source=old_source,sdk=inputs['sdk'],private=old_private,gates=old_gates,offline=offline,predecessor=predecessor)
    need(api.digest(old_snapshot)==TX_ADMISSION,'RX1 original admission mismatch')
    pins=compile_equivalence(old_source,inputs['source'])
    approval=read(root/'OBS3_MEM1_EXTERNAL_RELEASE.json');receipt=read(root/'OBS3_MEM1_RECEIPT.json')
    expected=dict(schema='OBS3_EXTERNAL_RELEASE_V1',scope='OBS3_OFFLINE_DUAL_BUILD_ONLY',head=TX_HEAD,tree=TX_TREE,admission_sha256=TX_ADMISSION,sa_disposition='D01_D11_B1_B2_B3_ACCEPTED',owner_go='OBS3_BUILD_GO '+TX_HEAD+' '+TX_ADMISSION,sa_review_url=TX_SA)
    need(approval==expected,'RX1 original release identity')
    expected=dict(schema='OBS3_ONE_USE_V1',status='NEW',scope='OBS3_OFFLINE_DUAL_BUILD_ONLY',head=TX_HEAD,tree=TX_TREE,admission_sha256=TX_ADMISSION,release_sha256=api.digest(approval),roles=['fcl_tx','fcl_rx'],prior_receipt_sha256=old_private['prior_receipt_sha256'])
    need(receipt==expected==read(ld/'receipt.json'),'RX1 original receipt identity')
    need(read(ld/'fcl_tx.exit')=={'exit':0},'RX1 TX exit identity')
    for n in ('before_build','after_build'):need(read(ld/('fcl_tx.integrity_'+n))=={'admission_sha256':TX_ADMISSION},'RX1 TX build integrity')
    lease=read(ld/'fcl_tx.lease');need(set(lease)=={'role','head','lease'} and lease['role']=='fcl_tx' and lease['head']==TX_HEAD and api.hexid(lease['lease'],64) and read(ld/'fcl_tx.consumed')==lease,'RX1 TX lease identity')
    need(file_identity(ld/'fcl_tx.build.log',api)==dict(bytes=1423404,sha256=TX_BUILD_LOG) and file_identity(ld/'fcl_tx.packages.log',api)==dict(bytes=3044,sha256=TX_FAILED_PKG),'RX1 original TX logs')
    report=read_report(tx.parent/'OBS3_MEM1_TX_COLLECTION_R1_ae3fca6.zip',api.alias_free)
    diag=api.alias_free(tx.parent/'OBS3_MEM1_COLLECTION_DIAG_ae3fca6.json')
    need(file_identity(diag,api)==dict(bytes=4022,sha256=TX_DIAG),'RX1 original memory diagnostic hash')
    d=read(diag);m=d['memory']
    need(d['head']==TX_HEAD and d['tree']==TX_TREE and d['admission_sha256']==TX_ADMISSION and d['status']=='READONLY_DIAG_COMPLETE_RELEASE_HELD' and d['nm_readonly_exit']==0 and m['budget_status']=='PASS' and all(m[k]==MEMORY[k] for k in ('capacity_bytes','span_bytes','margin_bytes','trace_bytes','trace_in_bss')),'RX1 actual TX memory diagnosis')
    need(all(d['artifacts'][n]==dict(present=True,**v) for n,v in artifact_pins().items()),'RX1 memory artifact identity')
    verify_artifacts(tx,ctx.core,'fcl_tx',artifact_pins(),api)
    recovery=api.alias_free(root/'OBS3_MEM1_TX_COLLECTION_RECOVERY_R1')
    for n in LOGS:
        name='fcl_tx.'+n+'.log';v=report['logs'][name]
        need(file_identity(recovery/name,api)==dict(bytes=v['bytes'],sha256=v['sha256']),'RX1 retained TX collection log mutation')
    # Entire historical ledgers and external authorization files are included
    # in the private admission digest. Never export this snapshot.
    ledgers={n:inventory(root/n,api) for n in ('OBS3_ONE_USE','OBS3_MEM1_ONE_USE')}
    auth={n:file_identity(root/n,api) for n in ('OBS3_EXTERNAL_RELEASE.json','OBS3_RECEIPT.json','OBS3_MEM1_EXTERNAL_RELEASE.json','OBS3_MEM1_RECEIPT.json')}
    return dict(head=TX_HEAD,tree=TX_TREE,admission_sha256=TX_ADMISSION,gatefile_sha256=TX_GATE,zip_sha256=TX_ZIP,terminal_sha256=TX_TERMINAL,diagnostic_sha256=TX_DIAG,sa_acceptance=TX_ACCEPTANCE,artifacts=artifact_pins(),collection=report['collection'],collection_logs=report['logs'],memory=MEMORY,compile_inputs=pins,tx_lease_sha256=hash_bytes(lease['lease'].encode('ascii')),ledgers=ledgers,authorizations=auth,tx_repo=str(tx))

def map_memory(raw):
    # Same GNU ld region/span convention as accepted M01. Include alignment
    # gaps, not nominal chip SRAM or just the sum of .data and .bss.
    lines = raw.decode("utf-8", errors="replace").splitlines()
    ms = next((i for i,x in enumerate(lines) if x.strip()=="Memory Configuration"), -1)
    ls = next((i for i,x in enumerate(lines) if x.strip()=="Linker script and memory map"), -1)
    need(0 <= ms < ls, "map structure")
    matches = []
    for line in lines[ms:ls]:
        m = re.match(r"^\s*dram0_0_seg\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)(?:\s+\S+)?\s*$", line)
        if m:
            matches.append((int(m[1],16), int(m[2],16)))
    need(len(matches)==1 and matches[0][1]>0, "DRAM region")
    origin, length = matches[0]
    end = origin + length
    sections = []
    for i in range(ls+1,len(lines)):
        m = re.match(r"^(\.[^\s]+)(?:\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\b.*)?\s*$", lines[i])
        if not m:
            continue
        name, addr, size = m.groups()
        if addr is None and i+1 < len(lines):
            nxt = re.match(r"^\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\b", lines[i+1])
            if nxt:
                addr, size = nxt.groups()
        if addr is None:
            continue
        a,n = int(addr,16),int(size,16)
        if n and (origin<=a<end or name.startswith(".dram0")):
            sections.append(dict(section=name,address=a,bytes=n,end=a+n))
    need(any(s["section"]==".dram0.bss" for s in sections), "map DRAM BSS missing")
    need(all(s["address"]>=origin for s in sections), "DRAM section below origin")
    span = max(s["end"] for s in sections)-origin
    return dict(region="dram0_0_seg",origin=origin,capacity_bytes=length,
                span_bytes=span,margin_bytes=length-span,sections=sections)

def trace_symbol(raw):
    symbols=[]
    for line in raw.decode("utf-8",errors="replace").splitlines():
        m=re.match(r"^\s*([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+[bBdD]\s+(.+)$",line)
        if m and m[3].strip()=="(anonymous namespace)::trace":
            symbols.append((int(m[1],16),int(m[2],16)))
    need(len(symbols)==1 and symbols[0][1]>0,"linked Trace symbol")
    return symbols[0]

def memory_qualification(mapfile,elf,symbol_log,api):
    """Same accepted MEM1 actual map/linked Trace gate; RX build only later."""
    m=map_memory(api.alias_free(mapfile).read_bytes())
    addr,size=trace_symbol(api.alias_free(symbol_log).read_bytes())
    in_bss=any(s['section']=='.dram0.bss' and s['address']<=addr and addr+size<=s['end'] for s in m['sections'])
    need(m['margin_bytes']>=8192 and size<=33408 and in_bss,'RX1 actual static memory budget')
    return dict(**m,trace_address=addr,trace_bytes=size,trace_in_bss=in_bss,budget_status='PASS',map_sha256=api.sha(mapfile),elf_sha256=api.sha(elf),symbol_log_sha256=api.sha(symbol_log))
