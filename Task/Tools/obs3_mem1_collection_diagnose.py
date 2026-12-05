"""Read-only MEM1 consumed-STOP diagnosis. No build/receipt/lease/device action."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HEAD="ae3fca660d1dcb165e7fa25c85c16bc69102da9f"
TREE="153e5ec42cc22671f3e5f0acd1ff3d80200168c9"
ADMISSION="907626948c908dbd0c16c7db3917a1c4d36c4759b0ea0bfff7bb1f5d10fcf4ef"
BUILD_HASH="84416a6fd0ee17a2a19e35d728fd53cc806a0ac9496a2db5eb058ddbd4ba091a"
WRAPPER="bd917dcf9e81778c9142de6ca02fe786dadad4ef"
BASE=Path(r"D:\Vibecode\biobutterfly")
E=Path("experiments/flight_virtual_bench")
NAMES=("packages","app_image","boot_image","partition","nm","nm_demangled","size","mem1_nm_size")
def need(ok,message):
    if not ok: raise ValueError(message)
def sha(b): return hashlib.sha256(b).hexdigest()
def ident(p):
    if not p.is_file() or p.is_symlink(): return {"present":False}
    return {"present":True,"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
def read(p): return json.loads(p.read_bytes())
def git(repo,*args):
    x=subprocess.run(["git","-C",str(repo),*args],capture_output=True,check=True,timeout=60)
    return x.stdout
def main():
    os.environ['GIT_OPTIONAL_LOCKS']='0'
    repo=BASE/("BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_"+HEAD[:7])
    out=BASE/"OBS3_MEM1_COLLECTION_DIAG_ae3fca6.json"
    need(not out.exists() and not out.is_symlink(),"existing diagnostic output")
    report={"head":HEAD,"tree":TREE,"admission_sha256":ADMISSION,"target_builds":0,"hardware_operations":0,"read_only":True,"status":"STOP"}
    try:
        need(git(repo,"rev-parse","HEAD").decode().strip()==HEAD and git(repo,"rev-parse","HEAD^{tree}").decode().strip()==TREE,"candidate identity")
        need(not git(repo,"status","--porcelain","--untracked-files=all").strip(),"candidate dirty")
        root=Path(git(repo,"rev-parse","--path-format=absolute","--git-common-dir").decode().strip())/"task004_private"
        ld=root/"OBS3_MEM1_ONE_USE"
        need(read(ld/"STOP.json").get("status")=="CONSUMED_STOP" and not (ld/"PASS.json").exists(),"successor STOP identity")
        need((root/"OBS3_ONE_USE"/"STOP.json").is_file(),"old STOP missing")
        receipt=read(ld/"receipt.json")
        need(receipt["head"]==HEAD and receipt["admission_sha256"]==ADMISSION,"receipt identity")
        need(read(ld/"fcl_tx.exit")=={"exit":0},"TX exit identity")
        for stage in ("before_build","after_build"):
            need(read(ld/("fcl_tx.integrity_"+stage))=={"admission_sha256":ADMISSION},"TX integrity identity")
        need(not (ld/"fcl_rx.lease").exists() and not (ld/"fcl_rx.build.log").exists(),"unexpected RX execution")
        log=ident(ld/"fcl_tx.build.log")
        need(log.get("sha256")==BUILD_HASH,"TX build log identity")
        report["predecessors_preserved"]=True
        report["tx_build_log"]=log
        context=read(ld/"context.json")
        need(Path(context["repo"]).resolve()==repo.resolve() and context["head"]==HEAD,"context identity")
        core=Path(context["core"])
        folder=repo/E/".pio/build/fcl_tx"
        framework=core/"packages/framework-arduinoespressif32"
        files={n:folder/n for n in ("firmware.bin","bootloader.bin","partitions.bin","firmware.elf","firmware.map")}
        files["boot_app0.bin"]=framework/"tools/partitions/boot_app0.bin"
        report["artifacts"]= {n:ident(p) for n,p in files.items()}
        toolroot=core/"packages/toolchain-xtensa-esp32/bin"
        exe=".exe" if os.name=="nt" else ""
        tools={"esptool":core/"packages/tool-esptoolpy/esptool.py","partition":framework/"tools/gen_esp32part.py","nm":toolroot/("xtensa-esp32-elf-nm"+exe),"size":toolroot/("xtensa-esp32-elf-size"+exe)}
        report["collection_tools"]={n:ident(p) for n,p in tools.items()}
        report["logs"]={}
        # Report only whitelisted error signatures and line numbers; raw private
        # collection/build logs stay at their original paths.
        signatures=("Traceback","Error:","ERROR","ValueError","FileNotFoundError","PermissionError","ModuleNotFoundError","ImportError","No such file","not found","No such command","Invalid value","Usage:","Access is denied","UnicodeEncodeError","OBS3_ACQUISITION_DENIED=","OBS3_INSTALLED_ONLY_GUARD_ACTIVE=cli","OBS3_INSTALLED_ONLY_GUARD_ACTIVE=scons","already exists","guard cache","Fatal error","A fatal error occurred","mbedtls_ct_memcmp","missing or incompatible installed dependency","unadmitted resolver path","Python network acquisition","package acquisition/update/remove","unsupported guarded CLI","unsupported installed PlatformIO","guard cache not empty","ModuleNotFoundError","No module named","Invalid image","Invalid magic","Invalid partition","Failed to connect","No such option","UnknownPackageError","NotImplementedError","TypeError")
        for name in NAMES:
            p=ld/("fcl_tx."+name+".log")
            v=ident(p)
            if v["present"]:
                lines=p.read_text(errors="replace").splitlines()
                v["lines"]=len(lines)
                v["markers"]={key:[i+1 for i,line in enumerate(lines) if key in line][:20] for key in signatures if any(key in line for line in lines)}
                if name=="nm":
                    v["required_c_symbol"]=bool(re.search(r"^\s*[0-9a-fA-F]+\s+T\s+mbedtls_ct_memcmp\s*$","\n".join(lines),re.M))
            report["logs"][name]=v
        report["guard_cache"]={"exists":(ld/"guard_pycache").is_dir(),"entries":sum(1 for _ in (ld/"guard_pycache").rglob("*")) if (ld/"guard_pycache").is_dir() else 0}
        report["collection_committed"]=(ld/"fcl_tx.collection").is_file()
        report["post_collection_integrity_present"]=(ld/"fcl_tx.integrity_after_collection").is_file()
        report["missing_artifacts"]=[n for n,v in report["artifacts"].items() if not v["present"] or not v["bytes"]]
        report["missing_tools"]=[n for n,v in report["collection_tools"].items() if not v["present"]]
        report["last_existing_collection_log"]=next((n for n in reversed(NAMES) if report["logs"][n]["present"]),None)
        report["first_missing_collection_log"]=next((n for n in NAMES if not report["logs"][n]["present"]),None)
        # Reuse pure map parser from exact previously reviewed wrapper blob.
        b=git(repo,"cat-file","blob",WRAPPER)
        need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==WRAPPER,"wrapper blob")
        ns={"__name__":"mem1_readonly_parser"}
        exec(compile(b,"<pinned wrapper>","exec"),ns)
        try:
            memory=ns["map_memory"](files["firmware.map"].read_bytes())
            report["memory"]=memory
            # Read-only symbol table inspection; not a compiler/linker/PIO call.
            nm=tools["nm"]
            need(nm.is_file() and files["firmware.elf"].is_file(),"missing linked symbol inputs")
            q=subprocess.run([str(nm),"-S","-C","--defined-only",str(files["firmware.elf"])],capture_output=True,timeout=60,check=False)
            report["nm_readonly_exit"]=q.returncode
            report["nm_readonly_stdout_sha256"]=sha(q.stdout)
            need(q.returncode==0,"read-only nm failed")
            addr,size=ns["trace_symbol"](q.stdout)
            memory.update(trace_address=addr,trace_bytes=size,trace_in_bss=any(s["section"]==".dram0.bss" and s["address"]<=addr and addr+size<=s["end"] for s in memory["sections"]))
            memory["budget_status"]="PASS" if memory["margin_bytes"]>=8192 and size<=33408 and memory["trace_in_bss"] else "HOLD"
        except (ValueError,OSError,subprocess.SubprocessError) as e:
            report["memory_diagnosis"]="INCOMPLETE"
            report["memory_error_type"]=type(e).__name__
        # Verify that original relevant byte identities did not change during diagnosis.
        need(report["artifacts"]=={n:ident(p) for n,p in files.items()} and ident(ld/"fcl_tx.build.log")==log,"artifact identity changed")
        report["status"]="READONLY_DIAG_COMPLETE_RELEASE_HELD"
    except (ValueError,KeyError,OSError,subprocess.SubprocessError) as e:
        report["error_type"]=type(e).__name__
    with out.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.write("\n")
    print("DIAG_STATUS="+report["status"])
    print("HANDOFF_JSON="+str(out))
    return 0 if report["status"]=="READONLY_DIAG_COMPLETE_RELEASE_HELD" else 1
if __name__=="__main__": raise SystemExit(main())
