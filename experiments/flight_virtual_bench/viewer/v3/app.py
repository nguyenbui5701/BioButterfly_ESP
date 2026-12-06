"""Virtual Servo Dynamics V3 — read-only host simulation; no actuator control."""
import argparse, csv, hashlib, io, json, math, sys, time, zipfile, zlib
from collections import deque
from pathlib import Path
from tempfile import mkdtemp
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from virtual_butterfly import parse
from virtual_butterfly_v2 import Observation, FIELDS, MODES, REASONS, AXES, BUTTONS
from model import BUILD, Model, Profile, Servo, provenance, admitted
from flutter import FlutterProfile, PRESETS, ENVELOPES, make_model, profile_provenance, preset

LIMIT=100000
MAX_INPUT=40*1024*1024


def profile_display(p):
    if isinstance(p,FlutterProfile):
        base=p.flight_profile
        name=base if p==preset(base,p.envelope) else f'CUSTOM ({base})'
        return f'V3-FLUTTER | {name} | VIRTUAL {p.envelope} | {p.wave}'
    name='Legacy' if p==Profile() else 'CUSTOM (Legacy)'
    return f'V3 {name} | VIRTUAL demo | {p.wave}'


class Evidence:
    def __init__(self,out,profile,source):
        out.mkdir(parents=True,exist_ok=True)
        self.folder=Path(mkdtemp(prefix='Butterfly_V3_',dir=out))
        self.profile=profile
        self.source=source
        self.f=(self.folder/'observations.csv').open('x',newline='',encoding='utf8')
        self.writer=csv.DictWriter(self.f,fieldnames=['elapsed_s','event','input_observed_s',*FIELDS,'v2_left_us','v2_right_us',*make_model(profile).snapshot()])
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
        summary=dict(schema='BUTTERFLY_V3_FLUTTER_V1',source_sha256={n:hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in ('model.py','app.py','flutter.py')},expected_build=BUILD,source=self.source,profile=profile_provenance(self.profile),profile_display=profile_display(self.profile),rows=self.rows,events=self.events,modes=self.modes,sessions=len(self.sessions),model_active_rows=self.active,limited_rows=self.limit_hits,truncated=self.rows>=LIMIT,error=self.error,limitation='Host model only; no measured electrical PWM, angle, forces, RF delivery or flight claim.')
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
    model=make_model(profile)
    rec=Evidence(out,profile,'R1 observed CSV replay (not raw wire)')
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
                previous=d;stamp=now
                # Reconstruct an observation, not original authenticated wire evidence.
                body=('VCO1,'+','.join(row[k] for k in FIELDS)).encode('ascii')
                observed,new=obs.read(body+b','+format(zlib.crc32(body),'08x').encode('ascii')+b'\n',now)
                result=model.update(observed,now,new)
                rec.record(now,event,d,result,stamp,row)
            elif event in ('UNKNOWN / STALE','DISCONNECTED','MODEL_SCHEDULER_GAP') or event.startswith('RX_STOP_REASON_'):
                stamp=None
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
    p.add_argument('--algorithm',choices=['legacy','flutter'],default='flutter')
    p.add_argument('--envelope',choices=list(ENVELOPES),default='demo')
    p.add_argument('--preset',choices=list(PRESETS),default='Cruise')
    p.add_argument('--boost',type=float)
    p.add_argument('--pitch',type=float)
    p.add_argument('--frequency-cap',type=float)
    p.add_argument('--steering-trim',type=float,default=0.)
    p.add_argument('--wave',choices=['triangle','sine'],default='triangle')
    p.add_argument('--variable',action='store_true')
    p.add_argument('--upper',type=float)
    p.add_argument('--lower',type=float)
    p.add_argument('--gain',type=float)
    for side in ('left','right'):
        for name,typ,default in [('trim',float,0),('tau',float,.025),('delay-ms',int,10),('speed',float,750),('deadband',float,.25)]:
            p.add_argument('--'+side+'-'+name,type=typ,default=default)
    a=p.parse_args()
    def servo(side): return Servo(**{k:getattr(a,side+'_'+k) for k in ('trim','tau','delay_ms','speed','deadband')})
    if a.algorithm=='legacy':
        if a.envelope!='demo':p.error('Legacy requires demo envelope')
        profile=Profile(a.wave,not a.variable,18 if a.upper is None else a.upper,20 if a.lower is None else a.lower,.2 if a.gain is None else a.gain,servo('left'),servo('right'))
    else:
        from dataclasses import replace
        profile=preset(a.preset,a.envelope,wave=a.wave,fixed=not a.variable,left=servo('left'),right=servo('right'),steering_trim=a.steering_trim)
        profile=replace(profile,**{k:getattr(a,k) for k in ('upper','lower','gain','boost','pitch','frequency_cap') if getattr(a,k) is not None})
    if a.replay: replay(a.replay,a.out,profile)
    else: live(a.port,a.out,profile)


def live(port,out,profile,serial_module=None,close_after_ms=None):
    import tkinter as tk
    if serial_module is None: import serial as serial_module
    serial=serial_module
    root=tk.Tk();root.title('BioButterfly V3 | SIMULATION ONLY');root.geometry('1040x850');root.minsize(820,700)
    root.configure(bg='#101e2d')
    def label(s,size=11):
        x=tk.Label(root,text=s,bg='#101e2d',fg='#e2e8f0',font=('Consolas',size),justify='left');x.pack(pady=2);return x
    label('BIOBUTTERFLY / VIRTUAL SERVO DYNAMICS V3',18)
    status=label('UNKNOWN');inputs=label('INPUT UNKNOWN');detail=label('');log=label('')
    profile_label=label('RUNNING: '+profile_display(profile))
    wing=tk.Canvas(root,bg='#172c40',height=250,highlightthickness=0);wing.pack(fill='both',expand=True,padx=10)
    plot=tk.Canvas(root,bg='#172c40',height=220,highlightthickness=0);plot.pack(fill='both',expand=True,padx=10,pady=6)
    chart=tk.StringVar(value='Angle')
    tk.OptionMenu(root,chart,'Angle','PWM','Speed','Error').pack()
    label('MODEL ONLY | grey planner target, white held command, cyan/amber modeled angles')
    label('REFERENCE: 333Hz / 750deg/s at 7.4V | ASSUMED: travel, dynamics and geometry | MEASURED: none',10)
    obs=Observation(BUILD);model=make_model(profile);history=deque(maxlen=180)
    start=time.monotonic();h=None;last_open=-10.;last_state=None;last_key=None;stamp=None;last_log=-1.
    settings_window=None
    try: rec=Evidence(out,profile,'live read-only VCO1')
    except OSError: rec=None
    timer=None
    def open_settings():
        nonlocal settings_window
        if settings_window is not None and settings_window.winfo_exists():
            settings_window.lift();return
        win=settings_window=tk.Toplevel(root);win.title('Simulation settings — host only')
        tk.Label(win,text='ASSUMED model parameters. Apply only with fresh RX non-ACTIVE state.').grid(row=0,column=0,columnspan=3,padx=8,pady=8)
        values={};variables={}
        def entry(row,key,value,column=1):
            v=variables[key]=tk.StringVar(win,value=str(value))
            e=tk.Entry(win,name=key,width=12,textvariable=v);e.grid(row=row,column=column,padx=5,pady=2);values[key]=e
        wave=tk.StringVar(win,value=profile.wave);fixed=tk.BooleanVar(win,value=profile.fixed)
        tk.Label(win,text='Waveform').grid(row=1,column=0,sticky='w');tk.OptionMenu(win,wave,'triangle','sine').grid(row=1,column=1)
        tk.Checkbutton(win,text='Fixed amplitude',variable=fixed).grid(row=1,column=2)
        for row,(key,value) in enumerate((('upper',profile.upper),('lower',profile.lower),('gain',profile.gain)),2):
            tk.Label(win,text=key).grid(row=row,column=0,sticky='w');entry(row,key,value)
        tk.Label(win,text='Left').grid(row=5,column=1);tk.Label(win,text='Right').grid(row=5,column=2)
        for row,key in enumerate(('trim','tau','delay_ms','speed','deadband'),6):
            tk.Label(win,text=key).grid(row=row,column=0,sticky='w')
            for col,side in enumerate(('left','right'),1):entry(row,side+'_'+key,getattr(getattr(profile,side),key),col)
        algorithm=tk.StringVar(win,value='flutter' if isinstance(profile,FlutterProfile) else 'legacy')
        envelope=tk.StringVar(win,value=getattr(profile,'envelope','demo'))
        flight=tk.StringVar(win,value=getattr(profile,'flight_profile','Cruise'))
        for row,key,default in ((16,'boost',.12),(17,'pitch',90.),(18,'frequency_cap',4.),(19,'steering_trim',0.)):
            tk.Label(win,text=key).grid(row=row,column=0,sticky='w');entry(row,key,getattr(profile,key,default))
        feedback=tk.Label(win,name='feedback',text='',wraplength=480,justify='left');feedback.grid(row=12,column=0,columnspan=3,pady=5)
        running=tk.Label(win,name='running_profile',wraplength=480,justify='left');running.grid(row=20,column=0,columnspan=3,sticky='w')
        pending=tk.Label(win,name='pending_profile',wraplength=480,justify='left');pending.grid(row=21,column=0,columnspan=3,sticky='w')
        loading=False
        def draft():
            def servo(side):return Servo(**{key:(int if key=='delay_ms' else float)(values[side+'_'+key].get()) for key in ('trim','tau','delay_ms','speed','deadband')})
            args=(wave.get(),fixed.get(),*[float(values[k].get()) for k in ('upper','lower','gain')],servo('left'),servo('right'))
            if algorithm.get()=='flutter':
                return FlutterProfile(*args,envelope.get(),flight.get(),*[float(values[k].get()) for k in ('boost','frequency_cap','pitch','steering_trim')])
            if envelope.get()!='demo':raise ValueError('Legacy requires demo envelope')
            return Profile(*args)
        def refresh(*_,clear=True):
            if loading:return
            running.config(text='RUNNING: '+profile_display(profile))
            try:
                q=draft();pending.config(text=('SELECTED (not applied): ' if q!=profile else 'SELECTED (applied): ')+profile_display(q))
            except (ValueError,TypeError):pending.config(text='SELECTED: invalid parameters (not applied)')
            if clear:feedback.config(text='')
        def load_selected(*_):
            nonlocal loading
            loading=True
            try:
                if algorithm.get()=='legacy':
                    envelope.set('demo');q=Profile();keys=('upper','lower','gain')
                else:
                    q=preset(flight.get(),envelope.get());keys=('upper','lower','gain','boost','frequency_cap','pitch','steering_trim')
                wave.set(q.wave);fixed.set(q.fixed)
                for key in keys:variables[key].set(str(getattr(q,key)))
            finally:loading=False
            refresh()
        def choose_flight(*_):
            algorithm.set('flutter');load_selected()
        def choose_envelope(*_):
            if envelope.get()!='demo':algorithm.set('flutter')
            load_selected()
        for row,name,var,choices,callback in ((13,'Algorithm',algorithm,('legacy','flutter'),load_selected),(14,'Virtual envelope',envelope,tuple(ENVELOPES),choose_envelope),(15,'Flight profile',flight,tuple(PRESETS),choose_flight)):
            tk.Label(win,text=name).grid(row=row,column=0,sticky='w');tk.OptionMenu(win,var,*choices,command=callback).grid(row=row,column=1)
        tk.Label(win,text='Selecting a preset loads motion defaults. Servo dynamics/trim retained.',wraplength=480).grid(row=22,column=0,columnspan=3)
        for v in (wave,fixed,*variables.values()):v.trace_add('write',refresh)
        refresh()
        def apply():
            nonlocal model,profile,rec,last_state,last_key,stamp,last_log
            now=time.monotonic();d=obs.stream.view(now)
            if h is None or d is None or d['build']!=BUILD or d['mode']==3 or model.active:
                feedback.config(text='REJECTED: fresh non-ACTIVE RX state required');return
            try:
                candidate=draft()
                lo,hi=ENVELOPES[getattr(candidate,'envelope','demo')][:2]
                if any(not lo<=p.angle<=hi for p in model.plants):raise ValueError('Residual angle outside new virtual envelope; restart App for new scenario')
            except (ValueError,TypeError) as e:
                feedback.config(text='REJECTED: '+str(e));return
            if candidate==profile:
                feedback.config(text='No change');return
            try: next_rec=Evidence(out,candidate,'live read-only VCO1 / profile change')
            except OSError as e:
                feedback.config(text='REJECTED: evidence unavailable: '+type(e).__name__);return
            try:
                if rec:print('RESULT:',rec.finish(),flush=True)
            except (OSError,ValueError) as e:
                next_rec.error=type(e).__name__
                try:next_rec.finish()
                except (OSError,ValueError):pass
                rec=None;feedback.config(text='REJECTED: previous evidence export failed');return
            replacement=make_model(candidate)
            for old,new in zip(model.plants,replacement.plants):
                new.angle=old.angle;new.reset()
            model,profile,rec=replacement,candidate,next_rec
            history.clear();last_state=last_key=stamp=None;last_log=-1.
            rec.record(now-start,'PROFILE_APPLIED',None,model.snapshot())
            refresh(clear=False)
            profile_label.config(text='RUNNING: '+profile_display(profile))
            feedback.config(text='APPLIED: '+profile_display(profile)+'; new evidence segment; no RX command')
        tk.Button(win,text='Apply simulation profile',command=apply).grid(row=11,column=0,columnspan=3,pady=5)
    tk.Button(root,text='Simulation settings',command=open_settings).pack()
    def tick():
        nonlocal h,last_open,last_state,last_key,stamp,last_log,timer
        now=time.monotonic()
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
            try:
                raw=h.read(4096);now=time.monotonic();d,new=obs.read(raw,now)
            except (OSError,serial.SerialException):
                try:h.close()
                except OSError:pass
                finally:h=None;obs.reset()
        now=time.monotonic();t=now-start
        gap=model.last is not None and now-model.last>.100000001
        state='DISCONNECTED' if h is None else 'UNKNOWN / STALE' if d is None else 'LIVE'
        if new: stamp=t
        if d is None: stamp=None
        m=model.update(d,now,new)
        if rec:
            if gap:rec.record(t,'MODEL_SCHEDULER_GAP',None,m,stamp)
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
        profile_label.config(text='RUNNING: '+profile_display(profile))
        detail.config(text=f"{m['model_state']} | {m['flap_hz']:.2f} Hz | PWM L/R {m['left_pwm_us']}/{m['right_pwm_us']} us | "+('RATE LIMIT ' if m['left_rate_limited'] or m['right_rate_limited'] else '')+('TRAVEL LIMIT' if m['left_travel_limited'] or m['right_travel_limited'] else ''))
        detail.config(text=detail.cget('text')+' | '+('DEMAND > SPEED (since activation)' if m['left_demand_exceeds_speed'] or m['right_demand_exceeds_speed'] else ''))
        log.config(text='Recording unavailable' if rec is None else f"Rows {rec.rows} | "+(rec.error or ('LIMIT' if rec.rows>=LIMIT else 'ZIP on close')))
        wing.delete('all');w=max(1,wing.winfo_width());hh=max(1,wing.winfo_height());cx=w/2;cy=hh*.48
        for side,k,color in [(-1,'left','#5eead4'),(1,'right','#fbbf24')]:
            angle=m[k+'_angle_deg'];q=math.radians(-side*angle);length=min(w*.32,hh*.7);x=cx+side*30
            def point(radial,offset,rotation=q):
                return (x+side*(radial*math.cos(rotation)-offset*math.sin(rotation)),cy-(radial*math.sin(rotation)+offset*math.cos(rotation)))
            horn=length*.23;hx,hy=point(horn,0)
            # Every wing vertex uses the same rigid transform; no GUI shape warping.
            vertices=[point(r*length,z*length) for r,z in ((.23,0),(.68,.25),(1,.12),(.92,-.19),(.56,-.30),(.23,-.06))]
            wing.create_polygon(*[v for xy in vertices for v in xy],fill=color,stipple='gray50',outline=color,width=2)
            wing.create_rectangle(x-17,cy-12,x+17,cy+12,fill='#64748b');wing.create_oval(x-5,cy-5,x+5,cy+5,fill='#ffffff');wing.create_line(x,cy,hx,hy,fill='#eab308',width=5)
            target=m[k+'_target_deg'];error=m[k+'_error_deg']
            if target is not None:
                tx,ty=point(horn,0,math.radians(-side*target));wing.create_line(x,cy,tx,ty,fill='#94a3b8',dash=(4,3),width=2)
            target_text='OFF' if target is None else f'{target:+.1f}° / err {error:+.1f}°'
            wing.create_text(w*(.25 if side<0 else .75),hh-24,fill=color,text=f"{k.upper()} actual {angle:+.1f}° | target {target_text} | {m[k+'_speed_deg_s']:+.0f}°/s")
        wing.create_text(cx,12,fill='#e2e8f0',text='Rigid horn / wing schematic (assumed geometry)')
        history.append((t,m));plot.delete('all');w=max(1,plot.winfo_width());hh=max(1,plot.winfo_height())
        for j,(k,color) in enumerate([('left','#5eead4'),('right','#fbbf24')]):
            y0=hh*(.25+j*.5);plot.create_line(35,y0,w-8,y0,fill='#475569');plot.create_text(6,y0,anchor='w',fill=color,text=k[0].upper())
            if chart.get()=='PWM':
                us=m[k+'_pwm_us'];x0=35;x1=w-8
                plot.create_text(x0,y0-24,anchor='w',fill=color,text='OFF' if us is None else f'{us} us / {us*m.get("carrier_hz",333)/10000:.1f}% duty | {m.get("carrier_hz",333)}Hz model')
                if us is not None:
                    edge=x0+(x1-x0)*us*m.get('carrier_hz',333)/1e6
                    plot.create_line(x0,y0+12,x0,y0-12,edge,y0-12,edge,y0+12,x1,y0+12,fill=color,width=2)
                continue
            fields,scale={'Angle':([(k+'_target_deg','#94a3b8'),(k+'_held_deg','#e2e8f0'),(k+'_angle_deg',color)],125),'Speed':([(k+'_speed_deg_s',color),(k+'_demand_deg_s','#94a3b8')],4000),'Error':([(k+'_error_deg',color)],250)}[chart.get()]
            if chart.get() in ('Angle','Error') and getattr(profile,'envelope','demo')!='demo':scale*=4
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
