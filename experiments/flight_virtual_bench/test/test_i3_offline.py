import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from i3_held import traces,normal

def wire(seq):
    body=struct.pack('<HBBIIBBHhhhhHH',0xb27e,1,1,7,seq,4,6,3,0,-500,0,0,0,0)
    return struct.pack('<HBB16s16sQI32s',0xb37e,1,5,b'1'*16,b'2'*16,1,seq,body).hex()
with TemporaryDirectory() as d:
    tx=Path(d)/'tx';rx=Path(d)/'rx';a=['FC_TRACE_BEGIN role=TX count=200 overflow=0'];b=['FC_TRACE_BEGIN role=RX count=190 overflow=0']
    for seq in range(1,201):
        a.append(f'FC_TRACE role=TX slot={seq} count=1 ms={seq*50} outcome=S prefix={wire(seq)}')
        if seq<=190:b.append(f'FC_TRACE role=RX slot={seq} count=1 ms={seq*50+1} outcome=R prefix={wire(seq)}')
    a.append('FC_TRACE_END role=TX count=200 overflow=0');b.append('FC_TRACE_END role=RX count=190 overflow=0');tx.write_text('\n'.join(a)+'\n',encoding='ascii');rx.write_text('\n'.join(b)+'\n',encoding='ascii');ta=traces(tx,'TX');ra=traces(rx,'RX');assert normal(ta,ra,1,200)['ratio']==0.95
    for bad in (ra[:-1],ra+[ra[0]]):
        try:normal(ta,bad,1,200)
        except ValueError:pass
        else:raise AssertionError('invalid trace admitted')
print('OFFLINE TRACE fixture PASS: 190/200, 189/200 rejected, duplicate rejected; no hardware')
