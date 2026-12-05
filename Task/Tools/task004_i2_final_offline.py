"""TASK-004 section31: read-only final I2 evidence, outside admitted tree.
No build, collection suite, serial, flash, receipt or physical release API.
Only new offline ELF disassembly and pure binary/metadata inspection.
"""
import argparse
import bisect
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import traceback
import zipfile
import zlib
from pathlib import Path

RX='ded169f05c45ddfba8af470239d025de0beb489e'
RT='77698d6b11e55c59022a87cd550c4882724accac'
TX='ae3fca660d1dcb165e7fa25c85c16bc69102da9f'
TT='153e5ec42cc22671f3e5f0acd1ff3d80200168c9'
AD='cfbd41efa6855f3810cf990e58c10afe115759406bc1b3e5ac04976afeddb2ce'
GATE='5065a0ef47bb652da935ae3866af1e5da7886b13807a702451493367163dceb6'
RXZIP='5dce26991eeba116bc5948841a359f122afc619c40e9d586496e53bf5b817006'
RXTERM='da85dc5cc3bfccadf0deabee288cf6ae77d677875d18ed73d7d7035f4de678fd'
E=Path('experiments/flight_virtual_bench')
SA='https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7436888566'
NAMES=('firmware.bin','bootloader.bin','partitions.bin','boot_app0.bin','firmware.elf','firmware.map')
APP={'TX':(766768,'244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f'),'RX':(747520,'6045dcecb5a82d502c195ff225d3fd92dc9405faf7b16e05da4bdcd65dfd8233')}
HIST_BOOT={'TX':'3d234a7471f67b013686dabd4dee7c1fa915c9928463616a94bc9297acf1abf8','RX':'551199f81b3cc7d8dee7f7ec71679c499780a94aed306c39fda6351587918f01'}
HIST_PART='148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1'
HIST_OTA='f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0'
HISTORY={
 'experiments/espnow_link/evidence/deployment/DEPLOYMENT_HISTORY.md':'cb4bc51c2e979b9a9f5fc0bad0333e2c2b200ee1',
 'experiments/gamepad_input/evidence/G2_CR001_OFFLINE_LAYOUT.md':'e316352afc8a33dae1d6a409fb19b354ea740f57',
 'experiments/gamepad_input/evidence/G2_CR001_RX_OTA_ANALYSIS.md':'be91536085e94fc81bb2ac614b8db65d0a92590f',
 'experiments/gamepad_input/evidence/G2_CR001_RX_BOOTLOADER_INSPECTION.md':'aa72ae98cca1b8e56b83ed25f9ff1538463864c3',
 'experiments/gamepad_input/evidence/G2_CR002_DEPLOYMENT_RECONCILIATION.md':'67a9393578af807ebda1afaa1e7b9f42024996e5',
 'experiments/gamepad_input/evidence/G2_CR002_RX_AUTHORIZATION.json':'9a631328b1ad4923ba165c44e12d9b2b52a51e05',
 'experiments/gamepad_input/evidence/G2_CR002_TX_AUTHORIZATION.json':'b16451f81e96c23bc8a1747476cf14b8180f991c',
}
ACT=re.compile(r'(?i)(?<![A-Za-z0-9])(?:gpio_set_level|digitalWrite|__digitalWrite|gpio_set_direction|pinMode|__pinMode|gpio_config|gpio_set_drive_capability|ledc[A-Za-z0-9_]*|analogWrite[A-Za-z0-9_]*|mcpwm[A-Za-z0-9_]*|servo[A-Za-z0-9_]*(?:::attach|::write(?:Microseconds)?)?|rmt_(?:write|transmit)[A-Za-z0-9_]*|dacWrite|dac_output_voltage|sigma_delta_set_duty|sdm_channel_set_pulse_density)(?![A-Za-z0-9_])')
PWM=re.compile(r'(?i)(?:ledc|analogWrite|mcpwm|servo|rmt_(?:write|transmit)|dacWrite|dac_output_voltage|sigma_delta_set_duty|sdm_channel_set_pulse_density)')
SAFE_SYMBOL=re.compile(r'^[A-Za-z0-9_.$:~(),<>&*+\- /[\]=]{1,240}$')
def need(x,msg):
    if not x:raise ValueError(msg)
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def ident(p):return dict(bytes=Path(p).stat().st_size,sha256=sha(p))
def blob(p):
    b=Path(p).read_bytes();return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def write(p,v):
    with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
def git(repo,*args):
    q=subprocess.run(['git','-C',str(repo),*args],capture_output=True,timeout=120,check=False)
    need(q.returncode==0,'GIT_READ');return q.stdout.decode('utf-8').strip()
def label(s):
    return s if SAFE_SYMBOL.fullmatch(s) and not re.search(r'(?i)(?:local_config|fc_app_key|password|secret|pmk|lmk|key_bytes)',s) else 'REDACTED_SYMBOL'
def image_extended(old,p,app,chip,revision):
    v=old.image(p,app,chip);b=p.read_bytes();pos=24;segments=[]
    for _ in range(b[1]):
        addr,n=struct.unpack_from('<II',b,pos);pos+=8
        need(addr+n<=2**32 and pos+n<=len(b),'IMAGE_SEGMENT_RANGE')
        segments.append(dict(load_address=addr,bytes=n,file_offset=pos));pos+=n
    v.update(entry_address=struct.unpack_from('<I',b,4)[0],segment_table=segments,image_bytes=len(b),historical_chip_revision=revision,
             historical_revision_in_full_range=v['min_full_rev']<=revision<=v['max_full_rev'],legacy_min_revision_check=(revision//100>=v['min_rev'] if chip==0 else revision>=v['min_rev']))
    need(v['historical_revision_in_full_range'] and v['legacy_min_revision_check'],'IMAGE_HISTORICAL_REVISION')
    need(v['hash_appended']==1 and v['appended_digest_valid'] and v['trailing_bytes']==0,'IMAGE_DIGEST_OR_TRAILING')
    if app:need(v['secure_version']==0,'APP_SECURE_VERSION_REVIEW')
    return v
def partition_extended(old,p):
    rows=old.partition(p);b=p.read_bytes()
    marker=next(i for i in range(0,len(b),32) if b[i:i+2]==b'\xeb\xeb')
    need(b[marker+2:marker+16]==b'\xff'*14 and b[marker+32:]==b'\xff'*(len(b)-marker-32),'PARTITION_TERMINATION')
    need(len({(x['type'],x['subtype']) for x in rows})==len(rows),'PARTITION_DUPLICATE_TYPE')
    need(all(x['offset']>=0x9000 and (x['type']!=0 or x['offset']%65536==0) for x in rows),'PARTITION_ALIGNMENT')
    return rows
def ota_support(p):
    b=p.read_bytes();need(len(b)==8192,'OTA_SUPPORT_SIZE');rows=[]
    for off in (0,4096):
        seq,_,state,crc=struct.unpack_from('<I20sII',b,off)
        need(crc==zlib.crc32(b[off:off+4],0xffffffff)&0xffffffff,'OTA_SUPPORT_CRC')
        need(b[off+32:off+4096]==b'\xff'*(4096-32),'OTA_SUPPORT_TAIL')
        rows.append(dict(seq=seq,state=state,crc=crc,crc_valid=True))
    need([x['seq'] for x in rows]==[1,0] and all(x['state']==0xffffffff for x in rows),'OTA_SUPPORT_SEQUENCE')
    return rows
def rx_report(path):
    need(ident(path)==dict(bytes=3435,sha256=RXZIP),'ORIGINAL_RX_ZIP')
    prefix='OBS3_MEM1_RX1_BUILD_EVIDENCE_ded169f/'
    with zipfile.ZipFile(path) as z:
        need(len(z.namelist())==2 and set(z.namelist())=={prefix+'terminal.json',prefix+'handoff_sha256.json'} and z.testzip() is None,'ORIGINAL_RX_ZIP_INVENTORY')
        b=z.read(prefix+'terminal.json');m=json.loads(z.read(prefix+'handoff_sha256.json'))
    need(len(b)==12202 and sha_bytes(b)==RXTERM and m=={'terminal.json':dict(bytes=len(b),sha256=RXTERM)},'ORIGINAL_RX_TERMINAL')
    v=json.loads(b);need(v['head']==RX and v['tree']==RT and v['admission_sha256']==AD and v['gatefile_sha256']==GATE and v['status']=='RX1_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED' and v['outer_exit']==0 and v['ledger_status']=='PASS' and v['rx_build_processes']==1 and v['tx_builds']==v['tx_collection_commands']==v['hardware_operations']==0,'ORIGINAL_RX_STATUS')
    need(v['rx_lease_consumed'] is True and v['rx_exit']=={'exit':0} and set(v['integrity'])=={'before_build','after_build','after_collection'} and all(x=={'admission_sha256':AD} for x in v['integrity'].values()),'ORIGINAL_RX_INTEGRITY')
    need(len(v['processes'])==9 and all(x['exit']==0 for x in v['processes']),'ORIGINAL_RX_PROCESS')
    return v
def map_ranges(raw):
    # GNU ld output input-section rows contain address, extent and the actual
    # object/archive member, on the same or continuation line. Ignore output
    # section headers and discarded sections; retain only linked input ranges.
    raw=raw.replace('\\','/');start=raw.find('Linker script and memory map');need(start>=0,'MAP_STRUCTURE')
    rows=[]
    pattern=re.compile(r'^\s*(?:\.[^\s]+\s+)?(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+(.+?)\s*$')
    for l in raw[start:].splitlines():
        m=pattern.match(l)
        if not m:continue
        a,n=int(m[1],16),int(m[2],16);owner=m[3]
        if not n or not re.search(r'\.(?:o|a)(?:\([^)]*\))?$',owner):continue
        rows.append((a,a+n,owner))
    need(len(rows)>100,'MAP_INPUT_RANGES')
    rows.sort();return rows,[x[0] for x in rows]
def owner_at(addr,ranges):
    rows,starts=ranges;i=bisect.bisect_right(starts,addr)
    # Object input ranges are nonoverlapping except aliases. Bound local
    # lookup and reject ambiguity instead of inventing ownership.
    found={x[2] for x in rows[max(0,i-32):i] if x[0]<=addr<x[1]}
    if len(found)!=1:return 'UNKNOWN','UNRESOLVED'
    s=found.pop();low=s.lower();member=s.rsplit('/',1)[-1]
    if '(' in s and s.endswith(')'):
        archive=s[:s.rfind('(')].rsplit('/',1)[-1];member=archive+'('+s[s.rfind('(')+1:-1].rsplit('/',1)[-1]+')'
    if '/src/' in low and '/.pio/' in low or re.search(r'(?:^|/)src/[^/]+\.o$',low):
        cat='APP_BOARD_INPUT' if 'frozen_board' in low else 'APPLICATION'
    elif 'frameworkarduino' in low or 'framework-arduinoespressif32' in low or re.search(r'libframeworkarduino',low):
        if re.search(r'usb|cdc|tinyusb',low):cat='SDK_USB'
        elif re.search(r'wifi|espnow|esp_now|phy|radio|coex',low):cat='SDK_RADIO'
        elif re.search(r'gpio|adc|analog|board|uart|pin',low):cat='SDK_GPIO_ADC_UART'
        else:cat='SDK_FRAMEWORK'
    elif re.search(r'lib(?:net80211|pp|phy|coexist|wifi|espnow|esp_wifi)',low):cat='SDK_RADIO'
    elif re.search(r'usb|cdc|tinyusb',low):cat='SDK_USB'
    elif '/tools/sdk/' in low or re.search(r'lib[^/]+\.a\(',low):cat='SDK_OTHER'
    else:cat='UNRESOLVED'
    return label(member),cat
def disasm_graph(text,ranges):
    funcs={};edges=[];refs=[];indirect={};current=None;loc=None;prior=[]
    head=re.compile(r'^([0-9a-fA-F]+)\s+<(.+)>:$')
    ins=re.compile(r'^\s*([0-9a-fA-F]+):\s+(?:[0-9a-fA-F]{2,16}\s+)+([A-Za-z][\w.]*)\s*(.*)$')
    target=re.compile(r'(?:0x)?([0-9a-fA-F]{6,16})\s+<(.+)>')
    direct=re.compile(r'^(?:call[04812]*|jal|j|tail|c\.j|c\.jal|b(?:eq|ne|lt|ge|ltu|geu|eqz|nez|nez\.n|eqz\.n)?(?:\.n)?|beqi|bnei|blti|bgei)$')
    for line in text.splitlines():
        m=head.match(line)
        if m:
            current=int(m[1],16);funcs[current]=m[2];loc=None;prior=[];continue
        if current is None:continue
        l=re.match(r'^(.+\.(?:c|cpp|cc|h|hpp|S|s)):(\d+)(?:\s.*)?$',line)
        if l:loc=dict(file=label(l[1].replace('\\','/').rsplit('/',1)[-1]),line=int(l[2]));continue
        m=ins.match(line)
        if not m:continue
        addr=int(m[1],16);op=m[2].lower();args=m[3];t=target.search(args)
        # Only opcode/register/small decimal immediates (not machine bytes,
        # literal pools, strings, full operands or memory contents) in context.
        short=[]
        if op in ('movi','movi.n','li','addi','addi.n','mv','mov','mov.n'):
            for token in args.split(','):
                token=token.strip()
                if re.fullmatch(r'(?:a(?:[0-9]|1[0-5])|[ast][0-9]|x[0-9]|zero|ra|sp|[0-9]{1,2})',token):short.append(token)
        if t:
            dest=int(t[1],16);sym=t[2]
            item=(current,addr,dest,sym,op,loc,list(prior[-5:]))
            if direct.fullmatch(op):edges.append(item)
            elif ACT.search(sym):refs.append(item)
        if op.startswith('callx') or op in ('jalr','c.jalr','jr','c.jr','jx'):
            # Indirect transfers are reported in reverse closure; not treated
            # as proven actuator paths or silently ignored.
            indirect[current]=indirect.get(current,0)+1
        prior.append(dict(op=op,small_operands=short));prior=prior[-5:]
    need(len(funcs)>100 and len(edges)>100,'OBJDUMP_PARSE')
    starts=sorted(funcs)
    def canonical(a):
        i=bisect.bisect_right(starts,a)-1
        return starts[i] if i>=0 else a
    incoming={};direct_hits=[]
    targets={a for a,n in funcs.items() if ACT.search(n)}
    for row in edges:
        f,a,d,n,op,loc,ctx=row;k=canonical(d)
        if k!=f:incoming.setdefault(k,[]).append(row)
        if (ACT.search(n) or k in targets) and (k!=f or op.startswith('call') or op in ('jal','c.jal')):direct_hits.append(row)
    def describe(row):
        f,a,d,n,op,loc,ctx=row;member,category=owner_at(a,ranges)
        return dict(caller=label(funcs.get(f,'UNKNOWN')),caller_address=f,site_address=a,target=label(n),target_address=d,opcode=op,object=member,category=category,source_location=loc,argument_context=ctx)
    hits=[describe(x) for x in direct_hits];reference_hits=[describe(x) for x in refs]
    # Backward call graph from all actuator/GPIO targets. Capture concrete
    # incoming paths (including SDK wrappers), not merely symbol presence.
    seen=set(targets);todo=list(targets);closure=[];limit=4000;truncated=False
    while todo:
        k=todo.pop()
        for row in incoming.get(k,[]):
            if len(closure)>=limit:truncated=True;todo=[];break
            closure.append(describe(row));f=row[0]
            if f not in seen:seen.add(f);todo.append(f)
    app=[x for x in closure+hits+reference_hits if x['category'] in ('APPLICATION','APP_BOARD_INPUT')]
    # TX board may call pinMode(INPUT)/ADC configuration; exact source and
    # debug/call evidence supplied for review. Never auto-whitelist writes
    # based only on belonging to an SDK archive.
    unresolved=[x for x in hits+reference_hits+closure if x['category']=='UNRESOLVED']
    return dict(functions=len(funcs),direct_edges=len(edges),linked_candidates=[dict(address=a,name=label(funcs[a]),object=owner_at(a,ranges)[0],category=owner_at(a,ranges)[1]) for a in sorted(targets)],
      direct_calls=hits,other_symbol_references=reference_hits,reverse_call_edges=closure,application_path_edges=app,
      unresolved_edges=len(unresolved),closure_truncated=truncated,
      indirect_in_reverse_closure=[dict(function=label(funcs[a]),address=a,count=indirect[a]) for a in sorted(seen & indirect.keys())],
      indirect_total=sum(indirect.values()),
      limitation='Direct/annotated ELF graph and map attribution, not a complete indirect-call or direct-register-write proof. SA must review specific GPIO use and SDK call paths; no symbol-only PASS.')
def elf_pointer_refs(path,candidates,ranges,chip):
    # ELF32 LE, only allocated PROGBITS. Report aligned word addresses
    # matching linked GPIO/PWM candidates, not raw contents. These may be
    # literal loads/function pointers or coincidental words; never infer use
    # from a match alone. Xtensa/RISC-V direct call graph is separate.
    b=path.read_bytes()
    need(b[:6]==b'\x7fELF\x01\x01' and len(b)>=52,'ELF_FORMAT')
    e=struct.unpack_from('<16sHHIIIIIHHHHHH',b)
    need(e[2]==(94 if chip==0 else 243),'ELF_MACHINE')
    off,ents,n,idx=e[6],e[11],e[12],e[13]
    need(ents==40 and n>0 and idx<n and off+n*ents<=len(b),'ELF_SECTION_TABLE')
    sh=[struct.unpack_from('<IIIIIIIIII',b,off+i*ents) for i in range(n)]
    names=b[sh[idx][4]:sh[idx][4]+sh[idx][5]]
    lookup={}
    for v in candidates:
        lookup.setdefault(v['address'],[]).append(v['name'])
    hits=[]
    for sec in sh:
        no,typ,flags,addr,fo,size,*_=sec
        if typ!=1 or not flags&2 or size<4:continue
        need(fo+size<=len(b) and no<len(names),'ELF_SECTION_BOUNDS')
        name=names[no:].split(b'\0',1)[0].decode('ascii',errors='replace')
        for i in range((-addr)%4,size-3,4):
            v=struct.unpack_from('<I',b,fo+i)[0]
            if v not in lookup:continue
            member,cat=owner_at(addr+i,ranges)
            hits.append(dict(section=label(name),address=addr+i,target_address=v,target_symbols=lookup[v],object=member,category=cat,interpretation='WORD_MATCH_NOT_PROVEN_CALL'))
            need(len(hits)<=4000,'ELF_POINTER_REFERENCE_BOUND')
    return hits

def selfcheck():
    # Focused parser fixtures only; no historical tests or device calls.
    raw='Linker script and memory map\n .text.a 0x100000 0x100 .pio/build/fcl_tx/src/frozen_board.cpp.o\n .text.b 0x100100 0x100 libFrameworkArduino.a(esp32-hal-gpio.c.o)\n'
    # Exercise parser with realistic minimum inventory; check disjoint ranges.
    raw+=''.join(' .text.x%d 0x%x 0x10 sdk/libx.a(x%d.o)\n'%(i,0x200000+i*16,i) for i in range(101))
    q=map_ranges(raw);need(owner_at(0x100010,q)[1]=='APP_BOARD_INPUT' and owner_at(0x100120,q)[1]=='SDK_GPIO_ADC_UART','PARSER_FIXTURE_MAP')
    s='00100000 <gp_board::init()>:\n  100010: 001122 call8 100100 <gpio_set_level>\n00100100 <gpio_set_level>:\n'
    s+=''.join('%08x <fn%d>:\n %x: 001122 call8 100100 <gpio_set_level>\n'%(0x200000+i*16,i,0x200000+i*16) for i in range(101))
    v=disasm_graph(s,q);need(len(v['direct_calls'])==102 and any(x['category']=='APP_BOARD_INPUT' for x in v['direct_calls']),'PARSER_FIXTURE_CALL')
    return 'PASS'
def source_screen(repo):
    files=list((repo/E/'src').glob('*.cpp'))+list((repo/E/'include').glob('*.h'))+[repo/'experiments/gamepad_input/src/gp_board.cpp',repo/'experiments/gamepad_input/include/verified_map.h',repo/'experiments/flight_command_safety/src/fc_safety.cpp']
    rows=[]
    for p in sorted(files):
        if p.name in ('local_config.h','fc_app_key.h'):continue
        text=p.read_text(encoding='utf-8');hits=[]
        for i,l in enumerate(text.splitlines(),1):
            for m in ACT.finditer(l):hits.append(dict(line=i,api=m[0]))
        rows.append(dict(path=p.relative_to(repo).as_posix(),blob=blob(p),api_mentions=hits))
    return rows
def sdk_config(core,chip,buildlog):
    root=core/'packages/framework-arduinoespressif32/tools/sdk'/chip;build=buildlog.read_text(encoding='utf-8',errors='replace').replace('\\','/').lower();out=[]
    keys=('CONFIG_SECURE_BOOT','CONFIG_SECURE_BOOT_V2_ENABLED','CONFIG_SECURE_FLASH_ENC_ENABLED','CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK','CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE','CONFIG_BOOTLOADER_APP_SECURE_VERSION','CONFIG_BOOTLOADER_APP_SECURE_VERSION_SIZE_EFUSE_FIELD')
    for cfg in root.rglob('sdkconfig.h'):
        if str(cfg.parent).replace('\\','/').lower() not in build:continue
        raw=cfg.read_text(encoding='utf-8');v={}
        for k in keys:
            m=re.search(r'^#define\s+'+k+r'\s+([0-9]+)\s*$',raw,re.M);v[k]=int(m[1]) if m else 'NOT_DEFINED_AS_NUMERIC'
        out.append(dict(sha256=sha(cfg),values=v))
    need(out,'SDK_CONFIG_PROVENANCE')
    archive=root/'lib/libmbedcrypto.a';header=root/'include/mbedtls/mbedtls/include/mbedtls/constant_time.h'
    need(archive.is_file() and header.is_file(),'SDK_CRYPTO_INPUTS')
    return out,archive
def deployment_tools(core):
    # Metadata only. No esptool main(), serial enumeration or version command
    # that could open a device. Standalone TX interpreter resolution is pinned
    # separately from the PIO package used historically on RX.
    py=Path(sys.executable).resolve();es=core/'packages/tool-esptoolpy/esptool.py'
    pkg=read(core/'packages/tool-esptoolpy/package.json');need(pkg['version']=='1.40501.0' and es.is_file(),'RX_TOOL_IDENTITY')
    command='import importlib.util,importlib.metadata,json; s=importlib.util.find_spec("esptool");print(json.dumps([s.origin,importlib.metadata.version("esptool")]))'
    env={k:v for k,v in os.environ.items() if k.upper() not in ('PYTHONPATH','PYTHONHOME','PYTHONSTARTUP')}
    env['PYTHONDONTWRITEBYTECODE']='1'
    p=subprocess.run([str(py),'-B','-X','utf8','-c',command],cwd=str(py.parent),env=env,capture_output=True,timeout=30,check=False)
    need(p.returncode==0,'TX_TOOL_RESOLUTION');origin,version=json.loads(p.stdout)
    f=Path(origin).resolve();need(version=='4.8.1' and f.is_file() and f.name=='__init__.py' and f.parent.name=='esptool','TX_TOOL_VERSION')
    # Pin all esptool Python/package data and installed dependency versions;
    # no raw package files or absolute user-site paths published.
    files={x.relative_to(f.parent).as_posix():ident(x) for x in sorted(f.parent.rglob('*')) if x.is_file() and '__pycache__' not in x.parts}
    need(files,'TX_TOOL_PACKAGE')
    return dict(python=ident(py),TX=dict(version=version,module_file=ident(f),package_tree_sha256=sha_bytes(json.dumps(files,sort_keys=True,separators=(',',':')).encode()),package_files=len(files),entry='python -m esptool',historical_port='COM5',historical_baud=57600),RX=dict(version='4.5.1',package_version=pkg['version'],script=ident(es),entry='PlatformIO tool-esptoolpy/esptool.py',historical_port='COM3',historical_baud=115200))
def main():
    a=argparse.ArgumentParser();a.add_argument('--base',default=r'D:\Vibecode\biobutterfly');a.add_argument('--management',required=True);a=a.parse_args()
    need(re.fullmatch(r'[0-9a-f]{40}',a.management),'MANAGEMENT_SHA')
    base=Path(a.base).resolve();repo=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_'+RX[:7]);tx=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_'+TX[:7])
    out=base/('TASK004_I2_FINAL_OFFLINE_'+a.management[:7]);archive=out.with_suffix('.zip');need(not out.exists() and not archive.exists(),'OUTPUT_CONFLICT_NO_RETRY');out.mkdir()
    private=out/'PRIVATE_DO_NOT_SHARE';private.mkdir();shared=out/'sanitized';shared.mkdir()
    result=dict(schema='TASK004_I2_FINAL_OFFLINE_V1',management=a.management,rx_head=RX,rx_tree=RT,tx_head=TX,tx_tree=TT,admission_sha256=AD,gatefile_sha256=GATE,sa=SA,status='STOP',target_builds=0,collection_suite_reruns=0,hardware_operations=0,flash_authority=0,i2_deployment='HELD',i3='HELD',roles={},blockers=[])
    rc=1;stage='EXACT_IDENTITY';protected=None
    try:
        need(sys.version_info[:2]==(3,10),'PYTHON310_REQUIRED')
        os.environ.pop('GIT_LFS_PATH',None);os.environ['GIT_OPTIONAL_LOCKS']='0';sys.dont_write_bytecode=True
        for w,h,t in ((repo,RX,RT),(tx,TX,TT)):
            need(git(w,'rev-parse','HEAD')==h and git(w,'rev-parse','HEAD^{tree}')==t and not git(w,'status','--porcelain','--untracked-files=all'),'WORKTREE_IDENTITY')
        for line in git(repo,'ls-tree','-r',RX,'--',E.as_posix()+'/test').splitlines():
            meta,n=line.split('\t',1);_,kind,pin=meta.split();f=repo/n
            need(kind=='blob' and not f.is_symlink() and f.resolve().is_relative_to(repo) and blob(f)==pin,'EXACT_HOST_BYTES')
        sys.path.insert(0,str(repo/E/'test/obs_cr'));sys.path.insert(0,str(repo/E/'test/i2'))
        import obs3_production as prod
        import obs3_rx1_lineage as rx
        import obs3_offline as off
        import qualify_i2 as old
        import obs_operator as op
        root=prod.alias_free(prod.common(repo)/'task004_private');need(root==prod.common(tx)/'task004_private','COMMON_REPOSITORY')
        ld=root/'OBS3_MEM1_RX1_ONE_USE';need(prod.sha(root/'OBS3_MEM1_RX1_ADMISSION/OBS3_GATE_EVIDENCE.json')==GATE,'GATEFILE_IDENTITY')
        need(not any((root/n).exists() for n in ('I2_ARTIFACT_ACCEPTANCE.json','I3_EXTERNAL_RELEASE.json','I3_RECEIPT.json','I3_ONE_USE')),'PHYSICAL_NAMESPACE_CONFLICT')
        history=('OBS3_ONE_USE','OBS3_MEM1_ONE_USE','OBS3_MEM1_RX1_ONE_USE','OBS3_MEM1_TX_COLLECTION_RECOVERY_R1')
        auth=('OBS3_EXTERNAL_RELEASE.json','OBS3_RECEIPT.json','OBS3_MEM1_EXTERNAL_RELEASE.json','OBS3_MEM1_RECEIPT.json','OBS3_MEM1_RX1_EXTERNAL_RELEASE.json','OBS3_MEM1_RX1_RECEIPT.json')
        def histories():return ({n:rx.inventory(root/n,prod) for n in history},{n:rx.file_identity(root/n,prod) for n in auth})
        protected=histories()
        roles=prod.role_artifact_identities(repo,RX) # Existing read-only role identity gate; not a new manual admission.
        need(roles=={k:dict(build_sha=TX if k=='TX' else RX,binary_sha256=v[1]) for k,v in APP.items()},'ROLE_ARTIFACT_IDENTITY')
        terminal=rx_report(base/'OBS3_MEM1_RX1_BUILD_EVIDENCE_ded169f.zip')
        need(terminal['role_identities']==roles and terminal['rx_collection']==read(ld/'fcl_rx.collection'),'RX_COLLECTION_BINDING')
        retained=rx.read_report(base/'OBS3_MEM1_TX_COLLECTION_R1_ae3fca6.zip',prod.alias_free)
        need(terminal['retained_tx']['artifacts']==retained['collection']['artifacts'] and terminal['retained_tx']['collection']==retained['collection'],'TX_COLLECTION_BINDING')
        settings=read(ld/'context.json');core=prod.alias_free(Path(settings['core']));need(Path(settings['repo']).resolve()==repo and settings['head']==RX,'RX_CONTEXT')
        result['role_identities']=roles;result['original_handoffs']={'TX':rx.TX_ZIP,'RX':RXZIP,'RX_terminal':RXTERM}
        for n,pin in HISTORY.items():need(blob(repo/n)==pin,'HISTORICAL_DOCUMENT_IDENTITY')
        result['historical_source_pins']=HISTORY
        result['parser_fixture']=selfcheck()
        # Every actual RX collection log and build log must match the accepted
        # original ZIP; TX raw log identities already rechecked by role gate.
        for n,v in terminal['logs'].items():
            f=ld/('fcl_rx.'+n+'.log');need(ident(f)=={k:v[k] for k in ('bytes','sha256')} and v['acquisition_denied'] is False and v['unicode_error'] is False,'RX_RAW_LOG_IDENTITY')
        result['ledger_status']={'OBS3_ONE_USE':'CONSUMED_STOP','OBS3_MEM1_ONE_USE':'CONSUMED_STOP','OBS3_MEM1_RX1_ONE_USE':'CONSUMED_PASS'}
        allpaths={};result['source_audit']=source_screen(repo)
        stage='OFFLINE_ARTIFACTS'
        for role,w,collection,chip,tool,prefix,rev,capacity in (
            ('TX',tx,retained['collection'],0,'toolchain-xtensa-esp32','xtensa-esp32-elf',301,0x140000),
            ('RX',repo,terminal['rx_collection'],5,'toolchain-riscv32-esp','riscv32-esp-elf',4,0x200000)):
            rl='fcl_'+role.lower();folder=w/E/'.pio/build'/rl;paths={n:folder/n for n in NAMES};paths['boot_app0.bin']=core/'packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin';allpaths[role]=paths
            pins={n:ident(prod.alias_free(p)) for n,p in paths.items()};need(pins==collection['artifacts'] and (pins['firmware.bin']['bytes'],pins['firmware.bin']['sha256'])==APP[role],'ARTIFACT_FREEZE')
            r=dict(artifacts=pins,collection_log_hashes=collection['logs'],memory=terminal['retained_tx']['memory'] if role=='TX' else collection['memory'])
            result['roles'][role]=r
            buildlog=(root/'OBS3_MEM1_ONE_USE' if role=='TX' else ld)/(rl+'.build.log')
            logs=root/'OBS3_MEM1_TX_COLLECTION_RECOVERY_R1' if role=='TX' else ld
            r['build_log']=ident(buildlog)
            r['memory_reserve']=r['memory']['margin_bytes']
            need(r['memory_reserve']==(18456 if role=='TX' else 159792) and r['memory']['trace_bytes']==33376 and r['memory']['trace_in_bss'] is True,'STATIC_MEMORY_BINDING')
            # F01: only new allowed subprocess is objdump on the existing ELF.
            try:
                exe=core/'packages'/tool/'bin'/(prefix+'-objdump'+('.exe' if os.name=='nt' else ''))
                exe=off.alias_free(exe,allow_installed_hardlinks=True);need(exe.is_file(),'OBJDUMP_MISSING')
                raw=private/(role+'_objdump.log')
                with raw.open('xb') as f:
                    q=subprocess.run([str(exe),'-d','-C','-l',str(paths['firmware.elf'])],cwd=private,stdout=f,stderr=subprocess.STDOUT,timeout=180,check=False)
                r['objdump']=dict(tool=ident(exe),arguments=['-d','-C','-l','firmware.elf'],exit=q.returncode,raw_log=ident(raw))
                need(q.returncode==0 and raw.stat().st_size>0,'OBJDUMP_EXIT')
                mp=paths['firmware.map'].read_text(encoding='utf-8',errors='replace');graph=disasm_graph(raw.read_text(encoding='utf-8',errors='replace'),map_ranges(mp))
                # Verify linked candidate symbols against retained actual nm,
                # including required GPIO symbols. No additional nm run.
                nm=(logs/(rl+'.nm_demangled.log')).read_text(encoding='utf-8',errors='replace')
                nm_candidates=[]
                for line in nm.splitlines():
                    m=re.match(r'^\s*([0-9a-fA-F]+)\s+[tTwW]\s+(.+)$',line)
                    if m and ACT.search(m[2]):nm_candidates.append(dict(address=int(m[1],16),name=label(m[2])))
                nm_names=[v['name'] for v in nm_candidates]
                graph['retained_nm_candidates']=nm_candidates
                for name in (('gpio_set_level',) if role=='TX' else ('gpio_set_level','digitalWrite')):
                    need(any(name in x for x in nm_names),'RETAINED_NM_GPIO_MISSING')
                    need(any(name in x['name'] for x in graph['linked_candidates']) or any(name in x['target'] for x in graph['direct_calls']),'OBJDUMP_GPIO_UNRESOLVED')
                # Aliases at the same linked address are not missing functions.
                parsed_addresses={x['address'] for x in graph['linked_candidates']}|{x['target_address'] for x in graph['direct_calls']}
                graph['linked_names_missing_from_disassembly']=[v for v in nm_candidates if v['address'] not in parsed_addresses]
                # Application direct output/PWM edges require a STOP. The
                # complete reverse graph (including board input and SDK
                # wrappers) is returned for human call-site adjudication.
                direct_app=[x for x in graph['direct_calls']+graph['other_symbol_references'] if x['category'] in ('APPLICATION','APP_BOARD_INPUT') and re.search(r'(?i)gpio_set_level|digitalWrite|ledc|analogWrite|mcpwm|servo|rmt_(?:write|transmit)|dacWrite',x['target'])]
                graph['direct_application_output_edges']=direct_app
                graph['elf_pointer_references']=elf_pointer_refs(paths['firmware.elf'],nm_candidates,map_ranges(mp),chip)
                graph['unresolved_pointer_references']=sum(x['category'] in ('UNRESOLVED','APPLICATION','APP_BOARD_INPUT') for x in graph['elf_pointer_references'])
                graph['status']='CALLSITE_EVIDENCE_SA_REVIEW_REQUIRED'
                if direct_app or graph['unresolved_edges'] or graph['closure_truncated'] or graph['linked_names_missing_from_disassembly'] or graph['unresolved_pointer_references']:
                    graph['status']='STOP_UNRESOLVED_CALLSITE';result['blockers'].append(role+'_F01_UNRESOLVED_CALLSITE')
                write(shared/(role+'_F01_callsites.json'),graph);r['F01']=graph['status']
            except Exception as exc:
                r['F01']='STOP';result['blockers'].append(role+'_F01_'+type(exc).__name__);r['F01_failure']=failure(exc)
            # F02 independent pure checks, regardless of callsite review status.
            try:
                app=image_extended(old,paths['firmware.bin'],True,chip,rev);boot=image_extended(old,paths['bootloader.bin'],False,chip,rev)
                part=partition_extended(old,paths['partitions.bin']);ota=ota_support(paths['boot_app0.bin'])
                configs,sdkarchive=sdk_config(core,'esp32' if role=='TX' else 'esp32c3',buildlog)
                mp=paths['firmware.map'].read_text(encoding='utf-8',errors='replace').replace('\\','/').lower()
                need(str(sdkarchive).replace('\\','/').lower() in mp,'SDK_LINK_PROVENANCE')
                app0=next(x for x in part if x['name']=='app0');need(app0['type']==0 and app0['subtype']==16 and app0['offset']==0x10000,'GENERATED_APP0')
                end=0x10000+((app['image_bytes']+4095)//4096)*4096
                need(end==(0xcc000 if role=='TX' else 0xc7000) and end<=0x10000+capacity,'HISTORICAL_APP_RANGE')
                bootmatch=pins['bootloader.bin']['sha256']==HIST_BOOT[role];partmatch=pins['partitions.bin']['sha256']==HIST_PART;otamatch=pins['boot_app0.bin']['sha256']==HIST_OTA
                # RX historically installed table is different from generated
                # table; latest CR002 replaced bootloader with the pinned
                # IDF4.4.7 build. It did not rewrite table or OTA metadata.
                sec_review=any(any(x['values'][k] not in (0,'NOT_DEFINED_AS_NUMERIC') for k in ('CONFIG_SECURE_BOOT','CONFIG_SECURE_BOOT_V2_ENABLED','CONFIG_SECURE_FLASH_ENC_ENABLED','CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK','CONFIG_BOOTLOADER_APP_SECURE_VERSION')) for x in configs)
                # Document actual historical RX layout explicitly, not the
                # generated dual-slot partition bytes in the current build.
                historic_rx=[dict(name=n,type=t,subtype=u,offset=o,size=z,flags=0) for n,t,u,o,z in (
                    ('nvs',1,2,0x9000,0x5000),('otadata',1,0,0xe000,0x2000),('app0',0,16,0x10000,0x200000),('spiffs',1,0x82,0x210000,0x1e0000),('coredump',1,3,0x3f0000,0x10000))]
                historic=part if role=='TX' and partmatch else historic_rx if role=='RX' else []
                need(historic and all(not (x['offset']<end and 0x10000<x['offset']+x['size']) or x['name']=='app0' for x in historic),'HISTORICAL_RANGE_OVERLAP')
                # Old IDF bootloader images may not expose a boot descriptor.
                # Extract a version only when actually present and printable.
                bb=paths['bootloader.bin'].read_bytes();boot_desc=None
                if len(bb)>=112 and bb[32]==0x50:
                    fields=re.findall(rb'v[0-9]+\.[0-9]+\.[0-9]+(?:[-a-zA-Z0-9.]+)?',bb[32:256])
                    if len(fields)==1:boot_desc=fields[0].decode('ascii')
                boot['descriptor_sdk_version_if_present']=boot_desc
                boot['sdk_provenance']='Pinned SDK and matching historical support image; descriptor absence is not proof of configuration'
                r['F02_evidence']=dict(app=app,bootloader=boot,generated_partitions=part,generated_partition_md5='PASS',historical_layout=historic,generated_layout_is_not_current_device=True,support_ota_records=ota,bootloader_matches_historical_candidate=bootmatch,generated_partition_matches_historical_dual=partmatch,support_ota_matches_historical_document=otamatch,
                  historical_app_slots=2 if role=='TX' else 1,historical_app0_offset=0x10000,historical_app0_capacity=capacity,sector_range=[0x10000,end],sector_count=(end-0x10000)//4096,remaining_historical_capacity=0x10000+capacity-end,
                  historical_ota='seq1 UNDEFINED, CRC valid, selects ota_0 under reference IDF; not observed current',bootloader_sdk_basis='Exact generated support-image match with TASK001 TX or CR002 RX historical IDF4.4.7 candidate; header overrides/on-flash bytes not independently attested',sdk_config=configs,sdk_link_provenance=True,
                  current_efuse='NOT_OBSERVED',current_ota='NOT_OBSERVED',current_layout='NOT_OBSERVED',rollback='Not guaranteed; RX single slot/no full backup. App SDK macro observations are not installed bootloader configuration.')
                r['F02']='DOCUMENTARY_COMPATIBILITY_REVIEW_REQUIRED'
                if not (bootmatch and partmatch and otamatch) or sec_review:
                    r['F02']='STOP_BOOT_CHAIN_REVIEW';result['blockers'].append(role+'_F02_BOOT_OR_SECURITY')
            except Exception as exc:
                r['F02']='STOP';r['F02_failure']=failure(exc);result['blockers'].append(role+'_F02_'+type(exc).__name__)
        result['artifact_identity_count']=sum(len(x['artifacts']) for x in result['roles'].values())
        stage='DEPLOYMENT_PROPOSAL'
        try:tools=deployment_tools(core)
        except Exception as exc:tools=dict(status='STOP_TOOL_IDENTITY',failure=failure(exc));result['blockers'].append('DEPLOYMENT_TOOL_IDENTITY')
        proposal=dict(schema='TASK004_I2_DEPLOYMENT_PROPOSAL_ONLY',status='HELD_NO_AUTHORITY',order=['RX','TX'],roles=roles,tools=tools,
            write_plan={k:dict(role=k,chip='esp32' if k=='TX' else 'esp32c3',historical_port='COM5' if k=='TX' else 'COM3',historical_baud=57600 if k=='TX' else 115200,app=APP[k][1],bytes=APP[k][0],offset=65536,erase_range=[65536,0xcc000 if k=='TX' else 0xc7000],artifact_path=str((tx if k=='TX' else repo)/E/'.pio/build'/('fcl_'+k.lower())/'firmware.bin'),flash_mode='dio',flash_freq='40m',flash_size='4MB',before='no_reset',after='no_reset',max_launches=1) for k in ('RX','TX')},
            prerequisites=['SA final F01/F02 acceptance','Separate explicit Owner digest-bound deployment GO and RX risk acceptance','Exact current device/port identity and safe USB-only bench; no actuator/PCB/2S','Revalidate exact tool and artifact identities before future one-use launch','RX write and exact ready/banner verification before TX'],
            risk='RX sole OTA app0, no full backup, no guaranteed rollback/restore; prior waiver not transferable. Current eFuse/boot metadata/device state unknown. TX backup historical only.',
            one_use_proposal=dict(schema='PROPOSED_NOT_ISSUED',fields=['role','build_sha','binary_sha256','bytes','write_range','tool_identity','port_identity','SA_review','Owner_GO','max_launches'],consume='exclusive create before each role launch; consumed even failure; no retry or reuse',release_issued=False,receipt_issued=False),
            prohibited=['bootloader/partition/OTA/NVS/eFuse writes','erase-all','force','restore/readback/reprovision','retry','actuator operation'])
        # Actual immutable held plan for all permissible reset policies; do not
        # choose current USB topology or issue any I3 authorization.
        plans=[]
        for t in ('same_handle','reenumerate'):
            for x in ('same_handle','reenumerate'):
                modes=dict(TX=t,RX=x);plan=op.held_plan(modes);plans.append(dict(reset_modes=modes,plan=plan,plan_sha256=prod.digest(plan)))
        proposal['held_i3']=dict(status='HELD',runner_blob=blob(repo/E/'test/obs_cr/obs_operator.py'),roles=roles,plans=plans,selected_reset_policy='NOT_AUTHORIZED',port_identity_fields=sorted(op.IDENTITY_FIELDS),source_sha256=prod.digest(prod.collect_source(repo,RX)),
            i2_acceptance_fields=['schema','head','status','rx_single_slot_risk_accepted','roles'],
            release_fields=['schema','scope','head','tree','source_sha256','roles','ports','reset_modes','plan_sha256','i2_sha256','os_open_behavior_accepted','sa_review','owner_go'],
            receipt_fields=['schema','status','release_sha256','head'],canonical_files=['I2_ARTIFACT_ACCEPTANCE.json','I3_EXTERNAL_RELEASE.json','I3_RECEIPT.json','I3_ONE_USE'],
            physical_gates=['B4 runtime heap/stack/timing/UART/RF/service','passive old-session exposure','strict normal capture >=10s and >=95% unique exact acceptance','RX tick <=10ms, STOP <=50ms, stale <=500ms','no unintended virtual output/rearm','exact role-specific FC_LINK_V1 banners'],release_issued=False,receipt_issued=False,lease_issued=False)
        write(shared/'deployment_held_proposal.json',proposal)
        stage='FINAL_PRESERVATION'
        need(histories()==protected,'HISTORICAL_LEDGER_MUTATION')
        for k,paths in allpaths.items():need({n:ident(p) for n,p in paths.items()}==result['roles'][k]['artifacts'],'ARTIFACT_MUTATION')
        for w,h,t in ((repo,RX,RT),(tx,TX,TT)):need(git(w,'rev-parse','HEAD')==h and git(w,'rev-parse','HEAD^{tree}')==t and not git(w,'status','--porcelain','--untracked-files=all'),'FINAL_SOURCE_IDENTITY')
        result['preservation']='MATCH';result['status']='STOP_OFFLINE_REVIEW_HELD' if result['blockers'] else 'OFFLINE_EVIDENCE_COMPLETE_SA_REVIEW_REQUIRED';rc=1 if result['blockers'] else 0
    except BaseException as exc:
        result.update(stop_stage=stage,failure=failure(exc));rc=1
    finally:
        if protected is not None and result.get('preservation')!='MATCH':
            try:
                result['ledger_preservation_on_stop']='MATCH' if histories()==protected else 'MISMATCH'
            except Exception:result['ledger_preservation_on_stop']='NOT_VERIFIED'
        result['outer_exit']=rc;write(shared/'terminal.json',result)
        files=sorted(shared.glob('*.json'));write(shared/'handoff_sha256.json',{p.name:ident(p) for p in files})
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(shared.glob('*.json')):z.write(p,p.name)
        print('I2_FINAL_OFFLINE_STATUS='+result['status'],flush=True);print('ARTIFACT_IDENTITIES='+str(result.get('artifact_identity_count',0)),flush=True)
        for k,v in result['roles'].items():print(k+'_F01='+v.get('F01','NOT_RUN')+'; '+k+'_F02='+v.get('F02','NOT_RUN'),flush=True)
        if 'stop_stage' in result:print('STOP_STAGE='+result['stop_stage']+'; '+result['failure']['predicate'],flush=True)
        print('HARDWARE_OPERATIONS=0; TARGET_BUILDS=0; FLASH_AUTHORITY=0; I2_DEPLOYMENT=HELD; I3=HELD',flush=True)
        print('HANDOFF_ZIP='+str(archive),flush=True)
    return rc
def failure(exc):
    msg=str(exc);safe=msg if re.fullmatch(r'[A-Z0-9_]{3,80}',msg) else 'PRIVATE_DETAIL_WITHHELD'
    frames=[dict(module=Path(x.filename).name,function=x.name,line=x.lineno) for x in traceback.extract_tb(exc.__traceback__) if Path(x.filename).name in ('<stdin>','task004_i2_final_offline.py','obs3_production.py','obs3_rx1_lineage.py','obs3_offline.py','obs3_admission.py','qualify_i2.py')]
    return dict(type=type(exc).__name__,predicate=safe,frames=frames[-8:])
if __name__=='__main__':raise SystemExit(main())
