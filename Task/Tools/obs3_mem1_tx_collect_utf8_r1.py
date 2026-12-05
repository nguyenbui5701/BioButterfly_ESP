"""MEM1 retained TX read-only collection. No build or receipt/lease mutation."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

HEAD="ae3fca660d1dcb165e7fa25c85c16bc69102da9f"
TREE="153e5ec42cc22671f3e5f0acd1ff3d80200168c9"
ADMISSION="907626948c908dbd0c16c7db3917a1c4d36c4759b0ea0bfff7bb1f5d10fcf4ef"
GATE="56abf956a0639dda64ac075a78e0356ed067c9ac1e5ab31966544f2fefd84bb5"
BUILD_HASH="84416a6fd0ee17a2a19e35d728fd53cc806a0ac9496a2db5eb058ddbd4ba091a"
FAILED_PKG="1217cc56929dd3eef81ff3e50fed0d055d4d325926c3b32d4278fb19f71197a3"
WRAPPER="bd917dcf9e81778c9142de6ca02fe786dadad4ef"
BASE=Path(r"D:\Vibecode\biobutterfly")
E=Path("experiments/flight_virtual_bench")
PINS={
 "boot_app0.bin":(8192,"f94c5d786a7a8fab06ac5d10e33bf37711a6697636dc037559ea19cc410a17f0"),
 "bootloader.bin":(17536,"3d234a7471f67b013686dabd4dee7c1fa915c9928463616a94bc9297acf1abf8"),
 "firmware.bin":(766768,"244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f"),
 "firmware.elf":(11596512,"4b7ac7509b229b18ce6dff49d970cd85b1c83d8667250405fcfcf53c511b955a"),
 "firmware.map":(10136049,"0d349e16e3b26cca79ad1fac3c4ef0b33d0e6982bd77e76d010b3359504d62bd"),
 "partitions.bin":(3072,"148b959cbff1c38aa8e1d5c0ba9d612c54997b945e56a63f41223eef650653a1"),
}
def need(x,msg):
    if not x: raise ValueError(msg)
def git(repo,*args):
    return subprocess.run(["git","-C",str(repo),*args],capture_output=True,check=True,timeout=60).stdout
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def jsonout(p,v):
    with p.open("x",encoding="utf-8") as f:
        json.dump(v,f,indent=2,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
def inventory(root):
    # No writes to historical ledger; hash every file, including private files,
    # internally only. Do not serialize inventory values to the public report.
    need(root.is_dir() and not root.is_symlink(),"historical ledger missing")
    out={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"historical ledger alias")
        if p.is_file(): out[p.relative_to(root).as_posix()]=sha(p)
    return out

# Only static predicate labels may leave the private machine. Never emit
# arbitrary exception text, paths, hashes of private data, or command output.
SAFE_FAILURES = frozenset((
    "current admission mismatch","actual context","offline tool environment changed",
    "installed dependency integrity mismatch","unsupported tool override GIT_LFS_PATH",
    "read-only tool exit","source changed/dirty","source root","frozen132 identity",
    "extra ignored build input","unsupported local libdeps","path alias",
    "hardlink path alias","installed-only contract identity","installed-only prerequisite missing",
    "offline policy evidence identity","installed-only probe evidence","prior SDK mismatch",
    "private identity","prior artifact identity","MEM1 predecessor retained failed evidence identity",
    "MEM1 predecessor role boundary","MEM1 predecessor receipt identity",
    "external exact Owner/SA release","receipt mismatch","SA review identity",
    "historical worktree identity","private pair/key validity","invalid local JSON",
    "retained TX artifact identity","identity changed during collection",
    "historical ledger/release changed","original collection must remain incomplete",
    "guard cache not empty","installed-only guard evidence failure",
    "linked C symbol missing","collection inventory","collected artifact identity",
    "non-collection Python process denied","non-collection native process denied",
    "non-collection process denied","collection-only scope","collection command identity",
    "host source identity","exact clean candidate","lease forbidden in recovery",
    "original log identity","original encoding failure","consumed predecessor",
    "unexpected RX record","receipt identity","TX exit identity","TX integrity identity",
    "TX lease identity","prior recovery evidence directory exists",
    "missing build artifacts/tools","unsupported project root input","PIO override",
    "Python310 required","collection role","candidate private staging incomplete",
    "MEM1 predecessor source identity","MEM1 predecessor gate identity",
    "MEM1 predecessor terminal identity","MEM1 predecessor lease identity"
))
def safe_failure(exc):
    import traceback
    message=str(exc)
    reason=message if message in SAFE_FAILURES else "UNCLASSIFIED_PRIVATE_DETAIL_WITHHELD"
    for name in ("packages","app_image","boot_image","partition","nm","nm_demangled","size"):
        if message=="artifact collection command "+name:
            reason=message
    if message.startswith("unsupported tool override "):
        key=message.removeprefix("unsupported tool override ")
        if re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}",key):
            reason="unsupported tool override "+key
    # Function/line only, no private path, source line, or local values.
    frames=[{"function":x.name,"line":x.lineno} for x in traceback.extract_tb(exc.__traceback__)
            if Path(x.filename).name in ("obs3_production.py","obs3_offline.py","obs3_admission.py","obs3_mem1_predecessor.py","obs3_preflight.py","<stdin>")]
    return {"predicate":reason,"frames":frames[-10:]}

def main():
    need(sys.version_info[:2]==(3,10),"Python310 required")
    lfs_path_present="GIT_LFS_PATH" in os.environ
    os.environ.pop("GIT_LFS_PATH",None)  # same process-local normalization as successful build wrapper
    os.environ["GIT_OPTIONAL_LOCKS"]="0"
    sys.dont_write_bytecode=True
    repo=BASE/("BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_"+HEAD[:7])
    out=BASE/"OBS3_MEM1_TX_COLLECTION_R1_ae3fca6"
    archive=out.with_suffix(".zip")
    need(not out.exists() and not out.is_symlink() and not archive.exists() and not archive.is_symlink(),"output exists; no automatic repeat")
    out.mkdir()
    report=dict(schema="OBS3_MEM1_RETAINED_TX_COLLECTION_V1",head=HEAD,tree=TREE,admission_sha256=ADMISSION,gatefile_sha256=GATE,status="STOP",target_builds=0,hardware_operations=0,release_issued=False,receipt_issued=False,lease_issued=False,logs={})
    report["git_lfs_path_removed_process_only"]=lfs_path_present
    rc=1;stage="SOURCE";private_dir=None
    try:
        need(git(repo,"rev-parse","HEAD").decode().strip()==HEAD and git(repo,"rev-parse","HEAD^{tree}").decode().strip()==TREE and not git(repo,"status","--porcelain","--untracked-files=all").strip(),"exact clean candidate")
        # Independently verify all admitted tracked host code before import.
        for line in git(repo,"ls-tree","-r",HEAD,"--",str(E/"test").replace("\\","/")).decode().splitlines():
            meta,name=line.split("\t",1);mode,kind,pin=meta.split()
            p=repo/name
            need(kind=="blob" and p.is_file() and not p.is_symlink() and blob(p.read_bytes())==pin,"host source identity")
        sys.path.insert(0,str(repo/E/"test/obs_cr"))
        import obs3_production as prod
        root=prod.alias_free(prod.common(repo)/"task004_private")
        old=root/"OBS3_ONE_USE";ld=root/"OBS3_MEM1_ONE_USE"
        stage="PREDECESSOR"
        need(prod.read_json(old/"STOP.json")=={"status":"CONSUMED_STOP"} and prod.read_json(ld/"STOP.json")=={"status":"CONSUMED_STOP"} and not (ld/"PASS.json").exists(),"consumed predecessor")
        need(not any(p.name.startswith("fcl_rx.") for p in ld.iterdir()),"unexpected RX record")
        receipt=prod.read_json(ld/"receipt.json")
        need(receipt["head"]==HEAD and receipt["admission_sha256"]==ADMISSION and prod.read_json(root/prod.RECEIPT)==receipt,"receipt identity")
        need(prod.read_json(ld/"fcl_tx.exit")=={"exit":0},"TX exit identity")
        for n in ("before_build","after_build"):
            need(prod.read_json(ld/("fcl_tx.integrity_"+n))=={"admission_sha256":ADMISSION},"TX integrity identity")
        need(prod.read_json(ld/"fcl_tx.lease")==prod.read_json(ld/"fcl_tx.consumed"),"TX lease identity")
        need(sha(ld/"fcl_tx.build.log")==BUILD_HASH and sha(ld/"fcl_tx.packages.log")==FAILED_PKG,"original log identity")
        need(b"UnicodeEncodeError" in (ld/"fcl_tx.packages.log").read_bytes(),"original encoding failure")
        need(not (ld/"fcl_tx.collection").exists() and not (ld/"fcl_tx.integrity_after_collection").exists(),"original collection must remain incomplete")
        hist_before=[inventory(old),inventory(ld)]
        release_before={n:sha(root/n) for n in ("OBS3_EXTERNAL_RELEASE.json","OBS3_RECEIPT.json",prod.RELEASE,prod.RECEIPT)}
        ctx=prod.LocalContext(**prod.read_json(ld/"context.json"))
        need(ctx.repo==repo.resolve() and ctx.head==HEAD and sha(ctx.gatefile)==GATE,"actual context")
        folder=repo/E/".pio/build/fcl_tx"
        files={n:folder/n for n in PINS}
        files["boot_app0.bin"]=ctx.core/"packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin"
        def artifact_pins():
            return {n:(prod.alias_free(p).stat().st_size,sha(p)) for n,p in files.items()}
        need(artifact_pins()==PINS,"retained TX artifact identity")
        stage="IDENTITY_BEFORE_OBSERVE"
        snapshot=ctx.observe()
        stage="IDENTITY_BEFORE_DIGEST"
        need(prod.digest(snapshot)==ADMISSION and snapshot["source"]["tree"]==TREE,"current admission mismatch")
        stage="IDENTITY_BEFORE_RELEASE_VALIDATE"
        prod.validate(snapshot,receipt,prod.read_json(root/prod.RELEASE))
        report["integrity_before_collection"]=ADMISSION
        stage="RECOVERY_DIRECTORY"
        need(not (root/"OBS3_MEM1_TX_COLLECTION_RECOVERY").exists() and not (root/"OBS3_MEM1_TX_COLLECTION_RECOVERY").is_symlink(),"prior recovery evidence directory exists")
        private_dir=root/"OBS3_MEM1_TX_COLLECTION_RECOVERY_R1"
        private_dir.mkdir(exist_ok=False)
        # Reuse the exact production collection and installed-only guard.
        # -I ignores PYTHONIOENCODING/PYTHONUTF8; use explicit -X utf8.
        # This adapter accepts only the Python and nm/size collection
        # commands emitted by the pinned collect() implementation.
        def process(args,**kw):
            args=list(args)
            need(kw.get("timeout")==60,"non-collection process denied")
            if Path(args[0]).resolve()==Path(sys.executable).resolve():
                guarded=(len(args)>=10 and args[1:3]==["-I","-B"] and Path(args[5]).name=="obs3_offline.py" and args[6]=="cli" and args[8:]==["pkg","list","-e","fcl_tx"])
                images=(args[1:4]==["-E","-s","-B"] and len(args)==9 and Path(args[4]).name=="esptool.py" and args[5:8]==["--chip","esp32","image_info"] and Path(args[8]) in (files["firmware.bin"],files["bootloader.bin"]))
                partition=(len(args)==6 and args[1:4]==["-E","-s","-B"] and Path(args[4]).name=="gen_esp32part.py" and Path(args[5])==files["partitions.bin"])
                need(guarded or images or partition,"non-collection Python process denied")
                args[1:1]=["-X","utf8"]
            else:
                prefix=ctx.core/"packages/toolchain-xtensa-esp32/bin"
                allowed={prefix/("xtensa-esp32-elf-"+n+(".exe" if os.name=="nt" else "")) for n in ("nm","size")}
                need(Path(args[0]) in allowed and Path(args[-1])==files["firmware.elf"],"non-collection native process denied")
            need("OBS3_LEASE" not in kw.get("env",{}),"lease forbidden in recovery")
            return subprocess.run(args,**kw)
        class Driver(prod.OfflineDriver):
            def build(self,*a,**kw): raise ValueError("TX/RX build prohibited")
            def run(self,log,args,lease=None,timeout=60):
                need(lease is None and timeout==60,"collection-only scope")
                name=Path(log).name
                need(name in {"fcl_tx."+n+".log" for n in ("packages","app_image","boot_image","partition","nm","nm_demangled","size")},"collection command identity")
                print("TX COLLECT "+name,flush=True)
                try:
                    result=super().run(log,args,lease,timeout)
                    report["logs"][name]={"exit":result}
                    return result
                finally:
                    p=Path(log)
                    if p.is_file():
                        raw=p.read_bytes()
                        info=report["logs"].setdefault(name,{})
                        info.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),unicode_error=b"UnicodeEncodeError" in raw,guard=b"OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli" in raw,acquisition_denied=b"OBS3_ACQUISITION_DENIED=" in raw)
        stage="UTF8_COLLECTION"
        result=Driver(ctx,process=process).collect("fcl_tx",private_dir)
        need(result["ok"] is True and len(result["logs"])==7 and len(result["artifacts"])==6,"collection inventory")
        need(result["artifacts"]=={n:{"bytes":v[0],"sha256":v[1]} for n,v in PINS.items()},"collected artifact identity")
        report["collection"]=result
        stage="IDENTITY_AFTER"
        need(ctx.observe()==snapshot and artifact_pins()==PINS,"identity changed during collection")
        need([inventory(old),inventory(ld)]==hist_before and {n:sha(root/n) for n in release_before}==release_before,"historical ledger/release changed")
        report["integrity_after_collection"]=ADMISSION
        report["old_ledgers_preserved"]=True
        report["memory_prior_diagnostic"]=dict(capacity_bytes=124580,span_bytes=106124,margin_bytes=18456,trace_bytes=33376,trace_in_bss=True,map_sha256=PINS["firmware.map"][1],elf_sha256=PINS["firmware.elf"][1])
        report["status"]="RETAINED_TX_COLLECTION_PASS_RX_HELD"
        rc=0
    except BaseException as exc:
        report["stop_stage"]=stage;report["stop_type"]=type(exc).__name__
        report["failure"]=safe_failure(exc)
        print("STOP_STAGE="+stage+"; PREDICATE="+report["failure"]["predicate"],flush=True)
    report["outer_exit"]=rc
    jsonout(out/"terminal.json",report)
    jsonout(out/"handoff_sha256.json",{"terminal.json":{"bytes":(out/"terminal.json").stat().st_size,"sha256":sha(out/"terminal.json")}})
    with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.glob("*.json")):z.write(p,out.name+"/"+p.name)
    print("TX_COLLECTION_STATUS="+report["status"],flush=True)
    print("HANDOFF_ZIP="+str(archive),flush=True)
    return rc
if __name__=="__main__": raise SystemExit(main())
