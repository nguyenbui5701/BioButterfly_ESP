import unittest
from obs_order import verify_slots, verify_order
from obs_runtime import parse
from test_obs_runtime import local


def slots():
    rows=[dict(slot=i+1,n=1,ms=i*50,out='S') for i in range(201)]
    return dict(rows=rows,before=dict(scheduled=0),after=dict(scheduled=201)),dict(slots=201,exact_R=201)


def ordered(phase):
    sequence=[(2,4),(3,5)]
    if phase=='stop_timeout':sequence += [(4,6),(1,14),(2,4),(3,5),(4,7),(1,14),(2,4),(3,5)]
    if phase=='mock_fault':sequence += [(5,9),(1,13),(2,4),(3,5)]
    rows=[];markers=[];matched={};safety={}
    gen=2
    for i,(mode,reason) in enumerate(sequence,1):
        t=i*50
        if mode in (4,5):gen+=1
        axes=(0,-600,20,0) if mode==3 else (0,0,0,0)
        req='600,-20' if mode==3 else '0,0'
        _,d=parse(local(i=i,event='transition',ms=t,phase=3,sid=1,gen=gen,last=i,age=0,mode=mode,reason=reason,enable=int(mode==3),flags=7,req=req,eff=req),'RX');rows.append(d)
        markers.append(dict(ms=t,safe_ms=t,session=1,gen=gen,mode=mode,reason=reason,last_seq=i,age=0))
        matched[i]=dict(out='R',p=dict(axes=axes,bits=0,gen=gen))
    for row,m in zip(rows,markers):
        t=m['ms']
        if m['reason']==6:safety['FC_STOP']=[dict(rx_ms=t-1,safe_ms=t,latency=1)]
        if m['reason']==7:
            row['age']=m['age']=450
            safety['FC_STALE']=[dict(last_valid=(t-450)&0xffffffff,safe_ms=t,age=450)]
        if m['reason']==9:safety['FC_MOCK_FAULT']=[dict(ms=t)]
        if m['reason']==13:safety.update(FC_MOCK_RESTORED=[dict(ms=t-20)],FC_MOCK_CLEAR=[dict(ms=t,ok=1)])
    return rows,markers,dict(session=1,matched=matched),phase,safety


class Tests(unittest.TestCase):
    def test_normal_slots(self):
        t,v=slots();self.assertEqual(verify_slots(t,v,True),201)
    def test_boundary_denominator(self):
        t,v=slots();t['after']['scheduled']=205;v['exact_R']=194
        with self.assertRaisesRegex(ValueError,'all-slot match'):verify_slots(t,v,True)
    def test_compressed_skips(self):
        t,v=slots();t['rows'][1:4]=[dict(slot=2,n=2,ms=150,out='K'),t['rows'][3]];v['exact_R']=199;self.assertEqual(verify_slots(t,v,True),201)
        t['rows'][2]['ms']=151
        with self.assertRaisesRegex(ValueError,'compressed slot tail'):verify_slots(t,v,True)
    def test_rate_and_wrap(self):
        t,v=slots()
        for x in t['rows']:x['ms']=(x['ms']+0xfffffff0)&0xffffffff
        self.assertEqual(verify_slots(t,v,True),201)
        t['rows'][-1]['ms']+=50
        with self.assertRaisesRegex(ValueError,'scheduler grid'):verify_slots(t,v,True)
    def test_positive_order(self):
        for phase,n in [('normal',1),('stop_timeout',3),('mock_fault',2),('tx_rebind',1),('rx_rebind',1)]:
            with self.subTest(phase=phase):self.assertEqual(verify_order(*ordered(phase))['ARM_gestures'],n)
    def test_unproved_arm(self):
        rows,m,v,p,s=ordered('normal');v['matched'].pop(1)
        with self.assertRaisesRegex(ValueError,'accepted release'):verify_order(rows,m,v,p,s)
    def test_missing_local_transition(self):
        rows,m,v,p,s=ordered('normal');rows.pop(0)
        with self.assertRaisesRegex(ValueError,'transition count'):verify_order(rows,m,v,p,s)
    def test_marker_mismatch(self):
        rows,m,v,p,s=ordered('normal');m[0]['last_seq']=99
        with self.assertRaisesRegex(ValueError,'transition identity'):verify_order(rows,m,v,p,s)
    def test_no_auto_motion_after_stop(self):
        rows,m,v,p,s=ordered('stop_timeout');del rows[3:5];del m[3:5]
        with self.assertRaisesRegex(ValueError,'motion without new ARM'):verify_order(rows,m,v,p,s)
    def test_wrong_event_order(self):
        rows,m,v,p,s=ordered('stop_timeout');rows[2]['reason']=m[2]['reason']=7;rows[6]['reason']=m[6]['reason']=6
        with self.assertRaises(ValueError):verify_order(rows,m,v,p,s)
    def test_mapping_mismatch(self):
        rows,m,v,p,s=ordered('normal');rows[1]['effective']=(600,20)
        with self.assertRaisesRegex(ValueError,'ACTIVE mapping'):verify_order(rows,m,v,p,s)
    def test_duplicate_arm(self):
        rows,m,v,p,s=ordered('normal');rows.insert(1,dict(rows[0]));m.insert(1,dict(m[0]))
        with self.assertRaisesRegex(ValueError,'accepted release'):verify_order(rows,m,v,p,s)
    def test_stop_marker_not_actual_transition(self):
        rows,m,v,p,s=ordered('stop_timeout');s['FC_STOP'][0]['safe_ms']+=1
        with self.assertRaisesRegex(ValueError,'STOP actual transition'):verify_order(rows,m,v,p,s)
    def test_stale_marker_age_not_actual_transition(self):
        rows,m,v,p,s=ordered('stop_timeout');s['FC_STALE'][0]['last_valid']+=1;s['FC_STALE'][0]['age']-=1
        with self.assertRaisesRegex(ValueError,'stale actual transition'):verify_order(rows,m,v,p,s)
    def test_mock_restore_after_clear(self):
        rows,m,v,p,s=ordered('mock_fault');s['FC_MOCK_RESTORED'][0]['ms']=s['FC_MOCK_CLEAR'][0]['ms']+1
        with self.assertRaisesRegex(ValueError,'clock reversal|mock transition'):verify_order(rows,m,v,p,s)
    def test_normal_unexpected_stop(self):
        rows,m,v,p,s=ordered('stop_timeout')
        with self.assertRaisesRegex(ValueError,'unexpected safety episode'):verify_order(rows,m,v,'normal',s)
if __name__=='__main__':unittest.main(verbosity=2)
