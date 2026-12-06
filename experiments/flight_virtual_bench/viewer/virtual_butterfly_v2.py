"""Read-only FCF-V1 VCO1 dashboard. No hardware commands or firmware changes."""
import argparse
import csv
import json
import math
import re
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp
from virtual_butterfly import Stream
from pwm_preview import Preview, PWM_FIELDS, CENTER_US, DEMO_AMPLITUDE_US, draw_scope

BUILD = 'ed5fa54cd0ce288271bbfa07cab655c532048e54'
MODES = ('BOOTING', 'DISARMED', 'ARMED_IDLE', 'ACTIVE', 'FAILSAFE_STOP', 'FAULT_LATCHED')
REASONS = ('BOOT','PROVISIONED','INVALIDATED','WAITING','ARMED','CONTROL','STOP','WATCHDOG_TIMEOUT','HEALTH','EXTERNAL_FAULT','TRANSPORT','QUEUE','CLOCK','CLEARED','RECOVERED')
AXES = ('lx', 'ly', 'rx', 'ry')
BUTTONS = ('B1', 'B2', 'B3', 'B4', 'LSW', 'RSW')
FIELDS = ('boot','build','sample','ms','phase','session','generation','seq','age','mode','reason','flags','valid',*AXES,'buttons','rt','rs','et','es','enable','fault','exhausted','drops','radio')
LIMIT = 100000


class Observation:
    def __init__(self, expected_build=BUILD):
        self.expected_build = expected_build
        self.stream = Stream()
        self.last_key = None
        self.gesture = None
        self.progress = 0.0
        self.qualified = False

    def reset(self):
        self.stream = Stream()
        self.gesture = None
        self.progress = 0.0
        self.qualified = False

    def read(self, raw, now):
        self.stream.feed(raw, now)
        d = self.stream.view(now)
        if d is None or d['build'] != self.expected_build:
            self.gesture = None
            self.progress = 0.0
            self.qualified = False
            return None, False
        key = (d['boot'], d['build'], d['sample'])
        new = key != self.last_key
        if new:
            self.last_key = key
            self.track(d, now)
        return d, new

    def track(self, d, now):
        # Advisory progress from observed samples, never permission to ARM.
        identity = (d['boot'], d['session'], d['generation'])
        if not (d['valid'] and d['phase'] == 3 and d['mode'] == 1 and not d['fault'] and all(d[k] == 0 for k in AXES) and d['buttons'] in (0, 1)):
            self.gesture = None
            self.progress = 0.0
            self.qualified = False
            return
        old = self.gesture
        contiguous = old is not None and old[0] == identity and 0 < now-old[1] <= .25 and 0 < ((d['ms']-old[2]) & 0xffffffff) <= 250
        held = d['buttons'] == 1
        if not contiguous:
            self.qualified = False
            self.progress = 0.0
        elif not held:
            self.progress = min(.5, self.progress + now-old[1]) if not old[3] else 0.0
            self.qualified = self.progress >= .5
        elif self.qualified:
            self.progress = min(1.5, self.progress + now-old[1]) if old[3] else .5
        else:
            self.progress = 0.0
        self.gesture = (identity, now, d['ms'], held)


class Recorder:
    def __init__(self, out, port, expected_build=BUILD):
        out.mkdir(parents=True, exist_ok=True)
        self.folder = Path(mkdtemp(prefix='Butterfly_V2_', dir=out))
        self.start = time.monotonic()
        self.port = port
        self.expected_build = expected_build
        self.lifecycle = None
        self.rows = self.samples = 0
        self.events = {}
        self.modes = {}
        self.last_state = None
        self.max_age = None
        self.last_flush = self.start
        self.error = None
        self.closed = False
        self.f = (self.folder/'observations.csv').open('x', newline='', encoding='utf-8')
        self.csv = csv.DictWriter(self.f, fieldnames=('utc','elapsed_s','event',*FIELDS,*PWM_FIELDS))
        self.csv.writeheader()

    def record(self, event, d=None, pwm=None):
        if self.closed or self.error or self.rows >= LIMIT:
            return
        now = time.monotonic()
        try:
            row = dict(utc=datetime.now(timezone.utc).isoformat(), elapsed_s=round(now-self.start, 3), event=event)
            if d is not None:
                row.update({k:d[k] for k in FIELDS})
                if pwm is not None:
                    row.update({k:pwm[k] for k in PWM_FIELDS})
            self.csv.writerow(row)
            self.rows += 1
            self.events[event] = self.events.get(event, 0)+1
            if d is not None:
                self.samples += 1
                mode = MODES[d['mode']]
                self.modes[mode] = self.modes.get(mode, 0)+1
                if d['age'] != 0xffffffff:
                    self.max_age = max(self.max_age or 0, d['age'])
            if now-self.last_flush >= 1:
                self.f.flush()
                self.last_flush = now
        except (OSError, ValueError) as exc:
            self.error = type(exc).__name__

    def observe(self, status, d, new, pwm=None):
        if status != self.last_state:
            self.record(status)
            self.last_state = status
        if new and d is not None:
            # Transition events refer to observations, not reconstructed RF events.
            old = self.lifecycle
            key = (d['boot'], d['session'], d['mode'], d['reason'])
            if old is None:
                self.record('RX_FIRST_OBSERVED')
            elif old[0] != key[0]:
                self.record('RX_BOOT_CHANGED')
            elif old[1] != key[1]:
                self.record('SESSION_CLOSED' if not key[1] else 'SESSION_BOUND' if not old[1] else 'SESSION_REPLACED')
            if old != key and d['mode'] == 4:
                self.record('RX_STOP_REASON_' + REASONS[d['reason']])
            if old != key and d['reason'] == 14:
                self.record('RX_RECOVERED')
            self.lifecycle = key
            self.record('SAMPLE', d, pwm)

    def finish(self):
        if self.closed:
            return None
        self.closed = True
        self.f.close()
        summary = dict(schema='BUTTERFLY_V2_OBSERVATION', expected_build=self.expected_build, port=self.port,
                       elapsed_s=round(time.monotonic()-self.start,3), rows=self.rows, samples=self.samples,
                       events=self.events, modes=self.modes, max_observed_age_ms=self.max_age,
                       recording_limit=LIMIT, truncated=self.rows>=LIMIT, error=self.error,
                       pwm_model='Host-only 333 Hz / 1520 us reference; +/-200 us demo amplitude; not measured PWM or approved travel.',
                       limitation='Host observations only; not RF delivery, continuous ARM, STOP latency or firmware safety qualification.')
        (self.folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
        archive = self.folder.with_suffix('.zip')
        with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
            for name in ('summary.json','observations.csv'):
                z.write(self.folder/name,name)
        return archive


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port', default='COM3')
    p.add_argument('--expected-build', default=BUILD, help='Exact deployed RX firmware commit; never auto-admit unknown firmware')
    p.add_argument('--out', type=Path, default=Path.home()/'BioButterfly_Logs')
    args = p.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', args.expected_build):
        p.error('--expected-build must be an exact 40-character lowercase Git SHA')
    import serial
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.title('BioButterfly V2 | RX virtual + PWM preview')
    root.geometry('980x800')
    root.minsize(820,720)
    root.configure(bg='#101e2d')
    style = ttk.Style(root)
    style.configure('TProgressbar', thickness=12)
    obs = Observation(args.expected_build)
    preview = Preview()
    try:
        rec = Recorder(args.out,args.port,args.expected_build)
    except OSError as exc:
        rec = None
        print('Recording unavailable:',type(exc).__name__,flush=True)
    h = None
    last_open = -10.0
    def label(parent, text='', size=12, color='#cbd5e1', **kw):
        return tk.Label(parent,text=text,font=('Segoe UI',size),bg='#101e2d',fg=color,**kw)
    label(root,'BIOBUTTERFLY  /  V2',21,'#e2e8f0').pack(pady=(10,1))
    status = label(root,'UNKNOWN',15,'#fbbf24')
    status.pack()
    detail = label(root,'',10)
    detail.pack()
    panel = tk.Frame(root,bg='#101e2d'); panel.pack(fill='both',expand=True,padx=14,pady=6)
    panel.columnconfigure(0,weight=1);panel.columnconfigure(1,weight=2);panel.rowconfigure(0,weight=1)
    controls = tk.Frame(panel,bg='#101e2d'); controls.grid(row=0,column=0,sticky='nsew',padx=(0,10))
    axis_labels = {}
    for k in AXES:
        label(controls,k.upper(),11).pack(anchor='w')
        bar = ttk.Progressbar(controls,maximum=2000,value=1000)
        bar.pack(fill='x')
        val = label(controls,'--',11);val.pack(anchor='e')
        axis_labels[k]=(bar,val)
    buttons_frame=tk.Frame(controls,bg='#101e2d');buttons_frame.pack(pady=8)
    buttons={}
    for i,k in enumerate(BUTTONS):
        w=label(buttons_frame,k+' --',11,width=7,relief='groove');w.grid(row=i//3,column=i%3,padx=2,pady=2);buttons[k]=w
    canvas=tk.Canvas(panel,bg='#172c40',highlightthickness=0);canvas.grid(row=0,column=1,sticky='nsew')
    arm=label(root,'ARM: wait for valid neutral input',11);arm.pack()
    armbar=ttk.Progressbar(root,maximum=1500);armbar.pack(fill='x',padx=35,pady=3)
    output=label(root,'Requested -- / Effective --',12);output.pack()
    pwmtext=label(root,'PWM PREVIEW — UNKNOWN',11);pwmtext.pack()
    scope=tk.Canvas(root,height=109,bg='#172c40',highlightthickness=0);scope.pack(fill='x',padx=14,pady=3)
    logstatus=label(root,'Recording...',10);logstatus.pack(pady=3)
    label(root,'USB-only / virtual illustration — not flight simulation / no commands to RX',10).pack(pady=(0,8))

    def tick():
        nonlocal h,last_open
        now=time.monotonic()
        if h is None and now-last_open>=1:
            last_open=now
            candidate=None
            try:
                candidate=serial.Serial(port=None,baudrate=115200,timeout=0,write_timeout=0)
                candidate.dtr=False;candidate.rts=False;candidate.port=args.port;candidate.open()
                h=candidate;obs.reset()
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
                h=None;obs.reset()
        state='DISCONNECTED' if h is None else 'UNKNOWN / STALE' if d is None else 'LIVE'
        pwm=preview.update(d,now)
        if rec:rec.observe(state,d,new,pwm)
        pwmtext.config(text=f"PWM PREVIEW ONLY | L {pwm['sim_left_us']} us / R {pwm['sim_right_us']} us | flap {pwm['sim_flap_hz']:.2f} Hz" if pwm['sim_pwm_state']=='SIM_ACTIVE' else "PWM PREVIEW ONLY | "+pwm['sim_pwm_state']+" — no pulse")
        draw_scope(scope,pwm)
        valid=d is not None and d['valid']
        if d is None:
            status.config(text=state,fg='#fbbf24');detail.config(text=args.port+' | no fresh RX sample')
        else:
            mode=MODES[d['mode']]
            link='READY' if d['phase']==3 else 'WAITING FOR TX'
            age='--' if d['age']==0xffffffff else str(d['age'])+' ms'
            status.config(text=mode+' | '+link,fg='#f87171' if d['fault'] or d['mode']==4 else '#5eead4' if d['phase']==3 else '#fbbf24')
            detail.config(text=f"{args.port} | age {age} | reason {REASONS[d['reason']]} | fault {d['fault']} | history {d['exhausted']} | observer drop {d['drops']}")
        for k,(bar,val) in axis_labels.items():
            bar['value']=d[k]+1000 if valid else 1000;val.config(text=f'{d[k]:+d}' if valid else '-- UNKNOWN')
        for i,k in enumerate(BUTTONS):
            pressed=bool(d['buttons']&(1<<i)) if valid else False
            buttons[k].config(text=k+(' ON' if pressed else ' OFF') if valid else k+' --',fg='#5eead4' if pressed else '#cbd5e1')
        armbar['value']=obs.progress*1000 if valid else 0
        if d is not None and d['mode']==4:
            hint='RX STOP: release all buttons and center sticks; wait for DISARMED' if d['reason']==6 else 'RX FAILSAFE: '+REASONS[d['reason']]+'; no automatic ARM'
        elif d is None or not valid:
            hint='ARM: waiting for fresh valid input'
        elif d['mode']!=1:
            hint='RX '+MODES[d['mode']]
        elif obs.qualified and d['buttons']==1:
            hint='ARM estimate: release B1 (RX decides)' if obs.progress>=1.5 else 'ARM estimate: keep holding B1'
        elif obs.qualified:
            hint='ARM: hold only B1 for about 2 seconds, then release'
        else:
            hint='ARM: center sticks and release all buttons'
        arm.config(text=hint)
        output.config(text=f"Requested {d['rt']}/{d['rs']} | Effective {d['et']}/{d['es']} | enable {d['enable']}" if d is not None else 'Requested -- | Effective -- | UNKNOWN')
        if rec:logstatus.config(text=f'Samples saved: {rec.samples} | '+('RECORDING ERROR' if rec.error else 'LIMIT REACHED' if rec.rows>=LIMIT else 'auto-export ZIP on exit'))
        else:logstatus.config(text='Recording unavailable — viewer only')
        canvas.delete('all');w=max(1,canvas.winfo_width());height=max(1,canvas.winfo_height())
        enabled=pwm['sim_pwm_state']=='SIM_ACTIVE'
        cx=w/2;cy=height*.48
        for side in (-1,1):
            pulse=pwm['sim_left_us' if side<0 else 'sim_right_us']
            span=min(w*.39,height*.45)*(.65+.25*(-side)*(pulse-CENTER_US)/DEMO_AMPLITUDE_US if enabled else .65)
            for y,scale,col in ((-.18,1,'#32b8c6'),(.20,.72,'#17849b')):
                x=cx+side*span*scale;yy=cy+y*height
                canvas.create_polygon(cx,cy,x,yy-height*.15,x,yy+height*.10,cx+side*12,cy+height*.08,smooth=True,fill=col,outline='#9ce7e8',width=2)
        canvas.create_oval(cx-8,cy-height*.16,cx+8,cy+height*.16,fill='#dbeafe',outline='')
        canvas.create_text(w/2,height*.9,text='ACTIVE' if enabled else 'STATIONARY / UNKNOWN' if d is None else 'STATIONARY',fill='#e2e8f0',font=('Segoe UI',12))
        root.after(50,tick)

    def close():
        if h is not None:
            try:h.close()
            except OSError:pass
        if rec:
            try:print('RESULT:',rec.finish(),flush=True)
            except (OSError,ValueError) as exc:print('Export failed:',type(exc).__name__,'CSV folder:',rec.folder,flush=True)
        root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)
    tick();root.mainloop()


if __name__=='__main__':
    main()
