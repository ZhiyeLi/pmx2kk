import sys,time,json,subprocess,ctypes
from ctypes import wintypes as wt
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pmx2kk_export'))
from common import attach_process_job,stop_process,release_process_job
record=ROOT/'work/job-child.json'
if record.exists():record.unlink()
process=subprocess.Popen([sys.executable,'-s',str(ROOT/'tests/process_tree_helper.py'),str(record)],creationflags=subprocess.CREATE_NO_WINDOW)
attach_process_job(process)
try:
 for _ in range(100):
  if record.exists():break
  time.sleep(.05)
 assert record.exists()
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];kernel.OpenProcess.restype=wt.HANDLE
 kernel.WaitForSingleObject.argtypes=[wt.HANDLE,wt.DWORD];kernel.WaitForSingleObject.restype=wt.DWORD
 kernel.CloseHandle.argtypes=[wt.HANDLE]
 child=kernel.OpenProcess(0x100000,False,json.loads(record.read_text())['pid'])
 assert child
 stop_process(process)
 assert kernel.WaitForSingleObject(child,5000)==0,'descendant survived cancel'
 kernel.CloseHandle(child)
finally:
 if process.poll() is None:stop_process(process)
 release_process_job(process)
print('PASS owned process job terminates parent and descendant')
