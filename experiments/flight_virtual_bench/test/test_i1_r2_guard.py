"""Focused admission/preflight unit fixture; no private keys or target tool calls."""
import json,tempfile,subprocess
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import i1_r2_guard as g
import run_i1_r2 as r

def stop(fn):
    try:fn()
    except (RuntimeError,FileNotFoundError,FileExistsError):return
    raise AssertionError('unexpected admission')
with tempfile.TemporaryDirectory() as d:
    root=Path(d);g.ROOT=root;g.LOCAL=root/'local';g.LOCAL.mkdir();ledger=root/'ledger';ledger.mkdir()
    head='a'*40;manifest='b'*64
    g.check_admission=lambda:(head,manifest);g.ledger_dir=lambda:ledger
    stop(lambda:g.admit_role('fcl_tx'))
    # Dummy text only, never compiled or provisioned.
    private={n:root/n for n in r.PRIVATE}
    for p in private.values():p.parent.mkdir(exist_ok=True);p.write_text('not a key or config')
    sdk={}
    for role,chip,tool,prefix,_ in r.ROLES:
        f=root/'framework/tools/sdk'/chip;header=f/'include/mbedtls/mbedtls/include/mbedtls/constant_time.h';header.parent.mkdir(parents=True);header.write_text('int mbedtls_ct_memcmp(const void *a, const void *b, size_t n);')
        lib=f/'lib/libmbedcrypto.a';lib.parent.mkdir();lib.write_text('fixture only');nm=root/'packages'/tool/'bin'/(prefix+'-nm');nm.parent.mkdir(parents=True);nm.write_text('fixture only')
    with patch.object(r.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='         U mbedtls_ct_memcmp\n')):stop(lambda:r.preflight(root/'framework',root/'packages'))
    with patch.object(r.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='00000000 T mbedtls_ct_memcmp\n')):sdk=r.preflight(root/'framework',root/'packages')
    assert set(sdk)=={'tx','rx'}
    rec={'head':head,'admission_sha256':manifest,'owner_approval':'HELD','status':'BUILD_IN_PROGRESS','next_role':'fcl_tx','private_hashes':{n:g.sha(p) for n,p in private.items()},'tx_collection_pass':False,'sdk_symbol_preflight':sdk}
    def save(): (g.LOCAL/'receipt.json').write_text(json.dumps(rec))
    save();(ledger/'I1_R2_ONE_USE.json').write_text(json.dumps({'head':head,'owner_approval':g.approval(head),'scope':'I1_R2 offline build only'}))
    stop(lambda:g.admit_role('fcl_tx'));rec['owner_approval']=g.approval(head);save()
    stop(lambda:g.admit_role('fcl_rx'));assert g.admit_role('fcl_tx')==head;stop(lambda:g.admit_role('fcl_tx'))
    rec['next_role']='fcl_rx';save();stop(lambda:g.admit_role('fcl_rx'));rec['tx_collection_pass']=True;save()
    p=private[r.PRIVATE[1]];p.write_text('changed');stop(lambda:g.admit_role('fcl_rx'));p.write_text('not a key or config')
    p=Path(sdk['rx']['archive']);p.write_text('changed');stop(lambda:g.admit_role('fcl_rx'));p.write_text('fixture only')
    assert g.admit_role('fcl_rx')==head;stop(lambda:g.admit_role('fcl_rx'))
print('R2 GUARD PASS: missing receipt/Owner GO, defined-vs-undefined symbol, wrong role, TX collection, private/SDK identity, one-use role markers; mocked SDK, no target build')
