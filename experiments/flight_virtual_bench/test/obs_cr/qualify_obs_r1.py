#!/usr/bin/env python3
"""One native-only, source-bound invocation. Never invokes PIO or a device API."""
import argparse, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[4]
BASE='291211fc53dced0ddf6be13ce5130a0954c5f4d3'
E='experiments/flight_virtual_bench/'
HERE=Path(__file__).resolve().parent
PINS={'experiments/gamepad_input/include/gp_protocol.h':'5790b6d8ac7d491854e6dde23ba9ff3189390db1','experiments/gamepad_input/src/gp_protocol.cpp':'722400d7c10c090066aa4107857bd64334ec20c8','experiments/flight_command_safety/include/fc_safety.h':'a2631d2bf22db4d39238dbc90cd8b9290156fc42','experiments/flight_command_safety/src/fc_safety.cpp':'bc6100fc5269e0bd35c71832e772ac9367c4d551',E+'include/fc_link.h':'def6794c76d8c20c5950b10a34b75198e22d6c8e',E+'src/fc_link.cpp':'f1b4a28c0ceca3d9e02b374f01d5f8ed84067a4b',E+'src/fc_crypto.cpp':'807deb14b6cdd40c75ee23003c6ac7e7f9fc74dd'}
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args])
def main():
    a=argparse.ArgumentParser();a.add_argument('--head',required=True);a.add_argument('--out',type=Path,required=True);args=a.parse_args()
    need(len(args.head)==40 and git('rev-parse','HEAD').decode().strip()==args.head,'exact HEAD mismatch')
    need(not git('status','--porcelain','--untracked-files=all'),'dirty checkout')
    out=args.out.resolve();need(not out.is_relative_to(ROOT),'evidence must be outside repo');out.mkdir(parents=True,exist_ok=False)
    result={'head':args.head,'tree':git('rev-parse','HEAD^{tree}').decode().strip(),'baseline':BASE,'status':'STOP','host_only':True,'target_builds':0,'hardware_operations':0,'steps':[],'pins':{}}
    log=(out/'qualification.log').open('x',encoding='utf-8')
    def record(line):print(line,flush=True);log.write(line+'\n');log.flush()
    def run(argv,step):
        record('COMMAND '+json.dumps([str(x) for x in argv]));p=subprocess.run([str(x) for x in argv],cwd=ROOT,capture_output=True,text=True,timeout=120)
        record(p.stdout);record(p.stderr);record('EXIT='+str(p.returncode));result['steps'].append({'step':step,'exit':p.returncode,'stdout_sha256':hashlib.sha256(p.stdout.encode()).hexdigest()});need(p.returncode==0,'host step '+step);return p.stdout
    def read(ref,path):
        b=git('show',ref+':'+path);h=git('rev-parse',ref+':'+path).decode().strip();need(blob(b)==h,'Git blob '+path);result['pins'][ref+':'+path]=h;return b
    try:
        for path,h in PINS.items():need(blob(read(BASE,path))==h and blob(read(args.head,path))==h and blob((ROOT/path).read_bytes())==h,'frozen source '+path)
        run(['g++','--version'],'compiler');run(['openssl','version'],'openssl');run([sys.executable,'--version'],'python')
        with tempfile.TemporaryDirectory(prefix='obs_r1_native_') as td:
            tmp=Path(td);common=tmp/'common';common.mkdir()
            for path in PINS:(common/Path(path).name).write_bytes(read(BASE,path))
            harness=read(BASE,E+'test/test_session.cpp').decode();need(harness.count('int main(){')==1,'immutable harness boundary')
            prefix=harness.split('int main(){')[0];delta=read(args.head,E+'test/obs_cr/obs_r1_native.inc').decode();test=tmp/'test.cpp';test.write_text(prefix+delta,encoding='utf-8')
            texts=[]
            for role,ref in [('baseline',BASE),('candidate',args.head)]:
                dst=tmp/role;dst.mkdir()
                for name,part in [('fc_session.h','include/'),('fc_session.cpp','src/')]: (dst/name).write_bytes(read(ref,E+part+name))
                if role=='candidate':
                    for name in ('obs_auth.h','obs_service.h'):(dst/name).write_bytes(read(ref,E+'include/'+name))
                exe=dst/('native.exe' if os.name=='nt' else 'native');cmd=['g++','-std=c++11','-Wall','-Wextra','-Werror','-pedantic','-O0','-g','-DFCL_HOST','-I'+str(dst),'-I'+str(common)]
                if role=='candidate':cmd+=['-DOBS_R1_CANDIDATE']
                cmd += [dst/'fc_session.cpp',common/'fc_link.cpp',common/'fc_crypto.cpp',common/'gp_protocol.cpp',common/'fc_safety.cpp',test,'-lcrypto','-pthread','-o',exe]
                run(cmd,role+'_compile');texts.append(run([exe],role+'_run'))
            need(texts[0].split('PARITY_END')[0]==texts[1].split('PARITY_END')[0] and all('PARITY_END' in t for t in texts),'differential transcript mismatch');record('ACTUAL_NATIVE_DIFFERENTIAL_PASS')
        # Prior unaffected helper tests retained; only affected/new host fixtures.
        for name in ('test_obs_runtime.py','test_obs_r1_runtime.py','test_obs3_guard.py'):
            read(args.head,E+'test/obs_cr/'+name);run([sys.executable,'-B',HERE/name],name)
        # This command is evidence collection, not a full D-gate assertion.
        result['status']='FOCUSED_HOST_RESULTS_COLLECTED';result['full_D01_D11']='NOT_ATTESTED';record('OBS3_BUILD_HELD; semantic full continuous campaign and target bounds require separate review')
        return 0
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError) as e:record('STOP '+str(e));return 1
    finally:
        log.close();(out/'receipt.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
if __name__=='__main__':sys.exit(main())
