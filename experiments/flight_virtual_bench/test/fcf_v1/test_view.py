import zlib
from virtual_butterfly import parse, Stream

def frame(sample=1, ms=100, boot='0000000000000001', **changes):
    v=dict(sample=sample,ms=ms,phase=3,session=2,generation=1,seq=1,age=10,mode=3,reason=5,flags=7,valid=1,lx=0,ly=500,rx=-200,ry=0,buttons=0,rt=500,rs=-200,et=500,es=-200,enable=1,fault=0,exhausted=0,drops=0,radio=1)
    v.update(changes); body=('VCO1,'+boot+','+'a'*40+','+','.join(map(str,v.values()))).encode();return body+b','+('%08x'%zlib.crc32(body)).encode()+b'\n'
assert parse(frame().strip())['et']==500
s=Stream();b=frame();s.feed(b[:31],0);s.feed(b[31:],0.01);assert s.view(0.01) is None
s.feed(frame(2,200),0.11);assert s.view(.12)['sample']==2;assert s.view(.62) is None
s.feed(frame(3,300,boot='0000000000000002'),.2);assert s.view(.2) is None
s.feed(frame(4,400,boot='0000000000000002'),.3);assert s.view(.3)
s.feed(frame(4,400,boot='0000000000000002'),.31);assert s.view(.31) is None
for kw in ({'et':501},{'mode':1},{'fault':1},{'age':450},{'buttons':64},{'lx':1001},{'enable':0},{'flags':1},{'radio':0},{'seq':0}):
    try:parse(frame(**kw).strip());raise AssertionError(kw)
    except ValueError:pass
try:parse(frame().strip()[:-1]+b'0');raise AssertionError('crc')
except ValueError:pass
s.feed(b'x'*400+b'\n',.4);assert s.view(.4) is None
s=Stream();s.feed(frame(age=400),0);s.feed(frame(2,200,age=400),.1);assert s.view(.12);assert s.view(.16) is None
print('viewer parser/stream checks PASS')
