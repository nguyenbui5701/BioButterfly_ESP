import hashlib,struct,tempfile,unittest
from pathlib import Path
import qualify_i2 as q
import i3_verify as v
import operator_held as op

def prefix(seq,axes=(0,0,0,0),bits=0,gen=2,sid=7):
    w=bytearray(80);w[:4]=b'\x7e\xb3\x01\x05';w[4:20]=b'a'*16;w[20:36]=b'b'*16;struct.pack_into('<QI',w,36,gen,seq);w[48:52]=b'\x7e\xb2\x01\x01';struct.pack_into('<II',w,52,sid,seq);w[60:64]=b'\x04\x06\x03\x00';struct.pack_into('<4hH',w,64,*axes,bits);return w.hex()
def snapshot(ms,seq,mode=1,ax=(0,0),gen=2,sid=7,age=0,role='RX'):
    return f'FC_{role}_STATE ms={ms} known=1 session={sid:08X} generation={gen} last_seq={seq} age={age} mode={mode} reason=5 enable={int(mode==3)} flags=7 requested={ax[0]},{ax[1]} effective={ax[0]},{ax[1]}'
def frame(role,rows,states,extra=(),base=None,after=None):
    base=base or dict(scheduled=0,skipped=0,sent=2,mac_ok=2,invalid=0,pause=0,max_loop=2,trace_overflow=0,fault=0,pending=0)
    n=sum(x[1] for x in rows);sent=sum(x[3]=='S' for x in rows);skip=n-sent
    after=after or {**base,'scheduled':n,'skipped':skip,'sent':base['sent']+sent,'mac_ok':base['mac_ok']+sent}
    def status(d,phase):return f'FC_STATUS role={role} phase={phase} '+' '.join(f'{k}={x}' for k,x in d.items())
    lines=[status(base,3),f'FC_CAPTURE role={role} ms=0',*states,*extra,f'FC_END role={role} ms=11000',status(after,0),f'FC_TRACE_BEGIN role={role} count={len(rows)} overflow=0']
    for slot,c,ms,o,p in rows:lines.append(f'FC_TRACE role={role} slot={slot} count={c} ms={ms} outcome={o} prefix={p}')
    lines.append(f'FC_TRACE_END role={role} count={len(rows)} overflow=0');return ('\n'.join(lines)+'\n').encode()
def normal_fixture():
    tx=[];rx=[];states=[]
    for i in range(201):
        seq=i+1;ms=i*50;a=(0,0,0,0);bits=0;mode=1
        if 12<=i<34:bits=1
        elif 34<=i<60:mode=2
        elif 60<=i<100:a=(0,-600,-500,0);mode=3
        elif 100<=i<150:a=(0,-500,500,0);mode=3
        elif i>=150:mode=2
        p=prefix(seq,a,bits);tx.append((seq,1,ms,'S',p));rx.append((seq,1,ms+1,'R',p))
        if i%4==0:states.append(snapshot(ms+5,seq,mode,(max(0,-a[1]),-a[2]) if mode==3 else (0,0)))
    return tx,rx,states
class Tests(unittest.TestCase):
    def test_image_checksum_and_digest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.bin';h=bytearray(24);h[0:4]=bytes((0xe9,1,2,0x20));h[23]=1;data=bytearray(256);data[:4]=bytes.fromhex('3254cdab');data[112:124]=b'v4.4.7-dirty';x=bytes(h)+struct.pack('<II',0x3f400020,len(data))+data;c=0xef
            for b in data:c^=b
            x+=b'\0'*((15-len(x))%16)+bytes([c]);p.write_bytes(x+hashlib.sha256(x).digest());self.assertTrue(q.image(p,True,0)['appended_digest_valid']);p.write_bytes(p.read_bytes()[:-1]+b'x');self.assertRaises(RuntimeError,q.image,p,True,0)
    def test_partition(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'p';x=struct.pack('<HBBII16sI',0x50aa,0,16,0x10000,0x200000,b'app0',0);p.write_bytes(x+b'\xeb\xeb'+b'\xff'*14+hashlib.md5(x).digest()+b'\xff'*32);self.assertEqual(q.partition(p)[0]['size'],0x200000);p.write_bytes(p.read_bytes()[:40]+b'x'*56);self.assertRaises(RuntimeError,q.partition,p)
    def test_normal(self):
        t,r,s=normal_fixture();a=v.capture(frame('TX',t,[snapshot(5,1,role='TX')]),'TX');b=v.capture(frame('RX',r,s),'RX');z=v.reconcile(a,b,True);self.assertEqual(z['exact_R'],201);self.assertEqual(z['slots'],201)
    def test_bad_role(self):
        t,r,s=normal_fixture();r[0]=(*r[0][:3],'S',r[0][4]);self.assertRaises(ValueError,v.capture,frame('RX',r,s),'RX')
    def test_payload(self):
        t,r,s=normal_fixture();r[1]=(*r[1][:4],prefix(2,(0,1,0,0)));self.assertRaises(ValueError,v.reconcile,v.capture(frame('TX',t,[snapshot(5,1,role='TX')]),'TX'),v.capture(frame('RX',r,s),'RX'),True)
    def test_extra(self):
        t,r,s=normal_fixture();r.append((202,1,10060,'R',prefix(202)));self.assertRaises(ValueError,v.reconcile,v.capture(frame('TX',t,[snapshot(5,1,role='TX')]),'TX'),v.capture(frame('RX',r,s),'RX'),True)
    def test_missing_slot(self):
        t,r,s=normal_fixture();t.pop(30);self.assertRaises(ValueError,v.reconcile,v.capture(frame('TX',t,[snapshot(5,1,role='TX')]),'TX'),v.capture(frame('RX',r,s),'RX'),True)
    def test_duplicate(self):
        m=v.Monitor(7);x=snapshot(1,1,3,(500,0),age=100);self.assertTrue(m.feed('RX',x,0));self.assertFalse(m.feed('RX',x,200));self.assertEqual(m.view('RX',349)['age'],449);self.assertIsNone(m.view('RX',350))
    def test_no_exact_live_sequence(self):
        m=v.Monitor(7);self.assertTrue(m.feed('TX',snapshot(5,1,role='TX'),0));self.assertTrue(m.feed('RX',snapshot(7,2),3));self.assertIn('DISARMED',m.render(3))
    def test_wrap(self):self.assertEqual(v.delta(2,0xfffffffe),4);self.assertRaises(ValueError,v.delta,1,2)
    def test_bad_raw(self):
        t,r,s=normal_fixture();x=frame('RX',r,s);self.assertRaises(ValueError,v.capture,x[:-1],'RX');self.assertRaises(ValueError,v.capture,x.replace(b'overflow=0',b'overflow=1',1),'RX')
    def test_gesture(self):
        t,r,s=normal_fixture();a=v.capture(frame('TX',t,[snapshot(5,1,role='TX')]),'TX');b=v.capture(frame('RX',r,s),'RX');z=v.reconcile(a,b,True);b['events']['FC_TRANSITION']=[dict(reason=4,mode=2,session=7,ms=1702,safe_ms=1703,last_seq=35)];self.assertEqual(v.gestures(b,z)['ARM_gestures'],1);z['matched'][20]['p']['bits']=0;self.assertRaises(ValueError,v.gestures,b,z)
    def test_operator_order(self):
        c=op.Cursor();self.assertEqual(c.next(),'admission');c.complete('admission',True);self.assertRaises(RuntimeError,c.complete,'normal',True);self.assertRaises(RuntimeError,c.complete,'calibration',True)
    def test_status_fault(self):
        t,r,s=normal_fixture();x=frame('RX',r,s);self.assertRaises(ValueError,v.capture,x.replace(b'max_loop=2',b'max_loop=11',1),'RX')
    def test_hold(self):
        with tempfile.TemporaryDirectory() as d:self.assertRaises(FileNotFoundError,v.verify,Path(d))
if __name__=='__main__':unittest.main(verbosity=2)
