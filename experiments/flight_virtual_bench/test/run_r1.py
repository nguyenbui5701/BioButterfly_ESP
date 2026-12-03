#!/usr/bin/env python3
"""One focused R1 invocation. No target tools, serial, keys or retries."""
from pathlib import Path
import hashlib, json, subprocess, sys, tempfile
ROOT=Path(__file__).resolve().parents[1]
PINS={'../gamepad_input/include/gp_protocol.h':'5790b6d8ac7d491854e6dde23ba9ff3189390db1','../gamepad_input/src/gp_protocol.cpp':'722400d7c10c090066aa4107857bd64334ec20c8','../flight_command_safety/include/fc_safety.h':'a2631d2bf22db4d39238dbc90cd8b9290156fc42','../flight_command_safety/src/fc_safety.cpp':'bc6100fc5269e0bd35c71832e772ac9367c4d551'}
def blob(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def run(args):
    print('COMMAND '+json.dumps(args),flush=True)
    p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
    print(p.stdout,end='');print(p.stderr,end='');print('EXIT='+str(p.returncode),flush=True)
    if p.returncode: sys.exit(p.returncode)
for p,h in PINS.items():
    if blob((ROOT/p).read_bytes())!=h: sys.exit('STOP frozen source mismatch: '+p)
print('Frozen pins 4/4 PASS',flush=True)
run(['g++','--version']);run(['openssl','version'])
with tempfile.TemporaryDirectory(prefix='fcl_r1_') as d:
    for name in ['test_r1','test_session']:
        exe=str(Path(d)/name)
        run(['g++','-std=c++11','-Wall','-Wextra','-Werror','-pedantic','-O0','-g','-fsanitize=address,undefined','-fno-pie','-no-pie','-DFCL_HOST','-Iinclude','-I../gamepad_input/include','-I../flight_command_safety/include','src/fc_link.cpp','src/fc_crypto.cpp','src/fc_session.cpp','test/'+name+'.cpp','../gamepad_input/src/gp_protocol.cpp','../flight_command_safety/src/fc_safety.cpp','-lcrypto','-pthread','-o',exe]);run([exe])
for name in ['test_monitor.py','test_monitor_r1.py']:run([sys.executable,'test/'+name])
print('I0 R1 FOCUSED PASS',flush=True)
