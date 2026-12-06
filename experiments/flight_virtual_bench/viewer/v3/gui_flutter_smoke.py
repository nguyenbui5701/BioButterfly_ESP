"""GUI preset dropdown, pending/running separation, guarded apply and evidence."""
import json, tempfile, time, zipfile
from pathlib import Path
import tkinter as tk
from app import live
from flutter import preset
from test_v3 import wire


class Fake:
    class SerialException(OSError):pass
    class Serial:
        outcomes=[]
        def __init__(self,**kw):self.n=0;self.at=0;self.dtr=True;self.rts=True
        def open(self):assert not self.dtr and not self.rts;self.at=time.monotonic()-.1
        def read(self,n):
            now=time.monotonic()
            if now-self.at<.1:return b''
            self.at=now;self.n+=1
            actions={5:self.active,12:self.sport,14:self.hover,16:self.cruise,18:self.custom,20:self.legacy,22:self.flutter}
            if self.n in actions:tk._default_root.after_idle(actions[self.n])
            return wire(self.n) if self.n<10 else wire(self.n,mode=4,reason=6,valid=0,enable=0,et=0)
        def write(self,*args):raise AssertionError('write forbidden')
        def close(self):pass
        def label(self,name):return self.win.nametowidget(name).cget('text')
        def select(self,row,name):
            menu=next(w for w in self.win.grid_slaves(row=row,column=1) if isinstance(w,tk.OptionMenu))
            menu.nametowidget(menu.cget('menu')).invoke(name)
        def check(self,base,gain,boost,pitch):
            assert base in self.label('pending_profile'),self.label('pending_profile')
            for key,v in (('gain',gain),('boost',boost),('pitch',pitch)):
                assert float(self.win.nametowidget(key).get())==v,(key,v)
        def apply(self,name):
            self.button.invoke();msg=self.label('feedback')
            assert msg.startswith('APPLIED:'),msg
            assert name in self.label('running_profile'),self.label('running_profile')
            assert 'SELECTED (applied)' in self.label('pending_profile')
            assert any(isinstance(w,tk.Label) and w.cget('text')==self.label('running_profile') for w in tk._default_root.winfo_children())
            self.outcomes.append(name)
        def active(self):
            root=tk._default_root
            next(w for w in root.winfo_children() if isinstance(w,tk.Button) and w.cget('text')=='Simulation settings').invoke()
            self.win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
            self.button=next(w for w in self.win.winfo_children() if isinstance(w,tk.Button) and w.cget('text')=='Apply simulation profile')
            self.select(15,'Sport');self.check('Sport',2.2,.18,96.)
            assert 'SELECTED (not applied)' in self.label('pending_profile')
            assert 'Cruise' in self.label('running_profile')
            self.button.invoke();assert self.label('feedback').startswith('REJECTED:')
            assert 'Cruise' in self.label('running_profile')
            self.outcomes.append('ACTIVE rejected')
        def sport(self):self.apply('Sport')
        def hover(self):
            self.select(15,'Hover');self.check('Hover',.85,.24,84.);self.apply('Hover')
        def cruise(self):
            self.select(15,'Cruise');self.check('Cruise',1.15,.12,90.);self.apply('Cruise')
        def custom(self):
            e=self.win.nametowidget('gain');e.delete(0,'end');e.insert(0,'0.5')
            assert 'CUSTOM (Cruise)' in self.label('pending_profile')
            assert 'CUSTOM' not in self.label('running_profile')
            self.apply('CUSTOM (Cruise)')
        def legacy(self):
            self.select(13,'legacy');self.apply('Legacy')
        def flutter(self):
            self.select(15,'Hover');self.check('Hover',.85,.24,84.);self.apply('Hover')


with tempfile.TemporaryDirectory() as d:
    live('FAKE',Path(d),preset('Cruise'),Fake,3300)
    assert Fake.Serial.outcomes==['ACTIVE rejected','Sport','Hover','Cruise','CUSTOM (Cruise)','Legacy','Hover'],Fake.Serial.outcomes
    summaries=[]
    for p in Path(d).glob('*.zip'):
        with zipfile.ZipFile(p) as z:
            assert z.testzip() is None
            summaries.append(json.loads(z.read('summary.json')))
    assert len(summaries)==7,len(summaries)
    assert sum(s['events'].get('PROFILE_APPLIED',0) for s in summaries)==6
    actual=sorted((s['profile']['parameters'].get('flight_profile','legacy'),s['profile']['parameters']['gain']) for s in summaries)
    assert actual==sorted([('Cruise',1.15),('Sport',2.2),('Hover',.85),('Cruise',1.15),('Cruise',.5),('legacy',.2),('Hover',.85)]),actual
    assert sum('CUSTOM (Cruise)' in s['profile_display'] for s in summaries)==1
    print('GUI PROFILE PASS',Fake.Serial.outcomes,'7 CRC-clean ZIPs, 6 profile events')
