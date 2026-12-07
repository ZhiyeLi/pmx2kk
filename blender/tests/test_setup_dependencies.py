import hashlib,io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]/'pmx2kk_export'
sys.path[:0]=[str(ROOT),str(ROOT/'setup')]
import resource_store as store
import python_cache
import environment_store
from common import environment_dependency_errors


class AcquisitionTests(unittest.TestCase):
 def row(self,data=b'good'):
  return dict(name='sample.zip',url='https://example.invalid/pinned.zip',sha256=hashlib.sha256(data).hexdigest())
 def test_three_retries_then_success(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'sample.zip';messages=[]
   with patch.object(store.urllib.request,'urlopen',side_effect=[OSError('network'),io.BytesIO(b'bad'),OSError('timeout'),io.BytesIO(b'good')]) as fetch,patch.object(store.time,'sleep'):
    store.download(self.row(),path,notify=messages.append)
   self.assertEqual(fetch.call_count,4);self.assertEqual(path.read_bytes(),b'good');self.assertIn('重试 3/3',messages[-1])
 def test_failed_refresh_keeps_previous_verified_file(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'sample.zip';path.write_bytes(b'good')
   with patch.object(store.urllib.request,'urlopen',side_effect=OSError('unavailable')) as fetch,patch.object(store.time,'sleep'):
    with self.assertRaisesRegex(RuntimeError,'3 次重试'):store.download(self.row(),path,force=True)
   self.assertEqual(fetch.call_count,4);self.assertEqual(path.read_bytes(),b'good');self.assertEqual(list(Path(folder).glob('*.partial')),[])
 def test_corrupt_bundled_archive_is_repaired_without_modifying_addon(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);bundled=root/'bundled.zip';bundled.write_bytes(b'corrupt')
   with patch.object(store.urllib.request,'urlopen',return_value=io.BytesIO(b'good')):
    got=store.obtain(self.row(),bundled,root/'cache')
   self.assertEqual(got.read_bytes(),b'good');self.assertEqual(bundled.read_bytes(),b'corrupt')
 def test_force_refresh_does_not_trust_a_valid_download_cache(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);(root/'sample.zip').write_bytes(b'good')
   with patch.object(store.urllib.request,'urlopen',return_value=io.BytesIO(b'good')) as fetch:
    store.obtain(self.row(),root/'missing.zip',root,force=True)
   fetch.assert_called_once()
 def test_shipped_archive_is_hashed_even_during_force_refresh(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);(root/'bundle.zip').write_bytes(b'good')
   with patch.object(store.urllib.request,'urlopen') as fetch:
    self.assertEqual(store.obtain(self.row(),root/'bundle.zip',root,force=True),root/'bundle.zip')
   fetch.assert_not_called()


class PythonCacheTests(unittest.TestCase):
 def archive(self,root):
  path=root/'test.whl'
  with zipfile.ZipFile(path,'w') as z:
   z.writestr('_brotli.cp311-win_amd64.pyd',b'extension');z.writestr('brotli.py',b'import _brotli')
  return path
 @patch('process_guard.SetupGate')
 @patch.object(python_cache,'smoke')
 def test_ready_marker_does_not_hide_missing_native_extension(self,smoke,gate):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);archive=self.archive(root)
   first=python_cache.ensure([archive],b'lock',root=root/'lib')
   (first/'_brotli.cp311-win_amd64.pyd').unlink()
   self.assertTrue((first/'ready.json').is_file())
   second=python_cache.ensure([archive],b'lock',root=root/'lib')
   self.assertNotEqual(first,second);self.assertEqual((second/'_brotli.cp311-win_amd64.pyd').read_bytes(),b'extension')
 @patch('process_guard.SetupGate')
 @patch.object(python_cache,'smoke')
 def test_same_length_corruption_and_unknown_old_dll_are_detected(self,smoke,gate):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);archive=self.archive(root);first=python_cache.ensure([archive],b'lock',root=root/'lib')
   (first/'_brotli.cp311-win_amd64.pyd').write_bytes(b'corrupted');(first/'old.dll').write_bytes(b'stale')
   second=python_cache.ensure([archive],b'lock',root=root/'lib')
   self.assertNotEqual(first,second);self.assertFalse((second/'old.dll').exists())
 @patch('process_guard.SetupGate')
 @patch.object(python_cache,'smoke')
 def test_reconfigure_creates_fresh_generation_keeps_old_intact(self,smoke,gate):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);archive=self.archive(root);first=python_cache.ensure([archive],b'lock',root=root/'lib')
   same=python_cache.ensure([archive],b'lock',root=root/'lib');self.assertEqual(first,same)
   second=python_cache.ensure([archive],b'lock',root=root/'lib',force=True)
   self.assertNotEqual(first,second);self.assertTrue((first/'_brotli.cp311-win_amd64.pyd').is_file())
 @patch('process_guard.SetupGate')
 @patch.object(python_cache,'smoke')
 def test_import_failure_rebuilds_and_failed_rebuild_is_not_activated(self,smoke,gate):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);archive=self.archive(root);first=python_cache.ensure([archive],b'lock',root=root/'lib')
   pointer=next((root/'lib').glob('active-*.json'));before=pointer.read_bytes()
   smoke.side_effect=ValueError('native loader failed')
   with self.assertRaisesRegex(ValueError,'native loader'):python_cache.ensure([archive],b'lock',root=root/'lib')
   self.assertEqual(pointer.read_bytes(),before)


class ReconfigureTests(unittest.TestCase):
 def test_reconfigure_does_not_change_old_calibration(self):
  with tempfile.TemporaryDirectory() as folder,patch.object(environment_store,'identity',return_value={'game':'fixture','files':[]}):
   root=Path(folder);first=environment_store.select_workspace(root,root)
   (first/'keep.txt').write_text('old environment')
   second=environment_store.select_workspace(root,root,fresh=True)
   self.assertNotEqual(first,second);self.assertEqual((first/'keep.txt').read_text(),'old environment')
 def test_export_check_finds_changed_sb3_binary(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);p=root/'SB3Utility/UnityPlugin.dll';p.parent.mkdir();p.write_bytes(b'good')
   (root/'dependency-receipt.json').write_text(json.dumps(dict(schema=1,files=[dict(path='SB3Utility/UnityPlugin.dll',sha256=store.sha(p))])))
   config={'sb3':str(p.parent)};self.assertEqual(environment_dependency_errors(config),[])
   p.write_bytes(b'evil');self.assertIn('环境重配置',environment_dependency_errors(config)[0])
