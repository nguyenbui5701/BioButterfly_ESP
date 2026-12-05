"""Owner-authorized MEM1 management wrapper. Outside the admitted candidate.
Only the pinned production launcher may build. No device API, package install,
source mutation, retry or fallback. Raw build data stays in the private ledger.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import zipfile

HEAD = "ae3fca660d1dcb165e7fa25c85c16bc69102da9f"
TREE = "153e5ec42cc22671f3e5f0acd1ff3d80200168c9"
ADMISSION = "907626948c908dbd0c16c7db3917a1c4d36c4759b0ea0bfff7bb1f5d10fcf4ef"
GATE = "56abf956a0639dda64ac075a78e0356ed067c9ac1e5ab31966544f2fefd84bb5"
OWNER = "OBS3_BUILD_GO " + HEAD + " " + ADMISSION
SA = "https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7435399839"
NAMESPACE = "OBS3_MEM1_ONE_USE"
RELEASE = "OBS3_MEM1_EXTERNAL_RELEASE.json"
RECEIPT = "OBS3_MEM1_RECEIPT.json"
E = Path("experiments/flight_virtual_bench")
ROLES = ("fcl_tx", "fcl_rx")
RESERVE = 8192
TRACE_MAX = 33408

def need(ok, message):
    if not ok:
        raise ValueError(message)

def exists(p):
    return p.exists() or p.is_symlink()

def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()

def write_json(p, data):
    with p.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())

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

def safe_log_summary(ledger, role):
    # Only named booleans, approved numeric section summaries and symbol
    # candidates; never copy raw private build stdout, maps, or binaries.
    p=ledger/(role+".build.log")
    raw=p.read_bytes() if p.is_file() else b""
    ans=dict(build_log_present=p.is_file())
    if p.is_file():
        ans.update(build_log_bytes=p.stat().st_size,build_log_sha256=sha(p),
                   cli_guard=b"OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli" in raw,
                   scons_guard=b"OBS3_INSTALLED_ONLY_GUARD_ACTIVE=scons" in raw,
                   acquisition_denied=b"OBS3_ACQUISITION_DENIED=" in raw)
    for name in ("exit","integrity_before_build","integrity_after_build",
                 "integrity_after_collection","collection"):
        q=ledger/(role+"."+name)
        if q.is_file():
            ans[name]=json.loads(q.read_bytes())
    ans["lease_present"]=(ledger/(role+".lease")).is_file()
    ans["lease_consumed"]=(ledger/(role+".consumed")).is_file()
    # Raw nm/size/image/partition evidence is preserved locally for I2.
    nm=ledger/(role+".nm_demangled.log")
    if nm.is_file():
        t=nm.read_text(errors="replace")
        candidates=("gpio_set_level","digitalWrite","analogWrite","ledcWrite","ledc_set_duty","ledc_update_duty","mcpwm_set_duty","Servo::write")
        ans["actuator_symbol_candidates_only"]=[s for s in candidates if s in t]
        ans["actuator_callsite_review"]="I2_HELD_NOT_PROVEN_BY_SYMBOLS"
    return ans

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--owner-go", required=True)
    p.add_argument("--base", default=r"D:\Vibecode\biobutterfly")
    args=p.parse_args()
    need(args.owner_go==OWNER,"exact Owner GO required")
    need(sys.version_info[:2]==(3,10),"admitted Python 3.10 required")
    os.environ.pop("GIT_LFS_PATH",None)
    os.environ["GIT_OPTIONAL_LOCKS"]="0"
    sys.dont_write_bytecode=True
    base=Path(args.base).resolve()
    candidate=base/("BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_"+HEAD[:7])
    old=base/"BioButterfly_ESP_TASK004_OBS3_ADMISSION_f0baaaa"
    out=base/("OBS3_MEM1_BUILD_EVIDENCE_"+HEAD[:7])
    bundle=out.with_suffix(".zip")
    need(candidate.is_dir() and old.is_dir(),"admitted worktree missing")
    need(not exists(out) and not exists(bundle),"existing output; no retry")
    out.mkdir()
    rc=1
    stage="A_EXACT_SOURCE"
    ledger=None
    issued_here=False
    terminal=dict(schema="OBS3_MEM1_BUILD_HANDOFF_V1",head=HEAD,tree=TREE,
                  admission_sha256=ADMISSION,gatefile_sha256=GATE,
                  owner_go=OWNER,sa_review_url=SA,hardware_operations=0,
                  i2_i3="HELD",status="STOP",roles={})
    try:
        # No code is copied into the admitted candidate.
        sys.path.insert(0,str(candidate/E/"test/obs_cr"))
        import obs3_production as prod
        need(prod.NAMESPACE==NAMESPACE and prod.RELEASE==RELEASE and prod.RECEIPT==RECEIPT,"fixed successor identity")
        need(prod.git(candidate,"rev-parse","HEAD")==HEAD and prod.git(candidate,"rev-parse","HEAD^{tree}")==TREE and not prod.git(candidate,"status","--porcelain","--untracked-files=all"),"candidate exact clean identity")
        root=prod.alias_free(prod.common(candidate)/"task004_private")
        need(root==prod.common(old)/"task004_private","canonical common directory")
        ledger=root/NAMESPACE
        need(not any(exists(root/n) for n in (NAMESPACE,RELEASE,RECEIPT)) and not exists(candidate/E/".pio"),"successor conflict; no retry")
        prior_ctx=prod.read_json(root/"OBS3_ONE_USE"/"context.json")
        gate=prod.alias_free(root/"OBS3_MEM1_ADMISSION"/"OBS3_GATE_EVIDENCE.json")
        need(sha(gate)==GATE,"gatefile identity")
        ctx=prod.LocalContext(candidate,HEAD,Path(prior_ctx["prior"]),
                              Path(prior_ctx["original"]),Path(prior_ctx["core"]),gate)
        stage="B_AUTOMATIC_IDENTITY"
        print("MEM1 exact admission verification (existing production collector)",flush=True)
        snapshot=ctx.observe()
        need(prod.digest(snapshot)==ADMISSION and snapshot["source"]["tree"]==TREE and snapshot["predecessor"]["status"]=="CONSUMED_STOP","admission mismatch")
        approval=prod.approval_schema(snapshot)
        approval["sa_review_url"]=SA
        need(approval["owner_go"]==OWNER,"Owner binding")
        receipt=dict(schema="OBS3_ONE_USE_V1",status="NEW",scope=approval["scope"],
                     head=HEAD,tree=TREE,admission_sha256=ADMISSION,
                     release_sha256=prod.digest(approval),roles=list(ROLES),
                     prior_receipt_sha256=snapshot["private"]["prior_receipt_sha256"])
        prod.validate(snapshot,receipt,approval)
        stage="C_EXCLUSIVE_RELEASE"
        prod.exclusive(root/RELEASE,approval)
        issued_here=True
        prod.exclusive(root/RECEIPT,receipt)
        terminal["release_issued"]=True
        terminal["receipt_issued"]=True

        class Driver(prod.OfflineDriver):
            def build(self,role,lease,ld):
                print("MEM1 BUILD "+role+" (one use)",flush=True)
                t=time.monotonic()
                try:
                    return super().build(role,lease,ld)
                finally:
                    write_json(out/(role+"_duration.json"),{"role":role,"seconds":round(time.monotonic()-t,3)})
            def collect(self,role,ld):
                print("MEM1 COLLECT "+role+" and measure static DRAM",flush=True)
                result=super().collect(role,ld)
                write_json(out/(role+"_artifact_collection.json"),result)
                folder=candidate/E/".pio/build"/role
                mp=prod.alias_free(folder/"firmware.map")
                need(sha(mp)==result["artifacts"]["firmware.map"]["sha256"],"collected map identity")
                memory=map_memory(mp.read_bytes())
                chip,tool,prefix=prod.CHIPS[role]
                exe=".exe" if os.name=="nt" else ""
                nm=ctx.core/"packages"/tool/"bin"/(prefix+"-nm"+exe)
                sym=ld/(role+".mem1_nm_size.log")
                elf=folder/"firmware.elf"
                need(self.run(sym,[nm,"-S","-C","--defined-only",elf])==0,"linked size command")
                trace_address,trace_bytes=trace_symbol(sym.read_bytes())
                need(any(section["address"]<=trace_address and trace_address+trace_bytes<=section["end"]
                         for section in memory["sections"] if section["section"]==".dram0.bss"),"Trace outside mapped DRAM BSS")
                memory.update(role=role,trace_address=trace_address,trace_bytes=trace_bytes,
                              map_sha256=sha(mp),nm_size_log_sha256=sha(sym),
                              planning_reserve_bytes=RESERVE,trace_budget_bytes=TRACE_MAX)
                memory["status"]="PASS" if memory["margin_bytes"]>=RESERVE and memory["trace_bytes"]<=TRACE_MAX else "STOP"
                write_json(out/(role+"_memory.json"),memory)
                print(role+" static DRAM margin="+str(memory["margin_bytes"])+" bytes; Trace="+str(memory["trace_bytes"])+" bytes; "+memory["status"],flush=True)
                need(memory["status"]=="PASS","static memory budget")
                result["mem1_memory"]=memory
                return result

        stage="D_EXISTING_PRODUCTION_LAUNCH"
        # The admitted launcher owns ledger consumption, leases, guard checks,
        # integrity checks, ordering, and STOP; no independent role dispatch.
        need(prod.launch(ctx,receipt,Driver(ctx)) is True,"production launch")
        need(prod.read_json(ledger/"PASS.json")=={"status":"DUAL_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED"},"terminal identity")
        terminal["status"]="DUAL_BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED"
        rc=0
    except BaseException as exc:
        terminal["stop_stage"]=stage
        terminal["stop_type"]=type(exc).__name__
        print("MEM1 STOP "+stage+" ("+type(exc).__name__+"); preserve evidence, do not retry",flush=True)
    finally:
        if ledger is not None and issued_here:
            terminal["ledger_present"]=ledger.is_dir()
            terminal["ledger_status"]="PASS" if (ledger/"PASS.json").is_file() else "CONSUMED_STOP" if (ledger/"STOP.json").is_file() else "PARTIAL_OR_NOT_CONSUMED"
            terminal["release_issued"]=(ledger.parent/RELEASE).is_file()
            terminal["receipt_issued"]=(ledger.parent/RECEIPT).is_file()
            for role in ROLES:
                terminal["roles"][role]=safe_log_summary(ledger,role)
        terminal["outer_exit"]=rc
        write_json(out/"terminal.json",terminal)
        files=sorted(out.glob("*.json"))
        write_json(out/"handoff_sha256.json",{f.name:dict(bytes=f.stat().st_size,sha256=sha(f)) for f in files})
        with zipfile.ZipFile(bundle,"x",zipfile.ZIP_DEFLATED) as z:
            for f in sorted(out.glob("*.json")):
                z.write(f,out.name+"/"+f.name)
        print("MEM1_STATUS="+terminal["status"],flush=True)
        print("HANDOFF_ZIP="+str(bundle),flush=True)
    return rc

if __name__=="__main__":
    raise SystemExit(main())
