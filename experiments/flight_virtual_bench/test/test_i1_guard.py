"""Offline guard regression; no actual private key, toolchain or target build."""
import json, subprocess, tempfile
from pathlib import Path
import i1_guard as g

def expect_stop(fn):
    try: fn()
    except (RuntimeError, FileNotFoundError, FileExistsError): return
    raise AssertionError('guard unexpectedly admitted')
with tempfile.TemporaryDirectory(prefix='fcl_guard_fixture_') as d:
    r=Path(d);g.ROOT=r/'experiments/flight_virtual_bench';g.REPO=r;g.LOCAL=g.ROOT/'evidence/local/I1_R1'
    def put(p,s):
        p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
    def git(*a): return subprocess.check_output(['git','-C',d,*a],text=True).strip()
    git('init','-q');git('config','user.name','Offline fixture');git('config','user.email','fixture@example.invalid')
    put(g.ROOT/'.gitignore','include/local_config.h\ninclude/fc_app_key.h\nevidence/local/\n')
    put(g.ROOT/'source.txt','tested source\n')
    m={'status':'I0_R1_HOST_PASS_I1_LOCAL_BUILD_CONDITIONAL','sha256':{'source.txt':g.sha(g.ROOT/'source.txt')},'frozen_git_blobs':{}}
    put(g.ROOT/'evidence/r1/admission.json',json.dumps(m));git('add','.');git('commit','-qm','fixture')
    head,h=g.check_admission();expect_stop(lambda:g.admit_role('fcl_tx'))
    # Dummy text is never compiled and is not a usable key/config.
    put(g.ROOT/'include/local_config.h','NOT CONFIG');put(g.ROOT/'include/fc_app_key.h','NOT KEY')
    receipt={'head':head,'admission_sha256':h,'status':'BUILD_IN_PROGRESS','next_role':'fcl_tx','private_hashes':{p:g.sha(g.ROOT/p) for p in ('include/local_config.h','include/fc_app_key.h')}}
    put(g.LOCAL/'receipt.json',json.dumps(receipt));expect_stop(lambda:g.admit_role('fcl_rx'))
    assert g.admit_role('fcl_tx')==head;expect_stop(lambda:g.admit_role('fcl_tx'))
    receipt['next_role']='fcl_rx';put(g.LOCAL/'receipt.json',json.dumps(receipt))
    put(g.ROOT/'include/fc_app_key.h','changed dummy');expect_stop(lambda:g.admit_role('fcl_rx'))
    put(g.ROOT/'include/fc_app_key.h','NOT KEY');put(g.ROOT/'source.txt','dirty');expect_stop(g.check_admission)
    put(g.ROOT/'source.txt','tested source\n');assert g.admit_role('fcl_rx')==head
    expect_stop(lambda:g.admit_role('fcl_rx'))
print('I1 GUARD fixture PASS: no receipt, wrong role, one-use each, changed private bytes, dirty source; no target build')
