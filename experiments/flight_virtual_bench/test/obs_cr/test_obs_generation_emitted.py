import unittest
from pathlib import Path
from obs_runtime import parse

class Tests(unittest.TestCase):
    def test_actual_accepted_prefixes(self):
        lines=Path(__file__).with_name('OBS_RF01_GENERATION.log').read_text().splitlines();rows=[parse(x,'TX')[1] for x in lines if x.startswith('FC_OBS_TX_GEN ')];self.assertEqual(len(rows),2);a,b=rows;self.assertEqual((a['kind'],b['kind']),(4,6));self.assertEqual(a['pair'],b['pair']);self.assertEqual(a['session'],b['session']);self.assertGreater(b['generation'],a['generation']);self.assertGreater(b['seq'],0)
    def test_wrong_role_and_ready_shape(self):
        line=next(x for x in Path(__file__).with_name('OBS_RF01_GENERATION.log').read_text().splitlines() if x.startswith('FC_OBS_TX_GEN '))
        with self.assertRaisesRegex(ValueError,'authority role'):parse(line,'RX')
        pre,prefix=line.split('prefix=');w=bytearray.fromhex(prefix);w[44]=1
        with self.assertRaisesRegex(ValueError,'READY generation prefix'):parse(pre+'prefix='+w.hex(),'TX')
if __name__=='__main__':unittest.main(verbosity=2)
