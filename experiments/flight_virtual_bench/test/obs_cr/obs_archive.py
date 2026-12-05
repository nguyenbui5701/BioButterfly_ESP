"""Offline OBS1 archive foundation; no serial, target or subprocess access.
Host journal schema proposal only. Never grants I3 or hardware acceptance.
"""
import hashlib
import json
import re
import unittest
from pathlib import Path

ROLES = ('TX', 'RX')
MAX_STREAM = 2_000_000
MAX_LINE = 320
MAX_EVENTS = 100_000
HEX40 = re.compile(r'[0-9a-f]{40}')
COMMANDS = {'TX': {'cal center', 'cal finish', 'begin', 'status', 'capture', 'end', 'dump', 'pause', 'resume'},
            'RX': {'bench start', 'status', 'capture', 'end', 'dump', 'mock fault', 'mock restore', 'mock clear'}}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def integer(x, lo=0):
    return type(x) is int and x >= lo

def banner(role, build):
    need(role in ROLES and isinstance(build, str) and HEX40.fullmatch(build), 'role/build')
    return f'ROLE={role} FC_LINK_V1 ready=1 build={build} sdk=v4.4.7-dirty channel_ok=1 encrypted=1 key_ready=1 BENCH_ONLY=1'

def index_archive(streams, journal, builds):
    """Derive complete lines from actual byte slices, not asserted parsed rows.
    Journal is one host monotonic ordered ledger, stream keys are role/direction.
    A reset may discard a partial line only with explicit loss => HOLD.
    """
    keys = {(r, d) for r in ROLES for d in ('in', 'out')}
    need(set(streams) == keys and set(builds) == set(ROLES), 'stream/role set')
    need(all(type(v) is bytes and len(v) <= MAX_STREAM for v in streams.values()), 'stream limit')
    need(type(journal) is list and 0 < len(journal) <= MAX_EVENTS, 'journal limit')
    for r in ROLES:
        banner(r, builds[r])
    pos = dict.fromkeys(keys, 0)
    buffers = {k: b'' for k in keys}
    starts = dict.fromkeys(keys, 0)
    epoch = dict.fromkeys(ROLES, 0)
    opened = dict.fromkeys(ROLES, False)
    reset = dict.fromkeys(ROLES, 0)
    pending = dict.fromkeys(ROLES, False)
    banners = set()
    lines, losses = [], []
    last = -1
    for i, e in enumerate(journal):
        need(type(e) is dict and e.get('index') == i and integer(e.get('index')), 'journal index')
        t, r, kind = e.get('host_ns'), e.get('role'), e.get('kind')
        need(integer(t) and t >= last and r in ROLES, 'journal clock/role')
        last = t
        if kind in ('open', 'close', 'reset'):
            need(set(e) == {'index', 'host_ns', 'role', 'kind'}, 'lifecycle schema')
            if kind == 'open':
                need(not opened[r] and (epoch[r] == 0 or pending[r]), 'unexpected reopen')
                opened[r] = True
                if epoch[r] == 0:
                    epoch[r] = 1
            elif kind == 'close':
                need(opened[r] and pending[r], 'unexpected close')
                opened[r] = False
            else:
                peer = 'RX' if r == 'TX' else 'TX'
                need(opened[r] and opened[peer] and not any(pending.values()) and reset[r] == 0, 'reset lifecycle')
                need((r, epoch[r]) in banners and (peer, epoch[peer]) in banners, 'reset before identity')
                reset[r] += 1
                epoch[r] += 1
                pending[r] = True
                for d in ('in', 'out'):
                    k = r, d
                    if buffers[k]:
                        losses.append((r, d, len(buffers[k])))
                        buffers[k] = b''
                        starts[k] = pos[k]
            continue
        need(kind == 'bytes' and set(e) == {'index','host_ns','role','kind','direction','offset','n','sha256'}, 'byte schema')
        k = r, e['direction']
        need(k in keys and opened[r] and integer(e['offset']) and e['offset'] == pos[k] and integer(e['n'],1), 'byte offset/lifecycle')
        end = pos[k] + e['n']
        raw = streams[k][pos[k]:end]
        need(len(raw) == e['n'] and sha(raw) == e['sha256'], 'byte identity')
        pos[k] = end
        buffers[k] += raw
        while b'\n' in buffers[k]:
            line, buffers[k] = buffers[k].split(b'\n',1)
            width = len(line)+1
            start = starts[k]
            starts[k] += width
            line = line.removesuffix(b'\r')
            need(0 < len(line) <= MAX_LINE and all(32 <= b <= 126 for b in line), 'line encoding/limit')
            value = line.decode('ascii')
            if k[1] == 'out':
                need(not pending[r] and (r, epoch[r]) in banners and value in COMMANDS[r], 'command admission')
            elif value.startswith('ROLE='):
                need(value == banner(r, builds[r]) and (r,epoch[r]) not in banners, 'banner mismatch/duplicate')
                banners.add((r,epoch[r]))
                pending[r] = False
            lines.append(dict(role=r,direction=k[1],epoch=epoch[r],start=start,end=start+width,host_ns=t,journal_index=i,line=value))
        need(len(buffers[k]) <= MAX_LINE+1, 'partial line limit')
    need(all(pos[k] == len(streams[k]) and not buffers[k] for k in keys), 'uncovered bytes/tail')
    need(all((r,epoch[r]) in banners and not pending[r] for r in ROLES), 'missing role identity')
    return dict(status='HOLD', hardware_acceptance=False, lines=lines, reset_counts=reset, partial_losses=losses)

class Tests(unittest.TestCase):
    def fixture(self):
        builds = {'TX':'a'*40,'RX':'b'*40}
        streams = {(r,d):b'' for r in ROLES for d in ('in','out')}
        j=[]
        def event(r,kind,**extra):
            j.append(dict(index=len(j),host_ns=len(j),role=r,kind=kind,**extra))
        def chunk(r,d,b):
            k=r,d
            event(r,'bytes',direction=d,offset=len(streams[k]),n=len(b),sha256=sha(b))
            streams[k]+=b
        for r in ROLES:
            event(r,'open')
            b=(banner(r,builds[r])+'\r\n').encode()
            chunk(r,'in',b[:17]);chunk(r,'in',b[17:])
        chunk('RX','out',b'status\n')
        event('RX','reset');event('RX','close');event('RX','open')
        chunk('RX','in',(banner('RX',builds['RX'])+'\n').encode())
        return streams,j,builds,event,chunk
    def test_exact(self):
        s,j,b,_,_=self.fixture();v=index_archive(s,j,b)
        self.assertEqual(v['status'],'HOLD');self.assertFalse(v['hardware_acceptance'])
        self.assertEqual(v['reset_counts'],{'TX':0,'RX':1});self.assertEqual(len(v['lines']),4)
        self.assertEqual(v['lines'][-1]['epoch'],2)
    def test_mutation(self):
        s,j,b,_,_=self.fixture();s['TX','in']=s['TX','in'].replace(b'ROLE',b'FAKE',1)
        with self.assertRaises(ValueError):index_archive(s,j,b)
    def test_uncovered(self):
        s,j,b,_,_=self.fixture();s['RX','in']+=b'x'
        with self.assertRaises(ValueError):index_archive(s,j,b)
    def test_peer_close(self):
        s,j,b,e,_=self.fixture();e('TX','close')
        with self.assertRaises(ValueError):index_archive(s,j,b)
    def test_repeat_reset(self):
        s,j,b,e,_=self.fixture();e('RX','reset')
        with self.assertRaises(ValueError):index_archive(s,j,b)
    def test_command(self):
        s,j,b,_,c=self.fixture();c('RX','out',b'arm\n')
        with self.assertRaises(ValueError):index_archive(s,j,b)
    def test_clock(self):
        s,j,b,_,_=self.fixture();j[-1]['host_ns']=0
        with self.assertRaises(ValueError):index_archive(s,j,b)
    def test_wrong_build(self):
        s,j,b,_,_=self.fixture();b['RX']='c'*40
        with self.assertRaises(ValueError):index_archive(s,j,b)

if __name__ == '__main__':
    unittest.main(verbosity=2)
