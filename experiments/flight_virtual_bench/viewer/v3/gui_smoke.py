import time,tempfile,zipfile,csv,io,json
from pathlib import Path
from app import live
from model import Profile
from test_v3 import wire
class Fake:
    class SerialException(OSError):pass
    class Serial:
        def __init__(self,**kw):self.n=0;self.at=0;self.dtr=True;self.rts=True
        def open(self):assert not self.dtr and not self.rts;self.at=time.monotonic()-.1
        def read(self,n):
            t=time.monotonic()
            if t-self.at<.1:return b''
            self.at=t;self.n+=1
            return wire(self.n) if self.n<10 else wire(self.n,mode=4,reason=6,valid=0,enable=0,et=0)
        def write(self,*a):raise AssertionError('write forbidden')
        def close(self):pass
with tempfile.TemporaryDirectory() as d:
    for _ in range(2):
        live('FAKE',Path(d),Profile(),Fake,1800)
    paths=list(Path(d).glob('*.zip'));assert len(paths)==2
    for p in paths:
        with zipfile.ZipFile(p) as z:
            assert z.testzip() is None
            s=json.loads(z.read('summary.json'));assert s['modes']['ACTIVE']>0 and s['modes']['FAILSAFE_STOP']>0 and s['model_active_rows']>0
            rows=list(csv.DictReader(io.StringIO(z.read('observations.csv').decode())))
            assert all(not x['left_pwm_us'] for x in rows if x['event']=='SAMPLE' and x['mode']=='4')
            print('GUI SMOKE PASS',s['modes'],s['model_active_rows'])
