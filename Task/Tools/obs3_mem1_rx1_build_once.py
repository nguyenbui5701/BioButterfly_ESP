"""Owner-authorized RX1 management wrapper; no TX build/collection or device API.
The admitted production launcher owns all build/lease/collection/memory gates.
This file is delivered separately; never copied into the admitted worktree.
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

HEAD = "ded169f05c45ddfba8af470239d025de0beb489e"
TREE = "77698d6b11e55c59022a87cd550c4882724accac"
ADMISSION = "cfbd41efa6855f3810cf990e58c10afe115759406bc1b3e5ac04976afeddb2ce"
GATE = "5065a0ef47bb652da935ae3866af1e5da7886b13807a702451493367163dceb6"
TX = "ae3fca660d1dcb165e7fa25c85c16bc69102da9f"
TX_APP = "244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f"
OWNER = "OBS3_MEM1_RX1_BUILD_GO " + HEAD + " " + ADMISSION
SA = "https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7436616604"
NAMESPACE = "OBS3_MEM1_RX1_ONE_USE"
RELEASE = "OBS3_MEM1_RX1_EXTERNAL_RELEASE.json"
RECEIPT = "OBS3_MEM1_RX1_RECEIPT.json"
ADM_DIR = "OBS3_MEM1_RX1_ADMISSION"
SCOPE = "OBS3_OFFLINE_RX1_BUILD_ONLY"
E = Path("experiments/flight_virtual_bench")
ROLE = "fcl_rx"
COMMANDS = ("build","packages","app_image","boot_image","partition","nm","nm_demangled","size","mem1_nm_size")
PASS = "RX1_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED"
SAFE = frozenset((
    "exact Owner GO required","Python310 required","unsupported Git environment override",
    "exact clean candidate","exact candidate ancestry","exact host source bytes","fixed successor identity",
    "canonical common directory","successor namespace conflict","candidate build namespace already exists",
    "retained TX context","gatefile identity","current admission mismatch","Owner binding",
    "receipt mismatch","external exact Owner/SA release","SA review identity","RX1 predecessor binding",
    "RX1 retained TX binding","RX1 canonical receipt","RX1 TX dispatch forbidden","RX1 only; TX dispatch denied",
    "RX1 legacy lease denied","wrong role/lease","lease context mismatch","no active OBS3 lease",
    "identity changed before role","identity changed after role build","identity changed during role collection",
    "identity changed after build","build or prehook failure","artifact collection failure",
    "guard cache not empty","installed-only guard evidence failure","SCons guard evidence missing",
    "missing build artifacts/tools","linked C symbol missing","RX1 linked memory symbol inspection",
    "RX1 actual static memory budget","map structure","DRAM region","map DRAM BSS missing",
    "DRAM section below origin","linked Trace symbol","production launch","terminal identity",
    "RX1 role identities","unexpected process scope","unexpected process order","unexpected process timeout",
    "collection process missing","RX1 completed ledger required","RX1 unexpected TX record",
    "RX1 artifact context","RX1 RX exit","RX1 RX integrity","RX1 RX lease","RX1 RX collection",
    "RX1 RX collection log mutation","RX1 memory identity","RX1 artifact mutation",
    "source changed/dirty","extra ignored build input","path alias","hardlink path alias",
    "installed dependency integrity mismatch","offline tool environment changed","prior SDK mismatch",
    "private identity","prior artifact identity","RX1 original admission mismatch",
    "RX1 retained TX collection log mutation","RX1 consumed STOP identity","RX1 gate mapping changed",
    "RX1 private/prior parity","RX1 firmware compile-input mismatch","RX1 original TX logs",
    "RX1 original release identity","RX1 original receipt identity","RX1 actual TX memory diagnosis",
    "RX1 memory artifact identity","RX1 focused host evidence","RX1 host log identity","RX1 host log status",
    "RX1 retained TX ZIP identity","RX1 retained TX terminal hash","RX1 original memory diagnostic hash",
    "RX1 exact successor gate/source required","RX1 TX build namespace forbidden",
    "historical worktree identity","MEM1 predecessor retained failed evidence identity",
    "RX1 predecessor role boundary","RX1 TX context identity","RX1 TX source","RX1 TX gate identity",
    "RX1 TX build integrity","RX1 TX lease identity","candidate private staging incomplete",
    "read-only tool exit","output conflict; no retry","admitted worktree missing",
))
def need(ok,msg):
    if not ok: raise ValueError(msg)
def exists(p): return p.exists() or p.is_symlink()
def sha_bytes(b): return hashlib.sha256(b).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(65536),b""): h.update(b)
    return h.hexdigest()
def git(repo,*args):
    return subprocess.run(["git","-C",str(repo),*args],capture_output=True,check=True,timeout=120).stdout
def read(p): return json.loads(p.read_bytes())
def write(p,v):
    with p.open("x",encoding="utf-8") as f:
        json.dump(v,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
def identity(p):
    return dict(bytes=p.stat().st_size,sha256=sha(p))
def safe_failure(exc):
    msg=str(exc)
    reason=msg if msg in SAFE else "PRIVATE_DETAIL_WITHHELD"
    if re.fullmatch(r"unsupported tool override [A-Z][A-Z0-9_]{0,63}",msg):
        reason=msg
    if msg in {"artifact collection command "+n for n in COMMANDS[1:]}: reason=msg
    frames=[dict(module=Path(x.filename).name,function=x.name,line=x.lineno)
            for x in traceback.extract_tb(exc.__traceback__)
            if Path(x.filename).name in ("<stdin>","obs3_mem1_rx1_build_once.py","obs3_production.py",
                "obs3_offline.py","obs3_admission.py","obs3_preflight.py","obs3_rx1_lineage.py","obs3_mem1_predecessor.py")]
    result=dict(type=type(exc).__name__,predicate=reason,frames=frames[-12:])
    if isinstance(exc,subprocess.CalledProcessError): result["subprocess_exit"]=exc.returncode
    if isinstance(exc,subprocess.TimeoutExpired): result["timeout_seconds"]=exc.timeout
    return result
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--owner-go",required=True)
    ap.add_argument("--base",default=r"D:\Vibecode\biobutterfly")
    a=ap.parse_args()
    need(a.owner_go==OWNER,"exact Owner GO required")
    base=Path(a.base).resolve()
    out=base/("OBS3_MEM1_RX1_BUILD_EVIDENCE_"+HEAD[:7])
    archive=out.with_suffix(".zip")
    need(not exists(out) and not exists(archive),"output conflict; no retry")
    out.mkdir()
    report=dict(schema="OBS3_MEM1_RX1_BUILD_HANDOFF_V1",head=HEAD,tree=TREE,
                admission_sha256=ADMISSION,gatefile_sha256=GATE,owner_go=OWNER,sa_review_url=SA,
                status="STOP",i2_i3="HELD",hardware_operations=0,tx_builds=0,tx_collection_commands=0,
                rx_build_processes=0,release_issued=False,receipt_issued=False,processes=[])
    stage="ENVIRONMENT";rc=1;ledger=None;issued_here=False;ctx=None
    try:
        need(sys.version_info[:2]==(3,10),"Python310 required")
        report["git_lfs_path_removed_process_only"]="GIT_LFS_PATH" in os.environ
        os.environ.pop("GIT_LFS_PATH",None);os.environ["GIT_OPTIONAL_LOCKS"]="0"
        need(all(k.upper()=="GIT_OPTIONAL_LOCKS" and v=="0" for k,v in os.environ.items() if k.upper().startswith("GIT_")),"unsupported Git environment override")
        sys.dont_write_bytecode=True
        repo=base/("BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_"+HEAD[:7])
        tx=base/("BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_"+TX[:7])
        stage="EXACT_SOURCE"
        need(repo.is_dir() and tx.is_dir(),"admitted worktree missing")
        need(git(repo,"rev-parse","HEAD").decode().strip()==HEAD and git(repo,"rev-parse","HEAD^{tree}").decode().strip()==TREE and not git(repo,"status","--porcelain","--untracked-files=all").strip(),"exact clean candidate")
        need(git(repo,"rev-parse",HEAD+"^").decode().strip()==TX,"exact candidate ancestry")
        # Verify tracked host bytes before importing any candidate code.
        for line in git(repo,"ls-tree","-r",HEAD,"--",E.as_posix()+"/test").decode().splitlines():
            meta,n=line.split("\t",1);mode,kind,pin=meta.split();f=repo/n
            need(kind=="blob" and f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(repo),"exact host source bytes")
            b=f.read_bytes();need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==pin,"exact host source bytes")
        sys.path.insert(0,str(repo/E/"test/obs_cr"))
        import obs3_production as prod
        import obs3_rx1_lineage as rx
        need((prod.NAMESPACE,prod.RELEASE,prod.RECEIPT,prod.ADMISSION_DIR,rx.SCOPE,rx.RX_ROLE)==(NAMESPACE,RELEASE,RECEIPT,ADM_DIR,SCOPE,ROLE),"fixed successor identity")
        root=prod.alias_free(prod.common(repo)/"task004_private")
        need(root==prod.common(tx)/"task004_private","canonical common directory")
        ledger=root/NAMESPACE
        need(not any(exists(root/n) for n in (NAMESPACE,RELEASE,RECEIPT)),"successor namespace conflict")
        need(not exists(repo/E/".pio"),"candidate build namespace already exists")
        settings=prod.read_json(root/"OBS3_MEM1_ONE_USE/context.json")
        need(Path(settings["repo"]).resolve()==tx.resolve() and settings["head"]==TX,"retained TX context")
        gate=prod.alias_free(root/ADM_DIR/"OBS3_GATE_EVIDENCE.json")
        need(sha(gate)==GATE,"gatefile identity")
        ctx=prod.LocalContext(repo,HEAD,settings["prior"],settings["original"],settings["core"],gate)
        stage="AUTOMATIC_ADMISSION_IDENTITY"
        print("RX1: verifying exact admitted inputs and retained TX lineage",flush=True)
        snap=ctx.observe()
        need(prod.digest(snap)==ADMISSION and snap["source"]["tree"]==TREE,"current admission mismatch")
        report["identity_before_release"]="MATCH"
        report["retained_tx"]= {k:snap["tx_lineage"][k] for k in ("head","tree","admission_sha256","terminal_sha256","artifacts","collection","memory")}
        approval=prod.approval_schema(snap);approval["sa_review_url"]=SA
        need(approval["owner_go"]==OWNER and approval["scope"]==SCOPE,"Owner binding")
        receipt=dict(schema="OBS3_ONE_USE_V1",status="NEW",scope=SCOPE,head=HEAD,tree=TREE,
                     admission_sha256=ADMISSION,release_sha256=prod.digest(approval),
                     roles=[ROLE],prior_receipt_sha256=snap["private"]["prior_receipt_sha256"])
        prod.validate(snap,receipt,approval)
        stage="EXCLUSIVE_RELEASE_RECEIPT"
        prod.exclusive(root/RELEASE,approval);issued_here=True;report["release_issued"]=True
        prod.exclusive(root/RECEIPT,receipt);report["receipt_issued"]=True
        # Observe, do not change, the admitted driver's subprocesses.
        # Their ordering and timeout are pinned; no alternative launch path.
        def process(args,**kw):
            name=Path(kw["stdout"].name).name
            i=len(report["processes"])
            need(i<len(COMMANDS),"unexpected process scope")
            expected=ROLE+"."+COMMANDS[i]+".log"
            need(name==expected,"unexpected process order")
            budget=1800 if i==0 else 60
            need(kw.get("timeout")==budget,"unexpected process timeout")
            row=dict(command=COMMANDS[i],timeout_seconds=budget,exit=None)
            report["processes"].append(row)
            if i==0: report["rx_build_processes"]+=1
            print("RX1 "+COMMANDS[i]+" (timeout "+str(budget)+"s)",flush=True)
            t=time.monotonic()
            try:
                result=subprocess.run(args,**kw)
                row["exit"]=result.returncode
                return result
            except BaseException as exc:
                row["failure_type"]=type(exc).__name__
                raise
            finally:
                row["duration_seconds"]=round(time.monotonic()-t,3)
        stage="PRODUCTION_RX1_LAUNCH"
        need(prod.launch(ctx,receipt,prod.OfflineDriver(ctx,process=process)) is True,"production launch")
        need(prod.read_json(ledger/"PASS.json")=={"status":PASS},"terminal identity")
        need(len(report["processes"])==len(COMMANDS) and all(x["exit"]==0 for x in report["processes"]),"collection process missing")
        stage="ROLE_ARTIFACT_IDENTITY"
        # Existing read-only final artifact identity admission; no extra
        # compilation, collection command, resolver probe or manual gate.
        roles=prod.role_artifact_identities(repo,HEAD)
        need(roles["TX"]=={"build_sha":TX,"binary_sha256":TX_APP} and roles["RX"]["build_sha"]==HEAD,"RX1 role identities")
        report["role_identities"]=roles
        report["status"]=PASS;rc=0
    except BaseException as exc:
        report["stop_stage"]=stage;report["failure"]=safe_failure(exc)
        print("STOP_STAGE="+stage+"; PREDICATE="+report["failure"]["predicate"],flush=True)
    finally:
        # No raw logs, private configs, leases or full snapshots leave the
        # machine. Read only artifacts belonging to this new attempt.
        if issued_here and ledger is not None:
            try:
                report["ledger_status"]="PASS" if (ledger/"PASS.json").is_file() else "CONSUMED_STOP" if (ledger/"STOP.json").is_file() else "PARTIAL_OR_NOT_CONSUMED"
                report["rx_lease_issued"]=(ledger/(ROLE+".lease")).is_file()
                report["rx_lease_consumed"]=(ledger/(ROLE+".consumed")).is_file()
                report["rx_exit"]=read(ledger/(ROLE+".exit")) if (ledger/(ROLE+".exit")).is_file() else None
                report["integrity"]={k:read(ledger/(ROLE+".integrity_"+k)) for k in ("before_build","after_build","after_collection") if (ledger/(ROLE+".integrity_"+k)).is_file()}
                report["logs"]={}
                for n in COMMANDS:
                    p=ledger/(ROLE+"."+n+".log")
                    if p.is_file():
                        raw=p.read_bytes()
                        report["logs"][n]=dict(**identity(p),cli_guard=b"OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli" in raw,
                            scons_guard=b"OBS3_INSTALLED_ONLY_GUARD_ACTIVE=scons" in raw,
                            acquisition_denied=b"OBS3_ACQUISITION_DENIED=" in raw,unicode_error=b"UnicodeEncodeError" in raw)
                c=ledger/(ROLE+".collection")
                if c.is_file(): report["rx_collection"]=read(c)
                elif ctx is not None:
                    folder=ctx.repo/E/".pio/build"/ROLE
                    report["partial_artifacts"]={n:identity(folder/n) for n in ("firmware.bin","firmware.elf","firmware.map","bootloader.bin","partitions.bin") if (folder/n).is_file() and not (folder/n).is_symlink()}
                    # Existing admitted parser only, read-only diagnostic if
                    # memory qualification stopped after symbol collection.
                    ml=ledger/(ROLE+".mem1_nm_size.log")
                    mp=folder/"firmware.map"
                    if ml.is_file() and mp.is_file() and ml.stat().st_size and mp.stat().st_size:
                        try:
                            mem=rx.map_memory(mp.read_bytes());addr,size=rx.trace_symbol(ml.read_bytes())
                            mem.update(trace_address=addr,trace_bytes=size,
                                trace_in_bss=any(s["section"]==".dram0.bss" and s["address"]<=addr and addr+size<=s["end"] for s in mem["sections"]))
                            report["partial_memory_measurement_not_accepted"]=mem
                        except Exception as exc: report["partial_memory_failure"]=safe_failure(exc)
                if report.get("rx_collection"):
                    m=report["rx_collection"]["memory"]
                    print("RX1 static DRAM reserve="+str(m["margin_bytes"])+" bytes; Trace="+str(m["trace_bytes"])+" bytes",flush=True)
            except BaseException as exc:
                report["handoff_read_failure"]=safe_failure(exc)
                report["status"]="STOP_HANDOFF_REVIEW_HELD";rc=1
        report["outer_exit"]=rc
        write(out/"terminal.json",report)
        write(out/"handoff_sha256.json",{"terminal.json":identity(out/"terminal.json")})
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.glob("*.json")): z.write(p,out.name+"/"+p.name)
        print("RX1_BUILD_STATUS="+report["status"],flush=True)
        print("HANDOFF_ZIP="+str(archive),flush=True)
    return rc
if __name__=="__main__":
    raise SystemExit(main())
