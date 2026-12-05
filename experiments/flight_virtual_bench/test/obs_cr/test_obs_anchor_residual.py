"""Focused raw-generation/identity mutations, no historical suite rerun."""
import re
import unittest
from test_obs_campaign import Campaign, mutate_archive
from test_obs_runtime import BUILDS
from obs_runtime import index_archive_v2

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.f,cls.result=Campaign().build().replay()
    def rejected(self,phase,role,marker,edit,why):
        s,j=mutate_archive(self.f,phase,role,marker,edit)
        # Removing a whole UART record must remove the empty journal chunk too.
        j=[e for e in j if e['kind']!='bytes' or e['n']]
        for i,e in enumerate(j):e['index']=i
        with self.assertRaisesRegex(ValueError,why):index_archive_v2(s,j,BUILDS,True)
    def test_rx_start_gen(self):
        self.rejected('normal','RX',b'FC_OBS_ANCHOR ',lambda b:re.sub(rb' gen=[0-9a-f]+ counts=',b' gen=1 counts=',b,count=1),'RX anchor generation authority')
    def test_rx_close_gen(self):
        self.rejected('stop_timeout','RX',b'edge=close',lambda b:re.sub(rb' gen=[0-9a-f]+ counts=',b' gen=ffffffff counts=',b,count=1),'RX anchor generation authority')
    def test_tx_start_gen(self):
        self.rejected('normal','TX',b'FC_OBS_ANCHOR ',lambda b:re.sub(rb' gen=[0-9a-f]+ counts=',b' gen=1 counts=',b,count=1),'TX anchor generation authority')
    def test_tx_close_gen(self):
        self.rejected('rx_live_reset','TX',b'edge=close',lambda b:re.sub(rb' gen=[0-9a-f]+ counts=',b' gen=ffffffff counts=',b,count=1),'TX anchor generation authority')
    def test_generation_source_missing(self):
        self.rejected('normal','TX',b'FC_OBS_TX_GEN ',lambda b:b''.join(x for x in b.splitlines(keepends=True) if not x.startswith(b'FC_OBS_TX_GEN ')),'TX anchor generation authority')
    def test_capture_id_reuse(self):
        self.rejected('stop_timeout','TX',b'edge=start',lambda b:re.sub(rb' id=[0-9a-f]+ edge=',b' id=1 edge=',b,count=1),'capture ID sequence')
    def test_reset_side_identity(self):
        self.rejected('tx_live_reset','TX',b'edge=start',lambda b:re.sub(rb' gen=[0-9a-f]+ counts=',b' gen=ffffffff counts=',b,count=1),'TX anchor generation authority')
    def test_volatile_loss_exact(self):
        phases=self.result['semantic']['phase_results']
        for name,role in [('tx_live_reset','TX'),('rx_live_reset','RX')]:
            v=phases[name]['lost_capture'];self.assertEqual(v['role'],role);self.assertEqual(v['session'],phases[name]['session']);self.assertGreater(v['id'],0)
if __name__=='__main__':unittest.main(verbosity=2)
