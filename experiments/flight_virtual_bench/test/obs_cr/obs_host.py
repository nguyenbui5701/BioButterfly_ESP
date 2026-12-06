"""Proposed OBS1 host evidence checks. No serial, build or device APIs.
This is a held extension, not a replacement for exact formal trace verification.
"""
import hashlib
import json
from pathlib import Path

MASK = 0xffffffff
REASONS = ('closed', 'nonce', 'session', 'generation', 'duplicate', 'reverse', 'epoch', 'window', 'kind', 'kernel', 'suppressed')
PHASES = ('admit', 'calibrate', 'normal', 'stop_timeout', 'mock_fault', 'tx_live_reset', 'tx_rebind', 'rx_live_reset', 'rx_rebind', 'final')

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def delta(a, b):
    need(type(a) is int and type(b) is int and 0 <= a <= MASK and 0 <= b <= MASK, 'clock range')
    d = (a-b) & MASK
    need(d < 0x80000000, 'clock reversal')
    return d

def exact_bytes(raw, events, role):
    """Check contiguous RX serial byte offsets, host time, boot identity and hashes.
    Other roles are independently reconciled; no cross-device timestamp math.
    """
    pos = 0
    last = -1
    for e in events:
        need(e['role'] == role and e['offset'] == pos and type(e['n']) is int and e['n'] > 0, 'byte coverage')
        need(type(e['host_ns']) is int and e['host_ns'] >= last, 'host clock')
        last = e['host_ns']
        end = pos + e['n']
        need(end <= len(raw) and hashlib.sha256(raw[pos:end]).hexdigest() == e['sha256'], 'chunk identity')
        pos = end
    need(pos == len(raw) and pos > 0 and raw.endswith(b'\n'), 'missing bytes/tail')
    return True

class PhaseCursor:
    """Host-only continuous phase controller. A failed stage is terminal."""
    def __init__(self):
        self.index = 0
        self.stopped = False
    def complete(self, phase, ok):
        if self.stopped or self.index >= len(PHASES) or PHASES[self.index] != phase or ok is not True:
            self.stopped = True
            raise ValueError('STOP phase order')
        self.index += 1

class Authority:
    """Read-only monitor state from parsed RX observations; unknown is not actual zero."""
    def __init__(self):
        self.boot = None
        self.sid = 0
        self.row = None
        self.high = None
        self.clock = None
    def admit(self, boot, sid):
        need(type(boot) is str and boot and type(sid) is int and 0 <= sid <= MASK, 'admission')
        self.boot, self.sid, self.row, self.high, self.clock = boot, sid, None, None, None
    def feed(self, row, host_ms):
        try:
            need(row['boot'] == self.boot and row['session'] == self.sid and type(host_ms) is int and host_ms >= 0, 'identity')
            need(type(row['mode']) is int and 0 <= row['mode'] <= 5 and type(row['generation']) is int and 0 < row['generation'] < 2**64 and type(row['last_seq']) is int and 0 <= row['last_seq'] <= MASK, 'state range')
            need(type(row['age']) is int and 0 <= row['age'] <= MASK and (row['last_seq']==0)==(row['age']==MASK), 'age range')
            need(type(row['enable']) is int and row['enable'] in (0,1) and len(row['effective'])==2 and all(type(v) is int for v in row['effective']), 'output type')
            if row['mode'] == 3:
                need(self.sid and row['enable']==1 and row['healthy'] is True and row['calibrated'] is True and row['age']<450 and 0<row['effective'][0]<=1000 and abs(row['effective'][1])<=1000 and row['effective']==row['requested'], 'ACTIVE invariant')
            else:
                need(row['enable']==0 and tuple(row['effective'])==(0,0), 'safe invariant')
                if row['mode']==2: need(self.sid and row['age']<450 and row['healthy'] is True and row['calibrated'] is True, 'IDLE invariant')
            if self.high: need(row['generation']>=self.high[0] and row['last_seq']>=self.high[1], 'authority rollback')
            if self.clock:
                need(host_ms>=self.clock[1], 'host reversal')
                if delta(row['ms'],self.clock[0])==0:return False
            self.clock=(row['ms'],host_ms)
            self.high=(row['generation'],row['last_seq'])
            self.row=(dict(row),host_ms)
            return True
        except (ValueError, KeyError, TypeError):
            self.row=None
            raise
    def view(self, host_ms):
        if not self.row:return None
        s,t=self.row;dt=host_ms-t
        if not 0<=dt<450 or (s['mode'] in (2,3) and s['age']+dt>=450):return None
        return dict(s,age=min(MASK,s['age']+dt))

def diagnostics(before, after):
    """Counters must reconcile by boot and are never credited across a reset."""
    need(before['boot']==after['boot'], 'boot mismatch')
    need(delta(after['ms'],before['ms'])>0, 'diagnostic window')
    keys=('auth_valid','accepted','stop','auth_failed','diag_drop','tick_count','tick_over10')+REASONS
    d={}
    for k in keys:
        a,b=before[k],after[k]
        need(type(a) is int and type(b) is int and 0<=a<=b<2**64-1, 'counter '+k)
        d[k]=b-a
    need(d['auth_valid']==d['accepted']+d['stop']+sum(d[k] for k in REASONS), 'authenticated accounting')
    need(not d['diag_drop'] and d['tick_count']>=2 and not d['tick_over10'] and 0<=before['tick_max_us']<=after['tick_max_us']<=10000, 'diagnostic/tick failure')
    return d

def old_session_outcome(events, old_pair, new_boot, role, phase_begin_ns, phase_end_ns):
    """Private rejection records, not inferred from lack of acceptance.
    Exact old pair is an opaque private token from the prior admitted trace.
    No qualifying received frame => INCONCLUSIVE; no injection or retries.
    """
    n=0
    for e in events:
        if e['boot']!=new_boot or e['role']!=role or not phase_begin_ns<=e['host_ns']<=phase_end_ns:continue
        if e['pair']!=old_pair:continue
        need(e['authenticated'] is True and e['kind']==('CONTROL' if role=='RX' else 'STATE'), 'unqualified old-pair record')
        need(e['decision']=='reject' and e['reason'] in ('closed','nonce','session'), 'old-session acceptance or wrong reason')
        n+=1
    return {'status':'PASS' if n else 'INCONCLUSIVE','qualifying':n}

def live_reset(events, resetting):
    """No end/dump before reset, peer stays bound. Event list is ordered by host clock."""
    peer='RX' if resetting=='TX' else 'TX'
    need(all(a['host_ns']<=b['host_ns'] for a,b in zip(events,events[1:])), 'event order')
    reset=[i for i,e in enumerate(events) if e['type']=='reset']
    need(len(reset)==1 and events[reset[0]]['role']==resetting, 'reset count/role')
    i=reset[0];pre,post=events[:i],events[i+1:]
    need(not any(e['type'] in ('end','dump','close') for e in pre), 'ended before reset')
    need(all(e['role']!=peer for e in events if e['type'] in ('reset','close','reopen')), 'peer interrupted')
    for role in (resetting,peer):
        need(any(e['type']=='bound' and e['role']==role for e in pre), 'missing bound peer')
    need(any(e['type']=='bound' and e['role']==peer for e in post), 'peer not still bound')
    need(any(e['type']=='boot' and e['role']==resetting for e in post), 'missing reboot identity')
    return True

def main():
    print(json.dumps({'status':'HELD','hardware_adapter':'NOT_RELEASED','phases':PHASES,'full_I3_acceptance':False}))
    return 2
if __name__=='__main__':
    raise SystemExit(main())
