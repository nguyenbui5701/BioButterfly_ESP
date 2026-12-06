"""FCF-V1 Section 51: one bounded USB-only deployment and practical check.
No builds, historic host retests, firmware modifications or automatic retries.
Owner physical GO is separate from launcher preparation. No servo/PCB/2S.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from types import SimpleNamespace
import zipfile
import traceback
import struct

HEAD="ed5fa54cd0ce288271bbfa07cab655c532048e54"
RX="ded169f05c45ddfba8af470239d025de0beb489e"
TX="ae3fca660d1dcb165e7fa25c85c16bc69102da9f"
E=Path("experiments/flight_virtual_bench")
APPS={"RX":(757344,"3d0807c9ed3b98c9523d4a9d96887a992a0321005b4253fdd95ed338a36bbb87",823296,"esp32c3","COM3",115200,"4.5.1"),
      "TX":(774816,"cca61d4f3969b0876cf6d73381ba93af16b44ce02c68f34ceef082bfcc0017c9",843776,"esp32","COM5",57600,"4.8.1")}
RECEIPT_PIN=dict(bytes=2246,sha256="8d449ba98b607c17743d67f0a739335937b9592750ac2749161c45d50a3ed2e8")
LOG_PIN=dict(bytes=255,sha256="34e9db25ae2efe1259d75921e08d11c8ffa9b30eb3af4f6b72ed2981fc4fc094")
MAX_RAW=1024*1024

def need(ok,why):
    if not ok:raise ValueError(why)
def ident(p):
    return dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def write(p,v):
    with p.open("x",encoding="utf-8") as f:
        json.dump(v,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args],timeout=30).decode().strip()
def blob(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def progress(s):
    print("[FCF] "+s,flush=True)
def mac_from_config(data,role):
    name=role.lower().encode()+b"_mac"
    matches=re.findall(rb"\b"+name+rb"\s*\[\s*(?:6)?\s*\]\s*=\s*\{([^{}]*)\}",data)
    need(len(matches)==1,"PRIVATE_MAC_SCHEMA")
    values=matches[0].strip().rstrip(b",").split(b",")
    need(len(values)==6 and all(re.fullmatch(rb"\s*(?:0[xX][0-9a-fA-F]{1,2}|[0-9]{1,3})\s*",x) for x in values),"PRIVATE_MAC_SHAPE")
    ints=[int(x.strip(),16 if x.strip().lower().startswith(b"0x") else 10) for x in values]
    need(all(0<=n<=255 for n in ints) and any(ints) and not ints[0]&1,"PRIVATE_MAC_INVALID")
    return bytes(ints)
def app_check(path,role):
    size,digest,end,*_=APPS[role]
    need(path.is_file() and not path.is_symlink() and ident(path)==dict(bytes=size,sha256=digest),"APP_IDENTITY_"+role)
    need(65536+((size+4095)//4096)*4096==end,"APP_RANGE_"+role)
def identity(meta):
    need(set(meta)=={"port","vid","pid","serial","location","interface"},"PORT_METADATA")
    need(bool(re.fullmatch(r"COM[1-9][0-9]{0,3}",meta["port"].upper())) and type(meta["vid"]) is int and 0<meta["vid"]<=65535 and type(meta["pid"]) is int and 0<meta["pid"]<=65535,"PORT_USB_IDENTITY")
    need(isinstance(meta["location"],str) and bool(meta["location"]),"PORT_USB_LOCATION")
    need(all(meta[k] is None or isinstance(meta[k],str) and bool(meta[k]) for k in ("serial","interface")),"PORT_USB_FIELDS")
def tool_env():
    env={k:v for k,v in os.environ.items() if k.upper() not in ("PYTHONPATH","PYTHONHOME","PYTHONSTARTUP") and not k.upper().startswith("ESPTOOL_")}
    env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1")
    return env

def verify_write(raw,role):
    s=raw.decode("utf-8",errors="replace").replace("\r","\n")
    size,digest,end,*_=APPS[role]
    ranges=[(int(a,16),int(b,16)) for a,b in re.findall(r"Flash will be erased from (0x[0-9a-fA-F]+) to (0x[0-9a-fA-F]+)",s)]
    writes=[(int(n),int(a,16)) for n,a in re.findall(r"Wrote (\d+) bytes(?: \(\d+ compressed\))? at (0x[0-9a-fA-F]+)",s)]
    need(ranges==[(0x10000,end-1)],"WRITE_ERASE_RANGE")
    need(writes==[(size,0x10000)],"WRITE_BYTE_COUNT")
    need(s.count("Hash of data verified.")==1,"WRITE_HASH_VERIFICATION")
    need(s.count("TASK004_SAME_CONNECTION_GUARD_PASS")==1,"WRITE_DEVICE_GUARD")
    return dict(bytes=size,offset=0x10000,erase_range=[0x10000,end],sectors=(end-0x10000)//4096,tool_data_hash_verified=True,same_connection_device_guard=True)
CHILD=r"""
import hashlib,json,os,re,sys,struct
from pathlib import Path
q=json.loads(sys.stdin.read())
sys.path.insert(0,q["module_parent"])
import esptool
def need(x,why="CHILD_SCOPE"):
    if not x:
        print("TASK004_CHILD_STOP="+why,flush=True)
        raise RuntimeError(why)
need(str(Path(esptool.__file__).resolve())==q["module_file"],"MODULE_ORIGIN")
def installed_rx_table():
    # Exact historical CR001 sector: five entries, flags zero, MD5, erased padding.
    rows=((1,2,0x9000,0x5000,b'nvs'),(1,0,0xe000,0x2000,b'otadata'),
          (0,0x10,0x10000,0x200000,b'app0'),(1,0x82,0x210000,0x1e0000,b'spiffs'),
          (1,3,0x3f0000,0x10000,b'coredump'))
    b=b''.join(struct.pack('<HBBII16sI',0x50aa,t,s,o,n,label,0) for t,s,o,n,label in rows)
    b+=b'\xeb\xeb'+b'\xff'*14+hashlib.md5(b).digest()
    return b+b'\xff'*(4096-len(b))

def installed_layout(role,table,end,generated_sha):
    need(len(table)==4096,'DEVICE_PARTITION_LENGTH')
    if role=='RX':
        need(table==installed_rx_table(),'DEVICE_RX_HISTORICAL_LAYOUT')
        need(0x10000<end<=0x210000 and end%4096==0,'DEVICE_RX_APP_RANGE')
    elif role=='TX':
        need(hashlib.sha256(table[:3072]).hexdigest()==generated_sha,'DEVICE_TX_PARTITION_LAYOUT')
        need(0x10000<end<=0x150000 and end%4096==0,'DEVICE_TX_APP_RANGE')
    else:raise ValueError('DEVICE_ROLE')

need(esptool.__version__==q["version"],"MODULE_VERSION")
need(q["role"] in ("RX","TX"))
expected=bytes.fromhex(q["mac"])
def device(esp):
    need(not esp.secure_download_mode,"SECURE_DOWNLOAD_MODE")
    need(esp.CHIP_NAME==("ESP32-C3" if q["role"]=="RX" else "ESP32"),"DEVICE_CHIP")
    desc=esp.get_chip_description()
    need(bool(re.fullmatch(r"ESP32-C3 \(revision v0\.4\)" if q["role"]=="RX" else r"ESP32-D0WD-V3 \(revision v3\.1\)",desc)),"DEVICE_REVISION")
    need(bytes(esp.read_mac())==expected,"PRIVATE_MAC_MISMATCH")
    # JEDEC capacity byte: 0x16 = 4 MiB.
    need(((esp.flash_id()>>16)&255)==0x16,"DEVICE_FLASH_CAPACITY")
    need(str(esp._port.port).upper()==q["port"].upper(),"DEVICE_PORT")
base=["--chip",q["chip"],"--port",q["port"],"--baud",str(q["baud"]),"--before","no_reset","--after","no_reset"]
original=esptool.write_flash
called=False
def guarded_write(esp,args):
    global called
    need(not called,"WRITE_REENTRY")
    called=True
    device(esp)
    need(args.operation=="write_flash" and args.before==args.after=="no_reset","WRITE_OPERATION")
    need(args.flash_mode=="dio" and args.flash_freq=="40m" and args.flash_size=="4MB","WRITE_FLASH_PARAMETERS")
    need(not args.force and not args.erase_all and not args.encrypt and not args.encrypt_files,"WRITE_PROHIBITED_FLAGS")
    need(len(args.addr_filename)==1,"WRITE_IMAGE_COUNT")
    offset,f=args.addr_filename[0]
    need(offset==65536 and Path(f.name).resolve()==Path(q["app"]).resolve(),"WRITE_APP_ADDRESS")
    f.seek(0);b=f.read();f.seek(0)
    need(len(b)==q["bytes"] and hashlib.sha256(b).hexdigest()==q["sha256"],"WRITE_APP_BYTES")
    need(q["end"]==65536+((len(b)+4095)//4096)*4096,"WRITE_APP_RANGE")
    need(not esp.get_secure_boot_enabled() and not esp.get_flash_encryption_enabled(),"DEVICE_FLASH_SECURITY")
    # Read ONLY the partition table, not NVS, keys, app or entire flash.
    need(esp.IS_STUB,"PARTITION_READ_STUB_REQUIRED")
    table=esp.read_flash(0x8000,4096)
    installed_layout(q["role"],table,q["end"],q["partition_sha256"])
    print("TASK004_DEVICE_SECURITY_LAYOUT_PASS",flush=True)
    print("TASK004_SAME_CONNECTION_GUARD_PASS",flush=True)
    return original(esp,args)
esptool.write_flash=guarded_write
esptool.main(base+["write_flash","-z","--flash_mode","dio","--flash_freq","40m","--flash_size","4MB","0x10000",q["app"]])
"""

def enumerate_ports(list_ports):
    return [dict(port=p.device,vid=p.vid,pid=p.pid,serial=p.serial_number,location=p.location,interface=p.interface) for p in list_ports.comports()]
def select_port(list_ports,port,op):
    a=[p for p in enumerate_ports(list_ports) if p["port"].upper()==port.upper()]
    need(len(a)==1,"PORT_NOT_UNIQUE")
    op.identity(a[0])
    return a[0]
def topology(list_ports,bound):
    a=[p for p in enumerate_ports(list_ports) if p["location"]==bound["location"]]
    need(len(a)<=1,"USB_TOPOLOGY_AMBIGUOUS")
    if not a:return None
    m=a[0]
    need(m["vid"]==bound["vid"] and (not m["serial"] or not bound["serial"] or m["serial"]==bound["serial"]),"USB_TOPOLOGY_SUBSTITUTED")
    return m
def check_write_identity(raw,role,expected):
    s=raw.decode("utf-8",errors="replace").replace("\r","\n")
    need("esptool.py v"+APPS[role][6] in s,"TOOL_VERSION_LOG")
    desc=r"Chip is ESP32-C3 \(revision v0\.4\)" if role=="RX" else r"Chip is ESP32-D0WD-V3 \(revision v3\.1\)"
    need(re.search(desc,s) is not None,"CHIP_REVISION_LOG")
    macs=re.findall(r"(?im)^MAC:\s*([0-9a-f]{2}(?::[0-9a-f]{2}){5})\s*$",s)
    need(bool(macs) and all(bytes.fromhex(x.replace(":",""))==expected for x in macs),"DEVICE_MAC_LOG")
def failure_text(raw):
    # Public diagnostics are deliberately allowlisted; raw output stays local.
    s=raw.decode("utf-8",errors="replace")
    for phrase in ("No serial data received","Failed to connect","Invalid head of packet","Wrong boot mode","Could not open","PermissionError","Timed out"):
        if phrase.lower() in s.lower():return phrase
    m=re.findall(r"(?m)^TASK004_CHILD_STOP=([A-Z0-9_]{3,60})\s*$",s)
    return m[-1] if m else "See private write log"


def say(s):print("[FCF] "+s,flush=True)

def confirm(s):
    need(input(s+" [Enter=đã thực hiện, nhập STOP để dừng]: ").strip()=="","OPERATOR_STOP")

def check_file(p,pin):
    need(p.is_file() and not p.is_symlink() and ident(p)==pin,"LOCAL_ARTIFACT_IDENTITY")

def source_file(repo,name):
    rel=Path(name)
    need(not rel.is_absolute() and '..' not in rel.parts and rel.suffix=='.py',"SOURCE_FILE_PATH")
    p=repo/rel
    need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(repo.resolve()),"SOURCE_FILE_PATH")
    spec=HEAD+':'+rel.as_posix()
    expected=subprocess.check_output(['git','-C',str(repo),'cat-file','blob',spec],timeout=30)
    need(blob(expected)==git(repo,'rev-parse',spec),"SOURCE_GIT_BLOB")
    b=p.read_bytes()
    # Git for Windows may materialize canonical LF blobs as CRLF. Admit
    # only exact bytes or the exact deterministic checkout transformation.
    if b!=expected and not (b'\r' not in expected and b==expected.replace(b'\n',b'\r\n')):
        say('Source mismatch: '+rel.as_posix())
        raise ValueError('SOURCE_FILE_PIN')
    return p

def run_read(args,log,cwd=None):
    with log.open("xb") as f:
        p=subprocess.run([str(x) for x in args],cwd=cwd,env=tool_env(),stdout=f,stderr=subprocess.STDOUT,timeout=180)
    need(p.returncode==0 and log.stat().st_size>0,"READONLY_TOOL_EXIT")
    return log.read_bytes()

def partitions(b,end):
    need(len(b)==3072,"PARTITION_TABLE_SIZE")
    rows=[];md5=False
    for i in range(0,len(b),32):
        x=b[i:i+32]
        if x[:2]==b"\xeb\xeb":
            need(x[:16]==b"\xeb\xeb"+b"\xff"*14 and x[16:]==hashlib.md5(b[:i]).digest(),"PARTITION_MD5")
            need(b[i+32:]==b"\xff"*(len(b)-i-32),"PARTITION_PADDING")
            md5=True;break
        need(x[:2]==b"\xaa\x50","PARTITION_MAGIC")
        _,typ,sub,off,n,label,flags=struct.unpack("<HBBII16sI",x)
        need(n>0 and off>=0x9000 and off%4096==0 and n%4096==0 and off+n<=0x400000,"PARTITION_BOUNDS")
        rows.append((typ,sub,off,n,flags))
    need(md5 and rows,"PARTITION_MD5_MISSING")
    ordered=sorted(rows,key=lambda r:r[2])
    need(all(a[2]+a[3]<=b[2] for a,b in zip(ordered,ordered[1:])),"PARTITION_OVERLAP")
    app=[r for r in rows if r[0]==0 and r[2]==0x10000]
    need(len(app)==1 and app[0][4]==0 and end<=app[0][2]+app[0][3],"APP_OUTSIDE_PARTITION")
    return dict(offset=app[0][2],capacity=app[0][3],type=app[0][0],subtype=app[0][1],sha256=hashlib.sha256(b).hexdigest())

def check_image(raw,role):
    t=raw.decode("utf-8",errors="replace").replace("\0","")
    chip=5 if role=="RX" else 0
    need(re.search(r"(?m)^Chip ID: "+str(chip)+r"(?: \([^\n]+\))?\s*$",t) is not None,"APP_CHIP_ID")
    need(re.search(r"(?m)^Checksum: 0x[0-9a-fA-F]+ \(valid\)\s*$",t) is not None,"APP_CHECKSUM")
    need(re.search(r"(?m)^Validation hash: [0-9a-fA-F]{64} \(valid\)\s*$",t) is not None,"APP_VALIDATION_HASH")
    need(re.search(r"(?m)^ESP-IDF: v?4\.4\.7(?:-dirty)?\s*$",t) is not None,"APP_SDK")
    need(re.search(r"(?m)^Flash mode: DIO\s*$",t) is not None and re.search(r"(?m)^Flash freq: 40m\s*$",t,re.I|re.M) is not None,"APP_FLASH_MODE")
    need(re.search(r"(?m)^Flash size: 4MB\s*$",t) is not None,"APP_FLASH_SIZE")

def artifact_admission(base,private,report):
    work=base/"BioButterfly_ESP_FCF_V1_1615357"
    need(git(work,"rev-parse","HEAD")==HEAD and not git(work,"status","--porcelain","--untracked-files=all"),"FCF_EXACT_WORKTREE")
    built=base/"TASK004_FCF_V1_ed5fa54cd0ce"
    check_file(built/"terminal.json",RECEIPT_PIN)
    v=json.loads((built/"terminal.json").read_bytes())
    need(v["head"]==HEAD and v["host"]=="PASS" and v["status"]=="BUILDS_COMPLETE_PENDING_SA_ARTIFACT_REVIEW" and v["flash"]==v["hardware"]=="NOT_RUN" and set(v["builds"])=={"fcl_tx","fcl_rx"},"BUILD_RECEIPT")
    check_file(built/"host.log",LOG_PIN)
    need(v["host_log"]==LOG_PIN and v["retained_host"]["host_log_sha256"]==LOG_PIN["sha256"],"HOST_RECEIPT")
    old=base/("BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_"+RX[:7])
    oldtx=base/("BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_"+TX[:7])
    need(git(old,"rev-parse","HEAD")==RX and git(oldtx,"rev-parse","HEAD")==TX,"I2_LINEAGE")
    common=Path(git(work,"rev-parse","--path-format=absolute","--git-common-dir"))/"task004_private"
    ledger=common/"OBS3_MEM1_RX1_ONE_USE"
    ctx=json.loads((ledger/"context.json").read_bytes());rc=json.loads((ledger/"receipt.json").read_bytes())
    need(ctx["head"]==rc["head"]==RX and Path(ctx["repo"]).resolve()==old.resolve() and rc["admission_sha256"]=="cfbd41efa6855f3810cf990e58c10afe115759406bc1b3e5ac04976afeddb2ce","PRIVATE_LINEAGE")
    prior=Path(ctx["prior"])/E/"evidence/local/I1_R2/receipt.json"
    need(ident(prior)["sha256"]==rc["prior_receipt_sha256"],"PRIVATE_RECEIPT")
    pins=json.loads(prior.read_bytes())["private_hashes"]
    need(set(pins)=={"include/local_config.h","include/fc_app_key.h"},"PRIVATE_INVENTORY")
    for name,pin in pins.items():
        for root in (work,old,oldtx):
            f=root/E/name
            need(f.is_file() and not f.is_symlink() and ident(f)["sha256"]==pin,"PRIVATE_PAIR_PIN")
    config=(work/E/"include/local_config.h").read_bytes()
    macs={r:mac_from_config(config,r) for r in APPS}
    need(macs["RX"]!=macs["TX"],"PRIVATE_PAIR_COLLISION")
    # Reuse admitted tools, not a rebuild, package resolution or prior tests.
    core=Path(ctx["core"]).resolve();offline=common/"OBS3_MEM1_ADMISSION"
    m=json.loads((offline/"OBS3_OFFLINE_ENV.json").read_bytes())
    need(m["head"]==TX and Path(m["core"]).resolve()==core,"OFFLINE_RECEIPT")
    py=Path(m["tools"]["python"]["path"])
    need(py.is_file() and ident(py)["sha256"]==m["tools"]["python"]["sha256"],"BUILD_PYTHON_PIN")
    scripts=work/E/"test/obs_cr"
    tracked=set()
    for line in git(work,"ls-tree","-r",HEAD,"--",(E/"test/obs_cr").as_posix()).splitlines():
        name=line.split("\t",1)[1]
        if name.endswith(".py"):source_file(work,name);tracked.add((work/name).resolve())
    need(all(f.resolve() in tracked for f in scripts.rglob("*.py")),"UNTRACKED_TOOL_SOURCE")
    script=r'''
import json,os,sys,subprocess
from pathlib import Path
scripts,offline,core,head=sys.argv[1:]
sys.path.insert(0,scripts)
os.environ.pop("GIT_LFS_PATH",None);os.environ["GIT_OPTIONAL_LOCKS"]="0"
from obs3_offline import collect_offline,reject_overrides
reject_overrides(Path(core))
def run(args):
    return subprocess.check_output([str(x) for x in args],stderr=subprocess.STDOUT,timeout=120).decode("utf-8")
collect_offline(Path(offline),head,Path(core),lambda p:json.loads(Path(p).read_bytes()),run)
print("FCF_INSTALLED_TOOL_IDENTITY_PASS")
'''
    raw=run_read([py,"-I","-B","-X","utf8","-c",script,scripts,offline,core,TX],private/"tool_identity.log")
    need(b"FCF_INSTALLED_TOOL_IDENTITY_PASS" in raw,"TOOL_IDENTITY_PASS")
    viewer_path=source_file(work,E/"viewer/virtual_butterfly.py")
    parser=SimpleNamespace(__name__="fcf_viewer",__file__=str(viewer_path))
    exec(compile(viewer_path.read_bytes(),str(viewer_path),"exec"),parser.__dict__)
    mp=source_file(work,E/"test/obs_cr/obs3_rx1_lineage.py")
    mem=SimpleNamespace(__name__="fcf_memory",__file__=str(mp))
    exec(compile(mp.read_bytes(),str(mp),"exec"),mem.__dict__)
    modules={"RX":(core/"packages/tool-esptoolpy/esptool/__init__.py").resolve()}
    origin=subprocess.check_output([sys.executable,"-B","-X","utf8","-c","import importlib.util; print(importlib.util.find_spec('esptool').origin)"],cwd=str(Path(sys.executable).parent),env=tool_env(),timeout=30).decode().strip()
    modules["TX"]=Path(origin).resolve()
    for f in modules.values():need(f.is_file() and f.name=="__init__.py" and f.parent.name=="esptool","ESPTOOL_MODULE")
    need(ident(modules["RX"].parent.parent/"esptool.py")["sha256"]=="a0fd5aa56a85907d137f945cbd777f1d581677cb846319fb1234af021e676753","RX_TOOL_SCRIPT")
    folder=modules["TX"].parent
    files={x.relative_to(folder).as_posix():ident(x) for x in sorted(folder.rglob("*")) if x.is_file() and "__pycache__" not in x.parts}
    need(hashlib.sha256(json.dumps(files,sort_keys=True,separators=(",",":")).encode()).hexdigest()=="684cbb6d4327a2085e13279d853d77cca187463c242b1eb0ef2a40c46719fd1a","TX_TOOL_PACKAGE")
    apps={};tables={}
    for role in ("RX","TX"):
        name="fcl_"+role.lower();d=work/E/".pio/build"/name;row=v["builds"][name]
        need(row["status"]=="BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED","ROLE_BUILD_RECEIPT")
        size,digest,end,chip,_,_,_=APPS[role]
        app=d/"firmware.bin";app_check(app,role);check_file(app,row["app"])
        check_file(d/"firmware.elf",row["elf"]);check_file(d/"firmware.map",row["map"]);check_file(built/(name+".log"),row["log"])
        need(row["app_range"]==[65536,end] and HEAD.encode() in app.read_bytes(),"APP_BUILD_BINDING")
        # Actual ELF image and IDF metadata using installed esptool 4.5.1.
        tool=modules["RX"].parent.parent/"esptool.py"
        raw=run_read([sys.executable,"-E","-s","-B",tool,"--chip",chip,"image_info","--version","2",app],private/(role+".image.log"))
        check_image(raw,role)
        part=d/"partitions.bin";b=part.read_bytes();partinfo=partitions(b,end)
        prior_part=(old if role=="RX" else oldtx)/E/".pio/build"/name/"partitions.bin"
        prior_pin=(json.loads((ledger/"fcl_rx.collection").read_bytes())["artifacts"]["partitions.bin"] if role=="RX" else {"bytes":3072,"sha256":"148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1"})
        check_file(prior_part,prior_pin);check_file(part,prior_pin)
        toolname,prefix=("toolchain-riscv32-esp","riscv32-esp-elf") if role=="RX" else ("toolchain-xtensa-esp32","xtensa-esp32-elf")
        nm=core/"packages"/toolname/"bin"/(prefix+"-nm.exe")
        symbols=run_read([nm,"-S","-C","--defined-only",d/"firmware.elf"],private/(role+".nm.log"))
        a,n=mem.trace_symbol(symbols);ram=mem.map_memory((d/"firmware.map").read_bytes())
        need(ram["margin_bytes"]>=8192 and n<=33408 and any(x["section"]==".dram0.bss" and x["address"]<=a and a+n<=x["end"] for x in ram["sections"]),"ACTUAL_STATIC_DRAM_MARGIN")
        report["artifacts"][role]=dict(app=row["app"],elf=row["elf"],map=row["map"],log=row["log"],range=[65536,end],partition=partinfo,static_dram_margin=ram["margin_bytes"],trace_bytes=n,chip=chip,sdk="4.4.7")
        apps[role]=app;tables[role]=partinfo["sha256"]
        say(role+" artifact PASS; static DRAM margin="+str(ram["margin_bytes"])+" bytes")
    return work,apps,tables,macs,modules,parser

def select(list_ports,role,excluded=None):
    for _ in range(3):
        candidates=[x for x in enumerate_ports(list_ports) if x["vid"] is not None and x["location"] and (excluded is None or (x["port"]!=excluded["port"] and x["location"]!=excluded["location"]))]
        say("Cổng khả dụng: "+", ".join(x["port"] for x in candidates))
        port=input("COM "+role+" (trước đây "+APPS[role][4]+"): ").strip().upper()
        found=[x for x in candidates if x["port"].upper()==port]
        if len(found)==1:identity(found[0]);return found[0]
        say("Cổng không hợp lệ hoặc là cổng board còn lại. Chưa ghi flash.")
    raise ValueError("PORT_SELECTION_EXHAUSTED")

def open_serial(serial,dev):
    s=serial.Serial(port=None,baudrate=115200,timeout=0,write_timeout=1,exclusive=True)
    s.dtr=False;s.rts=False;s.port=dev["port"];s.open()
    try:need(not s.dtr and not s.rts,"SERIAL_CONTROL_LINES")
    except BaseException:s.close();raise
    return s

def current_device(list_ports,bound,mac,seconds=20):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        a=[p for p in enumerate_ports(list_ports) if p["vid"] is not None and (p["location"]==bound["location"] or (p["serial"] and re.sub("[:-]","",p["serial"]).lower()==mac.hex()))]
        need(len(a)<=1,"USB_TOPOLOGY_AMBIGUOUS")
        if a:
            d=a[0];identity(d);need(d["vid"]==bound["vid"] and (not d["serial"] or not bound["serial"] or d["serial"]==bound["serial"] or re.sub("[:-]","",d["serial"]).lower()==mac.hex()),"USB_IDENTITY_CHANGED")
            return d
        time.sleep(.05)
    raise ValueError("USB_DEVICE_TIMEOUT")

def write_role(role,dev,app,table,mac,module,private,report,list_ports):
    size,digest,end,chip,_,baud,version=APPS[role]
    app_check(app,role);need(select_port(list_ports,dev["port"],SimpleNamespace(identity=identity))==dev,"PORT_CHANGED")
    row=report["roles"][role]=dict(status="STOP",port=dev["port"],app_sha256=digest,bytes=size,write_invocations=1)
    q=dict(role=role,module_parent=str(module.parent.parent),module_file=str(module),version=version,mac=mac.hex(),port=dev["port"],chip=chip,baud=baud,app=str(app),bytes=size,sha256=digest,end=end,partition_sha256=table)
    report["write_invocations"]+=1
    p=private/(role+".write.log")
    with p.open("xb") as log:
        r=subprocess.run([sys.executable,"-B","-X","utf8","-u","-c",CHILD],input=json.dumps(q).encode(),stdout=log,stderr=subprocess.STDOUT,cwd=str(Path(sys.executable).parent),env=tool_env(),timeout=600)
    row["write_exit"]=r.returncode
    raw=p.read_bytes()
    if r.returncode:row["diagnostic"]=failure_text(raw)
    need(r.returncode==0,"WRITE_EXIT_"+role)
    check_write_identity(raw,role,mac);row["write"]=verify_write(raw,role)
    need(raw.count(b"TASK004_DEVICE_SECURITY_LAYOUT_PASS")==1,"SAME_CONNECTION_LAYOUT_REQUIRED")
    row["status"]="WRITE_VERIFIED"
    say(role+" app-only write PASS")

class LiveRX:
    def __init__(self,serial,list_ports,dev,parser,path,guard=None):
        self.s=open_serial(serial,dev);self.dev=dev;self.list_ports=list_ports
        self.parser=parser;self.stream=parser.Stream();self.raw=path.open("xb");self.n=0
        self.line=bytearray();self.discard=False;self.boot=None;self.last=None;self.guard=guard
    def close(self):
        try:self.s.close()
        finally:self.raw.close()
    def poll(self):
        need(select_port(self.list_ports,self.dev["port"],SimpleNamespace(identity=identity))==self.dev,"RX_USB_CHANGED")
        b=self.s.read(4096);now=time.monotonic()
        if not b:return None
        self.n+=len(b);need(self.n<=MAX_RAW,"RX_RAW_BOUND");self.raw.write(b);self.raw.flush()
        # Examine every valid complete snapshot, not only the latest one.
        for c in b:
            if c==10:
                if not self.discard and self.line:
                    try:d=self.parser.parse(bytes(self.line).rstrip(b"\r"))
                    except (ValueError,UnicodeError):d=None
                    if d is not None:
                        need(d["build"]==HEAD and d["radio"]==1 and not d["fault"] and not d["exhausted"] and d["mode"]!=5,"RX_RUNTIME_FAULT_OR_BUILD")
                        if self.boot is None:self.boot=d["boot"]
                        need(d["boot"]==self.boot,"RX_UNEXPECTED_BOOT_CHANGE")
                        if self.last is not None:
                            need(d["sample"]>self.last["sample"] and 0<((d["ms"]-self.last["ms"])&0xffffffff)<0x80000000,"RX_NONMONOTONIC_SAMPLE")
                        if self.guard is not None:self.guard(d)
                        self.last=d
                self.line.clear();self.discard=False
            elif not self.discard:
                if len(self.line)>=320:self.line.clear();self.discard=True
                else:self.line.append(c)
        self.stream.feed(b,now)
        return self.stream.view(now)
    def await_state(self,predicate,seconds):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            d=self.poll()
            if d is not None and predicate(d):return d
            time.sleep(.02)
        raise ValueError("RX_EXPECTED_STATE_TIMEOUT")

def rx_safe(d):
    return d["phase"] in (0,1) and d["mode"] in (0,1) and d["session"]==d["seq"]==d["enable"]==d["rt"]==d["rs"]==d["et"]==d["es"]==d["valid"]==0 and d["age"]==0xffffffff

def rx_admission(serial,list_ports,dev,parser,private):
    def safe(d):need(rx_safe(d),"RX_UNSAFE_UNBOUND");return True
    rx=LiveRX(serial,list_ports,dev,parser,private/"RX.runtime.raw",safe)
    try:
        first=rx.await_state(safe,20)
        second=rx.await_state(lambda d:safe(d) and d["sample"]>first["sample"],10)
        return second
    finally:rx.close()

class TxRead:
    def __init__(self,s,path):
        self.s=s;self.f=path.open("xb");self.buf=b"";self.n=0
    def close(self):
        try:self.s.close()
        finally:self.f.close()
    def line(self,deadline):
        while time.monotonic()<deadline:
            if b"\n" in self.buf:
                a,self.buf=self.buf.split(b"\n",1);a=a.rstrip(b"\r")
                need(b"FC_FAULT" not in a and b"FC_COMMAND_BLOCKED" not in a,"TX_RUNTIME_FAULT")
                return a
            b=self.s.read(4096)
            if b:
                self.n+=len(b);need(self.n<=MAX_RAW,"TX_RAW_BOUND");self.f.write(b);self.f.flush();self.buf+=b;need(len(self.buf)<=8192,"TX_LINE_BOUND")
            time.sleep(.01)
        raise ValueError("TX_RUNTIME_TIMEOUT")
    def send(self,cmd):
        data=cmd+b"\n";need(self.s.write(data)==len(data),"TX_COMMAND_WRITE")
    def wait(self,pattern,seconds):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            a=self.line(deadline)
            if re.fullmatch(pattern,a):return a
            need(not a.startswith((b"CAL_CENTER ok=0",b"CAL_RESULT ok=0")),"TX_CAL_REJECTED")
        raise ValueError("TX_EXPECTED_RECORD_TIMEOUT")

def tx_admission(serial,list_ports,dev,private):
    tx=TxRead(open_serial(serial,dev),private/"TX.runtime.raw")
    try:
        say("TX: giữ B2, bấm/thả EN, thả B2. KHÔNG B4/BOOT.")
        banner=("ROLE=TX FC_LINK_V1 ready=1 build="+HEAD+" sdk=v4.4.7-dirty channel_ok=1 encrypted=1 key_ready=1 BENCH_ONLY=1").encode()
        deadline=time.monotonic()+60;seen=False;boot=None;cal=None
        while time.monotonic()<deadline and not(seen and boot and cal):
            a=tx.line(deadline)
            if a.startswith(b"ROLE="):need(a==banner,"TX_FIRMWARE_BANNER");seen=True
            elif a.startswith(b"FC_OBS_BOOT "):
                m=re.fullmatch(rb"FC_OBS_BOOT role=TX boot=([0-9a-f]{16}) ms=([0-9]+)",a)
                need(m and int(m[1],16)!=0 and boot is None,"TX_BOOT");boot=m[1]
            elif a.startswith(b"FCF_CAL "):
                m=re.fullmatch(rb"FCF_CAL state=(CAL_VALID|CAL_REQUIRED) reason=([a-z_]+)",a)
                need(m and cal is None,"TX_CAL_STATUS");cal=m[1].decode()
        need(seen and boot and cal,"TX_FRESH_BOOT_CAL")
        tx.send(b"status")
        a=tx.wait(rb"FC_STATUS role=TX phase=[01] scheduled=0 skipped=0 sent=[0-9]+ mac_ok=[0-9]+ invalid=0 pause=0 max_loop=[0-9]+ trace_overflow=0 fault=0 pending=[01]",10)
        need(int(re.search(rb"max_loop=([0-9]+)",a)[1])<=10,"TX_LOOP_DEADLINE")
        if cal=="CAL_REQUIRED":
            say("Chỉ hiệu chỉnh lần này. RX phải đang rút USB.")
            confirm("Đưa cả hai joystick về giữa, thả toàn bộ nút")
            tx.send(b"cal center");tx.wait(rb"CAL_CENTER ok=1 raw=[0-9]+,[0-9]+,[0-9]+,[0-9]+",5)
            confirm("Quét đủ cả hai đầu của 4 trục LX/LY/RX/RY trong vài giây, sau đó về giữa và thả nút")
            tx.send(b"cal finish");tx.wait(rb"CAL_RESULT ok=1",10)
            say("Calibration đã lưu NVS và firmware xác nhận đọc lại.")
        else:say("CAL_VALID: giữ calibration hiện có, không ghi NVS.")
        need(select_port(list_ports,dev["port"],SimpleNamespace(identity=identity))==dev,"TX_USB_CHANGED")
        return dict(fresh_boot=True,exact_build=True,calibration_initial=cal,calibration_written=cal=="CAL_REQUIRED",port=dev["port"])
    finally:tx.close()

def practical(serial,list_ports,rxdev,mac,parser,private,initial_boot):
    confirm("Rút USB cả hai board. Sau đó cắm RX trước, TX ngay sau đó; joystick giữa, thả nút. Không mở Serial Monitor/App")
    # No serial handle or host command during initial autonomous connection.
    time.sleep(5)
    dev=current_device(list_ports,rxdev,mac)
    def safe_before_arm(d):
        need(d["boot"]!=initial_boot,"RX_COLD_BOOT_NOT_NEW")
        need(not d["enable"] and d["et"]==d["es"]==0 and d["mode"] not in (2,3),"UNSOLICITED_MOTION")
    rx=LiveRX(serial,list_ports,dev,parser,private/"RX.functional.raw",safe_before_arm)
    try:
        def neutral(d):
            safe_before_arm(d)
            return d["phase"]==3 and d["mode"]==1 and d["session"]>0 and d["valid"]==1 and d["buttons"]==d["lx"]==d["ly"]==d["rx"]==d["ry"]==0
        d=rx.await_state(neutral,30)
        rx.guard=None
        say("Tự kết nối sau cấp nguồn, chưa ARM, nhận joystick thật: PASS.")
        say("Giữ joystick giữa ít nhất 0,5 giây; giữ B1 ít nhất 1 giây rồi thả. Gạt LY theo chiều throttle tăng (LY âm) và RX sang một phía.")
        def moving(d):
            return d["phase"]==3 and d["mode"]==3 and d["valid"]==1 and d["enable"]==1 and d["et"]>0 and d["es"]!=0
        active=rx.await_state(moving,45)
        say("Đã quan sát effective throttle="+str(active["et"])+" steer="+str(active["es"])+". Bấm B4 STOP ngay, thả nút, đưa joystick về giữa.")
        stopped=rx.await_state(lambda x:x["mode"]==4 and x["enable"]==x["et"]==x["es"]==0,20)
        return dict(new_rx_boot=True,operator_power_cycle_confirmed=True,no_host_commands_or_serial_during_initial_wait=True,neutral_disarmed=True,actual_motion=True,observed_throttle=active["et"],observed_steer=active["es"],stop_zero=True,port=dev["port"],formal_timing_not_measured=True,viewer_independence_not_run=True)
    finally:rx.close()

def prior_zero_write(base):
    folder=base/"TASK004_FCF_V1_SIMPLE_DEPLOYMENT"
    archive=folder.with_suffix(".zip")
    need(ident(archive)==dict(bytes=499,sha256="dc5a2b0a538c48325e02c19df71fd9d312b7d076cbc030a684645970bd658539"),"PRIOR_STOP_ARCHIVE")
    t=(folder/"terminal.json").read_bytes()
    need(len(t)==876 and hashlib.sha256(t).hexdigest()=="42e1db88b8d3a179e62b9253bda85d3551ce3f470ab756e2c214ff878a4cc494","PRIOR_STOP_TERMINAL")
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==t,"PRIOR_STOP_ZIP")
    v=json.loads(t)
    need(v["source"]=="81241ed4143a895f024f13f8908d2f8af0969bfc" and v["build_head"]==HEAD and v["status"]=="STOP" and v["exit"]==1 and v["stage"]=="ARTIFACT_ADMISSION" and v["failure"]=="SOURCE_FILE_PIN" and v["write_invocations"]==v["rebuilds"]==v["host_test_reruns"]==0 and v["roles"]==v["artifacts"]==v["raw_logs"]=={},"PRIOR_ZERO_WRITE")
    need(not any(f.name.startswith(("RX.","TX.")) for f in (folder/"PRIVATE_DO_NOT_SHARE").iterdir()),"PRIOR_ROLE_ACTIVITY")
    return ident(archive)

def prior_layout_stop(base):
    folder=base/"TASK004_FCF_V1_SIMPLE_DEPLOYMENT_EOL_R1"
    archive=folder.with_suffix(".zip")
    need(ident(archive)==dict(bytes=1552,sha256="88a766b383bfbeae543cc2beb0546c640e579298e734f71dad95e13d6e40071f"),"PRIOR_LAYOUT_ARCHIVE")
    t=(folder/"terminal.json").read_bytes()
    need(len(t)==3927 and hashlib.sha256(t).hexdigest()=="09f2965afac0e978daba8b6b7002dc4b4928acad73d22ced6b0ae2a8cdceb225","PRIOR_LAYOUT_TERMINAL")
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==t,"PRIOR_LAYOUT_ZIP")
    v=json.loads(t)
    need(v["source"]=="f599bc682b56da70c3952ac8ae42d05317bf5dcf" and v["build_head"]==HEAD and v["status"]=="STOP" and v["exit"]==1 and v["stage"]=="RX_WRITE" and v["failure"]=="WRITE_EXIT_RX" and v["write_invocations"]==1 and v["rebuilds"]==v["host_test_reruns"]==0 and set(v["roles"])=={"RX"},"PRIOR_LAYOUT_SCOPE")
    row=v["roles"]["RX"]
    need(row["diagnostic"]=="DEVICE_PARTITION_LAYOUT" and row["write_exit"]!=0 and row["write_invocations"]==1 and row["status"]=="STOP","PRIOR_LAYOUT_ROLE")
    p=folder/"PRIVATE_DO_NOT_SHARE"/"RX.write.log"
    need(ident(p)==v["raw_logs"]["RX.write.log"]==dict(bytes=722,sha256="00138a44fd5798d70de1e09e10dfcad8a444194b7d5d6cded29d41ad21539116"),"PRIOR_LAYOUT_WRITE_LOG")
    raw=p.read_bytes()
    need(b"TASK004_CHILD_STOP=DEVICE_PARTITION_LAYOUT" in raw and not any(x in raw for x in (b"TASK004_SAME_CONNECTION_GUARD_PASS",b"TASK004_DEVICE_SECURITY_LAYOUT_PASS",b"Flash will be erased",b"Wrote ",b"Hash of data verified.")),"PRIOR_LAYOUT_PREWRITE_ONLY")
    need(not any(f.name in ("TX.write.log","RX.runtime.raw","TX.runtime.raw") for f in (folder/"PRIVATE_DO_NOT_SHARE").iterdir()),"PRIOR_LAYOUT_ROLE_ACTIVITY")
    return ident(archive)

def main():
    p=argparse.ArgumentParser();p.add_argument("--base",default=r"D:\Vibecode\biobutterfly");p.add_argument("--source",required=True);p.add_argument("--owner-go",action="store_true");a=p.parse_args()
    need(a.owner_go,"OWNER_DEPLOYMENT_GO_REQUIRED")
    need(os.name=="nt" and sys.version_info[:2]==(3,10) and sys.stdin.isatty(),"WINDOWS_PYTHON310_CONSOLE_REQUIRED")
    base=Path(a.base).resolve();retained=prior_zero_write(base);layout_stop=prior_layout_stop(base);out=base/"TASK004_FCF_V1_SIMPLE_DEPLOYMENT_LAYOUT_R2";archive=out.with_suffix(".zip")
    need(not archive.exists(),"RUN_EXISTS");out.mkdir(exist_ok=False);private=out/"PRIVATE_DO_NOT_SHARE";private.mkdir()
    report=dict(source=a.source,build_head=HEAD,status="STOP",artifacts={},roles={},write_invocations=0,rebuilds=0,host_test_reruns=0,servo_pcb_2s_merge="HELD",retained_zero_write_stop=retained,retained_prewrite_layout_stop=layout_stop)
    stage="ARTIFACT_ADMISSION";rc=1
    try:
        _,apps,tables,macs,modules,parser=artifact_admission(base,private,report)
        say("Artifact PASS. USB ONLY. Không servo/PCB/2S. App-only, không backup toàn bộ/không bảo đảm rollback.")
        import serial
        from serial.tools import list_ports
        stage="RX_SELECT"
        confirm("Rút TX khỏi USB. Chỉ cắm RX, giữ BOOT, bấm/thả RESET rồi thả BOOT; đóng mọi Serial Monitor")
        rxdev=select(list_ports,"RX")
        stage="RX_WRITE";write_role("RX",rxdev,apps["RX"],tables["RX"],macs["RX"],modules["RX"],private,report,list_ports)
        stage="RX_RUNTIME"
        confirm("RX: thả BOOT, bấm/thả RESET bình thường đúng một lần, KHÔNG rút USB")
        rxdev=current_device(list_ports,rxdev,macs["RX"])
        first=rx_admission(serial,list_ports,rxdev,parser,private)
        report["roles"]["RX"].update(status="PASS",runtime=dict(build=HEAD,fresh_vco=True,zero_unbound=True,phase=first["phase"],mode=first["mode"],port=rxdev["port"]))
        say("RX PASS. Tiếp tục TX.")
        stage="TX_SELECT"
        confirm("Giữ RX cắm. Cắm TX, giữ B2+B4+BOOT, bấm/thả EN rồi thả B2/B4/BOOT")
        txdev=select(list_ports,"TX",rxdev)
        need(select_port(list_ports,rxdev["port"],SimpleNamespace(identity=identity))==rxdev,"RX_DEVICE_CHANGED")
        stage="TX_WRITE";write_role("TX",txdev,apps["TX"],tables["TX"],macs["TX"],modules["TX"],private,report,list_ports)
        stage="TX_RUNTIME_CAL"
        confirm("Rút RX khỏi USB; giữ TX cắm. Chưa bấm EN TX")
        need(not any(x["location"]==rxdev["location"] or (x["serial"] and re.sub("[:-]","",x["serial"]).lower()==macs["RX"].hex()) for x in enumerate_ports(list_ports)),"RX_STILL_CONNECTED")
        txdev=current_device(list_ports,txdev,macs["TX"])
        txev=tx_admission(serial,list_ports,txdev,private)
        report["roles"]["TX"].update(status="PASS",runtime=txev)
        stage="FUNCTIONAL_TRIAL"
        report["functional"]=practical(serial,list_ports,rxdev,macs["RX"],parser,private,first["boot"])
        report["status"]="FUNCTIONAL_TRIAL_PASS_PENDING_SA";report["formal_i3"]="HELD";rc=0
    except BaseException as exc:
        msg=str(exc);report.update(stage=stage,failure=msg if re.fullmatch(r"[A-Z0-9_]{3,90}",msg) else type(exc).__name__)
        report["frames"]=[dict(module=Path(x.filename).name,function=x.name,line=x.lineno) for x in traceback.extract_tb(exc.__traceback__)][-8:]
        write(private/"failure.private.json",dict(type=type(exc).__name__,detail=msg))
        say("STOP "+stage+" / "+report["failure"])
        if report["write_invocations"]:say("Nếu board đang cấp nguồn: đưa joystick về giữa, bấm B4 STOP và rút USB hai board. Không tự nạp lại.")
    finally:
        report["exit"]=rc
        report["raw_logs"]={f.name:ident(f) for f in private.iterdir() if f.is_file() and f.suffix in (".raw",".log")}
        write(out/"terminal.json",report)
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:z.write(out/"terminal.json","terminal.json")
        say(report["status"]+" | "+str(archive));say("Không tự chạy lại. Raw giữ tại máy. Servo/PCB/2S/merge HELD.")
    return rc

if __name__=="__main__":raise SystemExit(main())
