#!/usr/bin/env python3
"""Offline exact trace reconciliation and monitor replay. Hardware launcher HELD."""
import argparse
import re
from pathlib import Path
from monitor import Monitor, fields, uint


def traces(path,role):
    rows=[];beg=None;ended=False
    for line in path.read_text(encoding='ascii').splitlines():
        if line.startswith('FC_TRACE_BEGIN '):
            if beg is not None: raise ValueError('multiple dumps')
            d=fields(line,'role count overflow')
            if d['role']!=role or uint(d['overflow'])!=0: raise ValueError('begin/overflow')
            beg=uint(d['count'],512)
        elif line.startswith('FC_TRACE '):
            if beg is None or ended: raise ValueError('trace framing')
            d=fields(line,'role slot count ms outcome prefix')
            if d['role']!=role: raise ValueError('role')
            slot=uint(d['slot'],(1<<64)-1);n=uint(d['count']);ms=uint(d['ms']);out=d['outcome'];pre=d['prefix']
            if not slot or not n or out not in ('S','R','B','K','P','I','E'): raise ValueError('record')
            if out in ('S','R','B'):
                if n!=1 or not re.fullmatch('[0-9a-f]{160}',pre): raise ValueError('prefix')
                w=bytes.fromhex(pre)
                if w[:4]!=b'\x7e\xb3\x01\x05' or w[48:52]!=b'\x7e\xb2\x01\x01' or w[76:]!=b'\0'*4 or not any(w[4:20]) or not any(w[20:36]) or not int.from_bytes(w[36:44],'little'): raise ValueError('frame')
                sid=int.from_bytes(w[52:56],'little');seq=int.from_bytes(w[44:48],'little');inner=int.from_bytes(w[56:60],'little');axes=[int.from_bytes(w[k:k+2],'little',signed=True) for k in range(64,72,2)];bits=int.from_bytes(w[72:74],'little')
                if not sid or not seq or seq!=inner or w[60:64]!=b'\x04\x06\x03\x00' or any(abs(a)>1000 for a in axes) or bits>63 or w[74:76]!=b'\0\0': raise ValueError('inner')
                ident=(w[4:36],w[36:44],sid,seq)
                if role=='RX' and (slot!=seq or (out=='B')!=bool(bits&8)): raise ValueError('RX outcome')
            else:
                if pre or role!='TX': raise ValueError('nonpacket')
                ident=None;w=None
            rows.append((slot,n,ms,out,ident,w))
        elif line.startswith('FC_TRACE_END '):
            d=fields(line,'role count overflow')
            if ended or beg is None or d['role']!=role or uint(d['overflow']) or uint(d['count'],512)!=beg or len(rows)!=beg: raise ValueError('end')
            ended=True
    if not ended: raise ValueError('missing dump')
    return rows


def normal(tx,rx,first,last):
    if last-first+1<200: raise ValueError('normal window too short')
    scheduled=last-first+1;match=0;positions=set();sent={};accepted={}
    for slot,n,ms,out,ident,w in tx:
        for p in range(max(slot,first),min(slot+n,last+1)):
            if p in positions: raise ValueError('duplicate slot')
            positions.add(p)
        if first<=slot<=last and out=='S':
            if ident in sent: raise ValueError('duplicate sent')
            if int.from_bytes(w[72:74],'little')&8: raise ValueError('STOP in normal window')
            sent[ident]=w
    if len(positions)!=scheduled: raise ValueError('missing explicit scheduled slots')
    for slot,n,ms,out,ident,w in rx:
        if out=='R':
            if ident in accepted: raise ValueError('duplicate accepted')
            accepted[ident]=w
    for ident,w in sent.items():
        if ident in accepted:
            if accepted[ident]!=w: raise ValueError('payload mismatch')
            match+=1
    # RX records outside the selected normal window may belong to adjacent phases.
    if match*100<95*scheduled: raise ValueError('normal ratio')
    return {'scheduled':scheduled,'exact_accepted':match,'ratio':match/scheduled,'scope':'offline selected window only; no physical acceptance'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--offline',action='store_true');p.add_argument('--tx',type=Path);p.add_argument('--rx',type=Path);p.add_argument('--first',type=int);p.add_argument('--last',type=int);args=p.parse_args()
    if not args.offline: p.exit(2,'HELD: no COM, reset or flash authorization; I2 and Owner GO required\n')
    if None in (args.tx,args.rx,args.first,args.last): p.error('offline files and explicit normal slot bounds required')
    print(normal(traces(args.tx,'TX'),traces(args.rx,'RX'),args.first,args.last))
if __name__=='__main__':main()
