"""TASK-004 section 48. USB-only I3 management launcher candidate.
The frozen operator/verifier remain authoritative. Additional initial resets
are not part of the existing GO; the guard must not be bypassed.
No flash, build, replay, automatic ARM, or hardware acceptance issuer.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

BUILDS={'RX':'ded169f05c45ddfba8af470239d025de0beb489e','TX':'ae3fca660d1dcb165e7fa25c85c16bc69102da9f'}
APP_SHA={'RX':'6045dcecb5a82d502c195ff225d3fd92dc9405faf7b16e05da4bdcd65dfd8233','TX':'244e6c6c8e12b051d76a636e16ede299eb64de73c30888bdead123d9ec4a886f'}
I2_NAME='TASK004_I2_DEPLOY_SIMPLE_TX_SYNC_RECOVERY'
I2_SHA='46a3b74059923af80944e7d9b0604cb1b6448ccff3687e4743f14e81c621b5be'
TERMINAL_SHA='d1ab1efbefc8a724f390ce1bf44cda78f00f3ac4eb5016de88c216c35cb0a0ef'
I2_SOURCE='f1e2fdc705e22719f4b65128f54fd747978b68b0'
E=Path('experiments/flight_virtual_bench/test')
PINS={
'obs_cr/obs_operator.py':'fd4d3aba3a84e8728793365a98d257b02d5e350c',
'obs_cr/obs_bound_runner.py':'f844783465df8db1f4d481eca325ce97b63eee67',
'obs_cr/obs_archive.py':'cf42483f2be55c01b7d39bc4c1695732dd3a002a',
'obs_cr/obs_runtime.py':'19bbc3cffb4b6de807e6f76b52346ce986924a04',
'obs_cr/obs_semantic.py':'811b0d4c0800209e43eba433c903e918025e906a',
'obs_cr/obs_witness.py':'743ef18246966d53f53be53e16301d642f4a03af',
'obs_cr/obs_order.py':'72f3732666cd58b374572b647d74a2d77817ad53',
'obs_cr/obs_anchors.py':'9d35a99b5d4c94add739ce187390388bee008e25',
'obs_cr/obs_transactions.py':'bd4ada710759bcef1f09910fe2337f6d850b7fdd',
'obs_cr/obs_display.py':'06d524129e2c0cfabca0c917f6a42135791e1fd9',
'obs_cr/obs_reopen.py':'fbcd6d9bcf225e8445e3ef590813079f7d09c6a7',
'i2/i3_verify.py':'b6adfc1bd955c629068bf572100ac3ea3154c811'}
MODES={'TX':'same_handle','RX':'reenumerate'}
NS=1_000_000_000
PROMPTS_VI={
'CAL_CENTER':'Thả mọi nút, đưa hai joystick về giữa.',
'CAL_SWEEP':'Quét đủ bốn trục tới hai đầu hành trình; trở về giữa, thả nút.',
'NEUTRAL':'Giữ hai joystick giữa, thả mọi nút qua cả hai ACK capture.',
'NORMAL':'Neutral >=0.5s; giữ B1 >=1s rồi thả; tăng LY, lái RX hai phía, thả throttle, về giữa.',
'ARM_MOTION':'Neutral >=0.5s; giữ B1 >=1s rồi thả; tăng throttle và lái; xác nhận khi đang chuyển động ảo.',
'STOP_RECOVER_REARM':'Bấm B4 STOP lúc đang chuyển động ảo, thả; neutral >=0.5s; giữ B1 >=1s rồi thả; chuyển động lại.',
'NEUTRAL_RESUME':'Đưa joystick về giữa, thả nút, giữ neutral qua resume.',
'REARM_MOTION':'Neutral >=0.5s, giữ B1 mới >=1s rồi thả; chuyển động ảo.',
'MOCK_NEUTRAL':'MOCK fault: joystick giữa, thả nút, giữ neutral.',
'TX_NORMAL_RESET_B2_EN_RELEASE':'TX: giữ B2, bấm/thả EN, rồi thả B2. KHÔNG B4/BOOT. Giữ RX kết nối.',
'RX_NORMAL_RESET':'RX: giữ RESET khoảng 1 giây rồi thả đúng một lần. Giữ TX kết nối.',
'INITIAL_RX_RESET':'RX khởi động admission: giữ RESET khoảng 1 giây rồi thả đúng một lần, không BOOT, không rút USB.',
'INITIAL_TX_RESET':'TX khởi động admission: giữ B2, bấm/thả EN, thả B2. KHÔNG B4/BOOT.'}


def need(ok,why):
    if not ok:raise ValueError(why)


def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def read(p,limit=2_000_000):
    need(p.is_file() and not p.is_symlink() and p.stat().st_size<=limit,'FILE_IDENTITY_OR_BOUND')
    b=p.read_bytes();need(len(b)<=limit,'FILE_BOUND');return b

def ident(b):return dict(bytes=len(b),sha256=sha(b))
def write(p,v):
    with p.open('x',encoding='utf-8') as f:json.dump(v,f,indent=2,ensure_ascii=False);f.flush();os.fsync(f.fileno())

def show(s):print('[I3] '+s,flush=True)


def admit_i2(base):
    folder=base/I2_NAME;archive=folder.with_suffix('.zip');b=read(archive,4096)
    need(ident(b)==dict(bytes=2455,sha256=I2_SHA),'I2_ARCHIVE_PIN')
    t=read(folder/'terminal.json',20000)
    with zipfile.ZipFile(archive) as z:
        need(z.namelist()==['terminal.json'] and z.testzip() is None and z.read('terminal.json')==t,'I2_ARCHIVE_CONTENT')
    need(ident(t)==dict(bytes=13843,sha256=TERMINAL_SHA),'I2_TERMINAL_PIN')
    v=json.loads(t);need(v['source']==I2_SOURCE and v['status']=='I2_DEPLOYMENT_PASS_I3_HELD' and v['exit']==0 and v['builds']==v['collection_reruns']==0 and v['write_invocations']==1 and set(v['roles'])==set(BUILDS),'I2_ACCEPTANCE')
    devices={};raws={};private=folder/'PRIVATE_DO_NOT_SHARE'
    for r in BUILDS:
        row=v['roles'][r];ev=row['runtime']
        need(row['status']=='PASS' and row['build']==BUILDS[r] and row['app_sha256']==APP_SHA[r] and row['write_invocations']==int(r=='TX') and row['write_exit']==0,'I2_ROLE_ACCEPTANCE')
        need(ev['exact_banner'] and ev['safe_closed'] and ev['status_group_complete'] and not ev['fault_observed'] and ev['status_parts']==(11 if r=='RX' else 10),'I2_RUNTIME_ACCEPTANCE')
        name=r+'.runtime.raw';raws[r]=read(private/name)
        need(ident(raws[r])==ev['raw']==v['raw_logs'][name],'I2_RUNTIME_RAW_PIN')
        devices[r]=json.loads(read(private/(r+'.runtime_device.private.json'),4096));need(devices[r]['port']==row['port']==ev['port'],'I2_PORT_BINDING')
    need(devices['RX']['port']!=devices['TX']['port'] and devices['RX']['location']!=devices['TX']['location'],'I2_ROLE_COLLISION')
    return devices,raws


def host_path(base):
    rx=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_'+BUILDS['RX'][:7]);tx=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_ADMISSION_'+BUILDS['TX'][:7])
    for r,p in [('RX',rx),('TX',tx)]:
        need(subprocess.check_output(['git','-C',str(p),'rev-parse','HEAD'],timeout=30).decode().strip()==BUILDS[r],'HOST_HEAD_'+r)
    root=rx/E
    for name,pin in PINS.items():need(blob(read(root/name))==pin,'HOST_BLOB_'+name)
    sys.dont_write_bytecode=True;sys.path.insert(0,str(root/'obs_cr'))
    return root


def i2_boots(raws,parse):
    ids={}
    for r,b in raws.items():
        prefix=b'FC_OBS_BOOT ' if r=='TX' else b'FC_OBS_LOG '
        rows=[parse(l.decode('ascii'),r)[1]['boot'] for l in b.splitlines() if l.startswith(prefix)]
        need(len(rows)==1,'I2_BOOT_BINDING_'+r);ids[r]=rows[0]
    need(ids['RX']!=ids['TX'],'I2_BOOT_COLLISION');return ids


def compact(v):
    result={k:v[k] for k in ('status','slots','exact_R','exact_B','qualifying') if k in v}
    if v.get('slots'):result['delivery_pct']=round(100*v['exact_R']/v['slots'],3)
    for k in ('ARM_gestures','recovery_gestures'):
        if k in v.get('gestures',{}):result[k]=v['gestures'][k]
    return result


def reopen_after_reset(engine,role,action,seconds,enumerate_devices):
    """One observed USB disappearance/return; reopen immediately, not after YES.
    The actual raw engine open and every byte retain original timestamps.
    No new deadline or reset event is invented; no alternate COM is accepted.
    """
    deadline=engine.now()+seconds*NS;engine.note('operator_request',action=action,deadline_ns=deadline);engine.operator.request(action)
    absent=False;opened=False;confirmed=False;expected=engine.expected[role]
    while True:
        engine.poll();now=engine.now();need(now<=deadline,'USB_RESET_DEADLINE')
        if not confirmed:
            answer=engine.operator.poll(action)
            if answer is not None:
                need(answer is True,'OPERATOR_DECLINED');engine.note('operator_confirm',action=action);confirmed=True
        if not opened:
            matches=[x for x in enumerate_devices() if x.get('port')==expected['port'] or x.get('location')==expected['location']]
            need(len(matches)<=1,'USB_RESET_AMBIGUOUS')
            if not matches:absent=True
            else:
                need(matches[0]==expected,'USB_RESET_IDENTITY_CHANGED')
                if absent:
                    need(engine.now()<=deadline,'USB_RESET_DEADLINE');engine.open(role);opened=True
        if opened and confirmed:
            need(engine.now()<=deadline,'USB_RESET_DEADLINE');return
        need(engine.now()<deadline,'USB_RESET_DEADLINE');engine.clock.wait_until(min(deadline,engine.now()+10_000_000))


def engine_type(op,verify_through,enumerate_devices):
    class IntegratedEngine(op.OperatorEngine):
        def phase(self,name):
            if self.events:
                r=self.check();v=verify_through(r,r['stage']);show(r['stage']+' '+json.dumps(compact(v[r['stage']]),ensure_ascii=False))
            self.phase_name=name;show('Giai đoạn: '+name);return self.event('HOST','phase',phase=name)
        def reset_episode(self,role,mode,timeout_s):
            if mode=='same_handle':return super().reset_episode(role,mode,timeout_s)
            need(role=='RX' and self.reset_modes[role]==mode and self.phase_name=='rx_live_reset','RESET_POLICY')
            self.reset_notice(role);self.close(role);reopen_after_reset(self,role,'RX_NORMAL_RESET',timeout_s,enumerate_devices)
    return IntegratedEngine


def run_campaign(engine,plan,old_boots,enumerate_devices):
    # The existing audit requires a new real boot in admit. Initial resets
    # are explicitly distinct from the two prescribed active/live resets.
    need(plan[:5]==[['phase','admit'],['open','TX'],['open','RX'],['wait_boot','TX'],['wait_boot','RX']],'HELD_PLAN_PREFIX')
    engine.phase('admit')
    reopen_after_reset(engine,'RX','INITIAL_RX_RESET',5,enumerate_devices);engine.wait_boot('RX')
    engine.open('TX');engine.prompt('INITIAL_TX_RESET',5);engine.wait_boot('TX')
    observed=engine.check()['monitor'].boots
    need(set(observed)==set(BUILDS) and all(observed[r] and observed[r]!=old_boots[r] for r in BUILDS),'INITIAL_FRESH_BOOT_REQUIRED')
    return engine.execute(plan[5:])


def main():
    p=argparse.ArgumentParser();p.add_argument('--base',default=r'D:\Vibecode\biobutterfly');p.add_argument('--source',required=True);p.add_argument('--initial-resets-go',action='store_true');a=p.parse_args()
    # Section 48 does NOT itself authorize these additional two resets.
    # Do not issue or imply the new authorization here.
    if not a.initial_resets_go:show('HELD: cần SA/Owner duyệt thêm đúng một reset admission cho mỗi board. Chưa mở COM.');return 2
    need(os.name=='nt' and sys.version_info[:2]==(3,10) and sys.stdin.isatty(),'WINDOWS_PYTHON310_CONSOLE_REQUIRED')
    base=Path(a.base).resolve();out=base/'TASK004_I3_INTEGRATED_PHYSICAL_VIRTUAL_BENCH';archive=out.with_suffix('.zip')
    need(not archive.exists(),'RUN_EXISTS');out.mkdir(exist_ok=False);private=out/'PRIVATE_DO_NOT_SHARE';private.mkdir()
    report=dict(source=a.source,status='STOP',hardware_acceptance=False,i2_sha256=I2_SHA,builds=BUILDS,write_invocations=0,rebuilds=0,servo_pcb_2s_merge='HELD');stage='I2_ADMISSION';engine=None;backend=None;viewer=None;op=None;devices=None;rc=1
    try:
        devices,raws=admit_i2(base);stage='HOST_PINS';root=host_path(base)
        import obs_operator as op
        from obs_runtime import parse
        from obs_semantic import verify_through
        from obs_display import LatestDisplay,file_writer
        old_boots=i2_boots(raws,parse);op.PROMPTS.update(PROMPTS_VI)
        for role in devices:op.identity(devices[role])
        plan=op.held_plan(MODES);write(private/'local_run.json',dict(source=a.source,scope='SECTION48_PLUS_EXPLICIT_INITIAL_RESETS',i2_sha256=I2_SHA,ports=devices,reset_modes=MODES,plan=plan))
        stage='DEVICE_ADMISSION'
        import serial
        from serial.tools import list_ports
        def enumerate_devices():return [dict(port=x.device,vid=x.vid,pid=x.pid,serial=x.serial_number,location=x.location,interface=x.interface) for x in list_ports.comports()]
        for role in devices:op.select_device(enumerate_devices(),devices[role])
        report['ports']={r:v['port'] for r,v in devices.items()}
        show('CHỈ USB. Không servo, PCB, 2S. Thả nút, joystick giữa. Cả hai board phải giữ đúng cổng I2.')
        show('Admission: thêm đúng một reset RX và một reset TX; sau đó chỉ hai live reset trong campaign. Gõ YES sau thao tác được yêu cầu.')
        viewer=subprocess.Popen([sys.executable,'-B','-X','utf8',str(root/'obs_cr/obs_display.py'),'--file',str(private/'monitor.txt')],creationflags=subprocess.CREATE_NEW_CONSOLE)
        def permit():need(not (out/'terminal.json').exists(),'RUN_TERMINAL')
        backend=op.SerialBackend(enumerate_devices,serial.Serial,permit)
        engine=engine_type(op,verify_through,enumerate_devices)(backend,op.RealClock(),op.ConsoleOperator(),BUILDS,devices,MODES,display=LatestDisplay(file_writer(private/'monitor.txt')))
        stage='CAMPAIGN';actual=run_campaign(engine,plan,old_boots,enumerate_devices)
        stage='ARCHIVE';engine.save(private/'archive');stage='INDEPENDENT_REOPEN';reopened=op.reopen_operator(private/'archive',BUILDS,devices,True)
        need(actual['semantic']==reopened['semantic'],'REOPEN_SEMANTIC_MISMATCH')
        verdict=reopened['semantic'];report['verifier_status']=verdict['status'];report['phases']={k:compact(v) for k,v in verdict['phase_results'].items()}
        need(verdict['status'] in ('INCONCLUSIVE','SEMANTIC_FIXTURE_PASS'),'VERIFIER_STATUS')
        report['status']='INCONCLUSIVE' if verdict['status']=='INCONCLUSIVE' else 'PASS_PENDING_SA';rc=3 if report['status']=='INCONCLUSIVE' else 0
        for k,v in report['phases'].items():show(k+' '+json.dumps(v,ensure_ascii=False))
    except BaseException as exc:
        report.update(stage=stage,error_type=type(exc).__name__,phase=None if engine is None else engine.phase_name);show('STOP: '+stage+' / '+str(exc)[:160]);write(private/'failure.private.json',dict(stage=stage,error=repr(exc)))
        if engine is not None and not (private/'archive').exists():
            try:
                if not engine.stopped:engine.stopped=True;engine.note('terminal',reason=type(exc).__name__)
                engine.save(private/'archive');op.reopen_operator(private/'archive',BUILDS,devices,False);report['terminal_archive_integrity']=True
            except BaseException as e:report['terminal_archive_integrity']=False;write(private/'archive_failure.private.json',dict(error=repr(e)))
    finally:
        if backend is not None:
            for s in list(backend.handles.values()):
                try:s.close()
                except Exception:report['close_error']=True;report['status']='STOP';rc=1
        if viewer is not None:
            try:viewer.terminate();viewer.wait(timeout=3)
            except Exception:report['viewer_cleanup_error']=True
        report['archive_files']={}
        try:
            report['archive_files']={p.relative_to(private).as_posix():ident(read(p,16*1024*1024)) for p in sorted((private/'archive').rglob('*')) if p.is_file()}
        except Exception:
            report['archive_manifest_error']=True;report['status']='STOP';rc=1
        report['exit']=rc
        write(out/'terminal.json',report)
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:z.write(out/'terminal.json','terminal.json')
        show(report['status']+' | '+str(archive));show('Raw/private giữ tại máy. Không tự chạy lại. Servo/PCB/2S/merge HELD.')
    return rc

if __name__=='__main__':raise SystemExit(main())
