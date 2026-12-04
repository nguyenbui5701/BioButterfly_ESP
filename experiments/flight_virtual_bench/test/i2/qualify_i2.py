#!/usr/bin/env python3
"""TASK004 I2 read-only offline evidence. No build, serial or hardware APIs."""
import argparse, hashlib, json, os, re, struct, subprocess, sys
from pathlib import Path
HEAD='291211fc53dced0ddf6be13ce5130a0954c5f4d3'
PARENT='04558e92f84db163ceee30b16bd33db06eab5b00'
MANIFEST='de450c739d91b3c45aca83ffbbd7d5d0f8e2e9df95c4cc3eae279cd6718d5294'
PREFIX='experiments/flight_virtual_bench'
PRIVATE=('include/local_config.h','include/fc_app_key.h')
APPROVAL='I1_R2_BUILD_GO '+HEAD
NAMES=('firmware.bin','bootloader.bin','partitions.bin','firmware.elf','firmware.map','boot_app0.bin')
ACT=r'\b(?:ledcWrite(?:Tone|Note)?|analogWrite|mcpwm_set_duty(?:_in_us)?|mcpwm_init|servo_write|Servo::(?:attach|write|writeMicroseconds)|rmt_write_items|rmt_transmit|dacWrite|gpio_set_level|digitalWrite)\b'
def need(x,code):
    if not x: raise RuntimeError(code)
def sha(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
        return h.hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def git(p,*args):return subprocess.check_output(['git','-C',str(p),*args],stderr=subprocess.DEVNULL,text=True,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0'}).strip()
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def logfile(p):
    s=p.read_text(encoding='utf-8',errors='strict');need(re.findall(r'^EXIT=(\d+)\s*$',s,re.M)==['0'],'LOG_EXIT');return s
# ESP image header and app descriptor are nonsecret metadata; never export raw bytes.
def image(p,app,chip):
    b=p.read_bytes();need(len(b)>=24 and b[0]==0xe9 and 1<=b[1]<=16,'IMAGE_HEADER')
    cid=int.from_bytes(b[12:14],'little');need(cid==chip,'CHIP_ID')
    result=dict(chip_id=cid,segments=b[1],flash_mode=b[2],flash_size_code=b[3]>>4,flash_freq_code=b[3]&15,min_rev=b[14],min_full_rev=int.from_bytes(b[15:17],'little'),max_full_rev=int.from_bytes(b[17:19],'little'),hash_appended=b[23])
    need(b[2]==2 and b[3]>>4==2 and b[3]&15==0,'FLASH_HEADER_NOT_DIO_4MB_40MHZ')
    pos=24;checksum=0xef
    for _ in range(b[1]):
        need(pos+8<=len(b),'SEGMENT_HEADER');addr,n=struct.unpack_from('<II',b,pos);pos+=8;need(n<=len(b)-pos,'SEGMENT_LENGTH')
        for v in b[pos:pos+n]:checksum^=v
        pos+=n
    end=(pos+16)//16*16;need(end<=len(b) and b[end-1]==checksum,'IMAGE_CHECKSUM')
    need(b[23] in (0,1),'HASH_FLAG')
    if b[23]:need(end+32<=len(b) and hashlib.sha256(b[:end]).digest()==b[end:end+32],'IMAGE_DIGEST')
    result.update(checksum_valid=True,appended_digest_valid=bool(b[23]),trailing_bytes=len(b)-end-32*b[23])
    if app:
        need(len(b)>=176 and b[32:36]==bytes.fromhex('3254cdab'),'APP_DESCRIPTOR')
        version=b[144:176].split(b'\0',1)[0].decode('ascii');need(re.fullmatch(r'v?4\.4\.7(?:-dirty)?',version),'APP_IDF_VERSION')
        result.update(idf_version=version,secure_version=int.from_bytes(b[36:40],'little'))
    return result
def partition(p):
    b=p.read_bytes();rows=[];md5=False
    for pos in range(0,len(b),32):
        raw=b[pos:pos+32]
        if raw==b'\xff'*32:break
        if raw[:2]==b'\xeb\xeb':
            need(raw[16:]==hashlib.md5(b[:pos]).digest(),'PARTITION_MD5');md5=True;break
        need(raw[:2]==b'\xaa\x50','PARTITION_MAGIC');_,typ,sub,off,n,label,flags=struct.unpack('<HBBII16sI',raw)
        label=label.split(b'\0',1)[0].decode('ascii');need(re.fullmatch(r'[a-zA-Z0-9_]{1,16}',label) and n>0 and off%4096==n%4096==0 and off+n<=0x400000,'PARTITION_RANGE')
        rows.append(dict(name=label,type=typ,subtype=sub,offset=off,size=n,flags=flags))
    need(md5 and len({r['name'] for r in rows})==len(rows),'PARTITION_STRUCTURE');ordered=sorted(rows,key=lambda r:r['offset']);need(all(a['offset']+a['size']<=b['offset'] for a,b in zip(ordered,ordered[1:])),'PARTITION_OVERLAP')
    return rows
def qualify(repo,old,source,core,out):
    root=repo/PREFIX;prior=old/PREFIX;loc=root/'evidence/local/I1_R2';prev=prior/'evidence/local/I1_R1';mp=loc/'manifest.json'
    need(len({repo,old,source})==3 and git(repo,'rev-parse','HEAD')==HEAD and git(old,'rev-parse','HEAD')==PARENT,'EXACT_WORKTREE')
    common=Path(git(repo,'rev-parse','--path-format=absolute','--git-common-dir'));need(all(Path(git(p,'rev-parse','--path-format=absolute','--git-common-dir')).resolve()==common.resolve() for p in (old,source)),'COMMON_REPO')
    need(not git(repo,'status','--porcelain','--untracked-files=all'),'BUILT_TREE_DIRTY');need(sha(mp)==MANIFEST,'MANIFEST_IDENTITY');m=read(mp)
    need(m['head']==HEAD and m['status']=='DUAL_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED' and m['hardware_actions']==0 and m['private_config_match'] is True and m['reused_original_key_by_receipt'] is True,'MANIFEST_STATUS')
    admission=root/'evidence/r2/admission.json';pins=read(admission)['git_blobs'];need(len(pins)==62 and all(blob(root/n)==h for n,h in pins.items()),'SOURCE_PINS')
    ledger=common/'task004_private';r=read(loc/'receipt.json');o=read(prev/'receipt.json');om=read(prev/'manifest.json')
    need(r['head']==HEAD and r['status']=='CONSUMED_BUILD_EXIT_ZERO' and r['next_role'] is None and r['tx_collection_pass'] is True and r['admission_sha256']==sha(admission) and r['owner_approval']==APPROVAL,'R2_RECEIPT')
    need(read(ledger/'I1_R2_ONE_USE.json')==dict(head=HEAD,owner_approval=APPROVAL,scope='I1_R2 offline build only'),'R2_LEDGER')
    need(all((loc/('fcl_'+role+'.consumed')).read_text().strip()==HEAD for role in ('tx','rx')),'R2_ROLE_MARKERS')
    need(o['head']==om['head']==read(ledger/'I1_R1_ONE_USE.json')['head']==PARENT and o['status']==om['status']=='CONSUMED_STOP' and om['roles']=={} and om['hardware_actions']==0 and (prev/'fcl_tx.consumed').read_text().strip()==PARENT and not (prev/'fcl_rx.consumed').exists(),'R1_STOP')
    need(o['admission_sha256']==sha(prior/'evidence/r1/admission.json')==sha(root/'evidence/r1/admission.json'),'R1_ADMISSION')
    need(r['private_hashes']==o['private_hashes'] and set(r['private_hashes'])==set(PRIVATE) and all(sha(root/n)==sha(prior/n)==h for n,h in r['private_hashes'].items()) and (source/'experiments/gamepad_input/include/local_config.h').read_bytes()==(root/PRIVATE[0]).read_bytes(),'PRIVATE_IDENTITY')
    partial=prior/'.pio/build/fcl_tx/src/fc_crypto.cpp.o';oldlog=prev/'build_tx.log';need(partial.is_file() and all(x in oldlog.read_bytes() for x in (b'undefined reference to',b'mbedtls_ct_memcmp',b'EXIT=1')),'R1_PARTIAL_LOG')
    need(r['sdk_symbol_preflight']==m['sdk_symbol_preflight'],'SDK_RECEIPT')
    for n,v in m['packages'].items():need(read(core/'packages'/n/'package.json')['version']==v,'PACKAGE_VERSION')
    need(read(core/'platforms/espressif32/platform.json')['version']==m['platform']=='6.9.0','PLATFORM_VERSION')
    result={'built_head':HEAD,'manifest_sha256':MANIFEST,'source_pins':62,'receipt_ledger_roles':'PASS','r1_preservation':'CURRENT_RECEIPT_AND_STOP_CHECK_PASS_NO_HISTORICAL_PARTIAL_HASH','private_identity_match':True,'hardware_actions':0,'roles':{},'status':'I2_OFFLINE_EVIDENCE_REVIEW_REQUIRED'}
    protected=[mp,loc/'receipt.json',prev/'receipt.json',prev/'manifest.json',ledger/'I1_R1_ONE_USE.json',ledger/'I1_R2_ONE_USE.json',partial,oldlog]+[root/n for n in PRIVATE]+[prior/n for n in PRIVATE];before={p:sha(p) for p in protected}
    for role,chip,capacity in [('tx',0,0x140000),('rx',5,0x200000)]:
        d=root/'.pio/build'/('fcl_'+role);v=m['roles'][role];sdk=m['sdk_symbol_preflight'][role];sdkroot=core/'packages/framework-arduinoespressif32/tools/sdk'/sdk['chip']
        need(Path(sdk['header']).resolve()==(sdkroot/'include/mbedtls/mbedtls/include/mbedtls/constant_time.h').resolve() and Path(sdk['archive']).resolve()==(sdkroot/'lib/libmbedcrypto.a').resolve() and sdk['defined_external_c_symbol'] is True and sha(Path(sdk['header']))==sdk['header_sha256'] and sha(Path(sdk['archive']))==sdk['archive_sha256'],'SDK_IDENTITY')
        paths={n:d/n for n in NAMES};paths['boot_app0.bin']=core/'packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin';need(set(v['artifacts'])==set(paths) and v['build_exit']==0,'ARTIFACT_FIELDS')
        for n,p in paths.items():need(p.stat().st_size==v['artifacts'][n]['bytes'] and sha(p)==v['artifacts'][n]['sha256'],'ARTIFACT_IDENTITY_'+role+'_'+n)
        logs={n:logfile(loc/(n+'.log')) for n in ('build_'+role,'packages_'+role,'image_info_'+role+'_firmware.bin','image_info_'+role+'_bootloader.bin','partition_'+role,'nm_'+role,'nm_raw_'+role,'size_'+role)}
        norm=lambda s:s.replace('\\','/').lower();maptext=norm(paths['firmware.map'].read_text(errors='replace'));build=norm(logs['build_'+role]);need(norm(sdk['archive']) in maptext and norm(str(Path(sdk['header']).parent.parent)) in build,'SDK_LINK_PROVENANCE')
        need(re.search(r'^\s*[0-9a-fA-F]+\s+T\s+mbedtls_ct_memcmp\s*$',logs['nm_raw_'+role],re.M),'C_COMPARE_SYMBOL')
        candidates=sorted(set(m.group(0) for m in re.finditer(ACT,logs['nm_'+role],re.I)));sections={x:int(y) for x,y in re.findall(r'^\s*(\.[\w.]+)\s+(\d+)\s+\d+\s*$',logs['size_'+role],re.M)};need(sections,'SIZE_SECTIONS')
        n=paths['firmware.bin'].stat().st_size;end=65536+((n+4095)//4096)*4096;need(end<=65536+capacity and end==v['documentary_checks']['candidate_erase_end'],'APP_RANGE')
        cfgs=[]
        for cfg in sdkroot.rglob('sdkconfig.h'):
            if norm(str(cfg.parent)) not in build:continue
            raw=cfg.read_text(encoding='utf-8',errors='strict');wanted=('CONFIG_SECURE_BOOT','CONFIG_SECURE_BOOT_V2_ENABLED','CONFIG_SECURE_FLASH_ENC_ENABLED','CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK','CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE','CONFIG_BOOTLOADER_APP_SECURE_VERSION');values={k:(re.search(r'^#define\s+'+k+r'\s+([0-9]+)\s*$',raw,re.M).group(1) if re.search(r'^#define\s+'+k+r'\s+([0-9]+)\s*$',raw,re.M) else 'NOT_DEFINED_AS_NUMERIC') for k in wanted};cfgs.append(dict(sha256=sha(cfg),values=values))
        result['roles'][role]=dict(sdk_config_candidates=cfgs,artifact_identities=v['artifacts'],app=image(paths['firmware.bin'],True,chip),bootloader=image(paths['bootloader.bin'],False,chip),generated_partitions=partition(paths['partitions.bin']),log_exits={n:0 for n in logs},log_sha256={n:sha(loc/(n+'.log')) for n in logs if n.startswith(('image_info','partition','size'))},sdk_provenance=True,c_compare=True,linked_actuator_symbol_candidates=candidates,section_bytes=sections,sector_end=end,documented_capacity=capacity,remaining=65536+capacity-end,layout_basis='historical installed evidence only; generated partition is not current hardware',security='secure_version from app header; current eFuse/security/OTA state not observed')
    logfile(loc/'pio_version.log');need(all(sha(p)==v for p,v in before.items()),'PROTECTED_BYTES_CHANGED');need(not git(repo,'status','--porcelain','--untracked-files=all'),'BUILT_TREE_CHANGED')
    result['artifact_identity_count']=12;result['full_no_actuator_path']='SA_REVIEW_REQUIRED; linked symbol candidates are not call graph proof';result['deployment']='HELD';result['I3']='HELD';return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--built',type=Path,required=True);p.add_argument('--stopped',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--core',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();paths=[x.resolve() for x in (a.built,a.stopped,a.source,a.core)];out=a.out.resolve()
    try:
        need(not any(out==x or x in out.parents for x in paths),'OUTPUT_MUST_BE_EXTERNAL');need(not out.exists(),'OUTPUT_EXISTS');result=qualify(*paths,out)
        with out.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
        print('I2 OFFLINE EVIDENCE COLLECTED 12/12; SA REVIEW REQUIRED; I3 HELD')
    except Exception as e:
        print('I2 STOP:',str(e) if isinstance(e,RuntimeError) else type(e).__name__);sys.exit(1)
if __name__=='__main__':main()
