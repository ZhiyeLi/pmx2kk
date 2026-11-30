"""Small host-independent helpers; the adapter boundary is request/source JSON."""
import hashlib
import json
import os
import re
from pathlib import Path

VERSION = '0.4.6'
ROOT = Path(__file__).resolve().parent
ROLES = [('AUTO', '自动', ''), ('BODY', '身体 / 衣装', ''), ('HAIR', '头发', ''),
         ('HEAD_ACCESSORY', '头饰', ''), ('FACE', '脸部皮肤', ''), ('IRIS', '虹膜', ''),
         ('FACE_DETAIL', '眉睫 / 其他五官', ''), ('IGNORE', '不导出', '')]


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf8')
    temporary.replace(path)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def safe_name(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .')[:70]
    if not name or name.upper().split('.')[0] in {'CON', 'PRN', 'AUX', 'NUL', *('COM'+str(i) for i in range(1,10)), *('LPT'+str(i) for i in range(1,10))}:
        name = 'Character'
    return name


def dependency_errors(config):
    errors = []
    for key, label, relative in [
        ('game', 'KK 目录', 'abdata/chara/oo_base.unity3d'),
        ('sb3', 'SB3Utility 目录', 'plugins/UnityPlugin.dll'),
    ]:
        if not config.get(key) or not (Path(config[key]) / relative).is_file():
            errors.append(label + '无效，请点击“首次配置”选择 KK 并自动准备环境')
    for key, label in [('shader_template', '材质模板'), ('base_card', '基础女性卡'), ('fit_environment', 'KK 环境校准')]:
        if not config.get(key) or not Path(config[key]).is_file():
            errors.append(label + '不存在，请点击“首次配置”选择 KK 并自动准备环境')
    return errors


def stop_process(process):
    if process.poll() is None:
        import subprocess
        owned_job=getattr(process,'_pmx2kk_job',None)
        if owned_job:
            owned_job.terminate()
            process.wait(timeout=10)
            return
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if process.poll() is None:process.kill()
        process.wait(timeout=10)


def attach_process_job(process):
    """Own the entire Windows worker tree, including PowerShell/SB3 children."""
    if os.name!='nt':return
    import ctypes
    from ctypes import wintypes as wt
    class Basic(ctypes.Structure):
        _fields_=[('process_time',ctypes.c_int64),('job_time',ctypes.c_int64),('flags',wt.DWORD),
                  ('min_working',ctypes.c_size_t),('max_working',ctypes.c_size_t),('active',wt.DWORD),
                  ('affinity',ctypes.c_size_t),('priority',wt.DWORD),('scheduling',wt.DWORD)]
    class IO(ctypes.Structure):
        _fields_=[(name,ctypes.c_uint64) for name in ('read_ops','write_ops','other_ops','read_bytes','write_bytes','other_bytes')]
    class Extended(ctypes.Structure):
        _fields_=[('basic',Basic),('io',IO),('process_memory',ctypes.c_size_t),('job_memory',ctypes.c_size_t),
                  ('peak_process',ctypes.c_size_t),('peak_job',ctypes.c_size_t)]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateJobObjectW.argtypes=[ctypes.c_void_p,wt.LPCWSTR];kernel.CreateJobObjectW.restype=wt.HANDLE
    kernel.SetInformationJobObject.argtypes=[wt.HANDLE,ctypes.c_int,ctypes.c_void_p,wt.DWORD];kernel.SetInformationJobObject.restype=wt.BOOL
    kernel.AssignProcessToJobObject.argtypes=[wt.HANDLE,wt.HANDLE];kernel.AssignProcessToJobObject.restype=wt.BOOL
    kernel.TerminateJobObject.argtypes=[wt.HANDLE,wt.UINT];kernel.TerminateJobObject.restype=wt.BOOL
    kernel.CloseHandle.argtypes=[wt.HANDLE];kernel.CloseHandle.restype=wt.BOOL
    handle=kernel.CreateJobObjectW(None,None)
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    limits=Extended();limits.basic.flags=0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(handle,9,ctypes.byref(limits),ctypes.sizeof(limits)) or not kernel.AssignProcessToJobObject(handle,wt.HANDLE(int(process._handle))):
        error=ctypes.get_last_error();kernel.CloseHandle(handle);raise ctypes.WinError(error)
    class OwnedJob:
        def __init__(self):self.handle=handle
        def terminate(self):
            if self.handle and not kernel.TerminateJobObject(self.handle,1):raise ctypes.WinError(ctypes.get_last_error())
        def close(self):
            if self.handle:kernel.CloseHandle(self.handle);self.handle=None
    process._pmx2kk_job=OwnedJob()


def release_process_job(process):
    job=getattr(process,'_pmx2kk_job',None)
    if job:job.close();process._pmx2kk_job=None

