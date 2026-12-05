"""TASK-004 §34: pinned R1 successor overlay. Preparation is fake-host only.
The original exact deployment implementation is loaded from a Git blob;
only explicitly matched admission/authorization anchors are changed in memory.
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
import zipfile

RX="ded169f05c45ddfba8af470239d025de0beb489e"
TX="ae3fca660d1dcb165e7fa25c85c16bc69102da9f"
BASE_BLOB="4228e42ec1b923879b3d3e621596b20cccb8182c"
BASE_PROPOSAL="10cee3d07be7b26d1f81a4996f38d62e9e3aaa8060f360858667f6e3a54297ba"
OLD="TASK004_I2_DEPLOY_ONE_USE"
NEW="TASK004_I2_DEPLOY_R1_ONE_USE"
OLD_OUT="TASK004_I2_DEPLOY_EVIDENCE_ded169f"
NEW_OUT="TASK004_I2_DEPLOY_R1_EVIDENCE_ded169f"
OLD_ZIP="b508dab1a2c572b1cbe3d97ae683879822a9eadc77e01c96668e30a9a04bef0b"
OLD_TERM="49c4ac97abc5e711e412aefe1a40b4250748e82dda7c6ac3986023a6b3e7fda3"
OLD_LOG="dded8d6628ebda85289c131877a27a1b335fbc5274e23c46b78e34953c58749c"
OLD_GO="TASK004_I2_DEPLOY_GO "+RX+" "+BASE_PROPOSAL
SA="https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7438121638"
OLD_SA="https://github.com/nguyenbui5701/BioButterfly_ESP/pull/4#issuecomment-7437264878"
PATH="Task/Tools/task004_i2_deploy_r1.py"
PROPOSAL=dict(schema="TASK004_I2_DEPLOY_R1_PROPOSAL_V1",rx_head=RX,tx_head=TX,base_wrapper=BASE_BLOB,base_proposal=BASE_PROPOSAL,old_zip=OLD_ZIP,old_terminal=OLD_TERM,old_identity_log=OLD_LOG,namespace=NEW,sa_preparation=SA,order=["RX","TX"],rx_entry="BOOT_HELD_USB_INSERTION_ONLY",tx_entry="BOOT_EN_ONCE",enumeration_timeout_s=15,poll_s=0.5,stable_samples=3,identity_timeout_s=45,connect_attempts=1,reset_policy="no_reset",rx_write_timeout_s=300,tx_write_timeout_s=600,runtime_timeout_s=90,usb_only=True,risk="RX single slot; no full backup or guaranteed rollback/restore; current eFuse/OTA/security/layout unknown; normal boot metadata side effects not proven absent",max_identity_per_role=1,max_write_per_role=1,i3="HELD",admission="cfbd41efa6855f3810cf990e58c10afe115759406bc1b3e5ac04976afeddb2ce",apps={"RX":{"sha256":"6045dcecb5a82d502c195ff225d3fd92dc9405faf7b16e05da4bdcd65dfd8233","bytes":747520,"range":[65536,0xc7000],"sectors":183,"esptool":"4.5.1","baud":115200},"TX":{"sha256":"244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f","bytes":766768,"range":[65536,0xcc000],"sectors":188,"esptool":"4.8.1","baud":57600}})
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
DIGEST=sha(canonical(PROPOSAL))
def token(wrapper):return "TASK004_I2_DEPLOY_R1_GO "+RX+" "+DIGEST+" "+wrapper
def authorize(given,wrapper):
    need(re.fullmatch(r"[0-9a-f]{40}",wrapper) and given==token(wrapper),"EXACT_R1_OWNER_GO_REQUIRED")
def read(p):return json.loads(p.read_bytes())
def ident(p):
    b=p.read_bytes();return dict(bytes=len(b),sha256=sha(b))
def exists(p):return p.exists() or p.is_symlink()
def old_bind(base,root,alias,roles,pins=(OLD_ZIP,OLD_TERM,OLD_LOG)):
    zpin,tpin,lpin=pins;old=alias(root/OLD)
    need(old.is_dir() and not old.is_symlink(),"R1_OLD_NAMESPACE")
    expected={"release.json","STOP.json","RX.device.private.json","RX.identity.private.log"}
    need({p.name for p in old.iterdir()}==expected,"R1_OLD_WRITE_OR_TX_MARKER")
    files={n:ident(alias(old/n)) for n in sorted(expected)}
    need(read(old/"STOP.json")==dict(status="CONSUMED_STOP",stage="RX_DEVICE_IDENTITY"),"R1_OLD_STOP")
    release=dict(schema="TASK004_I2_DEPLOY_RELEASE_V1",owner_go=OLD_GO,proposal_sha256=BASE_PROPOSAL,sa_review=OLD_SA,roles=roles,order=["RX","TX"],rx_single_slot_risk_accepted=True,usb_only=True,max_write_launches_per_role=1,i3="HELD")
    need(read(old/"release.json")==release,"R1_OLD_RELEASE")
    log=old/"RX.identity.private.log";need(files[log.name]==dict(bytes=858,sha256=lpin) and b"No serial data received" in log.read_bytes(),"R1_OLD_LOG")
    zp=alias(base/(OLD_OUT+".zip"));need(ident(zp)==dict(bytes=1266,sha256=zpin),"R1_OLD_ZIP")
    with zipfile.ZipFile(zp) as z:
        prefix=OLD_OUT+"/";names=z.namelist();need(len(names)==2 and set(names)=={prefix+"terminal.json",prefix+"handoff_sha256.json"} and z.testzip() is None,"R1_OLD_ZIP_INVENTORY")
        b=z.read(prefix+"terminal.json");zm=z.read(prefix+"handoff_sha256.json");m=json.loads(zm)
    need(len(b)==1700 and sha(b)==tpin and m=={"terminal.json":dict(bytes=len(b),sha256=tpin)},"R1_OLD_TERMINAL")
    v=json.loads(b);need(v["head"]==RX and v["owner_go"]==OLD_GO and v["proposal_sha256"]==BASE_PROPOSAL and v["outer_exit"]==1 and v["ledger_status"]=="CONSUMED_STOP" and v["stop_stage"]=="RX_DEVICE_IDENTITY" and v["failure"]["predicate"]=="RX_IDENTITY_EXIT" and v["release_issued"] is True and v["write_launches"]==0 and set(v["roles"])=={"RX"} and v["roles"]["RX"]["identity_exit"]==1 and v["roles"]["RX"]["write_launches"]==0 and v["roles"]["RX"]["identity_log"]==files[log.name],"R1_OLD_TERMINAL_STATUS")
    for n in ("terminal.json","handoff_sha256.json"):
        p=alias(base/OLD_OUT/n);need(p.read_bytes()==(b if n=="terminal.json" else zm),"R1_OLD_LOCAL_TERMINAL")
    return dict(files=files,zip=ident(zp),terminal=m["terminal.json"],local_manifest=ident(base/OLD_OUT/"handoff_sha256.json"))
def namespace(root):
    need(not any(exists(root/n) for n in (NEW,"I2_ARTIFACT_ACCEPTANCE.json","I3_EXTERNAL_RELEASE.json","I3_RECEIPT.json","I3_ONE_USE")),"R1_NAMESPACE_CONFLICT")
def explicit(rows,port,validate):
    port=port.strip().upper();need(re.fullmatch(r"COM[1-9][0-9]{0,3}",port),"R1_EXPLICIT_CURRENT_PORT")
    a=[x for x in rows if x["port"].upper()==port];need(len(a)==1,"R1_PORT_NOT_UNIQUE");validate(a[0]);return a[0]
def at_topology(rows,prior,validate):
    a=[x for x in rows if x["location"]==prior["location"]];need(len(a)<=1,"R1_USB_AMBIGUOUS")
    if not a:return None
    x=a[0];validate(x)
    need(all(x[k]==prior[k] for k in ("vid","pid","location","interface","serial")),"R1_USB_IDENTITY_CHANGED")
    return x
def stable(snapshot,prior,validate,absent=False,clock=time.monotonic,sleep=time.sleep):
    deadline=clock()+15;last=None;count=0
    while clock()<deadline:
        x=at_topology(snapshot(),prior,validate);candidate=(x is None) if absent else x is not None
        if candidate:
            count=count+1 if x==last else 1;last=x
            if count==3:return x
        else:count=0;last=None
        sleep(.5)
    raise ValueError("R1_USB_ENUMERATION_TIMEOUT")
def entry(role,snapshot,validate,prompt,save,rx_port=None,clock=time.monotonic,sleep=time.sleep):
    rows=snapshot();save("before",rows)
    print("Close serial monitors; identify the CURRENT "+role+" port (no historical default).",flush=True)
    prior=explicit(rows,prompt("Current "+role+" port before ROM entry: "),validate)
    need(prior["port"]!=rx_port,"R1_RX_TX_COLLISION")
    need(at_topology(rows,prior,validate)==prior,"R1_USB_BASELINE")
    if role=="RX":
        need(prompt("Unplug RX ONLY. Type RX_UNPLUGGED: ").strip()=="RX_UNPLUGGED","R1_RX_UNPLUG_CONFIRM")
        stable(snapshot,prior,validate,True,clock,sleep);gone=snapshot();need(at_topology(gone,prior,validate) is None,"R1_RX_REAPPEARED");save("absent",gone)
        need(prompt("Hold XIAO BOOT, reconnect SAME data USB cable/socket, release BOOT after power-up. Type RX_BOOT_INSERTED: ").strip()=="RX_BOOT_INSERTED","R1_RX_BOOT_CONFIRM")
    else:
        need(prompt("TX only: hold BOOT, press EN once, release BOOT. Type TX_BOOT_ENTERED: ").strip()=="TX_BOOT_ENTERED","R1_TX_BOOT_CONFIRM")
    current=stable(snapshot,prior,validate,False,clock,sleep);rows=snapshot();save("after",rows)
    need(at_topology(rows,prior,validate)==current,"R1_USB_CHANGED_AFTER_STABLE")
    print("Stable current "+role+" port: "+current["port"],flush=True)
    chosen=explicit(rows,prompt("Confirm current "+role+" port: "),validate)
    need(chosen==current and chosen["port"]!=rx_port and at_topology(snapshot(),prior,validate)==chosen,"R1_CURRENT_PORT_MISMATCH")
    return chosen
class Flow:
    def __init__(self):self.state={"RX":"NEW","TX":"NEW"}
    def begin(self,r):
        need(self.state[r]=="NEW" and (r=="RX" or self.state["RX"]=="PASS"),"R1_ROLE_ORDER");self.state[r]="ENTRY"
    def identity(self,r,call,check,portcheck):
        need(self.state[r]=="ENTRY","R1_IDENTITY_REENTRY");self.state[r]="IDENTITY_CONSUMED"
        check(call());portcheck();self.state[r]="IDENTITY_PASS"
    def before_receipt(self,r):need(self.state[r]=="IDENTITY_PASS","R1_RECEIPT_WITHOUT_IDENTITY")
    def consumed(self,r):
        self.before_receipt(r);self.state[r]="WRITE_CONSUMED"
    def runtime_pass(self,r):
        need(self.state[r]=="WRITE_CONSUMED","R1_RUNTIME_ORDER");self.state[r]="PASS"
def patch(s):
    def replace(a,b):
        nonlocal s
        need(s.count(a)==1,"R1_BASE_ANCHOR_MISMATCH");s=s.replace(a,b)
    replace('NAMESPACE="TASK004_I2_DEPLOY_ONE_USE"','NAMESPACE="TASK004_I2_DEPLOY_R1_ONE_USE"')
    replace('out=base/"TASK004_I2_DEPLOY_EVIDENCE_ded169f"','out=base/"TASK004_I2_DEPLOY_R1_EVIDENCE_ded169f"')
    replace('report["focused_parser_fixtures"]=self_test()','report["focused_parser_fixtures"]=self_test();report["r1_fixtures"]=r1_test();report["r1_proposal_sha256"]=R1_DIGEST;report["r1_wrapper_blob"]=R1_BLOB')
    replace('        protected=histories()','        r1_previous=r1_old_bind(base,root,prod.alias_free,roles)\n        old_histories=histories\n        def histories():return (old_histories(),r1_old_bind(base,root,prod.alias_free,roles))\n        protected=histories();report["predecessor"]=r1_previous')
    replace('RX single slot: no backup/guaranteed recovery. Do not change cables after identifying a role.','RX single slot: no full backup or guaranteed rollback/restore. Current eFuse/OTA/security/layout unknown; normal boot metadata side effects not proven absent. Do not change cables after identifying a role.')
    replace('        ledger=root/NAMESPACE;ledger.mkdir(exist_ok=False);created_here=True','        r1_namespace(root);need(histories()==protected,"R1_PREDECESSOR_CHANGED")\n        ledger=root/NAMESPACE;ledger.mkdir(exist_ok=False);created_here=True\n        flow=R1Flow()')
    replace('max_write_launches_per_role=1,i3="HELD"))','max_write_launches_per_role=1,i3="HELD",r1_proposal_sha256=R1_DIGEST,r1_wrapper_blob=R1_BLOB,predecessor=r1_previous))')
    replace('            stage=role+"_DEVICE_IDENTITY"\n            print("Put "+role+" in ROM download mode ONCE (hold BOOT, press RESET/EN, release BOOT). Do not reset the other board.",flush=True)\n            port=input("Current "+role+" COM port ["+default+"]: ").strip().upper() or default\n            need(re.fullmatch(r"COM[1-9][0-9]{0,3}",port) is not None,"DEVICE_PORT_FORMAT")\n            dev=select_port(list_ports,port,op)', '            stage=role+"_USB_ENUMERATION"\n            flow.begin(role)\n            dev=r1_entry(role,lambda:enumerate_ports(list_ports),op.identity,input,lambda tag,value:write(ledger/(role+".R1.usb."+tag+".private.json"),value),rx_runtime_port)\n            port=dev["port"]\n            stage=role+"_DEVICE_IDENTITY"')
    replace('            check_identity(run_tool("identity",45),role,macs[role],identity_only=True)\n            need(select_port(list_ports,port,op)==dev,"DEVICE_IDENTITY_CHANGED")','            flow.identity(role,lambda:run_tool("identity",45),lambda raw:check_identity(raw,role,macs[role],identity_only=True),lambda:need(select_port(list_ports,port,op)==dev,"DEVICE_IDENTITY_CHANGED"))')
    replace('            receipt=dict(schema="TASK004_I2_ROLE_ONE_USE_V1"','            flow.before_receipt(role)\n            receipt=dict(schema="TASK004_I2_DEPLOY_R1_ROLE_ONE_USE_V1",r1_proposal_sha256=R1_DIGEST,r1_wrapper_blob=R1_BLOB')
    replace('            row["write_launches"]=1;report["write_launches"]+=1','            flow.consumed(role)\n            row["write_launches"]=1;report["write_launches"]+=1')
    replace('            row["status"]="PASS";write(ledger/(role+".PASS.json"),row)','            flow.runtime_pass(role)\n            row["status"]="PASS";write(ledger/(role+".PASS.json"),row)')
    # All deployment namespace file references, including RX gate and STOP,
    # are changed together; no historical ledger references match these strings.
    for a,b in (("TASK004_I2_DEPLOY_RELEASE_V1","TASK004_I2_DEPLOY_R1_RELEASE_V1"),("TASK004_I2_DEPLOY_HANDOFF_V1","TASK004_I2_DEPLOY_R1_HANDOFF_V1"),("release.json","R1.release.json"),(".receipt.json",".R1.receipt.json"),(".consumed.json",".R1.consumed.json"),("PASS.json","R1.PASS.json"),("STOP.json","R1.STOP.json")):
        # Restrict to literal deployment file names, not historical auth names.
        if a.endswith(".json"):
            s=s.replace(a+'"',b+'"')
        else:s=s.replace(a,b)
    return s

def self_test():
    import tempfile
    from contextlib import redirect_stdout
    from io import StringIO
    n=0
    def good(ok):
        nonlocal n;need(ok,"R1_FIXTURE_FAIL");n+=1
    def bad(fn):
        nonlocal n
        try:fn()
        except (ValueError,TimeoutError,FileNotFoundError):n+=1;return
        raise ValueError("R1_NEGATIVE_FIXTURE_FAIL")
    p=dict(port="COM3",vid=0x303a,pid=0x1001,location="1-2",interface=None,serial="fixture")
    q=dict(p,port="COM7");other=dict(p,port="COM5",location="1-3")
    v=lambda x:need(bool(x["location"]),"FIXTURE_METADATA")
    good(explicit([p],"COM3",v)==p);good(at_topology([q,other],p,v)==q)
    for rows,port in (([p],""),([],"COM3"),([p,p],"COM3"),([p],"COM7")):bad(lambda:explicit(rows,port,v))
    for x in (dict(q,serial="wrong"),dict(q,pid=2),dict(q,vid=1),dict(q,interface="wrong")):bad(lambda:at_topology([x],p,v))
    bad(lambda:at_topology([p,q],p,v))
    def run_stable(seq,absent=False):
        t=[0];i=[0]
        def snap():x=seq[min(i[0],len(seq)-1)];i[0]+=1;return x
        return stable(snap,p,v,absent,lambda:t[0],lambda s:t.__setitem__(0,t[0]+s))
    good(run_stable([[p],[],[],[]],True) is None);good(run_stable([[],[q],[q],[q]])==q)
    bad(lambda:run_stable([[]]));bad(lambda:run_stable([[p],[q]]*40));bad(lambda:run_stable([[dict(q,serial="wrong")]]))
    def entry_fixture(replies,collision=None):
        state=["before"];t=[0];answers=iter(replies);saved=[]
        def prompt(_):
            x=next(answers)
            if x=="RX_UNPLUGGED":state[0]="absent"
            if x=="RX_BOOT_INSERTED":state[0]="after"
            return x
        with redirect_stdout(StringIO()):
            out=entry("RX",lambda:{"before":[p,other],"absent":[other],"after":[q,other]}[state[0]],v,prompt,lambda tag,rows:saved.append(tag),collision,lambda:t[0],lambda s:t.__setitem__(0,t[0]+s))
        return out,saved
    good(entry_fixture(["COM3","RX_UNPLUGGED","RX_BOOT_INSERTED","COM7"])==(q,["before","absent","after"]))
    for replies in ([""],["COM3","wrong"],["COM3","RX_UNPLUGGED","wrong"],["COM3","RX_UNPLUGGED","RX_BOOT_INSERTED","COM5"],["COM3","RX_UNPLUGGED","RX_BOOT_INSERTED",""]):bad(lambda:entry_fixture(replies))
    bad(lambda:entry_fixture(["COM3"],"COM3"))
    for fail in ("sync","timeout","mac","chip","flash","port"):
        f=Flow();f.begin("RX");calls=[]
        def call():
            calls.append(1)
            if fail=="sync":raise ValueError("NO_SYNC")
            if fail=="timeout":raise TimeoutError()
            return b"fake"
        def check(_):need(fail not in ("mac","chip","flash"),"BAD_IDENTITY")
        bad(lambda:f.identity("RX",call,check,lambda:need(fail!="port","PORT_CHANGED")))
        good(calls==[1]);bad(lambda:f.before_receipt("RX"));bad(lambda:f.begin("TX"));bad(lambda:f.identity("RX",call,check,lambda:None))
    f=Flow();f.begin("RX");f.identity("RX",lambda:b"ok",lambda _:None,lambda:None);f.before_receipt("RX");f.consumed("RX");bad(lambda:f.begin("TX"));f.runtime_pass("RX");f.begin("TX");f.identity("TX",lambda:b"ok",lambda _:None,lambda:None);f.consumed("TX");f.runtime_pass("TX");good(f.state=={"RX":"PASS","TX":"PASS"})
    bad(lambda:authorize(OLD_GO,"a"*40));bad(lambda:authorize(token("a"*40),"b"*40));authorize(token("a"*40),"a"*40);good(True)
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);namespace(root);good(True);(root/NEW).mkdir();bad(lambda:namespace(root));(root/NEW).rmdir();(root/"I3_ONE_USE").mkdir();bad(lambda:namespace(root))
        old=root/OLD;old.mkdir();(old/"RX.receipt.json").touch();bad(lambda:old_bind(root,root,lambda p:p,{}));(old/"RX.receipt.json").unlink()
        release=dict(schema="TASK004_I2_DEPLOY_RELEASE_V1",owner_go=OLD_GO,proposal_sha256=BASE_PROPOSAL,sa_review=OLD_SA,roles={},order=["RX","TX"],rx_single_slot_risk_accepted=True,usb_only=True,max_write_launches_per_role=1,i3="HELD")
        (old/"release.json").write_bytes(canonical(release));(old/"STOP.json").write_bytes(canonical(dict(status="CONSUMED_STOP",stage="RX_DEVICE_IDENTITY")));(old/"RX.device.private.json").write_bytes(b"{}");(old/"RX.identity.private.log").write_bytes(b"No serial data received".ljust(858,b" "))
        def predicate(fn,want):
            nonlocal n
            try:fn()
            except ValueError as exc:need(str(exc)==want,"R1_WRONG_FAILURE_PREDICATE");n+=1;return
            raise ValueError("R1_NEGATIVE_FIXTURE_FAIL")
        predicate(lambda:old_bind(root,root,lambda p:p,{}),"R1_OLD_LOG")
        (old/"STOP.json").write_bytes(b"{}");predicate(lambda:old_bind(root,root,lambda p:p,{}),"R1_OLD_STOP")
        (old/"STOP.json").write_bytes(canonical(dict(status="CONSUMED_STOP",stage="RX_DEVICE_IDENTITY")));(old/"release.json").write_bytes(b"{}");predicate(lambda:old_bind(root,root,lambda p:p,{}),"R1_OLD_RELEASE")
    return n

def main():
    a=argparse.ArgumentParser();a.add_argument("--self-test",action="store_true");a.add_argument("--management");a.add_argument("--wrapper-blob");a.add_argument("--base",default=r"D:\Vibecode\biobutterfly");a.add_argument("--owner-go");q=a.parse_args()
    if q.self_test:
        print("R1_FOCUSED_TESTS="+str(self_test()));print("R1_PROPOSAL_SHA256="+DIGEST);print("ZERO_HARDWARE=1 ZERO_FLASH=1 ZERO_BUILD=1");return 0
    authorize(q.owner_go or "",q.wrapper_blob or "")
    need(q.management and re.fullmatch(r"[0-9a-f]{40}",q.management),"R1_MANAGEMENT_SHA")
    repo=Path(q.base).resolve()/("BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_"+RX[:7])
    def git(*args):return subprocess.run(["git","-C",str(repo),*args],capture_output=True,check=True,timeout=120).stdout
    need(blob(git("show",q.management+":"+PATH))==q.wrapper_blob,"R1_MANAGEMENT_BLOB")
    raw=git("cat-file","blob",BASE_BLOB);need(blob(raw)==BASE_BLOB,"R1_BASE_BLOB")
    ns=dict(__name__="r1_pinned_deployment",R1_DIGEST=DIGEST,R1_BLOB=q.wrapper_blob,R1Flow=Flow,r1_old_bind=old_bind,r1_namespace=namespace,r1_entry=entry,r1_test=self_test)
    exec(compile(patch(raw.decode("utf-8")),"<task004_i2_deploy_once>","exec"),ns)
    ns["OWNER"]=token(q.wrapper_blob);ns["SA"]=SA
    sys.argv=[sys.argv[0],"--base",q.base,"--owner-go",q.owner_go]
    return ns["main"]()
if __name__=="__main__":raise SystemExit(main())
