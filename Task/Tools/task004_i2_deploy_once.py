"""TASK-004 §32/33: one app-only RX-first deployment, USB-only.
No build, collection rerun, I3 commands, flash readback, restore or retry.
All device identifiers and raw logs stay in the local private ledger.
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
import traceback
import zipfile

RX="ded169f05c45ddfba8af470239d025de0beb489e"
TX="ae3fca660d1dcb165e7fa25c85c16bc69102da9f"
TREES={"RX":"77698d6b11e55c59022a87cd550c4882724accac","TX":"153e5ec42cc22671f3e5f0acd1ff3d80200168c9"}
HEADS={"RX":RX,"TX":TX}
AD="cfbd41efa6855f3810cf990e58c10afe115759406bc1b3e5ac04976afeddb2ce"
PROPOSAL="10cee3d07be7b26d1f81a4996f38d62e9e3aaa8060f360858667f6e3a54297ba"
OFFLINE_BLOB="1ce9ae578479189cd6169ac3a140418e3567cc7c"
OFFLINE_COMMIT="ec5237aa1a28bd1616d1e496a0f85555bdf43bf8"
OFFLINE_ZIP="32f58b15bcc1ab4364e3a595e5da08319c5470f63fb7f51bd3feb60bc4814ccd"
OWNER="TASK004_I2_DEPLOY_GO "+RX+" "+PROPOSAL
SA="https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7437264878"
E=Path("experiments/flight_virtual_bench")
APPS={"RX":(747520,"6045dcecb5a82d502c195ff225d3fd92dc9405faf7b16e05da4bdcd65dfd8233",0xc7000,"esp32c3","COM3",115200,"4.5.1"),"TX":(766768,"244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f",0xcc000,"esp32","COM5",57600,"4.8.1")}
NAMESPACE="TASK004_I2_DEPLOY_ONE_USE"
MAX_RAW=1024*1024
def need(ok,why):
    if not ok:raise ValueError(why)
def exists(p):return p.exists() or p.is_symlink()
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()
def ident(p):return dict(bytes=p.stat().st_size,sha256=sha(p))
def read(p):return json.loads(p.read_bytes())
def write(p,v):
    with p.open("x",encoding="utf-8") as f:
        json.dump(v,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
def git(repo,*args):
    q=subprocess.run(["git","-C",str(repo),*args],capture_output=True,check=True,timeout=120)
    return q.stdout
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def safe_failure(exc):
    reason=str(exc)
    if not re.fullmatch(r"[A-Z0-9_]{3,90}",reason):reason="PRIVATE_DETAIL_WITHHELD"
    out=dict(type=type(exc).__name__,predicate=reason,frames=[dict(module=Path(x.filename).name,function=x.name,line=x.lineno) for x in traceback.extract_tb(exc.__traceback__) if Path(x.filename).name in ("<task004_i2_deploy_once>","task004_i2_deploy_once.py","obs3_production.py","obs3_rx1_lineage.py","obs_runtime.py","obs3_offline.py")][-10:])
    if isinstance(exc,subprocess.TimeoutExpired):out["timeout_seconds"]=exc.timeout
    if isinstance(exc,subprocess.CalledProcessError):out["subprocess_exit"]=exc.returncode
    return out
def env_for_tool():
    env={k:v for k,v in os.environ.items() if k.upper() not in ("PYTHONPATH","PYTHONHOME","PYTHONSTARTUP") and not k.upper().startswith("ESPTOOL_")}
    env.update(PYTHONDONTWRITEBYTECODE="1",PYTHONUTF8="1",ESPTOOL_OPEN_PORT_ATTEMPTS="1")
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
# Run the original installed esptool main and original write_flash function.
# The narrow dispatch wrapper adds an identity/artifact check on the SAME
# connected loader object immediately before the original write function.
# No flash readback, force, security override or alternate write function.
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
need(q["role"] in ("RX","TX") and q["mode"] in ("identity","write"))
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
base=["--chip",q["chip"],"--port",q["port"],"--baud",str(q["baud"]),"--before","no_reset","--after","no_reset","--connect-attempts","1"]
if q["mode"]=="identity":
    original=esptool.flash_id
    def guarded_identity(esp,args):
        device(esp)
        print("TASK004_DEVICE_IDENTITY_PASS",flush=True)
        return original(esp,args)
    # flash_id is JEDEC identification, not flash-content readback.
    # It runs after normal SPI attachment, unlike the initial MAC banner.
    esptool.flash_id=guarded_identity
    esptool.main(base+["--no-stub","flash_id"])
else:
    original=esptool.write_flash
    def guarded_write(esp,args):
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
    esptool.main(base+["write_flash","--flash_mode","dio","--flash_freq","40m","--flash_size","4MB","0x10000",q["app"]])
"""
def check_identity(raw,role,expected,identity_only=False):
    s=raw.decode("utf-8",errors="replace").replace("\r","\n")
    version=APPS[role][6]
    need(("esptool.py v"+version) in s,"DEVICE_TOOL_VERSION")
    desc=r"Chip is ESP32-C3 \(revision v0\.4\)" if role=="RX" else r"Chip is ESP32-D0WD-V3 \(revision v3\.1\)"
    need(re.search(desc,s) is not None,"DEVICE_CHIP_REVISION")
    macs=re.findall(r"(?im)^MAC:\s*([0-9a-f]{2}(?::[0-9a-f]{2}){5})\s*$",s)
    need(bool(macs) and all(bytes.fromhex(x.replace(":",""))==expected for x in macs),"DEVICE_PRIVATE_MAC_MISMATCH")
    if identity_only:need(s.count("TASK004_DEVICE_IDENTITY_PASS")==1 and "Detected flash size: 4MB" in s,"DEVICE_FLASH_IDENTITY")
def self_test():
    for role in APPS:
        n,_,end,*_=APPS[role]
        good=("Flash will be erased from 0x00010000 to "+hex(end-1)+"...\nTASK004_SAME_CONNECTION_GUARD_PASS\nWrote "+str(n)+" bytes (100 compressed) at 0x00010000 in 1.0 seconds...\nHash of data verified.\n").encode()
        need(verify_write(good,role)["bytes"]==n,"FIXTURE_POSITIVE")
        for bad in (good.replace(b"0x00010000",b"0x00000000",1),good.replace(b"Hash of data verified.",b""),good+good,good.replace(b"TASK004_SAME_CONNECTION_GUARD_PASS",b"")):
            try:verify_write(bad,role)
            except ValueError:continue
            raise ValueError("FIXTURE_NEGATIVE")
    child=compile(CHILD,"<guarded_esptool_child>","exec")
    # Fake installed module, fake connected loader, fake opened image.
    # No pyserial, device or actual esptool call in these focused fixtures.
    import io,types,contextlib
    count=0
    for role in APPS:
        for case in ("pass","identity","bad_mac","bad_chip","bad_flash","bad_address","bad_bytes","bad_flags","bad_range"):
            module=types.ModuleType("esptool")
            module.__file__=str(Path("fake_esptool/__init__.py").resolve());module.__version__=APPS[role][6]
            calls=[]
            def original(esp,args):calls.append("ORIGINAL")
            module.write_flash=original;module.flash_id=original
            wanted=bytes.fromhex("020102030405")
            fake=types.SimpleNamespace(secure_download_mode=False,CHIP_NAME=("ESP32-C3" if role=="RX" else "ESP32"),_port=types.SimpleNamespace(port=APPS[role][4]),
                get_chip_description=lambda:("ESP32-C3 (revision v0.4)" if role=="RX" else "ESP32-D0WD-V3 (revision v3.1)"),
                read_mac=lambda:wanted if case!="bad_mac" else bytes(6),flash_id=lambda:0x1640ef if case!="bad_flash" else 0x1540ef)
            if case=="bad_chip":fake.CHIP_NAME="WRONG"
            payload=b"synthetic application fixture";app=io.BytesIO(payload if case!="bad_bytes" else b"bad");app.name=str(Path("fake_app.bin").resolve())
            args=types.SimpleNamespace(operation="write_flash",before="no_reset",after="no_reset",flash_mode="dio",flash_freq="40m",flash_size="4MB",force=case=="bad_flags",erase_all=False,encrypt=False,encrypt_files=None,addr_filename=[(0 if case=="bad_address" else 65536,app)])
            def fake_main(argv):
                if "write_flash" in argv:module.write_flash(fake,args)
                else:module.flash_id(fake,args)
            module.main=fake_main
            q=dict(role=role,mode="identity" if case=="identity" else "write",module_parent=str(Path("fake_esptool").resolve().parent),module_file=module.__file__,version=module.__version__,mac=wanted.hex(),port=APPS[role][4],chip=APPS[role][3],baud=APPS[role][5],app=app.name,bytes=len(payload),sha256=sha_bytes(payload),end=65536+(8192 if case=="bad_range" else 4096))
            old_module=sys.modules.get("esptool");old_stdin=sys.stdin;old_path=sys.path[:]
            failed=False
            try:
                sys.modules["esptool"]=module;sys.stdin=io.StringIO(json.dumps(q))
                with contextlib.redirect_stdout(io.StringIO()):
                    try:exec(child,{"__name__":"fake_child"})
                    except RuntimeError:failed=True
            finally:
                sys.stdin=old_stdin;sys.path[:]=old_path
                if old_module is None:sys.modules.pop("esptool",None)
                else:sys.modules["esptool"]=old_module
            good=case in ("pass","identity")
            need(failed!=good and calls==(["ORIGINAL"] if good else []),"CHILD_FIXTURE_DISPATCH")
            count+=1
    return {"write_log_parser":10,"same_connection_fake_dispatch":count}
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
    parts={};boot_record=None;local_record=None;status_record=None;deadline=time.monotonic()+90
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
                            banner=True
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
                                status=True;status_record=d;after_status=time.monotonic()
                            else:
                                need(sent and not status and tag in ("FC_OBS_LOG","FC_OBS_INGRESS","FC_OBS_AUTH","FC_OBS_EMIT_STATUS","FC_OBS_KIND","FC_OBS_TICK") and d["boot"]==boot,"RUNTIME_UNEXPECTED_PROTOCOL")
                                key=(tag,d["kind"] if tag=="FC_OBS_KIND" else 0);need(key not in parts,"RUNTIME_DUPLICATE_STATUS_PART");parts[key]=d
                        elif banner and line:raise ValueError("RUNTIME_UNEXPECTED_LINE")
                    need(len(buf)<=4096,"RUNTIME_PARTIAL_BOUND")
                if banner and boot and (role=="TX" or local) and not sent:
                    need(s.write(b"status\n")==7,"RUNTIME_STATUS_WRITE")
                    sent=True
                    write(private/(role+".status_sent.json"),{"command":"status","bytes":7})
                if status and time.monotonic()-after_status>=1 and not buf:
                    need(topology(list_ports,device)==m and not s.dtr and not s.rts,"RUNTIME_FINAL_IDENTITY")
                    write(private/(role+".runtime_device.private.json"),m)
                    return dict(exact_banner=True,banner=expected.decode("ascii"),fresh_boot=True,boot_record=boot_record,local_boot_state=local_record,safe_closed=True,rx_boot_zero=(True if role=="RX" else None),status_group_complete=True,closed_status=status_record,status_diagnostics={k+":"+str(j):{a:b for a,b in v.items() if a!="boot"} for (k,j),v in parts.items()},fault_observed=False,usb_reopens=reopens,port=m["port"],raw=ident(private/(role+".runtime.raw")),status_parts=len(parts),boot_id_private=True)
                time.sleep(.01)
    finally:
        if s is not None:s.close()
    raise ValueError("RUNTIME_ADMISSION_TIMEOUT")
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--owner-go",required=True);ap.add_argument("--base",default=r"D:\Vibecode\biobutterfly");a=ap.parse_args()
    need(a.owner_go==OWNER,"EXACT_OWNER_GO_REQUIRED")
    need(os.name=="nt" and sys.version_info[:2]==(3,10),"ADMITTED_WINDOWS_PYTHON310")
    need(sys.stdin.isatty(),"CONSOLE_STDIN_REQUIRED")
    base=Path(a.base).resolve();repo=base/("BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_"+RX[:7]);tx=base/("BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_"+TX[:7])
    out=base/"TASK004_I2_DEPLOY_EVIDENCE_ded169f";archive=out.with_suffix(".zip")
    need(not exists(out) and not exists(archive),"OUTPUT_CONFLICT_NO_RETRY");out.mkdir()
    report=dict(schema="TASK004_I2_DEPLOY_HANDOFF_V1",head=RX,proposal_sha256=PROPOSAL,admission_sha256=AD,owner_go=OWNER,sa=SA,status="STOP",roles={},i3="HELD",target_builds=0,collection_reruns=0,write_launches=0)
    ledger=None;created_here=False;stage="OFFLINE_IDENTITY";rc=1;protected=None;histories=None
    try:
        report["focused_parser_fixtures"]=self_test()
        os.environ.pop("GIT_LFS_PATH",None);os.environ["GIT_OPTIONAL_LOCKS"]="0";sys.dont_write_bytecode=True
        for role,w in (("RX",repo),("TX",tx)):
            need(git(w,"rev-parse","HEAD").decode().strip()==HEADS[role] and git(w,"rev-parse","HEAD^{tree}").decode().strip()==TREES[role] and not git(w,"status","--porcelain","--untracked-files=all").strip(),"WORKTREE_IDENTITY")
        for row in git(repo,"ls-tree","-r",RX,"--",E.as_posix()+"/test").decode().splitlines():
            meta,n=row.split("\t",1);_,kind,pin=meta.split();p=repo/n
            need(kind=="blob" and p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(repo) and blob(p.read_bytes())==pin,"EXACT_HOST_BYTES")
        sys.path.insert(0,str(repo/E/"test/obs_cr"))
        import obs3_production as prod
        import obs3_rx1_lineage as lineage
        import obs_operator as op
        import obs_runtime as parser
        root=prod.alias_free(prod.common(repo)/"task004_private")
        need(root==prod.common(tx)/"task004_private","COMMON_REPOSITORY")
        need(not any(exists(root/n) for n in (NAMESPACE,"I2_ARTIFACT_ACCEPTANCE.json","I3_EXTERNAL_RELEASE.json","I3_RECEIPT.json","I3_ONE_USE")),"DEPLOYMENT_NAMESPACE_CONFLICT")
        zpath=prod.alias_free(base/("TASK004_I2_FINAL_OFFLINE_"+OFFLINE_COMMIT[:7]+".zip"))
        need(sha(zpath)==OFFLINE_ZIP,"I2_ARCHIVE_IDENTITY")
        with zipfile.ZipFile(zpath) as z:
            need(z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==5,"I2_ARCHIVE_INVENTORY")
            pbytes=z.read("deployment_held_proposal.json");term=json.loads(z.read("terminal.json"))
        need(sha_bytes(pbytes)==PROPOSAL,"DEPLOYMENT_PROPOSAL_DIGEST")
        proposal=json.loads(pbytes)
        need(proposal["status"]=="HELD_NO_AUTHORITY" and proposal["order"]==["RX","TX"] and term["outer_exit"]==0 and term["blockers"]==[],"I2_OFFLINE_STATUS")
        roles=prod.role_artifact_identities(repo,RX)
        need(roles==proposal["roles"]=={k:dict(build_sha=HEADS[k],binary_sha256=v[1]) for k,v in APPS.items()},"ROLE_ARTIFACT_IDENTITY")
        settings=prod.read_json(root/"OBS3_MEM1_RX1_ONE_USE/context.json")
        core=prod.alias_free(Path(settings["core"]))
        history=("OBS3_ONE_USE","OBS3_MEM1_ONE_USE","OBS3_MEM1_RX1_ONE_USE","OBS3_MEM1_TX_COLLECTION_RECOVERY_R1")
        auth=("OBS3_EXTERNAL_RELEASE.json","OBS3_RECEIPT.json","OBS3_MEM1_EXTERNAL_RELEASE.json","OBS3_MEM1_RECEIPT.json","OBS3_MEM1_RX1_EXTERNAL_RELEASE.json","OBS3_MEM1_RX1_RECEIPT.json")
        def histories():return ({n:lineage.inventory(root/n,prod) for n in history},{n:lineage.file_identity(root/n,prod) for n in auth})
        protected=histories()
        # Reuse pinned offline tool-identity function; do not rerun F01/F02.
        b=git(repo,"cat-file","blob",OFFLINE_BLOB);need(blob(b)==OFFLINE_BLOB,"I2_TOOL_HELPER_BLOB")
        ns={"__name__":"offline_tool_identity_only"};exec(compile(b,"<pinned_i2_tool_identity>","exec"),ns)
        def tools_check():need(ns["deployment_tools"](core)==proposal["tools"],"DEPLOYMENT_TOOL_IDENTITY")
        tools_check()
        txorigin=subprocess.run([sys.executable,"-B","-X","utf8","-c","import importlib.util; print(importlib.util.find_spec('esptool').origin)"],cwd=str(Path(sys.executable).parent),env=env_for_tool(),capture_output=True,timeout=30,check=True).stdout.decode("utf-8").strip()
        modules={"TX":prod.alias_free(Path(txorigin)),"RX":prod.alias_free(core/"packages/tool-esptoolpy/esptool/__init__.py")}
        need(ident(modules["TX"])==proposal["tools"]["TX"]["module_file"] and modules["RX"].is_file(),"DEPLOYMENT_MODULE_IDENTITY")
        def rx_tool_inventory():
            folder=core/"packages/tool-esptoolpy"
            return {p.relative_to(folder).as_posix():ident(p) for p in sorted(folder.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}
        rx_tools_initial=rx_tool_inventory()
        need(rx_tools_initial and "esptool/__init__.py" in rx_tools_initial,"RX_TOOL_INVENTORY")
        paths={}
        for role,w in (("RX",repo),("TX",tx)):
            folder=w/E/".pio/build"/("fcl_"+role.lower());paths[role]={n:prod.alias_free(folder/n) for n in ("firmware.bin","bootloader.bin","partitions.bin","firmware.elf","firmware.map")}
            paths[role]["boot_app0.bin"]=prod.alias_free(core/"packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin")
            n,d,end,chip,port,baud,version=APPS[role];p=proposal["write_plan"][role]
            need(p==dict(role=role,chip=chip,historical_port=port,historical_baud=baud,app=d,bytes=n,offset=65536,erase_range=[65536,end],artifact_path=str(paths[role]["firmware.bin"]),flash_mode="dio",flash_freq="40m",flash_size="4MB",before="no_reset",after="no_reset",max_launches=1),"EXACT_WRITE_PLAN")
        def artifacts_check():
            for role in APPS:
                need({n:ident(p) for n,p in paths[role].items()}==term["roles"][role]["artifacts"],"ARTIFACT_IDENTITY")
            need(histories()==protected,"HISTORICAL_LEDGER_MUTATION")
        artifacts_check()
        private_pins={p:sha(repo/E/p) for p in prod.PRIVATE}
        need(private_pins=={p:sha(tx/E/p) for p in prod.PRIVATE},"PRIVATE_PAIR_IDENTITY")
        def prewrite_identity():
            artifacts_check();tools_check()
            need(rx_tool_inventory()==rx_tools_initial,"RX_TOOL_INVENTORY_CHANGED")
            for role,w in (("RX",repo),("TX",tx)):
                need(git(w,"rev-parse","HEAD").decode().strip()==HEADS[role] and git(w,"rev-parse","HEAD^{tree}").decode().strip()==TREES[role] and not git(w,"status","--porcelain","--untracked-files=all").strip(),"WORKTREE_IDENTITY")
                need({p:sha(w/E/p) for p in prod.PRIVATE}==private_pins,"PRIVATE_PAIR_CHANGED")
        data=(repo/E/"include/local_config.h").read_bytes()
        macs={role:bytes(prod.array(data,role.lower()+"_mac",6)) for role in APPS}
        need(macs["RX"]!=macs["TX"] and all(any(x) for x in macs.values()),"PRIVATE_PAIR_IDENTITY")
        stage="LOCAL_BENCH_CONFIRM"
        print("USB ONLY. Disconnect all actuators, servo, PCB and battery/2S. Keep sticks neutral and buttons released. RX single slot: no backup/guaranteed recovery. Do not change cables after identifying a role.",flush=True)
        need(input("Type USB_ONLY_RX_RISK_ACCEPTED to start this one deployment: ").strip()=="USB_ONLY_RX_RISK_ACCEPTED","BENCH_CONFIRMATION")
        import serial
        from serial.tools import list_ports
        stage="EXCLUSIVE_DEPLOYMENT_LEDGER"
        ledger=root/NAMESPACE;ledger.mkdir(exist_ok=False);created_here=True
        write(ledger/"release.json",dict(schema="TASK004_I2_DEPLOY_RELEASE_V1",owner_go=OWNER,proposal_sha256=PROPOSAL,sa_review=SA,roles=roles,order=["RX","TX"],rx_single_slot_risk_accepted=True,usb_only=True,max_write_launches_per_role=1,i3="HELD"))
        report["release_issued"]=True
        rx_runtime_port=None
        def rx_gate():
            passed=report["roles"]["RX"]
            need(passed["status"]=="PASS" and read(ledger/"RX.PASS.json")==json.loads(json.dumps(passed)),"RX_GATE_BEFORE_TX")
            need(ident(ledger/"RX.runtime.raw")==passed["runtime"]["raw"] and ident(ledger/"RX.write.private.log")==passed["write_log"],"RX_ACCEPTED_EVIDENCE_CHANGED")
            need(read(ledger/"RX.consumed.json")==dict(status="CONSUMED_BEFORE_WRITE_LAUNCH",receipt_sha256=sha(ledger/"RX.receipt.json")),"RX_RECEIPT_CHANGED")
            need(select_port(list_ports,rx_runtime_port,op)==read(ledger/"RX.runtime_device.private.json"),"RX_RUNTIME_DEVICE_CHANGED")
        for role in ("RX","TX"):
            if role=="TX":rx_gate()
            row=report["roles"][role]={"status":"STOP","write_launches":0}
            n,d,end,chip,default,baud,version=APPS[role]
            stage=role+"_DEVICE_IDENTITY"
            print("Put "+role+" in ROM download mode ONCE (hold BOOT, press RESET/EN, release BOOT). Do not reset the other board.",flush=True)
            port=input("Current "+role+" COM port ["+default+"]: ").strip().upper() or default
            need(re.fullmatch(r"COM[1-9][0-9]{0,3}",port) is not None,"DEVICE_PORT_FORMAT")
            dev=select_port(list_ports,port,op)
            if role=="TX":need(port!=rx_runtime_port,"RX_TX_PORT_COLLISION")
            write(ledger/(role+".device.private.json"),dev)
            q=dict(role=role,mode="identity",module_parent=str(modules[role].parent.parent),module_file=str(modules[role]),version=version,mac=macs[role].hex(),port=dev["port"],chip=chip,baud=baud,app=str(paths[role]["firmware.bin"]),bytes=n,sha256=d,end=end)
            def run_tool(mode,timeout):
                q["mode"]=mode;p=ledger/(role+"."+mode+".private.log")
                started=time.monotonic()
                try:
                    with p.open("xb") as log:
                        try:
                            proc=subprocess.run([sys.executable,"-B","-X","utf8","-c",CHILD],input=json.dumps(q).encode(),stdout=log,stderr=subprocess.STDOUT,cwd=str(Path(sys.executable).parent),env=env_for_tool(),timeout=timeout,check=False)
                            row[mode+"_exit"]=proc.returncode
                        finally:log.flush();os.fsync(log.fileno())
                    need(proc.returncode==0,role+"_"+mode.upper()+"_EXIT")
                    return p.read_bytes()
                finally:
                    row[mode+"_duration_seconds"]=round(time.monotonic()-started,3)
                    if p.is_file():
                        row[mode+"_log"]=ident(p)
                        marker=re.findall(rb"(?m)^TASK004_CHILD_STOP=([A-Z0-9_]{3,60})\r?$",p.read_bytes())
                        if marker:row[mode+"_guard_predicate"]=marker[-1].decode("ascii")
            check_identity(run_tool("identity",45),role,macs[role],identity_only=True)
            need(select_port(list_ports,port,op)==dev,"DEVICE_IDENTITY_CHANGED")
            row["device_identity_match"]=True;row["port"]=port
            stage=role+"_PREWRITE"
            prewrite_identity()
            need(select_port(list_ports,port,op)==dev,"DEVICE_IDENTITY_CHANGED")
            if role=="TX":rx_gate()
            receipt=dict(schema="TASK004_I2_ROLE_ONE_USE_V1",role=role,build_sha=HEADS[role],binary_sha256=d,bytes=n,erase_range=[65536,end],proposal_sha256=PROPOSAL,owner_go=OWNER,port=port,device_identity_sha256=sha(ledger/(role+".device.private.json")),tool_identity=proposal["tools"][role],max_launches=1)
            write(ledger/(role+".receipt.json"),receipt)
            write(ledger/(role+".consumed.json"),dict(status="CONSUMED_BEFORE_WRITE_LAUNCH",receipt_sha256=sha(ledger/(role+".receipt.json"))))
            row["write_launches"]=1;report["write_launches"]+=1
            stage=role+"_APP_ONLY_WRITE"
            print(role+" app-only write (one use)",flush=True)
            raw=run_tool("write",300 if role=="RX" else 600)
            check_identity(raw,role,macs[role]);row["write"]=verify_write(raw,role)
            stage=role+"_NORMAL_RUNTIME"
            row["runtime"]=runtime(role,dev,serial,list_ports,op,parser,ledger)
            row["status"]="PASS";write(ledger/(role+".PASS.json"),row)
            if role=="RX":rx_runtime_port=row["runtime"]["port"]
            print(role+" DEPLOYMENT PASS",flush=True)
        stage="FINAL_PRESERVATION"
        prewrite_identity();rx_gate()
        for role in ("RX","TX"):
            meta=read(ledger/(role+".runtime_device.private.json"))
            need(select_port(list_ports,meta["port"],op)==meta,"FINAL_RUNTIME_DEVICE_CHANGED")
        report["preservation"]="MATCH"
        # Only evidence is emitted. Canonical I2 acceptance / I3 release
        # remain absent until SA reviews the actual deployment.
        need(not any(exists(root/n) for n in ("I2_ARTIFACT_ACCEPTANCE.json","I3_EXTERNAL_RELEASE.json","I3_RECEIPT.json","I3_ONE_USE")),"PHYSICAL_NAMESPACE_CONFLICT")
        write(ledger/"I2_ARTIFACT_ACCEPTANCE_PROPOSED.json",dict(schema="I2_ARTIFACT_ACCEPTANCE_V1",head=RX,status="I2_ACCEPTED",rx_single_slot_risk_accepted=True,roles=roles))
        report["proposed_i2_artifact_acceptance_sha256"]=sha(ledger/"I2_ARTIFACT_ACCEPTANCE_PROPOSED.json")
        write(ledger/"PASS.json",dict(status="I2_DEPLOYMENT_PASS_I3_HELD"))
        report["status"]="I2_DEPLOYMENT_PASS_I3_HELD";rc=0
    except BaseException as exc:
        report["stop_stage"]=stage;report["failure"]=safe_failure(exc)
        print("STOP_STAGE="+stage+"; PREDICATE="+report["failure"]["predicate"],flush=True)
        if created_here and ledger is not None and ledger.is_dir() and not exists(ledger/"PASS.json"):
            try:write(ledger/"STOP.json",dict(status="CONSUMED_STOP",stage=stage))
            except Exception:report["terminal_ledger_write_failed"]=True
    finally:
        if protected is not None:
            try:report["historical_preservation"]="MATCH" if histories()==protected else "MISMATCH"
            except Exception:report["historical_preservation"]="NOT_VERIFIED"
        if created_here and ledger is not None:
            # On STOP, provide bounded identities of any partial UART stream
            # without exposing raw bytes or permanent device identifiers.
            report["runtime_evidence"]={role:ident(ledger/(role+".runtime.raw")) for role in APPS if (ledger/(role+".runtime.raw")).is_file()}
            report["ledger_status"]="PASS" if (ledger/"PASS.json").is_file() else "CONSUMED_STOP" if (ledger/"STOP.json").is_file() else "PARTIAL"
        report["outer_exit"]=rc
        write(out/"terminal.json",report);write(out/"handoff_sha256.json",{"terminal.json":ident(out/"terminal.json")})
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.glob("*.json")):z.write(p,out.name+"/"+p.name)
        print("I2_DEPLOY_STATUS="+report["status"],flush=True);print("HANDOFF_ZIP="+str(archive),flush=True)
    return rc
if __name__=="__main__":raise SystemExit(main())
