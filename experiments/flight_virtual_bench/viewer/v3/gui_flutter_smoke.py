"""Fake serial GUI: active rejection, STOP-only profile apply, ZIP segment provenance."""
import json, tempfile, time, zipfile
from pathlib import Path
import tkinter as tk
from app import live
from model import Profile
from flutter import FlutterProfile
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
            if self.n==5:tk._default_root.after_idle(self.attempt_active)
            if self.n==12:tk._default_root.after_idle(self.attempt_stop)
            return wire(self.n) if self.n<10 else wire(self.n,mode=4,reason=6,valid=0,enable=0,et=0)
        def write(self,*args):raise AssertionError('write forbidden')
        def close(self):pass
        def attempt_active(self):
            root=tk._default_root
            next(w for w in root.winfo_children() if isinstance(w,tk.Button) and w.cget('text')=='Simulation settings').invoke()
            self.win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
            next(w for w in self.win.winfo_children() if isinstance(w,tk.Button) and w.cget('text')=='Load FLUTTER preset').invoke()
            self.button=next(w for w in self.win.winfo_children() if isinstance(w,tk.Button) and w.cget('text')=='Apply simulation profile')
            self.button.invoke();self.outcomes.append(self.win.nametowidget('feedback').cget('text'))
        def attempt_stop(self):
            self.button.invoke();self.outcomes.append(self.win.nametowidget('feedback').cget('text'))


with tempfile.TemporaryDirectory() as d:
    live('FAKE',Path(d),Profile(),Fake,1900)
    assert len(Fake.Serial.outcomes)==2,Fake.Serial.outcomes
    assert Fake.Serial.outcomes[0].startswith('REJECTED:'),Fake.Serial.outcomes
    assert Fake.Serial.outcomes[1].startswith('APPLIED:'),Fake.Serial.outcomes
    summaries=[]
    for p in Path(d).glob('*.zip'):
        with zipfile.ZipFile(p) as z:
            assert z.testzip() is None
            summaries.append(json.loads(z.read('summary.json')))
    assert sorted(s['profile']['algorithm'] for s in summaries)==['flutter','legacy']
    assert sum(s['events'].get('PROFILE_APPLIED',0) for s in summaries)==1
    print('GUI TUNING PASS',Fake.Serial.outcomes,'two ZIP algorithms legacy/flutter')
