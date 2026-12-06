from monitor import Monitor

def line(ms,mode=3,age=100,gen=2,sid=0x12345678):
    return f'FC_RX_STATE ms={ms} known=1 session={sid:08X} generation={gen} last_seq=7 age={age} mode={mode} reason=5 enable={int(mode==3)} flags=7 requested=650,500 effective='+('650,500' if mode==3 else '0,0')
for mode in (2,3):
    m=Monitor(0x12345678);s=line(100,mode)
    assert m.feed('RX',s,0)
    for t in (1,100,200,349): assert not m.feed('RX',s,t)
    assert m.view('RX',349).age==449
    assert m.view('RX',350) is None and 'STATE UNKNOWN' in m.render(350)
    assert not m.feed('RX',s,400) and m.view('RX',400) is None
    assert m.feed('RX',line(101,mode,0),401) and m.view('RX',401).age==0
    assert not m.feed('RX',line(102,mode,0,1),402) and m.view('RX',402) is None
    assert not m.feed('RX',line(103,mode,0,1),403)
    assert m.feed('RX',line(104,mode,0,3),404)
    assert not m.feed('RX',line(105,mode,0,3,0x12345679),405)
    assert not m.feed('RX',line(100,mode,0,3),406)
    m.admit_session(0x12345679)
    assert m.view('RX',406) is None and m.feed('RX',line(0,mode,0,1,0x12345679),407)
m=Monitor(0x12345678);assert m.feed('RX',line(0xfffffffe),0);assert m.feed('RX',line(1),3)
assert not m.feed('RX',line(0xfffffffe),4)
assert m.feed('RX',line(2),5)
i='FC_RX_INPUT ms=10 valid=1 axes=0,-650,-500,0 buttons=0001 last_seq=7'
assert m.feed('RX',i,5) and not m.feed('RX',i,400)
assert m.inputs['RX'][0]==5
print('R1 MONITOR PASS duplicate timestamps, both armed age449/450, reverse gen/time, wrap, explicit lifecycle, input duplicate')
