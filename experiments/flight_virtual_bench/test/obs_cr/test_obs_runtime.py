import unittest
from obs_runtime import *

BUILDS={'TX':'a'*40,'RX':'b'*40}
BOOTS={'TX':'1111111111111111','RX':'2222222222222222'}

def startup(role,boot=None):
    b=boot or BOOTS[role]
    return (banner(role,BUILDS[role])+f'\nFC_OBS_BOOT role={role} boot={b} ms=0\n').encode()

def local(boot=BOOTS['RX'],i=1,event='boot',ms=0,phase=0,sid=0,gen=0,last=0,age=MASK,mode=0,reason=0,enable=0,flags=1,req='0,0',eff='0,0'):
    return f'FC_OBS_LOCAL boot={boot} id={i} event={event} ms={ms} phase={phase} session={sid:08X} generation={gen} last_seq={last} age={age} mode={mode} reason={reason} enable={enable} flags={flags} requested={req} effective={eff}'

def remote(ms=10):
    return f'FC_TX_STATE ms={ms} known=1 session=00000001 generation=2 last_seq=3 age=0 mode=3 reason=5 enable=1 flags=7 requested=600,-20 effective=600,-20'

def active():return local(i=2,event='heartbeat',ms=10,phase=3,sid=1,gen=2,last=3,age=0,mode=3,reason=5,enable=1,flags=7,req='600,-20',eff='600,-20')

def state_prefix():
    w=bytearray(80);w[:4]=b'\x7e\xb3\x01\x06';w[4:20]=b'\x01'*16;w[20:36]=b'\x02'*16;w[36:44]=(2).to_bytes(8,'little');w[44:48]=(3).to_bytes(4,'little');w[48:52]=(1).to_bytes(4,'little');w[56:60]=MASK.to_bytes(4,'little');w[63]=1;return w.hex()

class Tests(unittest.TestCase):
    def base(self,script=()):
        f=FakeRunner(FakeTransport(script),BUILDS);f.phase('admit',0);f.lifecycle('TX','open',1);f.lifecycle('RX','open',2);f.bytes('TX','in',startup('TX'),3);f.bytes('RX','in',startup('RX'),4);f.bytes('RX','in',(local()+'\n').encode(),5);return f
    def test_boot_generation_zero(self):
        _,s=parse(local(),'RX');self.assertEqual((s['generation'],s['session'],s['effective']),(0,0,(0,0)))
        for bad in (local(gen=1),local(eff='1,0'),local(mode=1),local(sid=1)):
            with self.assertRaises(ValueError):parse(bad,'RX')
        m=Monitor();m.boot('RX',BOOTS['RX']);m.feed('RX','FC_OBS_LOCAL',s,0);self.assertIsNotNone(m.view('RX','FC_OBS_LOCAL',449_000_000));self.assertIsNone(m.view('RX','FC_OBS_LOCAL',450_000_000));self.assertIn('not observed zero',m.render(450_000_000))
    def test_info_repeat(self):
        f=self.base([('TX','info',[(7,'TX',(banner('TX',BUILDS['TX'])+'\n').encode())])]);v=f.command('TX','info',6);self.assertFalse(v['outstanding']);self.assertFalse(f.stopped)
        with self.assertRaises(ValueError):f.bytes('TX','in',(banner('TX',BUILDS['TX'])+'\n').encode(),8)
    def test_bad_command_terminal(self):
        f=self.base()
        with self.assertRaises(ValueError):f.command('RX','arm',6)
        self.assertTrue(f.stopped)
        with self.assertRaises(ValueError):f.command('TX','info',7)
        self.assertFalse(f.transport.writes)
    def test_missing_ack_terminal(self):
        f=self.base([('TX','info',[])])
        with self.assertRaises(ValueError):f.command('TX','info',6)
        self.assertTrue(f.stopped);self.assertEqual(f.transport.writes,[('TX','info')])
    def test_passive_prefix(self):
        p=prefix(state_prefix(),6);r={**p,'role':'TX','boot':'3333333333333333','reason':2};e={**p,'role':'RX','boot':BOOTS['RX']}
        args=(p['pair'],'TX',r['boot']);self.assertEqual(passive_outcome([r],[e],[],*args)['status'],'PASS');self.assertEqual(passive_outcome([r],[],[],*args)['status'],'INCONCLUSIVE');self.assertEqual(passive_outcome([], [e],[],*args)['status'],'INCONCLUSIVE')
        with self.assertRaises(ValueError):passive_outcome([r],[e],[r],*args)
    def test_tick_and_counter(self):
        b=BOOTS['RX'];v=f'FC_OBS_TICK boot={b} calls=7 max_us=10000 over=0 reversal=0 terminal=0 kinds=1,1,1,1,1,1,1';self.assertEqual(parse(v,'RX')[1]['max_us'],10000)
        for bad in (v.replace('10000','10001'),v.replace('calls=7','calls=8'),v.replace('over=0','over=1')):
            with self.assertRaises(ValueError):parse(bad,'RX')
    def test_reset_live_and_noise(self):
        f=self.base([('RX','obs witness',[(22,'RX',f'FC_OBS_WITNESS_START boot={BOOTS["RX"]} ms=10\n'.encode())])]);
        for i,s in enumerate(STAGES[1:6],6):f.phase(s,i)
        f.bytes('RX','in',(active()+'\n').encode(),19);f.bytes('TX','in',(remote()+'\n').encode(),20);f.command('RX','obs witness',21);f.lifecycle('TX','reset',23);f.lifecycle('TX','close',24);f.lifecycle('TX','open',25);v=f.bytes('TX','in',b'\x01boot noise\n'+startup('TX','3333333333333333'),26);self.assertEqual(len(v['losses']),1);self.assertEqual(v['resets'][0]['old_boot'],BOOTS['TX'])
        with self.assertRaises(ValueError):f.lifecycle('RX','close',27)
    def test_reset_without_contemporaneous_state(self):
        f=self.base([('RX','obs witness',[(22,'RX',f'FC_OBS_WITNESS_START boot={BOOTS["RX"]} ms=10\n'.encode())])]);
        for i,s in enumerate(STAGES[1:6],6):f.phase(s,i)
        f.command('RX','obs witness',21)
        with self.assertRaises(ValueError):f.lifecycle('TX','reset',23)
    def test_mutation(self):
        f=self.base();f.streams['RX','in']=f.streams['RX','in'].replace(b'BOOT',b'FAIL',1)
        with self.assertRaises(ValueError):f._check()
    def test_unsafe_close(self):
        f=self.base()
        with self.assertRaises(ValueError):f.lifecycle('RX','close',6)
    def test_independent_authority(self):
        m=Monitor();m.boot('RX',BOOTS['RX']);m.boot('TX',BOOTS['TX']);t,d=parse(active(),'RX');m.feed('RX',t,d,0);t,d=parse(remote(),'TX');m.feed('TX',t,d,100_000_000);self.assertIsNone(m.view('RX','FC_OBS_LOCAL',450_000_000));self.assertIsNotNone(m.view('TX','FC_TX_STATE',450_000_000))

if __name__=='__main__':unittest.main(verbosity=2)
