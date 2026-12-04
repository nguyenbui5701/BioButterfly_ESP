"""Fake-only port/epoch/time envelope around the existing raw journal verifier.
Host budgets are offline qualification policy, not new firmware safety thresholds.
No serial, OS device, real reset, or process API is used.
"""
import json
from pathlib import Path
from obs_runtime import FakeRunner, FakeTransport, ROLES, STAGES, RESETS, ACK, need, sha
from obs_reopen import reopen, MAX_JOURNAL_BYTES

NS=1_000_000_000
PHASE_SECONDS=dict(zip(STAGES,(15,60,60,60,60,60,60,60,60,30)))
COMMAND_SECONDS={k:(30 if k=='dump' else 10 if k in ('cal finish','status') else 5) for k in ACK}
BOOT_SECONDS=10


def audit(events, lines, observed, expected, complete=False, now=None):
    need(type(expected) is dict and set(expected)==set(ROLES) and all(type(v) is str and v for v in expected.values()) and len(set(expected.values()))==2,'port identity inventory')
    need(type(observed) is list and len(observed)==len(events),'port observation coverage')
    epoch=dict.fromkeys(ROLES,0);opened=dict.fromkeys(ROLES,False);pending={};reset=None;phase=None;start=0;acks={};by_event={}
    for line in lines:by_event.setdefault(line['journal_index'],[]).append(line)
    def clock(t):
        need(phase is None or t-start<=PHASE_SECONDS[phase]*NS,'phase timeout')
        need(all(t-v<=BOOT_SECONDS*NS for v in pending.values()),'boot timeout')
        need(all(t-v[1]<=COMMAND_SECONDS[v[0]]*NS for v in acks.values()),'command timeout')
    for e,o in zip(events,observed):
        t=e['host_ns'];r=e['role'];k=e['kind'];clock(t)
        if k=='phase':
            need(o is None and not pending and not acks,'phase port lifecycle');phase=e['phase'];start=t;continue
        need(type(o) is dict and set(o)=={'port','epoch'} and o['port']==expected[r] and type(o['epoch']) is int,'observed port identity')
        if k=='open':
            need(not opened[r] and o['epoch']==epoch[r]+1 and (epoch[r]==0 or reset==r),'connection epoch open')
            epoch[r]+=1;opened[r]=True;pending.setdefault(r,t)
        else:
            need(opened[r] and o['epoch']==epoch[r],'connection epoch mismatch')
            if k=='reset':
                need(reset is None and RESETS.get(phase)==r,'reset connection identity');reset=r;pending[r]=t
            elif k=='close':opened[r]=False
        for line in by_event.get(e['index'],[]):
            tag=line['tag'];role=line['role'];need(role==r,'line/port role')
            if tag=='FC_OBS_BOOT':
                need(r in pending,'unsolicited connection boot');pending.pop(r)
                if reset==r:reset=None
            if tag=='COMMAND':
                need(r not in acks and r not in pending,'command during boot/pending');acks[r]=(line['data']['command'],t)
            elif r in acks and tag==ACK[acks[r][0]]:acks.pop(r)
    if now is not None:
        need(not events or now>=events[-1]['host_ns'],'poll clock reversal');clock(now)
    if complete:need(not pending and not acks and not any(opened.values()) and reset is None,'transport incomplete')
    return {'epochs':epoch,'hardware_acceptance':False}


class BoundRunner(FakeRunner):
    def __init__(self, transport, builds, expected_ports, observations):
        super().__init__(transport,builds,strict=True);self.expected_ports=dict(expected_ports);self.observations=list(observations);self.bound=[];self.last_poll=-1
    def _event(self,role,kind,host_ns,**kw):
        try:
            need(host_ns>=self.last_poll,'event clock reversal after poll');need(self.observations,'missing port observation');super()._event(role,kind,host_ns,**kw);self.bound.append(self.observations.pop(0))
        except (ValueError,KeyError,TypeError):self.stopped=True;raise
    def _check(self,complete=False):
        try:
            result=super()._check(complete);result['transport']=audit(self.events,result['lines'],self.bound,self.expected_ports,complete);return result
        except (ValueError,KeyError,TypeError):self.stopped=True;raise
    def poll(self,host_ns):
        try:
            need(not self.stopped,'terminal runner');need(host_ns>=self.last_poll,'poll clock reversal');result=self._check();audit(self.events,result['lines'],self.bound,self.expected_ports,now=host_ns);self.last_poll=host_ns
        except (ValueError,KeyError,TypeError):self.stopped=True;raise
    def finish(self):
        try:
            need(not self.observations,'unconsumed port observations');return super().finish()
        except (ValueError,KeyError,TypeError):self.stopped=True;raise
    def save_bound_archive(self,folder):
        root=Path(folder);root.mkdir(parents=True,exist_ok=False);self.save_private_archive(root/'raw')
        journal=(root/'raw'/'journal.json').read_bytes()
        (root/'transport.json').write_text(json.dumps(dict(schema='OBS_FAKE_PORT_V1',journal_sha256=sha(journal),observations=self.bound),indent=2),encoding='utf-8')


def reopen_bound(folder,builds,expected_ports):
    root=Path(folder);need(root.is_dir() and not root.is_symlink() and set(x.name for x in root.iterdir())=={'raw','transport.json'},'bound archive inventory')
    def read(p):
        need(p.is_file() and not p.is_symlink() and p.stat().st_size<=MAX_JOURNAL_BYTES,'bound archive size')
        with p.open('rb') as f:raw=f.read(MAX_JOURNAL_BYTES+1)
        need(len(raw)<=MAX_JOURNAL_BYTES,'bound archive size');return raw
    def unique(pairs):
        d={}
        for k,v in pairs:need(k not in d,'duplicate transport JSON key');d[k]=v
        return d
    journal=read(root/'raw'/'journal.json');m=json.loads(read(root/'transport.json'),object_pairs_hook=unique)
    need(type(m) is dict and set(m)=={'schema','journal_sha256','observations'} and m['schema']=='OBS_FAKE_PORT_V1' and m['journal_sha256']==sha(journal),'transport journal identity')
    result=reopen(root/'raw',builds);need(read(root/'raw'/'journal.json')==journal,'journal changed during read')
    result['transport']=audit(json.loads(journal)['events'],result['lines'],m['observations'],expected_ports,True);return result
