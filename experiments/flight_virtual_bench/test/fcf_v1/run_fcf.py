"""One focused source/test and conditional build invocation; never opens COM or flashes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
REPO=ROOT.parents[1]
BASELINE='ded169f05c45ddfba8af470239d025de0beb489e'
TX_BASE='ae3fca660d1dcb165e7fa25c85c16bc69102da9f'
PRIVATE=('include/local_config.h','include/fc_app_key.h')


def need(ok,reason):
    if not ok:raise RuntimeError(reason)


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(repo,*args):return subprocess.check_output(['git','-C',str(repo),*args],timeout=60).decode().strip()
def info(p):return {'bytes':p.stat().st_size,'sha256':sha(p)}


def command(args):
    return subprocess.check_output([str(x) for x in args],stderr=subprocess.STDOUT,timeout=120).decode('utf-8',errors='strict')


def read_json(p):return json.loads(Path(p).read_bytes())


def run(args,log,env=None,timeout=600):
    print('RUN '+Path(str(args[0])).name+' '+str(args[-1]),flush=True)
    with log.open('ab') as f:
        p=subprocess.run([str(x) for x in args],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
        f.write(('\nEXIT='+str(p.returncode)+'\n').encode())
    need(p.returncode==0,'COMMAND_EXIT_'+str(p.returncode))


def host_tests(log):
    g=shutil.which('g++');need(g is not None,'HOST_GXX_MISSING')
    common=['-std=c++11','-Wall','-Wextra','-Werror','-pedantic','-O0','-g','-Iinclude','-I../gamepad_input/include','-I../flight_command_safety/include']
    with tempfile.TemporaryDirectory(prefix='fcf_v1_') as d:
        a=Path(d)/('policy.exe' if os.name=='nt' else 'policy')
        b=Path(d)/('lifecycle.exe' if os.name=='nt' else 'lifecycle')
        run([g,*common,'test/fcf_v1/test_fcf_policy.cpp','../gamepad_input/src/gp_input.cpp','-o',a],log);run([a],log)
        run([g,*common,'-DFCL_HOST','src/fc_link.cpp','src/fc_crypto.cpp','src/fc_session.cpp','../gamepad_input/src/gp_protocol.cpp','../flight_command_safety/src/fc_safety.cpp','test/fcf_v1/test_fcf_lifecycle.cpp','-lcrypto','-pthread','-o',b],log);run([b],log)
        env=dict(os.environ,PYTHONPATH=str(ROOT/'viewer'),PYTHONDONTWRITEBYTECODE='1')
        run([sys.executable,'-B','test/fcf_v1/test_view.py'],log,env)
    with log.open('ab') as f:f.write(b'FCF_FOCUSED_HOST_PASS\n')


def local_inputs(base):
    old=base/('BioButterfly_ESP_TASK004_OBS3_MEM1_RX1_ADMISSION_'+BASELINE[:7])
    need(git(old,'rev-parse','HEAD')==BASELINE,'I2_RX_HEAD')
    common=Path(git(old,'rev-parse','--path-format=absolute','--git-common-dir'))/'task004_private'
    accepted=common/'OBS3_MEM1_RX1_ONE_USE'
    ctx=read_json(accepted/'context.json');receipt=read_json(accepted/'receipt.json')
    need(ctx['head']==receipt['head']==BASELINE and Path(ctx['repo']).resolve()==old.resolve() and receipt['admission_sha256']=='cfbd41efa6855f3810cf990e58c10afe115759406bc1b3e5ac04976afeddb2ce','I2_PRIVATE_BINDING')
    prior=Path(ctx['prior'])/'experiments/flight_virtual_bench/evidence/local/I1_R2/receipt.json'
    need(sha(prior)==receipt['prior_receipt_sha256'],'I2_PRIVATE_RECEIPT')
    pins=read_json(prior)['private_hashes'];need(set(pins)==set(PRIVATE),'PRIVATE_INVENTORY')
    core=Path(ctx['core']).resolve()
    sys.path.insert(0,str(ROOT/'test/obs_cr'))
    from obs3_offline import collect_offline,clean_env,reject_overrides
    reject_overrides(core)
    offline=collect_offline(common/'OBS3_MEM1_ADMISSION',TX_BASE,core,read_json,command)
    # Copy only the two previously accepted, gitignored private files into the
    # fresh FCF worktree. Never print private contents or modify old worktrees.
    for name in PRIVATE:
        src=old/'experiments/flight_virtual_bench'/name;dst=ROOT/name
        need(src.is_file() and not src.is_symlink() and sha(src)==pins[name],'PRIVATE_PIN')
        subprocess.run(['git','-C',str(REPO),'check-ignore','-q',str(dst)],check=True,timeout=30)
        need(not dst.exists() and not dst.is_symlink(),'FCF_PRIVATE_DESTINATION_EXISTS')
        with dst.open('xb') as f:f.write(src.read_bytes())
    return core,pins,clean_env(offline['tools']['path'])


def main():
    p=argparse.ArgumentParser();p.add_argument('--base',default=r'D:\Vibecode\biobutterfly');p.add_argument('--expected-head',required=True);p.add_argument('--build',action='store_true');a=p.parse_args()
    head=git(REPO,'rev-parse','HEAD');need(head==a.expected_head and not git(REPO,'status','--porcelain','--untracked-files=all'),'FCF_SOURCE_BINDING')
    subprocess.run(['git','-C',str(REPO),'merge-base','--is-ancestor',BASELINE,head],check=True,timeout=30)
    changed=git(REPO,'diff','--name-only',BASELINE,head).splitlines()
    need(all(x.startswith(('experiments/flight_virtual_bench/src/','experiments/flight_virtual_bench/include/','experiments/flight_virtual_bench/test/','experiments/flight_virtual_bench/viewer/')) or x=='experiments/flight_virtual_bench/README.md' for x in changed),'FCF_PATH_SCOPE')
    need(not any(x.endswith(('fc_link.cpp','fc_crypto.cpp','fc_link.h')) or '/frozen_' in x for x in changed),'FROZEN_PROTOCOL_OR_KERNEL')
    base=Path(a.base).resolve();out=base/('TASK004_FCF_V1_'+head[:12]);out.mkdir(exist_ok=False)
    log=out/'host.log';report={'head':head,'host':'NOT_RUN','builds':{},'status':'STOP','flash':'NOT_RUN','hardware':'NOT_RUN'}
    try:
        host_tests(log);report['host']='PASS';report['host_log']=info(log)
        if not a.build:report['status']='HOST_PASS_BUILD_NOT_RUN';return 0
        core,pins,env=local_inputs(base)
        for role in ('fcl_tx','fcl_rx'):
            lease=out/(role+'.lease.json')
            with lease.open('x') as f:json.dump({'schema':'FCF_V1_LOCAL_BUILD','state':'ACTIVE','role':role,'head':head,'repo':str(REPO),'host_log_sha256':sha(log),'private_hashes':pins},f)
            cache=out/(role+'_cache');cache.mkdir()
            run_env=dict(env,PLATFORMIO_CORE_DIR=str(core),PLATFORMIO_SETTING_ENABLE_TELEMETRY='no',PLATFORMIO_SETTING_CHECK_PLATFORMIO_INTERVAL='0',OBS3_GUARD_CACHE=str(cache),FCF_V1_BUILD_HEAD=head,FCF_V1_BUILD_RECEIPT=str(lease))
            buildlog=out/(role+'.log')
            report['builds'][role]={'status':'STARTED'}
            try:
                run([sys.executable,'-I','-B',ROOT/'test/obs_cr/obs3_offline.py','fcf-v1-build',core,'run','-v','-e',role],buildlog,run_env,1800)
            except BaseException:
                report['builds'][role]['status']='STOP'
                raise
            finally:
                lease.rename(lease.with_suffix('.consumed'))
            folder=ROOT/'.pio/build'/role;app=folder/'firmware.bin';elf=folder/'firmware.elf';mp=folder/'firmware.map'
            need(all(x.is_file() for x in (app,elf,mp)),'BUILD_ARTIFACT_MISSING')
            text=buildlog.read_text(encoding='utf-8',errors='replace')
            ram=re.findall(r'RAM:.*?used\s+(\d+)\s+bytes\s+from\s+(\d+)',text)
            need(ram,'PIO_RAM_REPORT_MISSING');used,total=map(int,ram[-1]);need(total-used>=8192,'PIO_RAM_MARGIN')
            report['builds'][role]={'status':'BUILD_EXIT_ZERO_ARTIFACT_REVIEW_REQUIRED','app':info(app),'elf':info(elf),'map':info(mp),'app_range':[0x10000,0x10000+((app.stat().st_size+4095)//4096)*4096],'pio_ram_used':used,'pio_ram_total':total,'pio_ram_margin':total-used,'log':info(buildlog)}
        report['status']='BUILDS_COMPLETE_PENDING_SA_ARTIFACT_REVIEW'
        return 0
    except BaseException as e:
        report['error_type']=type(e).__name__
        if report['host']!='PASS':report['host']='FAIL' if log.is_file() else 'BLOCKED'
        for role,v in report['builds'].items():
            if v['status']=='STARTED':v['status']='STOP'
        print('STOP: '+type(e).__name__,flush=True)
        # Logs remain local; private values and paths are not printed.
        return 1
    finally:
        if log.is_file():report['host_log']=info(log)
        (out/'terminal.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(report['status']+' | '+str(out/'terminal.json'),flush=True)


if __name__=='__main__':raise SystemExit(main())
