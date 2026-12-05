from monitor import Monitor
s='FC_RX_STATE ms=100 known=1 session=12345678 generation=2 last_seq=7 age=0 mode=3 reason=5 enable=1 flags=7 requested=650,500 effective=650,500'
m=Monitor(0x12345678)
assert m.feed('RX',s,0)
assert m.feed('RX','FC_RX_INPUT ms=100 valid=1 axes=0,-650,-500,0 buttons=0001 last_seq=7',0)
assert m.feed('TX','FC_TX ms=90 valid=1 axes=0,-600,-400,0 buttons=0000 slot=8',10)
assert 'ACTIVE' in m.render(449) and 'B1=ON' in m.render(449)
assert m.view('RX',450) is None and 'effective=0,0' in m.render(450)
assert not m.feed('RX',s.replace('12345678','12345679'),500)
assert m.view('RX',500) is None
assert not m.feed('RX',s.replace('flags=7','flags=1'),501)
assert not m.feed('RX',s.replace('mode=3','mode=1'),502)
assert not m.feed('TX',s,503)
assert not m.feed('RX','FC_RX_INPUT ms=101 valid=0 axes=0,0,1,0 buttons=0000 last_seq=7',504)
assert m.feed('RX',s.replace('ms=100','ms=200'),505)
assert not m.feed('RX',s.replace('generation=2','generation=1').replace('ms=100','ms=201'),506)
assert not m.feed('RX',s.replace('generation=2','generation=1').replace('ms=100','ms=202'),507)
print('MONITOR fixture PASS: stale449/450, wrong session, unsafe state, wrong source, invalid sample, reverse generation; no serial')
