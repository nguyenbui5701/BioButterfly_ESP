"""Held OBS3 admission qualification. Fake processes only, no target launcher.

The source closure is independent of the caller's manifest. A future source
revision must update this inventory deliberately; no real approval is accepted.
"""
import os
import json
from pathlib import Path
from run_obs3 import GATES, ROLES, PRIVATE, need, hexid, digest

E='experiments/flight_virtual_bench/'
G='experiments/gamepad_input/'
F='experiments/flight_command_safety/'
SHARED=tuple(E+p for p in (
    'platformio.ini','test/build_meta.py','test/obs_cr/obs3_production.py','test/obs_cr/obs3_admission.py','test/obs_cr/obs3_preflight.py','test/obs_cr/obs3_offline.py','test/obs_cr/obs3_mem1_predecessor.py',
    'include/fc_link.h','include/fc_session.h','include/obs_auth.h',
    'include/obs_emit.h','include/obs_ingress.h','include/obs_logger.h',
    'include/obs_service.h','include/obs_generation.h','include/obs_capture.h','include/obs_trace.h','src/fc_link.cpp','src/fc_crypto.cpp',
    'src/fc_session.cpp','src/target.cpp','src/frozen_gp.cpp','src/frozen_fc.cpp',
))+tuple(G+p for p in ('include/gp_protocol.h','src/gp_protocol.cpp'))+tuple(F+p for p in ('include/fc_safety.h','src/fc_safety.cpp'))
TX_ONLY=tuple(E+p for p in ('src/frozen_input.cpp','src/frozen_board.cpp'))+tuple(G+p for p in ('include/gp_board.h','include/gp_input.h','include/verified_map.h','src/gp_board.cpp','src/gp_input.cpp'))
ROLE_PATHS={'fcl_tx':tuple(sorted(SHARED+TX_ONLY)),'fcl_rx':tuple(sorted(SHARED))}
SOURCE_PATHS=tuple(sorted(set(SHARED+TX_ONLY)))
HOST_PATHS=tuple(sorted(E+'test/obs_cr/'+p for p in (
    'obs_archive.py','obs_runtime.py','obs_semantic.py','obs_witness.py',
    'obs_order.py','obs_reopen.py','test_obs_campaign.py','test_obs_r61.cpp',
    'test_obs_r6.cpp','run_obs3.py','obs3_admission.py','test_obs3_admission.py',
    'obs_bound_runner.py','test_obs_bound_runner.py','obs3_preflight.py','test_obs3_preflight.py','obs3_mem1_predecessor.py','test_obs_mem1_predecessor.py','test_obs_mem1.cpp','test_obs_mem1_linked.cpp','obs_trace_reference.h',
    'test_obs_runtime.py','test_obs_r1_runtime.py','test_obs_monitor_archive.py',
    'test_obs_witness.py','test_obs_order.py','test_obs3_guard.py',
    'qualify_obs_r1.py','obs_r1_native.inc','test_obs_logger.cpp',
    'obs_anchors.py','test_obs_capture.cpp','obs3_production.py','test_obs3_production.py',
    'obs_operator.py','test_obs_operator.py','test_obs_capture_emitted.py','OBS_B123_CAPTURE_LINKED.log',
    'test_obs_held_plan.py','test_obs_capture_load.cpp',
    'obs_transactions.py','obs_display.py','obs3_offline.py','test_obs_anchor_residual.py','test_obs_transaction_residual.py',
    'test_obs_admission_residual.py','test_obs_generation.cpp','test_obs_generation_emitted.py','OBS_RF01_GENERATION.log',
)))+(E+'test/i2/i3_verify.py',E+'test/test_session.cpp')
RX1_HOST_PATHS=tuple(E+'test/obs_cr/'+p for p in ('obs3_rx1_lineage.py','test_obs3_rx1.py','rx1_git_admission.py'))
HOST_PATHS+=RX1_HOST_PATHS


def pins(value, paths):
    return type(value) is dict and set(value)==set(paths) and all(hexid(v,40) for v in value.values())


def check(m, source, prior, receipt):
    need(type(m) is dict and set(m)=={'schema','head','tree','roles','source','host','gates','status'},'manifest schema')
    need(m['schema']=='OBS3_HELD_V2' and m['status']=='HELD_FAKE_ONLY','held fixture only')
    need(hexid(m['head'],40) and hexid(m['tree'],40),'source identity')
    need(m['roles']=={r:list(ROLE_PATHS[r]) for r in ROLES},'role closure')
    need(pins(m['source'],SOURCE_PATHS) and pins(m['host'],HOST_PATHS),'complete closure')
    need(source['head']==m['head'] and source['tree']==m['tree'] and source['clean'] is True,'source changed')
    need(source['source']==m['source'] and source['host']==m['host'],'observed blob mismatch')
    need(type(m['gates']) is dict and set(m['gates'])==set(GATES),'gate inventory')
    for g in m['gates'].values():
        need(type(g) is dict and set(g)=={'status','evidence_sha256'} and g['status']=='FAKE_PASS' and hexid(g['evidence_sha256'],64),'gate evidence')
    need(source['gate_evidence']=={k:v['evidence_sha256'] for k,v in m['gates'].items()},'observed evidence mismatch')
    need(set(source['private'])==set(PRIVATE) and source['private']==prior['private'] and all(hexid(x,64) for x in source['private'].values()),'private identity')
    need(prior['consumed'] is True and hexid(prior['receipt_sha256'],64),'prior receipt')
    need(receipt==dict(schema='OBS3_FAKE_RECEIPT_V2',status='NEW',authorization='FAKE_ONLY',head=m['head'],tree=m['tree'],admission_sha256=digest(m),prior_receipt_sha256=prior['receipt_sha256'],roles=list(ROLES)),'receipt mismatch')


class FakeBuild:
    def __init__(self, exits, collected):
        self.exits=list(exits);self.collected=list(collected);self.calls=[]
    def run(self, role):
        self.calls.append(('build',role));return self.exits.pop(0)
    def collect(self, role):
        self.calls.append(('collect',role));return self.collected.pop(0)


def exclusive(path, payload):
    with path.open('x',encoding='utf-8') as f:
        json.dump(payload,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())


def qualify(m, source, prior, receipt, root, fake):
    """Exclusive persistent fake namespace. No PIO, COM, device or real process."""
    need(type(fake) is FakeBuild and not fake.calls and len(fake.exits)==len(fake.collected)==2 and all(type(x) is int for x in fake.exits) and all(type(x) is bool for x in fake.collected),'fake process contract')
    check(m,source,prior,receipt)
    root=Path(root);need(root.is_dir() and not root.is_symlink(),'fake ledger root')
    namespace=root/'OBS3_FAKE_ONE_USE'
    # mkdir is the irreversible exclusive consume boundary. Existing partial
    # namespaces (including crashes before receipt) are never reused.
    namespace.mkdir(exist_ok=False)
    try:
        exclusive(namespace/'receipt.json',receipt)
        for role in ROLES:
            exclusive(namespace/(role+'.consumed'),dict(role=role,head=m['head']))
            rc=fake.run(role);exclusive(namespace/(role+'.exit'),dict(exit=rc))
            if rc!=0:
                exclusive(namespace/'STOP.json',dict(role=role,reason='build'));return False
            ok=fake.collect(role);exclusive(namespace/(role+'.collection'),dict(ok=ok))
            if not ok:
                exclusive(namespace/'STOP.json',dict(role=role,reason='collection'));return False
        exclusive(namespace/'FAKE_PASS.json',dict(status='CONSUMED_FAKE_PASS',head=m['head']))
        return True
    except BaseException:
        # Existing consume/role markers remain even if terminal recording fails.
        if not (namespace/'STOP.json').exists() and not (namespace/'FAKE_PASS.json').exists():
            exclusive(namespace/'STOP.json',dict(reason='exception'))
        raise


if __name__=='__main__':
    print('OBS3_BUILD_HELD: fake admission only; no Owner authorization or launcher')
    raise SystemExit(2)
