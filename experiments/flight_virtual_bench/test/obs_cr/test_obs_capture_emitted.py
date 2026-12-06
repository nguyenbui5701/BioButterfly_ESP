"""Consume actual shared native serializer output, not reconstructed anchor strings."""
import unittest
from pathlib import Path
from obs_runtime import parse, elapsed, prefix
class Tests(unittest.TestCase):
    def test_actual_linked_grammar(self):
        raw=Path(__file__).with_name('OBS_B123_CAPTURE_LINKED.log').read_text();lines=raw.split('B1_ACTUAL_LINKED_GRAMMAR_BEGIN\n',1)[1].split('B1_ACTUAL_LINKED_GRAMMAR_END',1)[0].splitlines();rows=[parse(line,'RX') for line in lines];a=[d for tag,d in rows if tag=='FC_OBS_ANCHOR'];t=[d for tag,d in rows if tag=='FC_TRACE'];self.assertEqual(len(a),2);self.assertEqual(a[1]['accepted']-a[0]['accepted'],1);self.assertEqual(a[1]['stop']-a[0]['stop'],2);self.assertEqual(len(t),3);self.assertEqual([x['outcome'] for x in t],['R','B','B']);self.assertTrue(all(prefix(x['prefix'],5)['session']==a[0]['session'] and elapsed(int(x['ms']),a[0]['ms'])<=elapsed(a[1]['ms'],a[0]['ms']) for x in t))
if __name__=='__main__':unittest.main(verbosity=2)
