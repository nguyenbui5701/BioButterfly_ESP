#!/usr/bin/env python3
"""Focused I0 wire subset only; no hardware or target build."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
gp = root.parent / 'gamepad_input'
pins = {'include/gp_protocol.h':'5790b6d8ac7d491854e6dde23ba9ff3189390db1','src/gp_protocol.cpp':'722400d7c10c090066aa4107857bd64334ec20c8'}
for name, expected in pins.items():
    b = (gp/name).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest() == expected
print('Frozen decoder pins 2/2 PASS', flush=True)
def run(args):
    print('COMMAND', ' '.join(map(str,args)), flush=True)
    p = subprocess.run(args, cwd=root, capture_output=True, text=True)
    print(p.stdout, end=''); print(p.stderr, end=''); print('EXIT',p.returncode,flush=True)
    if p.returncode: sys.exit(p.returncode)
    return p.stdout
run(['g++','--version'])
run(['openssl','version'])
assert run([sys.executable,'test/golden.py']).encode() == (root/'test/golden.hex').read_bytes()
with tempfile.TemporaryDirectory() as out:
    exe = str(Path(out)/'wire_test')
    run(['g++','-std=c++11','-Wall','-Wextra','-Werror','-pedantic','-O0','-g','-fsanitize=address,undefined','-fno-pie','-no-pie','-DFCL_HOST','-Iinclude','-I../gamepad_input/include','src/fc_link.cpp','src/fc_crypto.cpp','test/test_wire.cpp','../gamepad_input/src/gp_protocol.cpp','-lcrypto','-o',exe])
    run([exe,'test/golden.hex'])
