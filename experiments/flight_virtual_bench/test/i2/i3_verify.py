#!/usr/bin/env python3
"""Offline I3 evidence verifier. A frozen firmware observability HOLD cannot be promoted."""
import argparse, hashlib, json, re, sys
from pathlib import Path
HEAD='291211fc53dced0ddf6be13ce5130a0954c5f4d3'
MASK=0xffffffff
MODES=('BOOTING','DISARMED','ARMED_IDLE','ACTIVE','FAILSAFE_STOP','FAULT_LATCHED')
PHASES=('normal','stop_timeout','mock_fault','tx_reboot_before','tx_reboot_after','rx_reboot_before','rx_reboot_after')
def need(ok,msg):
    if not ok:raise ValueError(msg)
def delta(a,b):
    d=(a-b)&MASK;need(d<0x80000000,'clock reversal');return d
def num(s,cap=MASK,base=10):
    need(bool(re.fullmatch(r'[0-9]+' if base==10 else r'[0-9A-Fa-f]+',s)),'number');v=int(s,base);need(v<=cap,'range');return v
def fields(line,tag,keys):
    a=line.split(' ');need(a[0]==tag and len(a)==len(keys.split())+1,'field count '+tag);d={}
    for item,k in zip(a[1:],keys.split()):
        need(item.startswith(k+'='),'field order '+tag);d[k]=item[len(k)+1:]
    return d
def axes(s,n):
    a=s.split(',');need(len(a)==n and all(re.fullmatch(r'-?[0-9]+',v) for v in a),'axes');a=tuple(map(int,a));need(all(-1000<=v<=1000 for v in a),'axis range');return a
def packet(pre):
    need(re.fullmatch('[0-9a-f]{160}',pre),'prefix');w=bytes.fromhex(pre)
    need(w[:4]==b'\x7e\xb3\x01\x05' and any(w[4:20]) and any(w[20:36]) and w[48:52]==b'\x7e\xb2\x01\x01' and w[60:64]==b'\x04\x06\x03\x00' and w[74:]==b'\0'*6,'wire shape')
    get=lambda a,b:int.from_bytes(w[a:b],'little');gen=get(36,44);seq=get(44,48);sid=get(52,56);bits=get(72,74);a=tuple(int.from_bytes(w[i:i+2],'little',signed=True) for i in range(64,72,2))
    need(gen and seq and sid and seq==get(56,60) and bits<=63 and all(abs(x)<=1000 for x in a),'wire value')
    return {'pair':w[4:36].hex(),'gen':gen,'seq':seq,'sid':sid,'bits':bits,'axes':a,'prefix':pre}
def state(line,role):
    d=fields(line,'FC_'+role+'_STATE','ms known session generation last_seq age mode reason enable flags requested effective');s={k:num(d[k],(1<<64)-1 if k=='generation' else MASK) for k in ('ms','known','generation','last_seq','age','mode','reason','enable','flags')};s['session']=num(d['session'],base=16);s['requested']=axes(d['requested'],2);s['effective']=axes(d['effective'],2)
    need(s['known']<=1 and s['enable']<=1 and s['mode']<=5 and s['reason']<=14 and s['flags']<=7 and s['flags']&1 and s['requested'][0]>=0 and s['effective'][0]>=0,'state range')
    need((s['last_seq']==0)==(s['age']==MASK),'state age identity')
    if not s['known'] or not s['session']:
        need(not s['enable'] and s['effective']==(0,0) and s['mode'] not in (2,3) and not s['flags']&6,'unknown unsafe');return s
    need(s['generation']>0,'generation')
    if s['mode']==3:need(s['enable']==1 and s['flags']&6==6 and s['age']<450 and s['last_seq'] and s['effective']==s['requested'] and s['effective'][0]>0,'active invariant')
    else:need(not s['enable'] and s['effective']==(0,0),'safe invariant')
    if s['mode']==2:need(s['age']<450 and s['last_seq'] and s['flags']&6==6,'armed idle invariant')
    return s
def inputrow(line,role):
    d=fields(line,'FC_TX' if role=='TX' else 'FC_RX_INPUT','ms valid axes buttons '+('slot' if role=='TX' else 'last_seq'));a=axes(d['axes'],4);b=num(d['buttons'],63,16);v=num(d['valid'],1);need(v or (not any(a) and not b),'invalid input');return num(d['ms']),v,a,b
class Monitor:
    """RX alone authoritative. Duplicate timestamps never renew host freshness."""
    def __init__(self,sid):need(0<sid<=MASK,'session');self.sid=sid;self.values={};self.clock={};self.high={};self.errors=0
    def feed(self,role,line,host):
        tag=line.split(' ')[0];key=(role,tag)
        try:
            need(role in ('TX','RX') and type(host) is int and host>=0,'source/time')
            if tag=='FC_'+role+'_STATE':v=state(line,role);ms=v['ms'];need(not v['known'] or v['session']==self.sid,'session');p=self.high.get(role);need(not v['known'] or not p or (v['generation']>=p['generation'] and v['last_seq']>=p['last_seq']),'reverse authority')
            elif tag==('FC_TX' if role=='TX' else 'FC_RX_INPUT'):ms,valid,a,b=inputrow(line,role);v=(a,b) if valid else None
            else:raise ValueError('unexpected monitor tag')
            if key in self.clock:
                old,t=self.clock[key];need(host>=t,'host reverse');d=delta(ms,old)
                if not d:return False
            self.clock[key]=(ms,host);self.values[key]=(host,v)
            if isinstance(v,dict) and v['known']:self.high[role]=v
            return True
        except ValueError:
            self.errors+=1
            for k in list(self.values):
                if k[0]==role:self.values.pop(k)
            return False
    def view(self,role,host):
        t,s=self.values.get((role,'FC_'+role+'_STATE'),(0,None));elapsed=host-t
        if not s or not s['known'] or not 0<=elapsed<450 or (s['mode'] in (2,3) and s['age']+elapsed>=450):return None
        return {**s,'age':min(MASK,s['age']+elapsed) if s['last_seq'] else MASK}
    def render(self,host):
        s=self.view('RX',host);lines=['BENCH_ONLY | MOCK HEALTH | VIRTUAL OUTPUT ONLY','RX authority: '+('UNKNOWN (display zero only)' if s is None else f"{MODES[s['mode']]} session={s['session']:08X} gen={s['generation']} age={s['age']} reason={s['reason']} enable={s['enable']} requested={s['requested']} effective={s['effective']} mock={bool(s['flags']&2)} cal={bool(s['flags']&4)}")]
        for role,tag in [('TX','FC_TX'),('RX','FC_RX_INPUT')]:
            t,v=self.values.get((role,tag),(0,None));v=v if 0<=host-t<450 and (role=='TX' or s is not None) else None
            lines.append(role+' INPUT UNKNOWN' if v is None else role+' '+ ' '.join(f'{k}={x:+5}' for k,x in zip(('LX','LY','RX','RY'),v[0]))+' | '+' '.join(k+('=ON' if v[1]>>i&1 else '=OFF') for i,k in enumerate(('B1','B2','B3','B4','LSW','RSW'))))
        return '\n'.join(lines)
STATUS='role phase scheduled skipped sent mac_ok invalid pause max_loop trace_overflow fault pending'
def status(line,role):
    d=fields(line,'FC_STATUS',STATUS);need(d.pop('role')==role,'status role');s={k:num(v,(1<<64)-1) for k,v in d.items()};need(s['phase']<=3 and s['max_loop']<=10 and not s['trace_overflow'] and not s['fault'] and s['pending']<=1 and s['mac_ok']<=s['sent'],'status fault');return s
def capture(raw,role):
    need(raw.endswith(b'\n') and len(raw)<=2_000_000,'raw tail/size');lines=raw.decode('ascii').splitlines();rows=[];states=[];events={};statuses=[];begin=None;end=False;cap=None;closed=None;last_state=None;statepos=[]
    for i,line in enumerate(lines):
        tag=line.split(' ')[0]
        need(line and len(line)<=320 and all(32<=ord(c)<=126 for c in line),'raw line')
        if tag=='FC_STATUS':statuses.append((i,status(line,role)))
        elif tag=='FC_CAPTURE':
            d=fields(line,tag,'role ms');need(d['role']==role and cap is None and closed is None,'capture framing');cap=(i,num(d['ms']))
        elif tag=='FC_END':
            d=fields(line,tag,'role ms');need(d['role']==role and cap is not None and closed is None,'end framing');closed=(i,num(d['ms']));delta(closed[1],cap[1])
        elif tag=='FC_TRACE_BEGIN':
            d=fields(line,tag,'role count overflow');need(d['role']==role and closed is not None and begin is None and num(d['overflow'])==0,'dump begin');begin=num(d['count'],512)
        elif tag=='FC_TRACE':
            d=fields(line,tag,'role slot count ms outcome prefix');need(begin is not None and not end and d['role']==role,'trace framing');slot=num(d['slot'],(1<<64)-1);n=num(d['count']);ms=num(d['ms']);o=d['outcome'];need(slot and n and o in ('S','K','P','I','E') if role=='TX' else slot and n and o in ('R','B'),'role outcome');need(delta(ms,cap[1])<=delta(closed[1],cap[1]),'trace outside capture')
            if rows:delta(ms,rows[-1]['ms'])
            p=packet(d['prefix']) if o in ('S','R','B') else None
            need((n==1 if o!='K' else n>=1) and (p is not None or not d['prefix']),'trace count/prefix')
            if role=='RX':need(p['seq']==slot and (o=='B')==bool(p['bits']&8),'RX record kind')
            rows.append(dict(slot=slot,n=n,ms=ms,out=o,p=p))
        elif tag=='FC_TRACE_END':
            d=fields(line,tag,'role count overflow');need(d['role']==role and not end and begin is not None and num(d['overflow'])==0 and num(d['count'],512)==begin==len(rows),'dump end');end=True
        elif tag=='FC_'+role+'_STATE':
            s=state(line,role)
            if last_state:
                need(delta(s['ms'],last_state['ms'])>0,'duplicate state timestamp');need(not(s['known'] and last_state['known']) or (s['session']==last_state['session'] and s['generation']>=last_state['generation'] and s['last_seq']>=last_state['last_seq']),'state rollback')
            last_state=s;states.append(s);statepos.append(i)
        elif tag==('FC_TX' if role=='TX' else 'FC_RX_INPUT'):inputrow(line,role)
        elif tag in ('FC_STOP','FC_STALE','FC_TRANSITION','FC_MOCK_FAULT','FC_MOCK_RESTORED','FC_MOCK_CLEAR','FC_PAUSE','FC_RESUME'):
            keys={'FC_STOP':'rx_ms safe_ms latency','FC_STALE':'last_valid safe_ms age','FC_TRANSITION':'ms safe_ms session gen mode reason last_seq age','FC_MOCK_FAULT':'ms','FC_MOCK_RESTORED':'ms','FC_MOCK_CLEAR':'ok ms','FC_PAUSE':'ms','FC_RESUME':'ms'}[tag];need(role==('TX' if tag in ('FC_PAUSE','FC_RESUME') else 'RX'),'event role');d=fields(line,tag,keys);e={k:num(v,(1<<64)-1 if k=='gen' else MASK,16 if k=='session' else 10) for k,v in d.items()}
            if cap is not None and closed is None:events.setdefault(tag,[]).append(e)
        elif tag in ('FC_FAULT','FC_COMMAND_BLOCKED'):raise ValueError('target fault/blocked command')
        elif tag.startswith('ROLE='):
            need(line==f'ROLE={role} FC_LINK_V1 ready=1 build={HEAD} sdk=v4.4.7-dirty channel_ok=1 encrypted=1 key_ready=1 BENCH_ONLY=1','exact runtime banner')
        elif tag=='FC_BEGIN':
            need(line==('FC_BEGIN role=TX' if role=='TX' else 'FC_BEGIN role=RX BENCH_ONLY=1'),'begin marker')
        elif tag in ('CAL_CENTER','CAL','CAL_RESULT'):
            need(role=='TX','unexpected calibration role')
            d=fields(line,tag,{'CAL_CENTER':'ok raw','CAL':'axis low center high complete','CAL_RESULT':'ok'}[tag]);need(d.get('ok','1')=='1' and d.get('complete','1')=='1','calibration failure')
        else:raise ValueError('unknown or malformed line')
    need(cap and closed and end and rows and states and delta(closed[1],cap[1])<=25500,'incomplete/bounded capture');before=[s for i,s in statuses if i<cap[0]];after=[s for i,s in statuses if i>closed[0]];need(before and after and before[-1]['phase']==3 and after[-1]['phase']==0 and after[-1]['pending']==0,'status brackets')
    b,a=before[-1],after[-1];need(all(a[k]>=b[k] for k in ('scheduled','skipped','sent','mac_ok','invalid','pause','max_loop')),'counter reversal')
    return dict(rows=rows,states=[s for s,i in zip(states,statepos) if cap[0]<i<closed[0]],events=events,before=b,after=a,cap=cap[1],end=closed[1])
def reconcile(tx,rx,normal=False):
    t,r=tx['rows'],rx['rows'];cursor=t[0]['slot'];sent={};skip=0;pause=0;invalid=0
    for v in t:
        need(v['slot']==cursor,'slot gap/duplicate');cursor+=v['n'];o=v['out'];need(o!='E','send error')
        if o=='S':
            p=v['p'];need(not sent or p['seq']>max(sent),'TX duplicate/reverse seq');sent[p['seq']]=p
        else:skip+=v['n'];pause+=v['n'] if o=='P' else 0;invalid+=v['n'] if o=='I' else 0
    need(sent,'no sent control');first=min(sent);last=max(sent);base=tx['before'];after=tx['after'];gap=t[0]['slot']-1-base['scheduled'];need(0<=gap<=4 and after['scheduled']==cursor-1,'counter/slot boundary')
    for k,n in [('sent',len(sent)),('skipped',skip),('pause',pause),('invalid',invalid)]:need(n<=after[k]-base[k]<=n+gap,'counter reconciliation '+k)
    need(after['sent']-base['sent']+after['skipped']-base['skipped']==after['scheduled']-base['scheduled'],'all-slot accounting')
    pair={(p['pair'],p['sid']) for p in sent.values()};need(len(pair)==1,'multiple session in capture');pair=next(iter(pair));seen=set();accepted={};boundary=[]
    for v in r:
        p=v['p'];seq=p['seq'];need((p['pair'],p['sid'])==pair and seq not in seen,'RX duplicate/wrong nonce');seen.add(seq)
        if seq<first:
            need(not accepted and v['out']=='R' and len(boundary)<4,'unclassified leading RX');boundary.append(seq);continue
        need(seq<=last and seq in sent and p==sent[seq],'unmatched RX/payload')
        accepted[seq]=v
    # Leading RX has no TX prefix in capture: preserve as boundary, never count as exact.
    seqs=[k for k,v in accepted.items() if v['out']=='R'];need(all(b>a for a,b in zip(seqs,seqs[1:])),'RX reverse accepted sequence')
    for s in rx['states']:
        need(s['known'] and s['session']==pair[1],'RX state session')
        if s['last_seq'] in accepted and accepted[s['last_seq']]['out']=='R' and s['mode']==3:
            p=accepted[s['last_seq']]['p'];need(s['effective']==(max(0,-p['axes'][1]),-p['axes'][2]) and s['generation']==p['gen'],'state/accepted mapping')
        elif s['mode']==3:raise ValueError('active state not bound to exact accepted CONTROL')
    slots=cursor-t[0]['slot'];matched=sum(v['out']=='R' for v in accepted.values());
    if normal:
        need(slots>=200 and delta(t[-1]['ms'],t[0]['ms'])>=10000 and not pause and not invalid and all(not p['bits']&8 for p in sent.values()) and matched*100>=95*slots,'normal duration/ratio')
        need(any(s['mode']==2 for s in rx['states']) and any(s['mode']==3 for s in rx['states']) and any(s['mode']==2 and s['effective']==(0,0) for s in rx['states'][next(i for i,s in enumerate(rx['states']) if s['mode']==3)+1:]),'arm/motion/release observation')
        need(any(s['effective'][1]>0 for s in rx['states'] if s['mode']==3) and any(s['effective'][1]<0 for s in rx['states'] if s['mode']==3),'both steer directions')
    return dict(slots=slots,exact_R=matched,exact_B=sum(v['out']=='B' for v in accepted.values()),leading_boundary_unmatched=len(boundary),ratio=matched/slots,session=pair[1],nonce_pair=pair[0],matched=accepted)
def gestures(rx,result):
    """Reconcile actual accepted release / hold runs with RX transition last_seq."""
    accepted=list(result['matched'].values());trans=rx['events'].get('FC_TRANSITION',[]);armed=0;recovered=0
    def released(v):return v['out']=='R' and not any(v['p']['axes']) and v['p']['bits']==0
    def arm(v):return v['out']=='R' and not any(v['p']['axes']) and v['p']['bits']==1
    def run(end,pred):
        need(end>=0 and pred(accepted[end]),'gesture sample');start=end
        while start>0 and pred(accepted[start-1]) and delta(accepted[start]['ms'],accepted[start-1]['ms'])<=100:start-=1
        return start,delta(accepted[end]['ms'],accepted[start]['ms'])
    for e in trans:
        if e['reason'] not in (4,14):continue
        need(e['session']==result['session'] and delta(e['safe_ms'],e['ms'])<=10,'gesture transition identity/timing');idxs=[i for i,x in enumerate(accepted) if x['out']=='R' and x['p']['seq']==e['last_seq']];need(len(idxs)==1,'gesture transition accepted seq');i=idxs[0];need(released(accepted[i]),'gesture release')
        if e['reason']==4:
            need(e['mode']==2 and i>=2 and delta(accepted[i]['ms'],accepted[i-1]['ms'])<=100,'ARM release gate');start,duration=run(i-1,arm);need(duration>=1000 and start>0 and delta(accepted[start]['ms'],accepted[start-1]['ms'])<=100,'ARM hold/gap');_,neutral=run(start-1,released);need(neutral>=500,'neutral qualification');armed+=1
        else:
            need(e['mode']==1,'recovery mode');_,neutral=run(i,released);need(neutral>=500,'recovery neutral');recovered+=1
    return {'ARM_gestures':armed,'recovery_gestures':recovered}
def safe_after(states,event,mode):
    return any(s['mode']==mode and not s['enable'] and s['effective']==(0,0) and 0<=((s['ms']-event)&MASK)<=500 for s in states)
def safety(tx,rx,result):
    e=rx['events'];s=rx['states'];st=e.get('FC_STOP',[]);sl=e.get('FC_STALE',[]);need(st and sl,'missing STOP/stale')
    b=[v for v in result['matched'].values() if v['out']=='B'];need(len(b)==len(st) and [v['ms'] for v in b]==[v['rx_ms'] for v in st],'STOP trace/marker binding')
    for v in st:need(delta(v['safe_ms'],v['rx_ms'])==v['latency']<=50 and safe_after(s,v['safe_ms'],4),'STOP deadline/zero')
    for v in sl:need(delta(v['safe_ms'],v['last_valid'])==v['age']<=500 and safe_after(s,v['safe_ms'],4) and any(a['out']=='R' and a['ms']==v['last_valid'] for a in result['matched'].values()),'stale deadline/zero')
    pa=tx['events'].get('FC_PAUSE',[]);re_=tx['events'].get('FC_RESUME',[]);need(len(pa)==len(re_)==1 and delta(re_[0]['ms'],pa[0]['ms'])>=2000,'pause duration')
    modes=[x['mode'] for x in s];need(modes.count(3)>=3 and modes.count(4)>=2 and any(x==1 for x in modes),'recovery states incomplete')
    g=gestures(rx,result);need(g['ARM_gestures']>=3 and g['recovery_gestures']>=2,'missing rearm/recovery gesture')
    return {'STOP_markers':len(st),'stale_markers':len(sl),'timing_and_zero_samples':'PASS',**g}
def verify(folder):
    manifest=json.loads((folder/'archive.json').read_text());need(manifest['built_head']==HEAD and manifest['hardware_authorization']=='SEPARATE_OWNER_GO' and set(manifest['phases'])==set(PHASES),'archive phase/identity')
    results={};sessions=set();pairs=set()
    for phase in PHASES:
        d=manifest['phases'][phase];need(set(d)=={'tx','rx'},'phase file roles');streams=[]
        for role in ('tx','rx'):
            item=d[role];path=folder/(phase+'_'+role+'.raw');b=path.read_bytes();need(len(b)==item['bytes'] and hashlib.sha256(b).hexdigest()==item['sha256'],'raw identity');streams.append(capture(b,role.upper()))
        t,r=streams;v=reconcile(t,r,phase=='normal');need(v['session'] not in sessions and v['nonce_pair'] not in pairs,'reused session/nonce pair');sessions.add(v['session']);pairs.add(v['nonce_pair'])
        if phase=='normal':
            v['gestures']=gestures(r,v);need(v['gestures']['ARM_gestures']>=1,'normal ARM proof')
        if phase=='stop_timeout':v['safety']=safety(t,r,v)
        if phase=='mock_fault':
            e=r['events'];need(all(e.get(x) for x in ('FC_MOCK_FAULT','FC_MOCK_RESTORED','FC_MOCK_CLEAR')) and any(s['mode']==5 and s['effective']==(0,0) and not s['enable'] for s in r['states']),'mock fault evidence');need(e['FC_MOCK_CLEAR'][-1]['ok']==1 and any(s['mode']==1 for s in r['states']),'mock clear evidence')
        results[phase]={k:x for k,x in v.items() if k not in ('matched','nonce_pair')}
    return {'status':'I3_HOLD','phase_results':results,'blockers':['actual rejected old nonce frame is not observable in frozen target','closed-phase zero output and reboot lifecycle raw event/identity proof not fully implemented','operator phase event/identity reconciliation and no-auto-motion proof not complete'],'hardware_acceptance':False}
def main():
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);a=p.parse_args()
    try:print(json.dumps(verify(a.folder),indent=2));return 2
    except (ValueError,KeyError,OSError,UnicodeError) as e:print('I3 STOP:',type(e).__name__);return 1
if __name__=='__main__':sys.exit(main())
