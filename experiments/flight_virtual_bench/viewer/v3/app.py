"""Virtual Servo Dynamics V3 — read-only host simulation; no actuator control."""
import argparse, csv, io, json, math, sys, time, zipfile, zlib
from collections import deque
from pathlib import Path
from tempfile import mkdtemp
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from virtual_butterfly import parse
from virtual_butterfly_v2 import Observation, FIELDS, MODES, REASONS, AXES, BUTTONS
from model import BUILD, Model, Profile, Servo, provenance, admitted

LIMIT=100000
MAX_INPUT=40*1024*1024


class Evidence:
    def __init__(self,out,profile,source):
        out.mkdir(parents=True,exist_ok=True)
        self.folder=Path(mkdtemp(prefix='Butterfly_V3_',dir=out))
        self.profile=profile
        self.source=source
        self.f=(self.folder/'observations.csv').open('x',newline='',encoding='utf8')
        self.writer=csv.DictWriter(self.f,fieldnames=['elapsed_s','event','input_observed_s',*FIELDS,'v2_left_us','v2_right_us',*Model(profile).snapshot()])
        self.writer.writeheader()
        self.rows=0
        self.events={}
        self.sessions=set()
        self.modes={}
        self.active=0
        self.limit_hits=0
        self.error=None
        self.closed=False

    def record(self,t,event,d,model,observed=None,v2=None):
        if self.closed or self.error or self.rows>=LIMIT: return
        row=dict(elapsed_s=round(t,6),event=event,input_observed_s=observed,**model)
        if d is not None: row.update({k:d[k] for k in FIELDS})
        if v2: row.update(v2_left_us=v2.get('sim_left_us'),v2_right_us=v2.get('sim_right_us'))
        try:
            self.writer.writerow(row)
            self.rows+=1
            self.events[event]=self.events.get(event,0)+1
            if event=='SAMPLE' and d is not None:
                self.modes[MODES[d['mode']]]=self.modes.get(MODES[d['mode']],0)+1
                if d['session']: self.sessions.add((d['boot'],d['session']))
            self.active+=model['model_state']=='ACTIVE'
            self.limit_hits+=bool(model['left_limited'] or model['right_limited'])
            if self.rows%30==0: self.f.flush()
        except (OSError,ValueError) as e: self.error=type(e).__name__

    def finish(self):
        if self.closed: return None
        self.closed=True
        self.f.close()
        summary=dict(schema='BUTTERFLY_V3_MODEL_V1',expected_build=BUILD,source=self.source,profile=provenance(self.profile),rows=self.rows,events=self.events,modes=self.modes,sessions=len(self.sessions),model_active_rows=self.active,limited_rows=self.limit_hits,truncated=self.rows>=LIMIT,error=self.error,limitation='Host model only; no measured electrical PWM, angle, forces, RF delivery or flight claim.')
        (self.folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
        archive=self.folder.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for name in ('summary.json','observations.csv'): z.write(self.folder/name,name)
        return archive


def decode_row(row):
    body=('VCO1,'+','.join(row[k] for k in FIELDS)).encode('ascii')
    return parse(body+b','+format(zlib.crc32(body),'08x').encode('ascii'))


def read_rows(path):
    if path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as z:
            info=z.getinfo('observations.csv')
            if info.file_size>MAX_INPUT or z.namelist().count('observations.csv')!=1: raise ValueError('replay size/schema')
            raw=z.read(info)
    else:
        if path.stat().st_size>MAX_INPUT: raise ValueError('replay size')
        raw=path.read_bytes()
    return csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))


def replay(path,out,profile):
    model=Model(profile)
    rec=Evidence(out,profile,'V2 observed CSV replay (not raw wire)')
    last=None
    previous=None
    stamp=None
    t=0.
    obs=Observation(BUILD)
    try:
        for n,row in enumerate(read_rows(path)):
            if n>=LIMIT: raise ValueError('input row limit')
            now=float(row['elapsed_s'])
            if not math.isfinite(now) or now<t or now>86400: raise ValueError('replay clock')
            # Advance only with prior admitted observations, never future samples.
            while t+.025<now-1e-9:
                t+=.025
                d,_=obs.read(b'',t)
                model.update(d,t)
                # Bounded output at observed events only; integrator is 1ms.
                if now-t>1 and d is None: t=now-.025; break
            event=row['event']
            if event=='SAMPLE':
                d=decode_row(row)
                if d['build']!=BUILD: raise ValueError('wrong replay build')
                if previous and (d['boot'],d['build'])==(previous['boot'],previous['build']) and (d['sample']<=previous['sample'] or not 0<((d['ms']-previous['ms'])&0xffffffff)<0x80000000): raise ValueError('replayed sample')
                previous=last=d;stamp=now
                # Reconstruct an observation, not original authenticated wire evidence.
                body=('VCO1,'+','.join(row[k] for k in FIELDS)).encode('ascii')
                observed,new=obs.read(body+b','+format(zlib.crc32(body),'08x').encode('ascii')+b'\n',now)
                result=model.update(observed,now,new)
                rec.record(now,event,d,result,stamp,row)
            elif event in ('UNKNOWN / STALE','DISCONNECTED') or event.startswith('RX_STOP_REASON_'):
                last=stamp=None
                obs.reset()
                rec.record(now,event,None,model.update(None,now))
            else:
                observed,new=obs.read(b'',now)
                rec.record(now,event,None,model.update(observed,now,new),stamp)
            t=now
    except Exception as e:
        rec.error=type(e).__name__
        raise
    finally:
        archive=rec.finish()
        print('RESULT:',archive,flush=True)
    return archive


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',default='COM3')
    p.add_argument('--expected-build',default=BUILD,choices=[BUILD])
    p.add_argument('--out',type=Path,default=Path.home()/'BioButterfly_Logs')
    p.add_argument('--replay',type=Path)
    p.add_argument('--wave',choices=['triangle','sine'],default='triangle')
    p.add_argument('--variable',action='store_true')
    p.add_argument('--upper',type=float,default=18)
    p.add_argument('--lower',type=float,default=20)
    p.add_argument('--gain',type=float,default=.2)
    for side in ('left','right'):
        for name,typ,default in [('trim',float,0),('tau',float,.025),('delay-ms',int,10),('speed',float,750),('deadband',float,.25)]:
            p.add_argument('--'+side+'-'+name,type=typ,default=default)
    a=p.parse_args()
    def servo(side): return Servo(**{k:getattr(a,side+'_'+k) for k in ('trim','tau','delay_ms','speed','deadband')})
    profile=Profile(a.wave,not a.variable,a.upper,a.lower,a.gain,servo('left'),servo('right'))
    if a.replay: replay(a.replay,a.out,profile)
    else: live(a.port,a.out,profile)


def live(port,out,profile,serial_module=None,close_after_ms=None):
    import tkinter as tk
    if serial_module is None: import serial as serial_module
    serial=serial_module
    root=tk.Tk();root.title('BioButterfly V3 | SIMULATION ONLY');root.geometry('1040x800');root.minsize(820,650)
    root.configure(bg='#101e2d')
    def label(s,size=11):
        x=tk.Label(root,text=s,bg='#101e2d',fg='#e2e8f0',font=('Consolas',size),justify='left');x.pack(pady=2);return x
    label('BIOBUTTERFLY / VIRTUAL SERVO DYNAMICS V3',18)
    status=label('UNKNOWN');inputs=label('INPUT UNKNOWN');detail=label('');log=label('')
    wing=tk.Canvas(root,bg='#172c40',height=250,highlightthickness=0);wing.pack(fill='both',expand=True,padx=10)
    plot=tk.Canvas(root,bg='#172c40',height=220,highlightthickness=0);plot.pack(fill='both',expand=True,padx=10,pady=6)
    chart=tk.StringVar(value='Angle')
    tk.OptionMenu(root,chart,'Angle','PWM','Speed','Error').pack()
    label('MODEL ONLY | grey target, cyan modeled left, amber modeled right | no real PWM')
    label('REFERENCE: 333Hz / 750deg/s at 7.4V | ASSUMED: travel, dynamics and geometry | MEASURED: none',10)
    obs=Observation(BUILD);model=Model(profile);history=deque(maxlen=180)
    start=time.monotonic();h=None;last_open=-10.;last_state=None;last_key=None;stamp=None;last_log=-1.
    try: rec=Evidence(out,profile,'live read-only VCO1')
    except OSError: rec=None
    timer=None
    def tick():
        nonlocal h,last_open,last_state,last_key,stamp,last_log,timer
        now=time.monotonic();t=now-start
        if h is None and now-last_open>=1:
            last_open=now;candidate=None
            try:
                candidate=serial.Serial(port=None,baudrate=115200,timeout=0,write_timeout=0)
                candidate.dtr=False;candidate.rts=False;candidate.port=port;candidate.open();h=candidate;obs.reset()
            except (OSError,serial.SerialException):
                if candidate is not None:
                    try:candidate.close()
                    except OSError:pass
        d=None;new=False
        if h is not None:
            try:d,new=obs.read(h.read(4096),now)
            except (OSError,serial.SerialException):
                try:h.close()
                except OSError:pass
                finally:h=None;obs.reset()
        state='DISCONNECTED' if h is None else 'UNKNOWN / STALE' if d is None else 'LIVE'
        if new: stamp=t
        if d is None: stamp=None
        m=model.update(d,now,new)
        if rec:
            if state!=last_state: rec.record(t,state,None,m,stamp)
            if new and d is not None:
                key=(d['boot'],d['session'],d['generation'],d['mode'],d['reason'])
                if key!=last_key:
                    if last_key and key[:3]!=last_key[:3]: rec.record(t,'RX_IDENTITY_CHANGED',None,m,stamp)
                    if d['mode']==4: rec.record(t,'RX_STOP_REASON_'+REASONS[d['reason']],None,m,stamp)
                    if d['reason']==14: rec.record(t,'RX_RECOVERED',None,m,stamp)
                last_key=key;rec.record(t,'SAMPLE',d,m,stamp)
            elif t-last_log>=.1: rec.record(t,'MODEL',None,m,stamp);last_log=t
        last_state=state
        status.config(text=f'RX USB {state} | TX RF UNKNOWN' if d is None else f"RX USB LIVE | TX RF {'HEALTHY' if d['radio'] and d['valid'] else 'UNCONFIRMED'} | {MODES[d['mode']]} | {REASONS[d['reason']]} | session {d['session']} gen {d['generation']} | age {d['age']} ms")
        inputs.config(text='INPUT UNKNOWN' if d is None or not d['valid'] else ' '.join(f'{k.upper()} {d[k]:+5}' for k in AXES)+' | '+ ' '.join(f"{k}:{int(bool(d['buttons']&(1<<i)))}" for i,k in enumerate(BUTTONS)))
        detail.config(text=f"{m['model_state']} | {m['flap_hz']:.2f} Hz | PWM L/R {m['left_pwm_us']}/{m['right_pwm_us']} us | "+('LIMIT' if m['left_limited'] or m['right_limited'] else ''))
        detail.config(text=detail.cget('text')+' | '+('DEMAND > SPEED (since activation)' if m['left_demand_exceeds_speed'] or m['right_demand_exceeds_speed'] else ''))
        log.config(text='Recording unavailable' if rec is None else f"Rows {rec.rows} | "+(rec.error or ('LIMIT' if rec.rows>=LIMIT else 'ZIP on close')))
        wing.delete('all');w=max(1,wing.winfo_width());hh=max(1,wing.winfo_height());cx=w/2;cy=hh*.48
        for side,k,color in [(-1,'left','#5eead4'),(1,'right','#fbbf24')]:
            angle=m[k+'_angle_deg'];q=math.radians(-side*angle);length=min(w*.34,hh*.8);x=cx+side*30;hx=x+side*45*math.cos(q);hy=cy-45*math.sin(q);tipx=x+side*length*math.cos(q);tipy=cy-length*math.sin(q)
            wing.create_polygon(hx,hy,tipx,tipy-hh*.25,tipx,tipy+hh*.18,hx,hy+15,fill=color,stipple='gray50',outline=color,width=2)
            wing.create_rectangle(x-17,cy-12,x+17,cy+12,fill='#64748b');wing.create_oval(x-5,cy-5,x+5,cy+5,fill='#ffffff');wing.create_line(x,cy,hx,hy,fill='#eab308',width=5)
            wing.create_text(w*(.25 if side<0 else .75),hh-24,fill=color,text=f"{k.upper()} actual {angle:+.1f}° | target {m[k+'_target_deg'] if m[k+'_target_deg'] is None else round(m[k+'_target_deg'],1)}° | {m[k+'_speed_deg_s']:+.0f}°/s")
        wing.create_text(cx,12,fill='#e2e8f0',text='Rigid horn / wing schematic (assumed geometry)')
        history.append((t,m));plot.delete('all');w=max(1,plot.winfo_width());hh=max(1,plot.winfo_height())
        for j,(k,color) in enumerate([('left','#5eead4'),('right','#fbbf24')]):
            y0=hh*(.25+j*.5);plot.create_line(35,y0,w-8,y0,fill='#475569');plot.create_text(6,y0,anchor='w',fill=color,text=k[0].upper())
            if chart.get()=='PWM':
                us=m[k+'_pwm_us'];x0=35;x1=w-8
                plot.create_text(x0,y0-24,anchor='w',fill=color,text='OFF' if us is None else f'{us} us / {us*333/10000:.1f}% duty | 333Hz model')
                if us is not None:
                    edge=x0+(x1-x0)*us*333/1e6
                    plot.create_line(x0,y0+12,x0,y0-12,edge,y0-12,edge,y0+12,x1,y0+12,fill=color,width=2)
                continue
            fields,scale={'Angle':([(k+'_target_deg','#94a3b8'),(k+'_angle_deg',color)],125),'Speed':([(k+'_speed_deg_s',color),(k+'_demand_deg_s','#94a3b8')],4000),'Error':([(k+'_error_deg',color)],250)}[chart.get()]
            for field,c in fields:
                pts=[]
                for at,r in history:
                    if at<t-4.5:continue
                    v=r[field]
                    if v is None:
                        if len(pts)>=4:plot.create_line(*pts,fill=c,width=2)
                        pts=[];continue
                    pts.extend([35+(at-t+4.5)*(w-43)/4.5,y0-v*hh/scale])
                if len(pts)>=4:plot.create_line(*pts,fill=c,width=2)
        timer=root.after(25,tick)
    def close():
        if timer is not None:root.after_cancel(timer)
        try:
            if h is not None:h.close()
        finally:
            try:
                if rec:print('RESULT:',rec.finish(),flush=True)
            finally:root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    if close_after_ms is not None:root.after(close_after_ms,close)
    tick();root.mainloop()


if __name__=='__main__':main()
