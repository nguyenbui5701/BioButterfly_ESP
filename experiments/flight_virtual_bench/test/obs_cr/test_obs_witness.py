import copy
import unittest
from obs_runtime import parse
from obs_witness import verify_witness


def fixture(role):
    peer='RX' if role=='TX' else 'TX';kind=6 if role=='TX' else 5
    old='1111111111111111';pb='2222222222222222';new='3333333333333333'
    lines=[]
    def add(tag,who,boot,i,data,**kw):
        x=dict(direction='in',tag=tag,role=who,boot=boot,journal_index=i,start=i*1000,data=data,**kw);lines.append(x);return x
    def status(who,boot,i,phase,total=0,rejected=0):
        counts=[0]*78;counts[(kind-1)*13+2]=rejected
        return add('FC_STATUS',who,boot,i,dict(phase=phase,pending=0),diagnostics=dict(log=dict(lost=0),auth=dict(pending=0,auth=rejected),emit=dict(total=total,pending=0,stored=0,active=0),kind_values=counts))
    def wire(seq):
        w=bytearray(80);w[:4]=bytes((0x7e,0xb3,1,kind));w[4:36]=bytes(range(1,33));w[36:44]=(2).to_bytes(8,'little');w[44:48]=seq.to_bytes(4,'little')
        if kind==6:w[48:52]=(1).to_bytes(4,'little');w[56:60]=(0xffffffff).to_bytes(4,'little');w[63]=1
        else:w[48:52]=b'\x7e\xb2\x01\x01';w[52:56]=(1).to_bytes(4,'little');w[56:60]=seq.to_bytes(4,'little');w[60:64]=b'\x04\x06\x03\x00'
        return w.hex()
    add('FC_CAPTURE',role,old,1,{});add('FC_CAPTURE',peer,pb,2,{})
    status(peer,pb,3,3,7);add('FC_OBS_WITNESS_START',peer,pb,4,dict(ms=100))
    def emit(i,n,ms,seq):
        _,d=parse(f'FC_OBS_EMIT boot={pb} id={n} sent_ms={ms} mac_ms={ms+1} prefix={wire(seq)}',peer);return add('FC_OBS_EMIT',peer,pb,i,d)
    emit(5,8,110,1);reset=dict(index=6,old_boot=old,peer_boot=pb,session=1,generation=2)
    boot=add('FC_OBS_BOOT',role,new,7,{})
    add('FC_OBS_LOCAL' if peer=='RX' else 'FC_TX',peer,pb,8,dict(ms=120))
    emit(9,9,125,2)
    _,d=parse(f'FC_OBS_REJECT boot={new} id=1 arrival=4 decision_ms=5 phase=0 kind={kind} reason=2 prefix={wire(2)}',role)
    add('FC_OBS_REJECT',role,new,10,d);status(role,new,11,0,rejected=1)
    add('FC_OBS_WITNESS_END',peer,pb,12,dict(ms=140));add('FC_END',peer,pb,13,{});status(peer,pb,14,0,9);add('FC_TRACE_END',peer,pb,15,{})
    return lines,reset,boot,role

class Tests(unittest.TestCase):
    def test_positive_both_directions(self):
        for role in ('TX','RX'):
            with self.subTest(role=role):self.assertEqual(verify_witness(*fixture(role))['qualifying'],1)
    def test_no_post_boot_send_anchor_inconclusive(self):
        l,r,b,role=fixture('TX');l[:]=[x for x in l if x['journal_index']!=8];self.assertEqual(verify_witness(l,r,b,role)['status'],'INCONCLUSIVE')
    def test_delayed_log_not_send_proof(self):
        l,r,b,role=fixture('RX');next(x for x in l if x['journal_index']==9)['data']['sent_ms']=115;self.assertEqual(verify_witness(l,r,b,role)['status'],'INCONCLUSIVE')
    def test_wrong_prefix_inconclusive(self):
        l,r,b,role=fixture('TX');next(x for x in l if x['journal_index']==10)['data']['prefix']='aa'*80;self.assertEqual(verify_witness(l,r,b,role)['status'],'INCONCLUSIVE')
    def test_missing_emission_stop(self):
        l,r,b,role=fixture('TX');l[:]=[x for x in l if x['journal_index']!=9]
        with self.assertRaisesRegex(ValueError,'emission conservation'):verify_witness(l,r,b,role)
    def test_counter_acceptance_stop(self):
        for j in (0,1):
            l,r,b,role=fixture('RX');next(x for x in l if x['journal_index']==11)['diagnostics']['kind_values'][4*13+j]=1
            with self.assertRaisesRegex(ValueError,'accepted frame/STOP'):verify_witness(l,r,b,role)
    def test_missing_rejection_stop(self):
        l,r,b,role=fixture('RX');l[:]=[x for x in l if x['journal_index']!=10]
        with self.assertRaisesRegex(ValueError,'rejection conservation'):verify_witness(l,r,b,role)
    def test_rejection_wrong_phase_stop(self):
        l,r,b,role=fixture('TX');next(x for x in l if x['journal_index']==10)['data']['phase']=3
        with self.assertRaisesRegex(ValueError,'rejection identity'):verify_witness(l,r,b,role)
    def test_peer_end_before_reset_stop(self):
        l,r,b,role=fixture('RX');next(x for x in l if x['tag']=='FC_END')['journal_index']=5
        with self.assertRaisesRegex(ValueError,'witness lifecycle'):verify_witness(l,r,b,role)
    def test_coalesced_same_role_lines(self):
        l,r,b,role=fixture('RX')
        for x in l:
            if x['journal_index']==5:x['journal_index']=4
            if x['journal_index']==9:x['journal_index']=8
        self.assertEqual(verify_witness(l,r,b,role)['qualifying'],1)
    def test_reverse_same_chunk_order_inconclusive(self):
        l,r,b,role=fixture('RX');x=next(x for x in l if x['journal_index']==9);x.update(journal_index=8,start=7999)
        self.assertEqual(verify_witness(l,r,b,role)['status'],'INCONCLUSIVE')
    def test_zero_exposure_inconclusive(self):
        l,r,b,role=fixture('TX');l[:]=[x for x in l if x['journal_index']!=10];d=next(x for x in l if x['journal_index']==11)['diagnostics'];d['auth']['auth']=0;d['kind_values']=[0]*78;self.assertEqual(verify_witness(l,r,b,role)['status'],'INCONCLUSIVE')
if __name__=='__main__':unittest.main(verbosity=2)
