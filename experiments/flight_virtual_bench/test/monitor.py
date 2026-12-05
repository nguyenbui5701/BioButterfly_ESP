"""Virtual bench monitor: offline parser; does not open a port or send input."""
import re
from dataclasses import dataclass, replace

MODES = ['BOOTING','DISARMED','ARMED_IDLE','ACTIVE','FAILSAFE_STOP','FAULT_LATCHED']
BUTTONS = ['B1','B2','B3','B4','LSW','RSW']
REASONS = ['boot','provisioned','invalidated','waiting','armed','control','stop','timeout','health','external','transport','queue','clock','cleared','recovered']
TTL=450

def uint(x,limit=0xffffffff,base=10):
    if not re.fullmatch(r'[0-9]+' if base==10 else r'[0-9A-Fa-f]+', x): raise ValueError('integer')
    n=int(x,base)
    if not 0<=n<=limit: raise ValueError('range')
    return n

def axes(x,n):
    if not re.fullmatch(r'-?[0-9]+(?:,-?[0-9]+){'+str(n-1)+r'}',x): raise ValueError('axes')
    a=tuple(map(int,x.split(',')))
    if any(abs(v)>1000 for v in a): raise ValueError('axis range')
    return a

def fields(line,expected):
    parts=line.strip().split(); out={}
    for token in parts[1:]:
        k,sep,v=token.partition('=')
        if not sep or k in out: raise ValueError('field')
        out[k]=v
    if set(out)!=set(expected.split()): raise ValueError('schema')
    return out

@dataclass(frozen=True)
class View:
    session:int; generation:int; last_seq:int; age:int; mode:int; reason:int; enable:int; flags:int; requested:tuple; effective:tuple

def parse_state(line):
    d=fields(line,'ms known session generation last_seq age mode reason enable flags requested effective')
    ms=uint(d['ms']); known=uint(d['known'],1)
    s=View(uint(d['session'],base=16),uint(d['generation'],(1<<64)-1),uint(d['last_seq']),uint(d['age']),uint(d['mode'],5),uint(d['reason'],14),uint(d['enable'],1),uint(d['flags'],7),axes(d['requested'],2),axes(d['effective'],2))
    if not s.flags&1 or s.requested[0]<0 or s.effective[0]<0: raise ValueError('health/range')
    if (s.last_seq==0)!=(s.age==0xffffffff): raise ValueError('age identity')
    if not known or not s.session:
        if s.enable or s.effective!=(0,0) or s.mode in (2,3) or s.flags&6: raise ValueError('unknown output')
        return ms,None
    if not s.generation: raise ValueError('generation')
    if s.mode==3:
        if not (s.enable and s.flags&6==6 and s.last_seq and s.age<TTL and s.effective[0]>0 and s.effective==s.requested): raise ValueError('ACTIVE invariant')
    elif s.enable or s.effective!=(0,0): raise ValueError('safe invariant')
    if s.mode==2 and (not s.last_seq or s.age>=TTL or s.flags&6!=6): raise ValueError('idle invariant')
    return ms,s

class Monitor:
    def __init__(self,session):
        if not 0<session<=0xffffffff: raise ValueError('expected session')
        self.session=session;self.views={};self.inputs={};self.clocks={};self.high={};self.errors=[]
    def admit_session(self,session):
        # Explicit trusted operator lifecycle only, never invoked by serial data.
        if not 0<session<=0xffffffff: raise ValueError("expected session")
        self.session=session;self.views.clear();self.inputs.clear();self.clocks.clear();self.high.clear()
    def feed(self,role,line,host_ms):
        tag=line.split(' ',1)[0]
        try:
            if role not in ('TX','RX') or not isinstance(host_ms,int): raise ValueError('source')
            if tag in ('FC_TX_STATE','FC_RX_STATE'):
                if tag!='FC_'+role+'_STATE': raise ValueError('source')
                ms,s=parse_state(line)
                if s is not None and s.session!=self.session: raise ValueError('session')
                p=self.high.get(role)
                if s is not None and p is not None:
                    if s.generation<p.generation or s.last_seq<p.last_seq: raise ValueError('reverse snapshot')
                if not self._time(tag,ms,host_ms): return False
                self.views[role]=(host_ms,s)
                if s is not None: self.high[role]=s
                return True
            if tag in ('FC_TX','FC_RX_INPUT'):
                if tag!=('FC_TX' if role=='TX' else 'FC_RX_INPUT'): raise ValueError('source')
                d=fields(line,'ms valid axes buttons '+('slot' if role=='TX' else 'last_seq'))
                ms=uint(d['ms']);valid=uint(d['valid'],1);a=axes(d['axes'],4);b=uint(d['buttons'],63,16)
                if not valid and (any(a) or b): raise ValueError('invalid input output')
                if not self._time(tag,ms,host_ms): return False
                self.inputs[role]=(host_ms,(a,b) if valid else None);return True
            return False # diagnostic markers handled separately by the held runbook
        except (ValueError,KeyError,IndexError):
            self.errors.append((role,tag));self.views.pop(role,None);self.inputs.pop(role,None);return False
    def _time(self,tag,ms,host):
        if tag in self.clocks:
            old,arr=self.clocks[tag]
            if (ms-old)&0xffffffff>=0x80000000 or host<arr: raise ValueError('clock')
            if ms==old: return False
        self.clocks[tag]=(ms,host)
        return True
    def view(self,role,now):
        t,s=self.views.get(role,(0,None));age=now-t
        if s is None or not 0<=age<TTL or (s.mode in (2,3) and s.age+age>=TTL): return None
        return replace(s,age=min(0xffffffff,s.age+age)) if s.last_seq else s
    def render(self,now):
        lines=['BENCH_ONLY | MOCK HEALTH | VIRTUAL OUTPUT ONLY']
        for role in ('TX','RX'):
            t,i=self.inputs.get(role,(0,None));i=i if 0<=now-t<TTL and (role!='RX' or self.view(role,now) is not None) else None
            if i is None: lines.append(role+' INPUT UNKNOWN')
            else:
                a,b=i;lines.append(role+' '+ ' '.join(f'{n}={v:+5d}' for n,v in zip(('LX','LY','RX','RY'),a))+' | '+' '.join(n+('=ON' if b&(1<<j) else '=OFF') for j,n in enumerate(BUTTONS)))
            s=self.view(role,now)
            if s is None: lines.append(role+' STATE UNKNOWN | effective=0,0 (display only)')
            else: lines.append(f'{role} {MODES[s.mode]} reason={REASONS[s.reason]} session={s.session:08X} gen={s.generation} seq={s.last_seq} age={s.age} mock_healthy={bool(s.flags&2)} cal={bool(s.flags&4)} requested={s.requested} effective={s.effective} virtual_enable={s.enable}')
        return '\n'.join(lines)
