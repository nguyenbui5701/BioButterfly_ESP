#!/usr/bin/env python3
"""One-use local offline build. Outputs remain private; no upload/COM/reset."""
import argparse, importlib.util, json, os, re, secrets, subprocess, sys
from pathlib import Path
from i1_guard import ROOT,REPO,LOCAL,sha,git,check_admission

owned=False
def require(ok,why):
    if not ok: raise RuntimeError(why)
def write_json(p,d): p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
def run(name,args):
    with (LOCAL/(name+'.log')).open('xb') as f:
        cmd=[str(a) for a in args];f.write(('COMMAND '+json.dumps(cmd)+'\n').encode());f.flush()
        p=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT);f.write(('\nEXIT='+str(p.returncode)+'\n').encode())
    print(name,'EXIT',p.returncode,flush=True)
    require(p.returncode==0,'STOP '+name+'; private log retained')
def parse_array(data,name,n):
    # Existing trusted local C++ byte-array config; do not print its contents.
    m=re.search(rb'\b'+name.encode()+rb'\s*\[\s*(?:'+str(n).encode()+rb')?\s*\]\s*=\s*\{([^{}]*)\}',data)
    require(m is not None,'private config array missing: '+name)
    toks=m.group(1).strip().rstrip(b',').split(b',')
    require(len(toks)==n and all(re.fullmatch(rb'\s*(?:0[xX][0-9a-fA-F]{1,2}|[0-9]{1,3})\s*',t) for t in toks),'private config array format: '+name)
    vals=[int(t.strip(),16 if t.strip().lower().startswith(b'0x') else 10) for t in toks]
    require(all(0<=v<=255 for v in vals),'private config byte range: '+name)
    return bytes(vals)
def main():
    global owned
    p=argparse.ArgumentParser();p.add_argument('--private-source',type=Path,required=True);p.add_argument('--expected-head',required=True);args=p.parse_args()
    source=args.private_source.resolve();head,manifest=check_admission();require(head==args.expected_head,'wrong exact HEAD')
    require(source!=REPO and (source/'.git').exists(),'use separate clean checkout and existing private source repository')
    orig=source/'experiments/gamepad_input/include/local_config.h';require(orig.is_file(),'missing original TASK002 private config; no key created')
    data=orig.read_bytes();tx,rx,pmk,lmk=[parse_array(data,k,n) for k,n in [('tx_mac',6),('rx_mac',6),('pmk',16),('lmk',16)]]
    require(tx!=rx and all(any(x) for x in (tx,rx,pmk,lmk)),'invalid private pair')
    cfg=ROOT/'include/local_config.h';key=ROOT/'include/fc_app_key.h';require(not cfg.exists() and not key.exists(),'unknown local key/config exists; no overwrite')
    # Verify existing pinned packages before any private key generation or build.
    core=Path(os.environ.get('PLATFORMIO_CORE_DIR',r'D:\PlatformIO' if os.name=='nt' else str(Path.home()/'.platformio'))).resolve()
    os.environ['PLATFORMIO_CORE_DIR']=str(core);os.environ['PYTHONUTF8']='1';os.environ['PYTHONIOENCODING']='utf-8'
    os.environ['PLATFORMIO_SETTING_ENABLE_TELEMETRY']='no';os.environ['PLATFORMIO_SETTING_CHECK_PLATFORMIO_INTERVAL']='0'
    packages=core/'packages'; versions={'framework-arduinoespressif32':'3.20017.0','tool-esptoolpy':'1.40501.0','toolchain-xtensa-esp32':'8.4.0+2021r2-patch5','toolchain-riscv32-esp':'8.4.0+2021r2-patch5','tool-scons':'4.40801.0'}
    for n,v in versions.items():
        require((packages/n/'package.json').is_file(),'missing pinned package '+n)
        require(json.loads((packages/n/'package.json').read_text())['version']==v,'pinned package version mismatch: '+n)
    require(json.loads((core/'platforms/espressif32/platform.json').read_text())['version']=='6.9.0','platform version mismatch')
    esptool=packages/'tool-esptoolpy/esptool.py';framework=packages/'framework-arduinoespressif32';bootapp=framework/'tools/partitions/boot_app0.bin';parttool=framework/'tools/gen_esp32part.py'
    require(all(x.is_file() for x in (esptool,bootapp,parttool)),'offline image tools missing')
    require(not (ROOT/'.pio').exists(),'existing target build tree; no reuse/rebuild')
    require(importlib.util.find_spec('platformio') is not None,'PlatformIO Python module missing; no install')
    # A fixed marker in the original local repository prevents another attempt via a different worktree.
    common=Path(subprocess.check_output(['git','-C',str(source),'rev-parse','--path-format=absolute','--git-common-dir'],text=True).strip())
    require(common.is_dir(),'original Git common directory missing')
    ledger=common/'task004_private';ledger.mkdir(exist_ok=True)
    with (ledger/'I1_R1_ONE_USE.json').open('x') as f: json.dump({'head':head,'scope':'I1 offline build only'},f)
    LOCAL.mkdir(parents=True,exist_ok=False);owned=True
    run('pio_version',[sys.executable,'-m','platformio','--version'])
    k=secrets.token_bytes(32);require(any(k) and all(k[i:i+16] not in (pmk,lmk) for i in (0,16)),'key independence check failed')
    with cfg.open('xb') as f:f.write(data)
    with key.open('x',encoding='ascii') as f:f.write('#pragma once\n#include <stdint.h>\nstatic const uint8_t fc_app_key[32] = {'+','.join('0x%02x'%b for b in k)+'};\n')
    receipt={'head':head,'admission_sha256':manifest,'status':'BUILD_IN_PROGRESS','next_role':'fcl_tx','private_hashes':{'include/local_config.h':sha(cfg),'include/fc_app_key.h':sha(key)}}
    write_json(LOCAL/'receipt.json',receipt)
    result={'head':head,'status':'I1_IN_PROGRESS','private_config_match':True,'independent_csprng_key':True,'platform':'6.9.0','packages':versions,'hardware_actions':0,'roles':{}}
    write_json(LOCAL/'manifest.json',result)
    old_boot={'tx':'3d234a7471f67b013686dabd4dee7c1fa915c9928463616a94bc9297acf1abf8','rx':'551199f81b3cc7d8dee7f7ec71679c499780a94aed306c39fda6351587918f01'}
    old_part='148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1';old_ota='f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0'
    for role,chip,tool,prefix,cap in [('tx','esp32','toolchain-xtensa-esp32','xtensa-esp32-elf',0x140000),('rx','esp32c3','toolchain-riscv32-esp','riscv32-esp-elf',0x200000)]:
        env='fcl_'+role;receipt['next_role']=env;write_json(LOCAL/'receipt.json',receipt)
        run('build_'+role,[sys.executable,'-m','platformio','run','-e',env]);require((LOCAL/(env+'.consumed')).exists(),'build guard not executed')
        run('packages_'+role,[sys.executable,'-m','platformio','pkg','list','-e',env])
        d=ROOT/'.pio/build'/env; files={n:d/n for n in ('firmware.bin','bootloader.bin','partitions.bin','firmware.elf','firmware.map')};files['boot_app0.bin']=bootapp
        require(all(x.is_file() for x in files.values()),'missing candidate artifacts '+role)
        for n in ('firmware.bin','bootloader.bin'):run('image_info_'+role+'_'+n,[sys.executable,esptool,'--chip',chip,'image_info',files[n]])
        run('partition_'+role,[sys.executable,parttool,files['partitions.bin']])
        exe='.exe' if os.name=='nt' else '';nm=packages/tool/'bin'/(prefix+'-nm'+exe);size=packages/tool/'bin'/(prefix+'-size'+exe)
        run('nm_'+role,[nm,'-C','--defined-only',files['firmware.elf']]);run('size_'+role,[size,'-A',files['firmware.elf']])
        identities={n:{'bytes':x.stat().st_size,'sha256':sha(x)} for n,x in files.items()}
        length=identities['firmware.bin']['bytes'];rounded=(length+4095)//4096*4096
        compat={'documented_app0_capacity':cap,'candidate_erase_start':65536,'candidate_erase_end':65536+rounded,'fits_documented_app0':0<rounded<=cap,'bootloader_matches_prior':identities['bootloader.bin']['sha256']==old_boot[role],'generated_partition_matches_prior_generated':identities['partitions.bin']['sha256']==old_part,'boot_app0_matches_prior_ota':identities['boot_app0.bin']['sha256']==old_ota,'rx_installed_single_slot_distinct_from_generated':role=='rx'}
        result['roles'][role]={'build_exit':0,'artifacts':identities,'documentary_checks':compat,'linker_review':'private nm/map/size and image_info collected; SA inspection required'};write_json(LOCAL/'manifest.json',result)
        require(all(compat[k] for k in ('fits_documented_app0','bootloader_matches_prior','generated_partition_matches_prior_generated','boot_app0_matches_prior_ota')),'documentary compatibility mismatch '+role)
    require(check_admission()==(head,manifest) and orig.read_bytes()==cfg.read_bytes() and all(sha(ROOT/n)==h for n,h in receipt['private_hashes'].items()),'post-build source/config changed')
    receipt['status']='CONSUMED_BUILD_EXIT_ZERO';receipt['next_role']=None;write_json(LOCAL/'receipt.json',receipt)
    result['status']='DUAL_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED';write_json(LOCAL/'manifest.json',result)
    print('I1 dual build complete; I2/I3 HELD. Return manifest.json only initially; never send private config, binaries, receipt or unreviewed logs. Directory:',LOCAL)
if __name__=='__main__':
    try:main()
    except Exception as e:
        if owned:
            for name in ('receipt.json','manifest.json'):
                path=LOCAL/name
                if path.exists():
                    record=json.loads(path.read_text());record['status']='CONSUMED_STOP';record['stop_type']=type(e).__name__;write_json(path,record)
        # Do not expose raw exception strings containing private source content.
        print('STOP I1:', str(e) if isinstance(e,RuntimeError) else type(e).__name__)
        sys.exit(1)
