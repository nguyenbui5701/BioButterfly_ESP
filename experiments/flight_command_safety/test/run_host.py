#!/usr/bin/env python3
"""Native-only C++11 tests. No target build, serial, flash or hardware access."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GP = ROOT.parent / 'gamepad_input'
PINS = {'include/gp_protocol.h': '5790b6d8ac7d491854e6dde23ba9ff3189390db1',
        'src/gp_protocol.cpp': '722400d7c10c090066aa4107857bd64334ec20c8'}


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def main():
    parent = ROOT / 'evidence' / 'local'
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='host_', dir=parent))
    print('Evidence:', out, flush=True)
    log = out / 'host.log'
    def record(s):
        with log.open('a', encoding='utf-8') as f:
            f.write(s + '\n')
        print(s, flush=True)
    def run(args):
        record('COMMAND ' + json.dumps([str(a) for a in args]))
        p = subprocess.run([str(a) for a in args], cwd=out, capture_output=True, text=True, encoding='utf-8', errors='replace')
        record('STDOUT\n' + p.stdout + '\nSTDERR\n' + p.stderr + '\nEXIT ' + str(p.returncode))
        if p.returncode:
            raise RuntimeError('STOP: command exit ' + str(p.returncode))
    try:
        sources = [ROOT/'src/fc_safety.cpp', ROOT/'test/test_fc.cpp', GP/'src/gp_protocol.cpp']
        files = sources + [ROOT/'include/fc_safety.h', GP/'include/gp_protocol.h', Path(__file__)]
        for name, expected in PINS.items():
            actual = blob((GP/name).read_bytes())
            if actual != expected:
                raise RuntimeError('STOP: frozen codec blob mismatch ' + name)
        ids = {str(p.relative_to(ROOT.parent)): {'git_blob': blob(p.read_bytes()), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in files}
        (out/'source_identity.json').write_text(json.dumps(ids, indent=2)+'\n', encoding='utf-8')
        record('PINNED UPSTREAM 2/2 PASS\n' + json.dumps(ids, indent=2))
        gcc = shutil.which('g++') or (r'D:\msys64\ucrt64\bin\g++.exe' if os.name == 'nt' else 'g++')
        gcov = shutil.which('gcov') or str(Path(gcc).with_name('gcov.exe' if os.name == 'nt' else 'gcov'))
        if os.name == 'nt' and Path(gcc).is_absolute():
            os.environ['PATH'] = str(Path(gcc).parent) + os.pathsep + os.environ.get('PATH','')
        run([gcc,'--version']); run([gcov,'--version'])
        flags = ['-std=c++11','-Wall','-Wextra','-Werror','-pedantic','-O0','-g','--coverage','-I'+str(ROOT/'include'),'-I'+str(GP/'include')]
        if sys.platform.startswith('linux'):
            flags += ['-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie']
        else:
            record('Sanitizers not enabled on this host; coverage and strict warnings retained.')
        objs = []
        for src in sources:
            obj = out/(src.stem+'.o'); objs.append(obj)
            run([gcc]+flags+['-c',src,'-o',obj])
        exe = out/('fc_tests.exe' if os.name=='nt' else 'fc_tests')
        run([gcc]+flags+objs+['-o',exe]); run([exe])
        for src,obj in zip(sources,objs):
            run([gcov,'-b','-c','--json-format','-o',obj,src])
        cov = {}
        for path in sorted(out.glob('*.gcov.json.gz')):
            with gzip.open(path,'rt',encoding='utf-8') as f:
                data=json.load(f)
            for item in data['files']:
                name = Path(item['file']).name
                if name not in {'fc_safety.cpp','fc_safety.h','test_fc.cpp','gp_protocol.cpp','gp_protocol.h'}:
                    continue
                lines=item['lines']; branches=[b for l in lines for b in l.get('branches',[])]
                cov[name]={'lines_executed':sum(l['count']>0 for l in lines),'lines_total':len(lines),'branch_edges_taken':sum(b['count']>0 for b in branches),'branch_edges_total':len(branches)}
        if 'fc_safety.cpp' not in cov:
            raise RuntimeError('STOP: no kernel coverage')
        record('COVERAGE\n'+json.dumps(cov,indent=2))
        (out/'coverage.json').write_text(json.dumps(cov,indent=2)+'\n',encoding='utf-8')
        record('C3 HOST BUILD / LOG / COVERAGE PASS; host logic only')
        return 0
    except Exception as exc:
        record(str(exc)); return 1


if __name__ == '__main__':
    sys.exit(main())
