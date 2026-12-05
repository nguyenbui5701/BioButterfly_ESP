import subprocess
import tempfile
import unittest
from pathlib import Path
from obs3_preflight import collect, blob, SOURCE_PATHS, HOST_PATHS

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.git('init','-q');self.git('config','user.name','fixture');self.git('config','user.email','fixture@example.invalid');self.git('config','core.autocrlf','false')
        for path in set(SOURCE_PATHS+HOST_PATHS):
            p=self.root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((path+'\n').encode())
        self.git('add','.');self.git('commit','-qm','fixture');self.head=self.git('rev-parse','HEAD').strip();self.pin={SOURCE_PATHS[0]:blob((self.root/SOURCE_PATHS[0]).read_bytes())}
    def git(self,*a):return subprocess.check_output(['git','-C',str(self.root),*a],text=True)
    def collect(self):return collect(self.root,self.head,self.head,self.pin)
    def test_held_source_collection(self):
        v=self.collect();self.assertEqual(v['status'],'HELD');self.assertEqual(set(v['source']),set(SOURCE_PATHS));self.assertEqual(set(v['host']),set(HOST_PATHS));self.assertEqual(v['owner_authorization'],'NONE');self.assertEqual(v['target_builds'],0)
    def test_dirty_source(self):
        (self.root/SOURCE_PATHS[0]).write_text('changed')
        with self.assertRaisesRegex(ValueError,'dirty checkout'):self.collect()
    def test_missing_source(self):
        self.git('rm',SOURCE_PATHS[-1]);self.git('commit','-qm','missing');self.head=self.git('rev-parse','HEAD').strip()
        with self.assertRaisesRegex(ValueError,'invalid source path'):self.collect()
    def test_wrong_head(self):
        with self.assertRaisesRegex(ValueError,'HEAD mismatch'):collect(self.root,'a'*40,self.head,self.pin)
    def test_wrong_frozen(self):
        self.pin[SOURCE_PATHS[0]]='a'*40
        with self.assertRaisesRegex(ValueError,'frozen identity'):self.collect()
if __name__=='__main__':unittest.main(verbosity=2)
