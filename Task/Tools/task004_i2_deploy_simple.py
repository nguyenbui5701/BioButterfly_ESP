"""TASK-004 section 39: personal USB-only deployment, no historical wrappers.
One official esptool write invocation per board; RX runtime gates TX.
No build, standalone identity connection, support-image write, retry or I3.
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

RX="ded169f05c45ddfba8af470239d025de0beb489e"
TX="ae3fca660d1dcb165e7fa25c85c16bc69102da9f"
HEADS={"RX":RX,"TX":TX}
E=Path("experiments/flight_virtual_bench")
APPS={"RX":(747520,"6045dcecb5a82d502c195ff225d3fd92dc9405faf7b16e05da4bdcd65dfd8233",0xc7000,"esp32c3","COM3",115200,"4.5.1"),
      "TX":(766768,"244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f",0xcc000,"esp32","COM5",57600,"4.8.1")}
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
    print("[I2] "+s,flush=True)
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
import hashlib,json,os,re,sys
from pathlib import Path
q=json.loads(sys.stdin.read())
sys.path.insert(0,q["module_parent"])
import esptool
def need(x,why="CHILD_SCOPE"):
    if not x:
        print("TASK004_CHILD_STOP="+why,flush=True)
        raise RuntimeError(why)
need(str(Path(esptool.__file__).resolve())==q["module_file"],"MODULE_ORIGIN")
need(esptool.__version__==q["version"],"MODULE_VERSION")
need(q["role"] in ("RX","TX"))
expected=bytes.fromhex(q["mac"])
def device(esp):
    need(not esp.secure_download_mode,"SECURE_DOWNLOAD_MODE")
    need(esp.CHIP_NAME==("ESP32-C3" if q["role"]=="RX" else "ESP32"),"DEVICE_CHIP")
    desc=esp.get_chip_description()
    need(bool(re.fullmatch(r"ESP32-C3 \(revision v0\.4\)" if q["role"]=="RX" else r"ESP32-D0WD-V3 \(revision v3\.1\)",desc)),"DEVICE_REVISION")
    need(bytes(esp.read_mac())==expected,"PRIVATE_MAC_MISMATCH")
    # JEDEC capacity byte: 0x16 = 4 MiB. No flash content read.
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
def runtime(role,device,serial,list_ports,op,parser,private):
    # Capture while operator performs ONE normal reset. No reset via DTR/RTS.
    # On USB CDC disappearance, at most one re-open on the same USB topology.
    # A missing fresh boot record is STOP; never reconstruct a lost record.
    def opened(m):
        op.identity(m)
        s=serial.Serial(port=None,baudrate=115200,timeout=0,write_timeout=1,exclusive=True)
        s.dtr=False;s.rts=False;s.port=m["port"];s.open()
        try:need(select_port(list_ports,m["port"],op)==m and not s.dtr and not s.rts,"RUNTIME_OPEN_IDENTITY")
        except BaseException:s.close();raise
        return s
    m=topology(list_ports,device);need(m is not None,"RUNTIME_USB_MISSING")
    s=opened(m);reopens=0;buf=b"";total=0;boot=None;local=None;banner=False;status=False;sent=False;after_status=None
    expected=("ROLE="+role+" FC_LINK_V1 ready=1 build="+HEADS[role]+" sdk=v4.4.7-dirty channel_ok=1 encrypted=1 key_ready=1 BENCH_ONLY=1").encode()
    parts={};boot_record=None;local_record=None;status_record=None;deadline=time.monotonic()+90;next_log=time.monotonic()+5
    print("NORMAL RESET "+role+" ONCE NOW: "+("release BOOT; press RESET once" if role=="RX" else "hold B2, press EN once, release B2; do not press B4 or BOOT"),flush=True)
    try:
        with (private/(role+".runtime.raw")).open("xb") as raw:
            while time.monotonic()<deadline:
                current=topology(list_ports,device)
                if current!=m:
                    if s is not None:s.close();s=None
                    if current is not None:
                        need(reopens==0,"RUNTIME_REOPEN_LIMIT")
                        need(not buf,"RUNTIME_PARTIAL_AT_REENUM")
                        s=opened(current);m=current;reopens+=1
                    else:time.sleep(.02);continue
                if s is None:
                    if current is None:time.sleep(.02);continue
                    need(reopens==0 and not buf,"RUNTIME_REOPEN_LIMIT")
                    s=opened(current);m=current;reopens+=1
                try:b=s.read(8192)
                except (OSError,serial.SerialException):
                    if topology(list_ports,device)!=m:
                        s.close();s=None;time.sleep(.02);continue
                    raise
                if b:
                    raw.write(b);raw.flush();total+=len(b);need(total<=MAX_RAW,"RUNTIME_RAW_BOUND")
                    buf+=b
                    while b"\n" in buf:
                        line,buf=buf.split(b"\n",1);line=line.rstrip(b"\r")
                        need(len(line)<=4096,"RUNTIME_LINE_BOUND")
                        if b"FC_FAULT" in line or b"FC_COMMAND_BLOCKED" in line:raise ValueError("RUNTIME_TARGET_FAULT")
                        if line.startswith(b"ROLE="):
                            need(line==expected,"RUNTIME_BANNER_MISMATCH")
                            banner=True;progress(role+" exact runtime banner received")
                        elif line.startswith(b"FC_"):
                            need(banner,"RUNTIME_PROTOCOL_BEFORE_BANNER")
                            tag,d=parser.parse(line.decode("ascii"),role)
                            if tag=="FC_OBS_BOOT":
                                need(boot is None,"RUNTIME_MULTIPLE_BOOTS");boot=d["boot"];boot_record={k:v for k,v in d.items() if k!="boot"}
                            elif tag=="FC_OBS_LOCAL":
                                need(role=="RX" and boot is not None and d["boot"]==boot and d["event"]=="boot" and d["phase"]==d["session"]==d["generation"]==d["enable"]==0 and d["mode"]==0 and d["requested"]==d["effective"]==(0,0),"RUNTIME_RX_SAFE_BOOT")
                                need(local is None,"RUNTIME_MULTIPLE_LOCAL_BOOT");local=True;local_record={k:v for k,v in d.items() if k!="boot"}
                            elif tag=="FC_STATUS":
                                need(sent and not status and d["phase"]==d["fault"]==d["pending"]==d["trace_overflow"]==d["scheduled"]==d["sent"]==0,"RUNTIME_CLOSED_STATUS")
                                expected_parts={("FC_OBS_LOG",0),("FC_OBS_INGRESS",0),("FC_OBS_AUTH",0),("FC_OBS_EMIT_STATUS",0)}|{("FC_OBS_KIND",j) for j in range(1,7)}|({("FC_OBS_TICK",0)} if role=="RX" else set())
                                need(set(parts)==expected_parts,"RUNTIME_STATUS_GROUP")
                                a=parts[("FC_OBS_AUTH",0)];e=parts[("FC_OBS_EMIT_STATUS",0)];i=parts[("FC_OBS_INGRESS",0)]
                                need(a["phase"]==a["pending"]==a["saturated"]==e["pending"]==e["stored"]==e["active"]==e["overflow"]==i["pending"]==i["dropped"]==i["saturated"]==0,"RUNTIME_PENDING_OR_FAULT")
                                need(sum(v for j in range(1,7) for v in parts[("FC_OBS_KIND",j)]["values"])==a["auth"],"RUNTIME_AUTH_CONSERVATION")
                                if role=="RX":
                                    t=parts[("FC_OBS_TICK",0)];need(t["calls"]>0 and t["max_us"]<=10000 and t["over"]==t["reversal"]==t["terminal"]==0,"RUNTIME_TICK_FAULT")
                                status=True;status_record=d;after_status=time.monotonic();progress(role+" complete FC_STATUS verified")
                            else:
                                need(sent and not status and tag in ("FC_OBS_LOG","FC_OBS_INGRESS","FC_OBS_AUTH","FC_OBS_EMIT_STATUS","FC_OBS_KIND","FC_OBS_TICK") and d["boot"]==boot,"RUNTIME_UNEXPECTED_PROTOCOL")
                                key=(tag,d["kind"] if tag=="FC_OBS_KIND" else 0);need(key not in parts,"RUNTIME_DUPLICATE_STATUS_PART");parts[key]=d
                                progress(role+" status record "+str(len(parts))+" ("+tag+")")
                        elif banner and line:raise ValueError("RUNTIME_UNEXPECTED_LINE")
                    need(len(buf)<=4096,"RUNTIME_PARTIAL_BOUND")
                if banner and boot and (role=="TX" or local) and not sent:
                    need(s.write(b"status\n")==7,"RUNTIME_STATUS_WRITE")
                    sent=True;progress(role+" status requested")
                    write(private/(role+".status_sent.json"),{"command":"status","bytes":7})
                if status and time.monotonic()-after_status>=1 and not buf:
                    need(topology(list_ports,device)==m and not s.dtr and not s.rts,"RUNTIME_FINAL_IDENTITY")
                    write(private/(role+".runtime_device.private.json"),m)
                    return dict(exact_banner=True,banner=expected.decode("ascii"),fresh_boot=True,boot_record=boot_record,local_boot_state=local_record,safe_closed=True,rx_boot_zero=(True if role=="RX" else None),status_group_complete=True,closed_status=status_record,status_diagnostics={k+":"+str(j):{a:b for a,b in v.items() if a!="boot"} for (k,j),v in parts.items()},fault_observed=False,usb_reopens=reopens,port=m["port"],raw=ident(private/(role+".runtime.raw")),status_parts=len(parts),boot_id_private=True)
                if time.monotonic()>=next_log:
                    progress(role+" waiting: banner="+str(banner)+" boot="+str(boot is not None)+" records="+str(len(parts))+" FC_STATUS="+str(status))
                    next_log=time.monotonic()+5
                time.sleep(.01)
    finally:
        if s is not None:s.close()
    raise ValueError("RUNTIME_ADMISSION_TIMEOUT")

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

# Section 42: retain the original RX write and boot; never reset/reflash RX.
STATUS_TAGS={"FC_OBS_LOG","FC_OBS_INGRESS","FC_OBS_AUTH","FC_OBS_EMIT_STATUS","FC_OBS_KIND","FC_OBS_TICK"}
RX_PARTS={(k,0) for k in STATUS_TAGS if k!="FC_OBS_KIND"}|{("FC_OBS_KIND",j) for j in range(1,7)}
RX_BANNER=("ROLE=RX FC_LINK_V1 ready=1 build="+RX+" sdk=v4.4.7-dirty channel_ok=1 encrypted=1 key_ready=1 BENCH_ONLY=1").encode()

def rx_status_part(parts,tag,d,boot):
    need(tag in STATUS_TAGS and d["boot"]==boot,"RX_STATUS_BOOT_OR_TAG")
    key=(tag,d["kind"] if tag=="FC_OBS_KIND" else 0)
    need(key in RX_PARTS and key not in parts,"RX_STATUS_DUPLICATE_PART")
    parts[key]=d

def rx_status_check(parts,d):
    need(d["phase"]==d["fault"]==d["pending"]==d["trace_overflow"]==d["scheduled"]==d["sent"]==0,"RUNTIME_CLOSED_STATUS")
    rx_diagnostics_check(parts)

def rx_diagnostics_check(parts):
    need(set(parts)==RX_PARTS,"RUNTIME_STATUS_GROUP")
    a=parts[("FC_OBS_AUTH",0)];e=parts[("FC_OBS_EMIT_STATUS",0)];i=parts[("FC_OBS_INGRESS",0)]
    need(a["phase"]==a["pending"]==a["saturated"]==e["pending"]==e["stored"]==e["active"]==e["overflow"]==i["pending"]==i["dropped"]==i["saturated"]==0,"RUNTIME_PENDING_OR_FAULT")
    need(sum(v for j in range(1,7) for v in parts[("FC_OBS_KIND",j)]["values"])==a["auth"],"RUNTIME_AUTH_CONSERVATION")
    t=parts[("FC_OBS_TICK",0)]
    need(t["calls"]>0 and t["max_us"]<=10000 and t["over"]==t["reversal"]==t["terminal"]==0,"RUNTIME_TICK_FAULT")

def retained_rx(raw,parser):
    need(0<len(raw)<=MAX_RAW,"RX_RETAINED_RAW_BOUND")
    lines=raw.split(b"\n");tail=lines.pop()
    banner=False;boot=None;local=None;parts={};status=None
    for line in lines:
        line=line.rstrip(b"\r")
        need(len(line)<=4096 and b"FC_FAULT" not in line and b"FC_COMMAND_BLOCKED" not in line,"RX_RETAINED_FAULT")
        if line.startswith(b"ROLE="):
            need(line==RX_BANNER,"RUNTIME_BANNER_MISMATCH");banner=True
        elif line.startswith(b"FC_"):
            need(banner,"RUNTIME_PROTOCOL_BEFORE_BANNER")
            tag,d=parser.parse(line.decode("ascii"),"RX")
            if tag=="FC_OBS_BOOT":
                need(boot is None,"RUNTIME_MULTIPLE_BOOTS");boot=d
            elif tag=="FC_OBS_LOCAL":
                need(boot is not None and local is None and d["boot"]==boot["boot"] and d["event"]=="boot" and d["phase"]==d["session"]==d["generation"]==d["enable"]==d["mode"]==0 and d["requested"]==d["effective"]==(0,0),"RUNTIME_RX_SAFE_BOOT")
                local=d
            elif tag=="FC_STATUS":
                need(local is not None and status is None,"RX_RETAINED_STATUS_ORDER")
                rx_status_check(parts,d);status=d
            else:
                need(local is not None and status is None,"RX_RETAINED_STATUS_ORDER")
                rx_status_part(parts,tag,d,boot["boot"])
        elif banner and line:raise ValueError("RUNTIME_UNEXPECTED_LINE")
    need(banner and boot is not None and local is not None,"RX_RETAINED_BOOT_MISSING")
    # Only an incomplete final FC_STATUS is admissible as missing evidence,
    # never parse or fill its absent fields; discard it as a status group.
    if tail:
        need(status is None and len(tail)<=4096 and tail.startswith(b"FC_STATUS role=RX ") and re.fullmatch(rb"[A-Za-z0-9_= \r]+",tail) is not None,"RX_RETAINED_UNEXPECTED_TAIL")
        fields=("phase","scheduled","skipped","sent","mac_ok","invalid","pause","max_loop","trace_overflow","fault","pending")
        tokens=tail.rstrip(b"\r").split(b" ")[2:]
        if tokens and not tokens[-1]:tokens.pop()
        need(len(tokens)<=len(fields),"RX_RETAINED_TAIL_FIELDS")
        for i,x in enumerate(tokens):
            prefix=fields[i].encode()+b"="
            if i==len(tokens)-1 and prefix.startswith(x):continue
            need(x.startswith(prefix) and re.fullmatch(rb"[0-9]*",x[len(prefix):]) is not None,"RX_RETAINED_TAIL_FIELDS")
            value=x[len(prefix):]
            if value and (i<len(tokens)-1 or tail.endswith(b" ") or tail.endswith(b"\r")):
                if fields[i] in ("phase","scheduled","sent","fault","trace_overflow","pending"):need(int(value)==0,"RX_RETAINED_TAIL_UNSAFE")
                if fields[i]=="max_loop":need(int(value)<=10,"RX_RETAINED_TAIL_UNSAFE")
        # A CR without LF is still incomplete; no synthetic newline.
    return boot,local,parts,status

def original_rx(base,mac,parser):
    folder=base/"TASK004_I2_DEPLOY_SIMPLE";private=folder/"PRIVATE_DO_NOT_SHARE"
    terminal=(folder/"terminal.json").read_bytes()
    archive=folder.with_suffix(".zip")
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==terminal,"RX_ORIGINAL_ARCHIVE")
    old=json.loads(terminal)
    need(old["source"]=="b5e9bd11a6ffb27a35d85e399492863d8ca8b414" and old["status"]=="STOP" and old["stage"]=="RX_RUNTIME" and old["failure"]=="RUNTIME_ADMISSION_TIMEOUT" and old["exit"]==1 and old["i3"]=="HELD" and old["write_invocations"]==1 and old["builds"]==old["collection_reruns"]==0 and set(old["roles"])=={"RX"},"RX_ORIGINAL_STOP")
    row=old["roles"]["RX"]
    size,digest,*_=APPS["RX"]
    need(row["build"]==RX and row["bytes"]==size and row["app_sha256"]==digest and row["status"]=="STOP" and row["write_invocations"]==1 and row["write_exit"]==0 and row["same_connection_guard_seen"] is True,"RX_ORIGINAL_WRITE")
    need(not any(p.name.startswith("TX.") for p in private.iterdir()),"TX_PREVIOUS_ACTIVITY")
    for name in ("RX.write.log","RX.runtime.raw"):
        need(ident(private/name)==old["raw_logs"][name],"RX_ORIGINAL_LOG_HASH")
    need(row["write_log"]==old["raw_logs"]["RX.write.log"],"RX_ORIGINAL_WRITE_HASH")
    raw=(private/"RX.write.log").read_bytes()
    check_write_identity(raw,"RX",mac)
    need(verify_write(raw,"RX")==row["write"],"RX_ORIGINAL_WRITE_RESULT")
    need(json.loads((private/"RX.status_sent.json").read_bytes())=={"command":"status","bytes":7},"RX_ORIGINAL_STATUS_REQUEST")
    boot,local,parts,status=retained_rx((private/"RX.runtime.raw").read_bytes(),parser)
    meta_path=private/"RX.runtime_device.private.json"
    meta=json.loads(meta_path.read_bytes()) if meta_path.is_file() else None
    return row,boot,local,parts,status,meta,old["raw_logs"],ident(folder/"terminal.json")

def previous_status(base,boot,parser):
    # Only the latest stopped continuation, not a replay of old qualification.
    folder=base/"TASK004_I2_DEPLOY_SIMPLE_CONTINUE_TX"
    archive=folder.with_suffix(".zip")
    need(ident(archive)=={"bytes":432,"sha256":"3e1d4f0aa3ced290c130db628b5dc7fe17edd7d13b0f40c0508d6510e7e9fbda"},"RX_PREVIOUS_STOP_ARCHIVE")
    terminal=(folder/"terminal.json").read_bytes()
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==terminal,"RX_PREVIOUS_STOP_TERMINAL")
    old=json.loads(terminal)
    need(old["source"]=="b637fe7bf8233dec467800c627e7eec5bcf6cfca" and old["status"]=="STOP" and old["failure"]=="RX_FC_STATUS_INCOMPLETE" and old["write_invocations"]==0 and not old["roles"],"RX_PREVIOUS_STOP")
    p=folder/"PRIVATE_DO_NOT_SHARE"/"RX.status.raw"
    need(ident(p)==old["raw_logs"]["RX.status.raw"],"RX_PREVIOUS_RAW_IDENTITY")
    lines=p.read_bytes().split(b"\n");prefix=lines.pop()
    need(prefix==b"FC_STATUS role=RX phase=0 scheduled=0 skipped=0 sent=0 mac_ok=0 ","RX_PREVIOUS_TAIL_PREFIX")
    parts={}
    for line in lines:
        tag,d=parser.parse(line.rstrip(b"\r").decode("ascii"),"RX")
        rx_status_part(parts,tag,d,boot)
    rx_diagnostics_check(parts)
    return prefix,parts

def partial_status(buf):
    # No invented newline or missing values; just recognize an exact grammar
    # prefix before sending the read-only output stimulus.
    start=b"FC_STATUS role=RX "
    if not buf.startswith(start) or len(buf)>4096:return False
    fields=("phase","scheduled","skipped","sent","mac_ok","invalid","pause","max_loop","trace_overflow","fault","pending")
    tokens=buf[len(start):].split(b" ")
    if len(tokens)>len(fields):return False
    for i,token in enumerate(tokens):
        key=fields[i].encode()+b"="
        last=i==len(tokens)-1
        if last and key.startswith(token):continue
        if not token.startswith(key):return False
        value=token[len(key):]
        if re.fullmatch(rb"[0-9]*" if last else rb"[0-9]+",value) is None:return False
        if value:
            if fields[i] in ("phase","scheduled","sent","trace_overflow","fault","pending") and int(value)!=0:return False
            if fields[i]=="max_loop" and int(value)>10:return False
    return True

def observe_rx_status(device,boot,serial,list_ports,op,parser,private,prior):
    # One normal-mode open and one status request; no reset or retry.
    s=serial.Serial(port=None,baudrate=115200,timeout=0,write_timeout=1,exclusive=True)
    s.dtr=False;s.rts=False;s.port=device["port"]
    parts={};status=None;buf=b"";total=0
    prefix,old_parts=prior
    old_tail=False;started=False;info_sent=False;info_seen=False
    def consume_old(line):
        # Only the exact suffix of the known prior partial record can be
        # segregated. It is never evidence for the fresh status group.
        nonlocal old_tail
        need(not old_tail and not started and line.startswith(b"invalid="),"RX_UNEXPECTED_PRIOR_TAIL")
        tag,d=parser.parse((prefix+line).decode("ascii"),"RX")
        need(tag=="FC_STATUS","RX_PRIOR_TAIL_TAG");rx_status_check(old_parts,d)
        old_tail=True
        progress("RX previous status tail isolated (not used for acceptance)")
    try:
        s.open()
        need(select_port(list_ports,device["port"],op)==device and not s.dtr and not s.rts,"RX_CONTINUATION_DEVICE_CHANGED")
        with (private/"RX.status.raw").open("xb") as raw:
            quiet=time.monotonic()+0.5;limit=time.monotonic()+5
            while time.monotonic()<quiet:
                need(time.monotonic()<limit,"RX_PRE_STATUS_NOT_QUIET")
                b=s.read(8192)
                if b:
                    raw.write(b);raw.flush();total+=len(b);need(total<=MAX_RAW,"RUNTIME_RAW_BOUND")
                    buf+=b;quiet=time.monotonic()+0.5
                    while b"\n" in buf:
                        line,buf=buf.split(b"\n",1)
                        consume_old(line.rstrip(b"\r"))
                    need(len(buf)<=4096,"RUNTIME_PARTIAL_BOUND")
                time.sleep(.01)
            need(not buf,"RX_PRIOR_TAIL_INCOMPLETE")
            need(select_port(list_ports,device["port"],op)==device and not s.dtr and not s.rts,"RX_CONTINUATION_DEVICE_CHANGED")
            need(s.write(b"status\n")==7,"RUNTIME_STATUS_WRITE")
            write(private/"RX.status_sent.json",{"command":"status","bytes":7})
            progress("RX status requested; waiting for 11 diagnostic records + FC_STATUS")
            deadline=time.monotonic()+90;next_log=time.monotonic()+5;last_data=time.monotonic()
            while time.monotonic()<deadline:
                need(select_port(list_ports,device["port"],op)==device and not s.dtr and not s.rts,"RX_CONTINUATION_DEVICE_CHANGED")
                b=s.read(8192)
                if b:
                    raw.write(b);raw.flush();total+=len(b);need(total<=MAX_RAW,"RUNTIME_RAW_BOUND")
                    buf+=b;last_data=time.monotonic()
                    while b"\n" in buf:
                        line,buf=buf.split(b"\n",1);line=line.rstrip(b"\r")
                        need(len(line)<=4096,"RUNTIME_LINE_BOUND")
                        if not started and line.startswith(b"invalid="):
                            consume_old(line);continue
                        if status is not None:
                            need(info_sent and not info_seen and line==RX_BANNER,"RX_UNEXPECTED_INFO_RESPONSE")
                            info_seen=True;progress("RX exact info banner received");continue
                        need(line.startswith(b"FC_"),"RX_CONTINUATION_UNEXPECTED_LINE")
                        started=True
                        tag,d=parser.parse(line.decode("ascii"),"RX")
                        if tag=="FC_STATUS":
                            rx_status_check(parts,d);status=d
                            progress("RX FC_STATUS complete; safe closed state verified")
                        else:
                            rx_status_part(parts,tag,d,boot)
                            progress("RX status records "+str(len(parts))+"/11 ("+tag+")")
                    need(len(buf)<=4096,"RUNTIME_PARTIAL_BOUND")
                now=time.monotonic()
                if status is None and set(parts)==RX_PARTS and buf and not info_sent and now-last_data>=0.5:
                    need(partial_status(buf),"RX_UNEXPECTED_STATUS_PREFIX")
                    rx_diagnostics_check(parts)
                    need(now<deadline,"RX_FC_STATUS_INCOMPLETE")
                    info_sent=True
                    need(s.write(b"info\n")==5,"RX_INFO_WRITE")
                    write(private/"RX.info_sent.json",{"command":"info","bytes":5})
                    progress("RX FC_STATUS tail pending; sent info once (no reset)")
                if status is not None and buf:
                    # Allow an exact fragmented info response to finish within
                    # the original deadline, never accept a partial banner.
                    need(info_sent and not info_seen and ((RX_BANNER+b"\r\n").startswith(buf) or (RX_BANNER+b"\n").startswith(buf)),"RX_UNEXPECTED_INFO_PREFIX")
                if status is not None and not buf and now-last_data>=1:
                    return parts,status,{"prior_tail_isolated":old_tail,"info_sent":info_sent,"info_banner_verified":info_seen}
                if now>=next_log:
                    progress("RX waiting: "+str(len(parts))+"/11 records; FC_STATUS "+("complete" if status is not None else "pending")+"; info "+("sent" if info_sent else "not sent"))
                    next_log=now+5
                time.sleep(.02)
    finally:
        if s.is_open:s.close()
    raise ValueError("RX_FC_STATUS_INCOMPLETE")

# Exact safe stale suffix from the two stopped CDC captures. Never acceptance evidence.
STALE_LOCAL_TAIL = (b"session=00000000 generation=0 last_seq=0 age=4294967295 "
                    b"mode=0 reason=0 enable=0 flags=1 requested=0,0 effective=0,0\n")

class RxStartup:
    """Classify only known safe startup lines, never use them as live status."""
    def __init__(self,parser):
        self.parser=parser
        self.boot=None
        self.local=False
        self.stale=False
        self.banners=0
        self.live_banner=False

    def accept(self,line,requested):
        if line==RX_BANNER:
            self.banners+=1
            need(self.banners<=2,"RX_STARTUP_DUPLICATE_BANNER")
            self.live_banner=requested
            return True
        if line+b"\n"==STALE_LOCAL_TAIL:
            need(not self.stale and not self.local,"RX_STARTUP_DUPLICATE_LOCAL")
            self.stale=True
        elif line.startswith(b"FC_OBS_BOOT "):
            need(self.boot is None and not self.local and not self.stale,"RX_STARTUP_DUPLICATE_BOOT")
            tag,d=self.parser.parse(line.decode("ascii"),"RX")
            self.boot=d["boot"]
        elif line.startswith(b"FC_OBS_LOCAL "):
            need(not self.local and not self.stale,"RX_STARTUP_DUPLICATE_LOCAL")
            tag,d=self.parser.parse(line.decode("ascii"),"RX")
            need(d["event"]=="boot" and d["phase"]==d["session"]==d["generation"]==d["last_seq"]==d["mode"]==d["reason"]==d["enable"]==0 and d["age"]==4294967295 and d["flags"]==1 and d["requested"]==d["effective"]==(0,0),"RX_STARTUP_UNSAFE_LOCAL")
            need(self.boot is None or self.boot==d["boot"],"RX_STARTUP_BOOT_MISMATCH")
            self.boot=d["boot"];self.local=True
        else:
            return False
        self.live_banner=False
        return True

    def prefix(self,buf):
        return not buf or any(x.startswith(buf) for x in (STALE_LOCAL_TAIL,RX_BANNER+b"\n",RX_BANNER+b"\r\n",b"FC_OBS_BOOT ",b"FC_OBS_LOCAL ")) or (buf.startswith((b"FC_OBS_BOOT ",b"FC_OBS_LOCAL ")) and re.fullmatch(rb"[A-Za-z0-9_= ,\r]+",buf) is not None)


def recover_silent_rx(s,device,serial,list_ports,op,raw,startup,private,deadline):
    """One operator reset, only after zero received bytes; one CDC re-open at most."""
    import msvcrt
    limit=min(deadline,time.monotonic()+30)
    confirmed=False;confirmed_at=None;reopened=False;buf=b"";total=0
    last_data=time.monotonic()
    original=device
    write(private/"RX.manual_reset_requested.json",{"received_bytes":0,"maximum_manual_resets":1})
    progress("RX ZERO bytes: release BOOT, press RX RESET ONCE, then press Enter. Do NOT reset again.")
    while time.monotonic()<limit:
        if not confirmed and msvcrt.kbhit():
            ch=msvcrt.getwch()
            if ch=="\r":
                confirmed=True;confirmed_at=time.monotonic()
                write(private/"RX.manual_reset_confirmed.json",{"operator_confirmed":True})
            elif ch in ("\x03","\x1b"):
                raise ValueError("RX_MANUAL_RESET_CANCELLED")
        ports=enumerate_ports(list_ports)
        matches=[d for d in ports if re.sub(r"[:-]","",d["serial"] or "").lower()==re.sub(r"[:-]","",original["serial"] or "").lower()]
        need(len(matches)<=1,"RX_RESET_DEVICE_AMBIGUOUS")
        if matches:
            current=matches[0];op.identity(current)
            need((current["vid"],current["pid"],current["location"])==(original["vid"],original["pid"],original["location"]),"RX_RESET_DEVICE_SUBSTITUTED")
            need(select_port(list_ports,current["port"],op)==current,"RX_RESET_DEVICE_CHANGED")
        else:
            current=None
        if current!=device or not s.is_open:
            need(not total and not reopened,"RX_RESET_STREAM_INTERRUPTED")
            if s.is_open:s.close()
            if current is not None:
                s.port=current["port"];s.dtr=False;s.rts=False
                s.open();reopened=True;device=current
                progress("RX CDC re-opened on "+device["port"])
        if current is not None and s.is_open:
            need(not s.dtr and not s.rts,"RX_RESET_CONTROL_LINES")
            try:
                b=s.read(8192)
            except (serial.SerialException,OSError):
                need(not total and not reopened,"RX_RESET_READ_FAILED")
                s.close();time.sleep(.05);continue
            if b:
                raw.write(b);raw.flush();total+=len(b);buf+=b;last_data=time.monotonic()
                need(total<=MAX_RAW,"RUNTIME_RAW_BOUND")
                while b"\n" in buf:
                    line,buf=buf.split(b"\n",1);line=line.rstrip(b"\r")
                    need(len(line)<=4096 and startup.accept(line,False),"RX_RESET_UNEXPECTED_STARTUP")
                need(len(buf)<=4096 and startup.prefix(buf),"RX_RESET_UNEXPECTED_PREFIX")
            if confirmed and time.monotonic()-confirmed_at>=1 and time.monotonic()-last_data>=.5:
                # Same COM can keep a stale Windows handle after reset. Re-open
                # once only when no bytes were captured; never discard a stream.
                if not total and not reopened:
                    s.close();s.port=current["port"];s.dtr=False;s.rts=False;s.open()
                    reopened=True;device=current;last_data=time.monotonic()
                    progress("RX CDC re-opened on "+device["port"])
                    continue
                need(select_port(list_ports,device["port"],op)==device,"RX_RESET_DEVICE_CHANGED")
                return device,buf,total,reopened
        time.sleep(.02)
    raise ValueError("RX_MANUAL_RESET_RECOVERY_TIMEOUT")


def rx_command_runtime(device,serial,list_ports,op,parser,private):
    # Current safe state confirmation only: no reset, reopen, ARM or flash.
    s=serial.Serial(port=None,baudrate=115200,timeout=0,write_timeout=1,exclusive=True)
    s.dtr=False;s.rts=False;s.port=device["port"]
    buf=b"";total=0;banner=False;boot=None;parts={};status=None
    startup=RxStartup(parser)
    manual_reset=False;reset_reopened=False
    status_info=False;status_banner=False;end_sent=False;end_at=None
    transition=None;marker=None;local=None;end_ack=None;end_info=False;end_banner=False
    commands=[]
    def bound():
        need(select_port(list_ports,device["port"],op)==device and not s.dtr and not s.rts,"RX_COMMAND_DEVICE_CHANGED")
    def send(cmd,label):
        bound();data=cmd.encode("ascii")+b"\n"
        need(s.write(data)==len(data),"RX_COMMAND_WRITE")
        commands.append(cmd);write(private/("RX."+label+".json"),{"command":cmd,"bytes":len(data)})
        progress("RX "+cmd+" sent ("+label+")")
    def safe_local(d,event):
        need(d["boot"]==boot and d["event"]==event and d["phase"]==d["session"]==d["last_seq"]==d["enable"]==0 and d["mode"]==1 and d["reason"]==2 and d["generation"]>0 and d["age"]==4294967295 and d["flags"]==1 and d["requested"]==d["effective"]==(0,0),"RX_COMMAND_UNSAFE_LOCAL")
    def banner_prefix(b):
        return (RX_BANNER+b"\n").startswith(b) or (RX_BANNER+b"\r\n").startswith(b)
    try:
        s.open();bound()
        with (private/"RX.runtime.raw").open("xb") as raw:
            # Drain only recognized startup records. Keep partial bytes for
            # completion after info/status; never discard or synthesize input.
            quiet=time.monotonic()+.5;limit=time.monotonic()+5
            while time.monotonic()<quiet:
                need(time.monotonic()<limit,"RX_COMMAND_PRE_NOT_QUIET");bound();b=s.read(8192)
                if b:
                    raw.write(b);raw.flush();total+=len(b);buf+=b;quiet=time.monotonic()+.5
                    need(total<=MAX_RAW,"RUNTIME_RAW_BOUND")
                    while b"\n" in buf:
                        line,buf=buf.split(b"\n",1);line=line.rstrip(b"\r")
                        need(len(line)<=4096 and startup.accept(line,False),"RX_COMMAND_UNEXPECTED_PRE_BYTES")
                    need(len(buf)<=4096 and startup.prefix(buf),"RX_COMMAND_UNEXPECTED_PRE_BYTES")
                time.sleep(.01)
            # Adjacent read-only commands stimulate any final CDC packet.
            # An exact live banner must precede the fresh status group.
            send("info","initial_info");send("status","status_sent")
            deadline=time.monotonic()+90;last_data=time.monotonic();next_log=last_data+5
            silence_until=last_data+4
            while time.monotonic()<deadline:
                bound();b=s.read(8192)
                if b:
                    raw.write(b);raw.flush();total+=len(b);need(total<=MAX_RAW,"RUNTIME_RAW_BOUND")
                    buf+=b;last_data=time.monotonic()
                    while b"\n" in buf:
                        line,buf=buf.split(b"\n",1);line=line.rstrip(b"\r")
                        need(len(line)<=4096 and b"FC_FAULT" not in line and b"FC_COMMAND_BLOCKED" not in line,"RUNTIME_TARGET_FAULT")
                        if not parts and status is None and startup.accept(line,True):
                            banner=startup.live_banner
                            if banner:progress("RX exact live firmware banner verified")
                            continue
                        need(banner,"RUNTIME_BANNER_MISMATCH")
                        if status is not None and status_info and not status_banner:
                            need(line==RX_BANNER,"RX_COMMAND_STATUS_INFO_MISMATCH")
                            status_banner=True;continue
                        if end_ack is not None:
                            need(end_info and not end_banner and line==RX_BANNER,"RX_COMMAND_END_INFO_MISMATCH")
                            end_banner=True;continue
                        tag,d=parser.parse(line.decode("ascii"),"RX")
                        if status is None:
                            if tag=="FC_STATUS":
                                rx_status_check(parts,d);status=d;progress("RX complete pre-end CLOSED status verified")
                            else:
                                if boot is None:
                                    need(tag=="FC_OBS_LOG","RX_COMMAND_STATUS_START");boot=d["boot"]
                                    need(startup.boot is None or startup.boot==boot,"RX_STARTUP_STATUS_BOOT_MISMATCH")
                                rx_status_part(parts,tag,d,boot);progress("RX status records "+str(len(parts))+"/11")
                            continue
                        need(end_sent,"RX_COMMAND_UNSOLICITED_END")
                        if transition is None:
                            need(tag=="FC_OBS_LOCAL","RX_COMMAND_TRANSITION_REQUIRED");safe_local(d,"transition");transition=d
                        elif marker is None:
                            need(tag=="FC_TRANSITION","RX_COMMAND_TRANSITION_MARKER")
                            need(parser.uint(d["session"],base=16)==parser.uint(d["last_seq"])==0 and parser.uint(d["mode"])==1 and parser.uint(d["reason"])==2 and parser.uint(d["gen"],(1<<64)-1)==transition["generation"] and parser.uint(d["age"])==4294967295 and parser.uint(d["safe_ms"])==transition["ms"],"RX_COMMAND_TRANSITION_MISMATCH")
                            parser.elapsed(transition["ms"],parser.uint(d["ms"]));marker=d
                        elif local is None:
                            need(tag=="FC_OBS_LOCAL","RX_COMMAND_END_LOCAL_REQUIRED");safe_local(d,"end")
                            need(d["generation"]==transition["generation"] and d["id"]==transition["id"]+1,"RX_COMMAND_END_LOCAL_BINDING")
                            parser.elapsed(d["ms"],transition["ms"]);local=d
                        else:
                            need(tag=="FC_END" and d["ms"]==parser.uint(marker["ms"]),"RX_COMMAND_END_ACK")
                            end_ack=d;progress("RX complete current-boot DISARMED/zero end state verified")
                    need(len(buf)<=4096,"RUNTIME_PARTIAL_BOUND")
                now=time.monotonic();idle=now-last_data
                need(total or now<silence_until,"RX_NO_RESPONSE_NO_RESET")
                if status is None and set(parts)==RX_PARTS and not status_info and idle>=.5:
                    need(not buf or partial_status(buf[:-1] if buf.endswith(b"\r") else buf),"RX_COMMAND_BAD_STATUS_PREFIX")
                    rx_diagnostics_check(parts);send("info","status_tail_info");status_info=True
                if status is not None and not end_sent:
                    # If the optional info response is split, end stimulates its tail.
                    # It must parse exactly before any end evidence is accepted.
                    need(not buf or (status_info and not status_banner and banner_prefix(buf)),"RX_COMMAND_UNEXPECTED_AFTER_STATUS")
                    send("end","end_sent");end_sent=True;end_at=time.monotonic()
                if end_sent and end_ack is None and not end_info and now-end_at>=1 and idle>=1:
                    # Firmware's end boundary is bounded to 500 ms. Never issue
                    # a command while that boundary could still be pending.
                    if status_info and not status_banner:
                        need(banner_prefix(buf),"RX_COMMAND_BAD_STATUS_INFO_PREFIX")
                    else:
                        prefix=(b"FC_OBS_LOCAL boot="+boot.encode()+b" " if transition is None or (marker is not None and local is None) else b"FC_TRANSITION " if marker is None else b"FC_END role=RX ms=")
                        need(prefix.startswith(buf) or (buf.startswith(prefix) and re.fullmatch(rb"[A-Za-z0-9_= ,\-\r]+",buf) is not None),"RX_COMMAND_BAD_END_PREFIX")
                    send("info","end_tail_info");end_info=True
                if end_ack is not None:
                    need(not buf or (end_info and not end_banner and banner_prefix(buf)),"RX_COMMAND_BAD_FINAL_PREFIX")
                    if not buf and (not end_info or end_banner) and idle>=1:
                        bound();write(private/"RX.runtime_device.private.json",device)
                        return boot,parts,status,transition,local,end_ack,{"commands":commands,"manual_reset_confirmed":manual_reset,"reset_cdc_reopened":reset_reopened,"stale_local_tail_isolated":startup.stale,"startup_local_observed":startup.local,"startup_boot_matches_status":startup.boot==boot if startup.boot is not None else None,"status_tail_info":status_info,"end_tail_info":end_info,"all_received_banners_complete":True}
                if now>=next_log:
                    progress("RX waiting: info="+str(banner)+" status="+str(len(parts))+"/11 full="+str(status is not None)+" end="+str(end_ack is not None));next_log=now+5
                time.sleep(.02)
    finally:
        if s.is_open:s.close()
    raise ValueError("RX_COMMAND_RUNTIME_INCOMPLETE")

def command_prior_stop(base):
    folder=base/"TASK004_I2_DEPLOY_SIMPLE_CURRENT_BOOT"
    archive=folder.with_suffix(".zip")
    need(ident(archive)=={"bytes":505,"sha256":"6afef5d9b031275d2302bff7fa3c77963916904e49a9b8b72bf860a7fb9927ff"},"RX_LAST_STOP_ARCHIVE")
    terminal=(folder/"terminal.json").read_bytes()
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==terminal,"RX_LAST_STOP_TERMINAL")
    old=json.loads(terminal)
    need(old["source"]=="36a3f41eb857843f8962bcecc388aeffa83a6164" and old["status"]=="STOP" and old["stage"]=="RX_CONTINUATION" and old["failure"]=="RX_RECOVERY_REOPEN_BOUNDARY" and old["exit"]==1 and old["i3"]=="HELD" and old["write_invocations"]==old["builds"]==old["collection_reruns"]==0 and not old["roles"],"RX_LAST_STOP")
    private=folder/"PRIVATE_DO_NOT_SHARE"
    for name in ("RX.pre_reset.raw","RX.runtime.raw"):
        need(ident(private/name)==old["raw_logs"][name],"RX_LAST_STOP_RAW_IDENTITY")
    need((private/"RX.pre_reset.raw").read_bytes()==b"" and (private/"RX.runtime.raw").read_bytes()==STALE_LOCAL_TAIL,"RX_LAST_STOP_RAW")
    need(not any(f.name.startswith("TX.") for f in private.iterdir()),"RX_LAST_STOP_ACTIVITY")
    return ident(folder/"terminal.json")

def port_collision_prior(base,mac,op,parser):
    folder=base/"TASK004_I2_DEPLOY_SIMPLE_COMMAND_RECOVERY"
    archive=folder.with_suffix(".zip")
    need(ident(archive)=={"bytes":2049,"sha256":"cb491012689392f5ad2f854b82021d6f4264a7cc38a023efd80d2447c5316442"},"RX_PASS_ARCHIVE")
    terminal=(folder/"terminal.json").read_bytes()
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==terminal,"RX_PASS_TERMINAL")
    old=json.loads(terminal)
    need(old["source"]=="fd9e2210f533831db86a4f2f28b9068cf9d67006" and old["status"]=="STOP" and old["stage"]=="TX_SELECT_COM" and old["failure"]=="RX_TX_PORT_COLLISION" and old["exit"]==1 and old["i3"]=="HELD" and old["write_invocations"]==old["builds"]==old["collection_reruns"]==0 and set(old["roles"])=={"RX","TX"},"TX_COLLISION_STOP")
    rx,tx=old["roles"]["RX"],old["roles"]["TX"]
    need(rx["status"]=="PASS" and rx["write_invocations"]==0 and rx["retained_write_invocations"]==1 and rx["write_exit"]==0 and tx["status"]=="STOP" and tx["write_invocations"]==0,"RX_PASS_TX_NOT_WRITTEN")
    private=folder/"PRIVATE_DO_NOT_SHARE"
    need(not any(f.name.startswith("TX.") for f in private.iterdir()),"TX_LAST_STOP_ACTIVITY")
    raw=private/"RX.runtime.raw"
    need(ident(raw)==old["raw_logs"]["RX.runtime.raw"]==rx["runtime"]["raw"],"RX_PASS_RAW_IDENTITY")
    ev=rx["runtime"]
    need(ev["current_boot_bound"] and ev["safe_closed"] and ev["current_disarmed"] and ev["status_group_complete"] and ev["status_parts"]==11 and not ev["fault_observed"],"RX_PASS_EVIDENCE")
    device=json.loads((private/"RX.runtime_device.private.json").read_bytes());op.identity(device)
    need(device["port"]==rx["port"]==ev["port"] and re.sub(r"[:-]","",device["serial"] or "").lower()==mac.hex(),"RX_PASS_DEVICE_BINDING")
    # Bind the subsequent fresh query to the actual previous boot, not merely
    # the USB port. Private boot IDs are never printed or put in the ZIP.
    boot=None
    for line in raw.read_bytes().splitlines():
        if line.startswith(b"FC_OBS_LOG "):
            need(boot is None,"RX_PASS_DUPLICATE_BOOT_LOG")
            tag,d=parser.parse(line.decode("ascii"),"RX");boot=d["boot"]
    need(boot is not None,"RX_PASS_BOOT_MISSING")
    return device,boot,ident(folder/"terminal.json")

def select_tx_port(list_ports,op,rx_bound):
    # Three operator input attempts only; no port opens, writes or flash retries.
    for _ in range(3):
        need(select_port(list_ports,rx_bound["port"],op)==rx_bound,"RX_RUNTIME_DEVICE_CHANGED")
        candidates=sorted({d["port"] for d in enumerate_ports(list_ports) if d["port"].upper()!=rx_bound["port"].upper() and d["location"]!=rx_bound["location"]})
        progress("RX reserved "+rx_bound["port"]+"; TX candidate COM: "+(", ".join(candidates) if candidates else "none"))
        port=input("Current TX COM (previously COM5; NOT "+rx_bound["port"]+"): ").strip().upper()
        if port not in {p.upper() for p in candidates}:
            progress("Invalid or reserved TX COM; no flash started. Enter the current TX download-mode port.");continue
        dev=select_port(list_ports,port,op)
        if port==rx_bound["port"].upper() or dev["location"]==rx_bound["location"]:
            progress("RX port reserved; no flash started.");continue
        return port,dev
    raise ValueError("TX_COM_SELECTION_EXHAUSTED")

def reconnect_prior_stop(base):
    folder=base/"TASK004_I2_DEPLOY_SIMPLE_TX_PORT_RECOVERY"
    terminal=(folder/"terminal.json").read_bytes()
    with zipfile.ZipFile(folder.with_suffix(".zip")) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==terminal,"RX_RECONNECT_STOP_ARCHIVE")
    expected=dict(builds=0,collection_reruns=0,exit=1,failure="PORT_NOT_UNIQUE",i3="HELD",mode="TX_PORT_RECOVERY_NO_RX_REFLASH",raw_logs={},roles={},source="48012a9a25d811fefe9f55076945a7d24e85e0e8",stage="RX_CONTINUATION",status="STOP",write_invocations=0)
    need(json.loads(terminal)==expected,"RX_RECONNECT_STOP")
    need(not any((folder/"PRIVATE_DO_NOT_SHARE").iterdir()),"RX_RECONNECT_STOP_ACTIVITY")
    return ident(folder/"terminal.json")

def discover_rx(list_ports,op,mac,previous,seconds=60):
    deadline=time.monotonic()+seconds
    next_log=0
    while True:
        matches=[d for d in enumerate_ports(list_ports) if re.sub(r"[:-]","",d["serial"] or "").lower()==mac.hex()]
        need(len(matches)<=1,"RX_RECONNECT_AMBIGUOUS")
        if matches:
            device=matches[0]
            op.identity(device)
            need((device["vid"],device["pid"])==(previous["vid"],previous["pid"]),"RX_RECONNECT_NOT_NORMAL_MODE")
            need(select_port(list_ports,device["port"],op)==device,"RX_RECONNECT_DEVICE_CHANGED")
            progress("RX identified on "+device["port"]+"; no reset or reflash")
            return device
        now=time.monotonic()
        need(now<deadline,"RX_RECONNECT_NOT_FOUND")
        if now>=next_log:
            progress("Connect RX USB now in normal mode; do not press BOOT or RESET")
            next_log=now+5
        time.sleep(min(.5,deadline-now))

def silent_prior_stop(base):
    folder=base/"TASK004_I2_DEPLOY_SIMPLE_RX_RECONNECT"
    archive=folder.with_suffix(".zip")
    need(ident(archive)=={"bytes":435,"sha256":"9c515942546b6e84b088cc3bb53630796b2018e3d371c1fa6f1958819e6b6fac"},"RX_SILENT_STOP_ARCHIVE")
    terminal=(folder/"terminal.json").read_bytes()
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==terminal,"RX_SILENT_STOP_TERMINAL")
    empty={"bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
    expected=dict(builds=0,collection_reruns=0,exit=1,failure="RX_COMMAND_RUNTIME_INCOMPLETE",i3="HELD",mode="RX_RECONNECT_TX_NO_RX_REFLASH",raw_logs={"RX.runtime.raw":empty},roles={},source="95d9cb8cb66f43032c3de5c0362689e482a0f8d5",stage="RX_CONTINUATION",status="STOP",write_invocations=0)
    need(json.loads(terminal)==expected,"RX_SILENT_STOP")
    private=folder/"PRIVATE_DO_NOT_SHARE"
    need(ident(private/"RX.runtime.raw")==empty and not any(f.name.startswith("TX.") for f in private.iterdir()),"RX_SILENT_STOP_ACTIVITY")
    return ident(folder/"terminal.json")

def tx_sync_prior(base,mac,op,parser):
    folder=base/"TASK004_I2_DEPLOY_SIMPLE_RX_RESET_RECOVERY"
    archive=folder.with_suffix(".zip")
    need(ident(archive)=={"bytes":2270,"sha256":"4b59ccbd33db7a5587149fb4e7f37796a72ba67c77f31dea605b3ebb67801261"},"TX_SYNC_PRIOR_ARCHIVE")
    terminal=(folder/"terminal.json").read_bytes()
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==["terminal.json"] and z.testzip() is None and z.read("terminal.json")==terminal,"TX_SYNC_PRIOR_TERMINAL")
    old=json.loads(terminal)
    need(old["source"]=="4b85c55d8c7ae89819d981aacd3a1d25f786a03f" and old["mode"]=="RX_RESET_RECOVERY_TX_NO_RX_REFLASH" and old["status"]=="STOP" and old["stage"]=="TX_WRITE" and old["failure"]=="WRITE_EXIT_TX" and old["exit"]==1 and old["i3"]=="HELD" and old["write_invocations"]==1 and old["builds"]==old["collection_reruns"]==0 and set(old["roles"])=={"RX","TX"},"TX_SYNC_PRIOR_STOP")
    rx,tx=old["roles"]["RX"],old["roles"]["TX"]
    need(rx["status"]=="PASS" and rx["write_invocations"]==0 and rx["retained_write_invocations"]==1 and rx["write_exit"]==0 and rx["same_connection_guard_seen"] is True and rx["write"]["tool_data_hash_verified"] is True,"RX_RETAINED_PASS")
    need(rx["build"]==RX and rx["bytes"]==APPS["RX"][0] and rx["app_sha256"]==APPS["RX"][1],"RX_RETAINED_APP")
    need(tx["status"]=="STOP" and tx["write_invocations"]==1 and tx["write_exit"]==1 and tx["same_connection_guard_seen"] is False and tx["diagnostic"]=="Failed to connect" and "write" not in tx and "runtime" not in tx,"TX_SYNC_NOT_WRITTEN")
    need(tx["build"]==TX and tx["bytes"]==APPS["TX"][0] and tx["app_sha256"]==APPS["TX"][1],"TX_RETAINED_APP")
    private=folder/"PRIVATE_DO_NOT_SHARE"
    raw=private/"RX.runtime.raw";txlog=private/"TX.write.log"
    need(ident(raw)==old["raw_logs"]["RX.runtime.raw"]==rx["runtime"]["raw"] and ident(txlog)==old["raw_logs"]["TX.write.log"]==tx["write_log"],"TX_SYNC_PRIOR_LOGS")
    log=txlog.read_bytes()
    need(b"Failed to connect" in log and not any(x in log for x in (b"TASK004_SAME_CONNECTION_GUARD_PASS",b"Flash will be erased",b"Writing at ",b"Wrote ",b"Hash of data verified",b"TASK004_CHILD_STOP=")),"TX_SYNC_PREWRITE_ONLY")
    ev=rx["runtime"]
    need(ev["exact_banner"] and ev["banner"]==RX_BANNER.decode("ascii") and ev["current_boot_bound"] and ev["safe_closed"] and ev["current_disarmed"] and ev["status_group_complete"] and ev["status_parts"]==11 and not ev["fault_observed"],"RX_RETAINED_RUNTIME")
    device=json.loads((private/"RX.runtime_device.private.json").read_bytes());op.identity(device)
    need(device["port"]==rx["port"]==ev["port"] and re.sub(r"[:-]","",device["serial"] or "").lower()==mac.hex(),"RX_RETAINED_DEVICE")
    boot=None
    for line in raw.read_bytes().splitlines():
        if line.startswith(b"FC_OBS_LOG "):
            need(boot is None,"RX_RETAINED_DUPLICATE_BOOT")
            tag,d=parser.parse(line.decode("ascii"),"RX");boot=d["boot"]
    need(boot is not None,"RX_RETAINED_BOOT_MISSING")
    return rx,device,boot,ident(folder/"terminal.json")

def resume_rx(base,mac,serial,list_ports,op,parser,private):
    row,device,previous_boot,terminal=tx_sync_prior(base,mac,op,parser)
    port=device["port"]
    need(select_port(list_ports,port,op)==device,"RX_PASS_DEVICE_CHANGED")
    progress("RX PASS retained on "+port+"; confirming current safe state, NO RESET")
    boot,parts,status,transition,local,ack,commands=rx_command_runtime(device,serial,list_ports,op,parser,private)
    need(boot==previous_boot and not commands["manual_reset_confirmed"],"RX_PASS_BOOT_CHANGED")
    need(select_port(list_ports,port,op)==device,"RX_CONTINUATION_DEVICE_CHANGED")
    evidence=dict(row["runtime"])
    evidence.update(fresh_boot=False,boot_record=None,local_boot_state=None,rx_boot_zero=None,current_boot_matches_previous=True,usb_metadata_matches_previous=True,local_end_state={k:v for k,v in local.items() if k!="boot"},local_transition_state={k:v for k,v in transition.items() if k!="boot"},end_ack=ack,closed_status=status,status_diagnostics={k+":"+str(j):{a:b for a,b in d.items() if a!="boot"} for (k,j),d in parts.items()},raw=ident(private/"RX.runtime.raw"),command_recovery=commands)
    result=dict(row,status="PASS",write_invocations=0,last_stop_terminal=terminal,runtime=evidence,port=port)
    return result,device

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base",default=r"D:\Vibecode\biobutterfly")
    p.add_argument("--source",required=True,help="Git commit of this launcher (run record only)")
    p.add_argument("--owner-go",action="store_true",help="Owner approved USB-only run and RX risk")
    p.add_argument("--continue-tx",action="store_true",help="Retain RX PASS; no RX reset or reflash")
    a=p.parse_args()
    need(a.owner_go,"OWNER_GO_REQUIRED")
    need(os.name=="nt" and sys.version_info[:2]==(3,10) and sys.stdin.isatty(),"WINDOWS_PYTHON310_CONSOLE_REQUIRED")
    base=Path(a.base).resolve()
    repos={"RX":base/("BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_"+RX[:7]),"TX":base/("BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_"+TX[:7])}
    need(a.continue_tx,"RX_RECONNECT_TX_ONLY_REQUIRED")
    out=base/"TASK004_I2_DEPLOY_SIMPLE_TX_SYNC_RECOVERY"
    archive=out.with_suffix(".zip")
    need(not archive.exists() and not archive.is_symlink(),"RUN_EXISTS")
    out.mkdir(exist_ok=False)
    private=out/"PRIVATE_DO_NOT_SHARE";private.mkdir()
    report=dict(source=a.source,status="STOP",roles={},i3="HELD",write_invocations=0,builds=0,collection_reruns=0,mode="TX_SYNC_RECOVERY_NO_RX_REFLASH")
    stage="CHECK_FILES";rc=1
    try:
        progress("Checking retained RX evidence and TX app/tool" if a.continue_tx else "Checking accepted app files and installed tools")
        apps={k:w/E/".pio/build"/("fcl_"+k.lower())/"firmware.bin" for k,w in repos.items()}
        for k,w in repos.items():
            need(git(w,"rev-parse","HEAD")==HEADS[k],"BUILD_HEAD_"+k)
            if not a.continue_tx or k=="TX":app_check(apps[k],k)
        # Read the existing private role mapping only; never expose it.
        configs={k:(w/E/"include/local_config.h").read_bytes() for k,w in repos.items()}
        need(configs["RX"]==configs["TX"],"PRIVATE_PAIR_MISMATCH")
        # Use the already accepted build receipt's private MAC mapping pin.
        # Read just these two records and the referenced receipt; no old
        # qualification, build, artifact inventory or ledger traversal.
        root=Path(git(repos["RX"],"rev-parse","--path-format=absolute","--git-common-dir"))/"task004_private"
        admitted=root/"OBS3_MEM1_RX1_ONE_USE"
        ctx=json.loads((admitted/"context.json").read_bytes())
        receipt=json.loads((admitted/"receipt.json").read_bytes())
        need(ctx["head"]==receipt["head"]==RX and Path(ctx["repo"]).resolve()==repos["RX"].resolve() and receipt["admission_sha256"]=="cfbd41efa6855f3810cf990e58c10afe115759406bc1b3e5ac04976afeddb2ce","ACCEPTED_PRIVATE_BINDING")
        prior=Path(ctx["prior"])/E/"evidence/local/I1_R2/receipt.json"
        raw=prior.read_bytes()
        need(hashlib.sha256(raw).hexdigest()==receipt["prior_receipt_sha256"],"ACCEPTED_PRIVATE_RECEIPT")
        pin=json.loads(raw)["private_hashes"]["include/local_config.h"]
        need(all(hashlib.sha256(b).hexdigest()==pin for b in configs.values()),"ACCEPTED_DEVICE_MAPPING")
        macs={k:mac_from_config(configs[k],k) for k in APPS}
        need(macs["RX"]!=macs["TX"],"PRIVATE_PAIR_COLLISION")
        parser_dir=repos["RX"]/E/"test/obs_cr"
        for name,pin in (("obs_runtime.py","19bbc3cffb4b6de807e6f76b52346ce986924a04"),("obs_archive.py","cf42483f2be55c01b7d39bc4c1695732dd3a002a")):
            f=parser_dir/name
            need(not f.is_symlink() and blob(f.read_bytes())==pin,"RUNTIME_PARSER_PIN")
        sys.path.insert(0,str(parser_dir));import obs_runtime as parser
        sys.path.pop(0)
        import serial
        from serial.tools import list_ports
        op=SimpleNamespace(identity=identity)
        rx_module=(Path(ctx["core"])/"packages/tool-esptoolpy/esptool/__init__.py").resolve()
        # Resolve the already-installed standalone TX package in the same
        # Python environment used for flashing; do not install anything.
        origin=subprocess.check_output([sys.executable,"-B","-X","utf8","-c","import importlib.util; print(importlib.util.find_spec('esptool').origin)"],cwd=str(Path(sys.executable).parent),env=tool_env(),timeout=30).decode().strip()
        modules={"TX":Path(origin).resolve()}
        if not a.continue_tx:modules["RX"]=rx_module
        for k,f in modules.items():
            need(f.is_file() and f.name=="__init__.py" and f.parent.name=="esptool","TOOL_MODULE_"+k)
        if not a.continue_tx:need(ident(rx_module.parent.parent/"esptool.py")["sha256"]=="a0fd5aa56a85907d137f945cbd777f1d581677cb846319fb1234af021e676753","RX_TOOL_SCRIPT")
        # The accepted TX installed package inventory is small (53 files).
        folder=modules["TX"].parent
        files={x.relative_to(folder).as_posix():ident(x) for x in sorted(folder.rglob("*")) if x.is_file() and "__pycache__" not in x.parts}
        need(hashlib.sha256(json.dumps(files,sort_keys=True,separators=(",",":")).encode()).hexdigest()=="684cbb6d4327a2085e13279d853d77cca187463c242b1eb0ef2a40c46719fd1a","TX_TOOL_PACKAGE")
        print("USB ONLY. No servo/actuator/PCB/2S. Neutral sticks, buttons released. RX single app slot, no full backup or guaranteed rollback; current security/layout unknown.",flush=True)
        rx_bound=None
        if a.continue_tx:
            stage="RX_CONTINUATION"
            report["roles"]["RX"],rx_bound=resume_rx(base,macs["RX"],serial,list_ports,op,parser,private)
            progress("RX PASS (retained flash); proceeding directly to TX")
        for role in (("TX",) if a.continue_tx else ("RX","TX")):
            if role=="TX":
                need(report["roles"]["RX"]["status"]=="PASS" and rx_bound is not None,"RX_RUNTIME_REQUIRED")
                need(select_port(list_ports,rx_bound["port"],op)==rx_bound,"RX_RUNTIME_DEVICE_CHANGED")
            stage=role+"_SELECT_COM"
            size,digest,end,chip,_,baud,version=APPS[role]
            row=report["roles"][role]=dict(status="STOP",app_sha256=digest,bytes=size,build=HEADS[role],write_invocations=0)
            print("TX DOWNLOAD MODE (if not already done): hold B2 + B4 + BOOT, press/release EN, then release B2/B4/BOOT. Close serial monitors. Do not reset RX.",flush=True)
            if role=="TX":
                port,dev=select_tx_port(list_ports,op,rx_bound)
                need(port!=rx_bound["port"] and dev["location"]!=rx_bound["location"],"RX_TX_PORT_COLLISION")
            else:
                port=input("Current RX COM (e.g. COM3): ").strip().upper()
                need(re.fullmatch(r"COM[1-9][0-9]{0,3}",port) is not None,"CURRENT_COM_REQUIRED")
                dev=select_port(list_ports,port,op)
            app_check(apps[role],role)
            need(select_port(list_ports,port,op)==dev,"PORT_CHANGED")
            if role=="TX":need(select_port(list_ports,rx_bound["port"],op)==rx_bound,"RX_RUNTIME_DEVICE_CHANGED")
            row["port"]=port
            stage=role+"_WRITE"
            q=dict(role=role,module_parent=str(modules[role].parent.parent),module_file=str(modules[role]),version=version,mac=macs[role].hex(),port=port,chip=chip,baud=baud,app=str(apps[role]),bytes=size,sha256=digest,end=end)
            progress(role+" official esptool "+version+" connect + app-only write; normal synchronization")
            path=private/(role+".write.log")
            row["write_invocations"]=1;report["write_invocations"]+=1
            try:
                with path.open("xb") as log:
                    proc=subprocess.run([sys.executable,"-B","-X","utf8","-u","-c",CHILD],input=json.dumps(q).encode(),stdout=log,stderr=subprocess.STDOUT,cwd=str(Path(sys.executable).parent),env=tool_env(),timeout=300 if role=="RX" else 600,check=False)
                    row["write_exit"]=proc.returncode
            finally:
                if path.is_file():
                    row["write_log"]=ident(path)
                    raw=path.read_bytes()
                    row["same_connection_guard_seen"]=b"TASK004_SAME_CONNECTION_GUARD_PASS" in raw
                    if row.get("write_exit")!=0:row["diagnostic"]=failure_text(raw)
            need(row.get("write_exit")==0,"WRITE_EXIT_"+role)
            check_write_identity(raw,role,macs[role])
            row["write"]=verify_write(raw,role)
            progress(role+" write verified; normal reset and fresh safe runtime")
            stage=role+"_RUNTIME"
            row["runtime"]=runtime(role,dev,serial,list_ports,op,parser,private)
            row["status"]="PASS"
            if role=="RX":rx_bound=json.loads((private/"RX.runtime_device.private.json").read_bytes())
            progress(role+" PASS")
        stage="FINAL_DEVICE_CHECK"
        for role in ("RX","TX"):
            meta=json.loads((private/(role+".runtime_device.private.json")).read_bytes())
            need(select_port(list_ports,meta["port"],op)==meta,"FINAL_RUNTIME_DEVICE_CHANGED")
        report["status"]="I2_DEPLOYMENT_PASS_I3_HELD";rc=0
    except BaseException as exc:
        report["stage"]=stage
        msg=str(exc)
        report["failure"]=msg if re.fullmatch(r"[A-Z0-9_]{3,90}",msg) else type(exc).__name__
        progress("STOP: "+stage+" / "+report["failure"])
        for role,row in report["roles"].items():
            if "diagnostic" in row:progress(role+": "+row["diagnostic"])
    finally:
        report["exit"]=rc
        report["raw_logs"]={f.name:ident(f) for f in private.glob("*") if f.is_file() and (f.suffix==".raw" or f.suffix==".log")}
        write(out/"terminal.json",report)
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:z.write(out/"terminal.json","terminal.json")
        progress(report["status"]+" | "+str(archive))
        progress("Raw logs private. I3 HELD. No automatic reflash.")
    return rc
if __name__=="__main__":raise SystemExit(main())
