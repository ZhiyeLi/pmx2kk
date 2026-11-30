import sys,tempfile,unittest,unittest.mock
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pmx2kk_export'))
from common import safe_name,write_json,read_json
from export_worker import publish_pair

class IOContracts(unittest.TestCase):
 def test_pair_refuses_existing_card(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'work') as td:
   root=Path(td);a=root/'a';b=root/'b';a.write_bytes(b'mod');b.write_bytes(b'card');target=root/'result.zipmod';target.with_suffix('.png').write_bytes(b'user card')
   with self.assertRaises(ValueError):publish_pair([a,b],target)
   self.assertEqual(target.with_suffix('.png').read_bytes(),b'user card');self.assertFalse(target.exists())
 def test_pair_rolls_back_failed_second_link(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'work') as td:
   root=Path(td);a=root/'a';b=root/'b';a.write_bytes(b'mod');b.write_bytes(b'card');target=root/'result.zipmod'
   import os
   real=os.link;calls=[]
   def fail_second(src,dst):
    calls.append(dst)
    if len(calls)==2:raise OSError('simulated disk failure')
    real(src,dst)
   with unittest.mock.patch('export_worker.os.link',side_effect=fail_second):
    with self.assertRaises(OSError):publish_pair([a,b],target)
   self.assertFalse(target.exists());self.assertFalse(target.with_suffix('.png').exists());self.assertEqual(a.read_bytes(),b'mod')
 def test_unicode_json(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'work') as td:
   path=Path(td)/'资料.json';write_json(path,{'name':'角色 🌙'});self.assertEqual(read_json(path)['name'],'角色 🌙')
 def test_volume_without_hardlinks(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'work') as td:
   root=Path(td);a=root/'a';b=root/'b';a.write_bytes(b'mod');b.write_bytes(b'card');target=root/'result.zipmod'
   error=OSError('hard links unsupported');error.winerror=50
   with unittest.mock.patch('export_worker.os.link',side_effect=error):publish_pair([a,b],target)
   self.assertEqual(target.read_bytes(),b'mod');self.assertEqual(target.with_suffix('.png').read_bytes(),b'card')
   self.assertFalse(list(root.glob('*.pending')))
 def test_portable_filename(self):
  self.assertEqual(safe_name('CON'),'Character');self.assertNotIn('/',safe_name('../a/b'));self.assertTrue(safe_name('岛风'))

if __name__=='__main__':unittest.main()
