#!/usr/bin/env python3
"""HELD until Owner explicitly approves exact R2 HEAD. Offline builds only."""
import argparse, importlib.util, json, os, re, subprocess, sys
from pathlib import Path
import run_i1 as legacy
from i1_r2_guard import ROOT,REPO,LOCAL,PARENT,sha,git,check_admission,ledger_dir,approval,require
from run_i1 import parse_array,write_json
legacy.LOCAL=LOCAL
run=legacy.run
owned=False
PRIVATE=('include/local_config.h','include/fc_app_key.h')
ROLES=[('tx','esp32','toolchain-xtensa-esp32','xtensa-esp32-elf',0x140000),('rx','esp32c3','toolchain-riscv32-esp','riscv32-esp-elf',0x200000)]
def readgit(p,*args): return subprocess.check_output(['git','-C',str(p),*args],text=True).strip()
def preflight(framework,packages):
    result={}
    for role,chip,tool,prefix,_ in ROLES:
        sdk=framework/'tools/sdk'/chip
        header=sdk/'include/mbedtls/mbedtls/include/mbedtls/constant_time.h'
        lib=sdk/'lib/libmbedcrypto.a';nm=packages/tool/'bin'/(prefix+'-nm'+('.exe' if os.name=='nt' else ''))
        require(all(p.is_file() for p in (header,lib,nm)),'missing exact SDK header/archive/nm: '+role)
        require(re.search(rb'int\s+mbedtls_ct_memcmp\s*\(\s*const void\s*\*\s*\w+\s*,\s*const void\s*\*\s*\w+\s*,\s*size_t\s+\w+\s*\)\s*;',header.read_bytes()) is not None,'unexpected SDK declaration: '+role)
        p=subprocess.run([str(nm),'-g','--defined-only',str(lib)],capture_output=True,text=True)
        require(p.returncode==0,'SDK nm failed: '+role)
        require(re.search(r'^\s*[0-9a-fA-F]+\s+T\s+mbedtls_ct_memcmp\s*$',p.stdout,re.M) is not None,'no external defined C symbol: '+role)
        result[role]={'chip':chip,'header':str(header),'archive':str(lib),'nm':str(nm),'header_sha256':sha(header),'archive_sha256':sha(lib),'defined_external_c_symbol':True}
    return result

def main():
    global owned
    p=argparse.ArgumentParser();p.add_argument('--private-source',type=Path,required=True);p.add_argument('--stopped-worktree',type=Path,required=True);p.add_argument('--expected-head',required=True);args=p.parse_args()
    source=args.private_source.resolve();stopped=args.stopped_worktree.resolve();head,manifest=check_admission()
    require(head==args.expected_head and len(head)==40,'wrong exact HEAD')
    require(len({source,stopped,REPO})==3,'distinct worktrees required')
    common=ledger_dir().parent;require(all(Path(readgit(p,'rev-parse','--path-format=absolute','--git-common-dir')).resolve()==common.resolve() for p in (source,stopped)),'worktrees not from same original repository')
    require(readgit(stopped,'rev-parse','HEAD')==PARENT,'wrong stopped HEAD')
    old=stopped/'experiments/flight_virtual_bench';oldlocal=old/'evidence/local/I1_R1';ledger=ledger_dir()
    oldreceipt=json.loads((oldlocal/'receipt.json').read_text());oldmanifest=json.loads((oldlocal/'manifest.json').read_text());oldledger=json.loads((ledger/'I1_R1_ONE_USE.json').read_text())
    require(oldreceipt['head']==oldmanifest['head']==oldledger['head']==PARENT and oldreceipt['status']==oldmanifest['status']=='CONSUMED_STOP' and oldmanifest['roles']=={} and oldmanifest['hardware_actions']==0,'R1 consumed STOP identity mismatch')
    require(oldreceipt['admission_sha256']==sha(old/'evidence/r1/admission.json')==sha(ROOT/'evidence/r1/admission.json'),'old admission mismatch')
    require((oldlocal/'fcl_tx.consumed').read_text().strip()==PARENT and not (oldlocal/'fcl_rx.consumed').exists(),'old role marker mismatch')
    log=oldlocal/'build_tx.log';require(b'undefined reference to' in log.read_bytes() and b'mbedtls_ct_memcmp' in log.read_bytes() and b'EXIT=1' in log.read_bytes(),'old linker diagnostic missing')
    partial=old/'.pio/build/fcl_tx/src/fc_crypto.cpp.o';require(partial.is_file(),'old partial object missing')
    orig=source/'experiments/gamepad_input/include/local_config.h';data=(old/PRIVATE[0]).read_bytes();keydata=(old/PRIVATE[1]).read_bytes()
    require(set(oldreceipt['private_hashes'])==set(PRIVATE) and all(sha(old/n)==h for n,h in oldreceipt['private_hashes'].items()) and data==orig.read_bytes(),'old receipt/private pair mismatch')
    tx,rx,pmk,lmk=[parse_array(data,k,n) for k,n in [('tx_mac',6),('rx_mac',6),('pmk',16),('lmk',16)]];k=parse_array(keydata,'fc_app_key',32)
    require(tx!=rx and all(any(x) for x in (tx,rx,pmk,lmk,k)) and all(k[i:i+16] not in (pmk,lmk) for i in (0,16)),'private pair/key invalid')
    protected=[oldlocal/'receipt.json',oldlocal/'manifest.json',oldlocal/'fcl_tx.consumed',ledger/'I1_R1_ONE_USE.json',log,partial,orig]+[old/n for n in PRIVATE]
    protected_ids={p:sha(p) for p in protected}
    require(not LOCAL.exists() and not (ROOT/'.pio').exists() and not (ledger/'I1_R2_ONE_USE.json').exists() and not any((ROOT/n).exists() for n in PRIVATE),'R2 namespace already used or private files exist')
    core=Path(os.environ.get('PLATFORMIO_CORE_DIR',r'D:\PlatformIO')).resolve();packages=core/'packages'
    os.environ.update(PLATFORMIO_CORE_DIR=str(core),PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PLATFORMIO_SETTING_ENABLE_TELEMETRY='no',PLATFORMIO_SETTING_CHECK_PLATFORMIO_INTERVAL='0')
    versions={'framework-arduinoespressif32':'3.20017.0','tool-esptoolpy':'1.40501.0','toolchain-xtensa-esp32':'8.4.0+2021r2-patch5','toolchain-riscv32-esp':'8.4.0+2021r2-patch5','tool-scons':'4.40801.0'}
    for n,v in versions.items():require(json.loads((packages/n/'package.json').read_text())['version']==v,'package mismatch: '+n)
    require(json.loads((core/'platforms/espressif32/platform.json').read_text())['version']=='6.9.0','platform mismatch')
    esptool=packages/'tool-esptoolpy/esptool.py';framework=packages/'framework-arduinoespressif32';bootapp=framework/'tools/partitions/boot_app0.bin';parttool=framework/'tools/gen_esp32part.py'
    require(all(x.is_file() for x in (esptool,bootapp,parttool)) and importlib.util.find_spec('platformio') is not None,'missing pinned offline tools')
    sdk=preflight(framework,packages);print('Read-only SDK header/archive C symbol preflight 2/2 PASS; no build launched',flush=True)
    require(input('Only after explicit new Owner GO, type '+approval(head)+': ').strip()==approval(head),'Owner GO not supplied')
    require(check_admission()==(head,manifest) and all(sha(p)==h for p,h in protected_ids.items()),'source or stopped evidence changed')
    with (ledger/'I1_R2_ONE_USE.json').open('x') as f:json.dump({'head':head,'owner_approval':approval(head),'scope':'I1_R2 offline build only'},f)
    LOCAL.mkdir(parents=True,exist_ok=False);owned=True
    for n,bytes_ in zip(PRIVATE,(data,keydata)):
        with (ROOT/n).open('xb') as f:f.write(bytes_)
    receipt={'head':head,'admission_sha256':manifest,'owner_approval':approval(head),'status':'BUILD_IN_PROGRESS','next_role':'fcl_tx','private_hashes':{n:sha(ROOT/n) for n in PRIVATE},'tx_collection_pass':False,'sdk_symbol_preflight':sdk}
    require(receipt['private_hashes']==oldreceipt['private_hashes'],'copied key/config identity mismatch');write_json(LOCAL/'receipt.json',receipt)
    result={'head':head,'status':'I1_R2_IN_PROGRESS','private_config_match':True,'reused_original_key_by_receipt':True,'platform':'6.9.0','packages':versions,'hardware_actions':0,'roles':{},'sdk_symbol_preflight':sdk}
    write_json(LOCAL/'manifest.json',result);run('pio_version',[sys.executable,'-m','platformio','--version'])
    old_boot={'tx':'3d234a7471f67b013686dabd4dee7c1fa915c9928463616a94bc9297acf1abf8','rx':'551199f81b3cc7d8dee7f7ec71679c499780a94aed306c39fda6351587918f01'}
    old_part='148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1';old_ota='f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0'
    for role,chip,tool,prefix,cap in ROLES:
        env='fcl_'+role;receipt['next_role']=env;write_json(LOCAL/'receipt.json',receipt)
        run('build_'+role,[sys.executable,'-m','platformio','run','-v','-e',env]);require((LOCAL/(env+'.consumed')).exists(),'build guard not executed')
        run('packages_'+role,[sys.executable,'-m','platformio','pkg','list','-e',env])
        d=ROOT/'.pio/build'/env; files={n:d/n for n in ('firmware.bin','bootloader.bin','partitions.bin','firmware.elf','firmware.map')};files['boot_app0.bin']=bootapp
        require(all(x.is_file() for x in files.values()),'missing candidate artifacts '+role)
        for n in ('firmware.bin','bootloader.bin'):run('image_info_'+role+'_'+n,[sys.executable,esptool,'--chip',chip,'image_info',files[n]])
        run('partition_'+role,[sys.executable,parttool,files['partitions.bin']])
        exe='.exe' if os.name=='nt' else '';nm=packages/tool/'bin'/(prefix+'-nm'+exe);size=packages/tool/'bin'/(prefix+'-size'+exe)
        run('nm_'+role,[nm,'-C','--defined-only',files['firmware.elf']]);run('size_'+role,[size,'-A',files['firmware.elf']])
        run('nm_raw_'+role,[nm,'-g','--defined-only',files['firmware.elf']])
        symbols=(LOCAL/('nm_raw_'+role+'.log')).read_text(errors='replace')
        require(re.search(r'^\s*[0-9a-fA-F]+\s+T\s+mbedtls_ct_memcmp\s*$',symbols,re.M) is not None,'ELF missing C compare: '+role)
        maptext=files['firmware.map'].read_text(errors='replace').replace('\\','/').lower()
        archive=sdk[role]['archive'].replace('\\','/').lower()
        buildtext=(LOCAL/('build_'+role+'.log')).read_text(errors='replace').replace('\\','/').lower()
        headerdir=str(Path(sdk[role]['header']).parent.parent).replace('\\','/').lower()
        require(archive in maptext and headerdir in buildtext,'actual SDK include/archive provenance not demonstrated: '+role)
        # Record candidate actuator symbols for SA map review, never infer physical safety.
        act=[line.strip() for line in (LOCAL/('nm_'+role+'.log')).read_text(errors='replace').splitlines() if re.search(r'\b(?:ledcWrite|analogWrite|mcpwm_set_duty|servo_write|rmt_write_items)\b',line)]
        require(not act,'unexpected actuator symbol: '+role)
        identities={n:{'bytes':x.stat().st_size,'sha256':sha(x)} for n,x in files.items()}
        length=identities['firmware.bin']['bytes'];rounded=(length+4095)//4096*4096
        compat={'documented_app0_capacity':cap,'candidate_erase_start':65536,'candidate_erase_end':65536+rounded,'fits_documented_app0':0<rounded<=cap,'bootloader_matches_prior':identities['bootloader.bin']['sha256']==old_boot[role],'generated_partition_matches_prior_generated':identities['partitions.bin']['sha256']==old_part,'boot_app0_matches_prior_ota':identities['boot_app0.bin']['sha256']==old_ota,'rx_installed_single_slot_distinct_from_generated':role=='rx'}
        result['roles'][role]={'build_exit':0,'artifacts':identities,'documentary_checks':compat,'linker_review':'C compare defined, crypto archive in map, selected actuator symbol screen clear; private full map/size/image_info SA review pending'};write_json(LOCAL/'manifest.json',result)
        require(all(compat[k] for k in ('fits_documented_app0','bootloader_matches_prior','generated_partition_matches_prior_generated','boot_app0_matches_prior_ota')),'documentary compatibility mismatch '+role)
        require(all(sha(p)==h for p,h in protected_ids.items()),'historical evidence changed')
        require(all(sha(Path(v['header']))==v['header_sha256'] and sha(Path(v['archive']))==v['archive_sha256'] for v in sdk.values()),'SDK identity changed')
        if role=='tx':receipt['tx_collection_pass']=True;write_json(LOCAL/'receipt.json',receipt)
    require(check_admission()==(head,manifest) and all(sha(p)==h for p,h in protected_ids.items()) and all(sha(ROOT/n)==h for n,h in receipt['private_hashes'].items()),'post-build identity changed')
    receipt['status']='CONSUMED_BUILD_EXIT_ZERO';receipt['next_role']=None;write_json(LOCAL/'receipt.json',receipt)
    result['status']='DUAL_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED';write_json(LOCAL/'manifest.json',result)
    print('I1 R2 dual build complete; I2/I3 HELD. Return manifest.json only; no private config, receipt, binaries or raw logs.')
if __name__=='__main__':
    try:main()
    except Exception as e:
        if owned:
            for name in ('receipt.json','manifest.json'):
                path=LOCAL/name
                if path.exists():
                    record=json.loads(path.read_text());record['status']='CONSUMED_STOP';record['stop_type']=type(e).__name__;write_json(path,record)
        print('STOP I1 R2:',str(e) if isinstance(e,RuntimeError) else type(e).__name__);sys.exit(1)
