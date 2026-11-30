"""Setup archive validation and pinned dependency integrity checks."""
import importlib.util,json,sys,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'pmx2kk_export'
spec=importlib.util.spec_from_file_location('setup_worker',ROOT/'setup/worker.py');worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)

class SetupTests(unittest.TestCase):
    def test_relative_archive_escape_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('../escape.txt','no')
            with self.assertRaises(ValueError):worker.extract(p,Path(d)/'out')
            self.assertFalse((Path(d)/'escape.txt').exists())
    def test_absolute_archive_escape_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr(str(Path(d)/'escape.txt'),'no')
            with self.assertRaises(ValueError):worker.extract(p,Path(d)/'out')
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip';entry=zipfile.ZipInfo('link');entry.external_attr=0o120777<<16
            with zipfile.ZipFile(p,'w') as z:z.writestr(entry,'../escape')
            with self.assertRaises(ValueError):worker.extract(p,Path(d)/'out')
    def test_native_archive_paths(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('BepInEx/plugins/sample.dll',b'test')
            worker.extract(p,Path(d)/'out');self.assertEqual((Path(d)/'out/BepInEx/plugins/sample.dll').read_bytes(),b'test')
    def test_release_dependencies(self):
        for row in json.loads((ROOT/'setup/dependencies.lock.json').read_text()):
            if row['id']!='sb3':self.assertEqual(worker.sha(ROOT/'setup/packages'/row['name']),row['sha256'])

if __name__=='__main__':unittest.main()
