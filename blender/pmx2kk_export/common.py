"""Small host-independent helpers; the adapter boundary is request/source JSON."""
import hashlib
import json
import os
import re
from pathlib import Path

VERSION = '0.5.5.2'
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
            errors.append(label + '无效，请点击“环境配置 / 环境重配置”选择 KK / KKS')
    for key, label in [('shader_template', '材质模板'), ('base_card', '基础女性卡'), ('fit_environment', 'KK 环境校准')]:
        if not config.get(key) or not Path(config[key]).is_file():
            errors.append(label + '不存在，请点击“环境配置 / 环境重配置”选择 KK / KKS')
    return errors


def environment_dependency_errors(config):
    """Full binary checks for an export worker, never for each UI redraw."""
    if not config.get('sb3'):return []
    root=Path(config['sb3']).resolve().parent;receipt=root/'dependency-receipt.json'
    if not receipt.is_file():return []  # Existing older/manual environments remain usable.
    try:
        record=read_json(receipt)
        if record['schema']!=1 or not record['files']:raise ValueError('依赖清单格式错误')
        for row in record['files']:
            path=(root/row['path']).resolve()
            if not path.is_relative_to(root) or not path.is_file() or sha256(path)!=row['sha256']:
                return ['环境依赖损坏或缺失：'+row['path']+'；请点击“环境重配置”自动重新获取和部署依赖']
    except (OSError,ValueError,KeyError,TypeError) as exc:return ['环境依赖清单无效，请点击“环境重配置”：'+str(exc)]
    return []


def stop_process(process):
    import subprocess
    owned_job=getattr(process,'_pmx2kk_job',None)
    if owned_job:
        # A worker can exit before its child. Always drain the owned job, even
        # when Popen.poll() already reports that the worker itself has exited.
        owned_job.terminate()
        process.wait(timeout=10)
        owned_job.wait_empty()
        return
    if process.poll() is None:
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
    class Accounting(ctypes.Structure):
        _fields_=[('user',ctypes.c_int64),('kernel',ctypes.c_int64),
                  ('period_user',ctypes.c_int64),('period_kernel',ctypes.c_int64),
                  ('faults',wt.DWORD),('total',wt.DWORD),('active',wt.DWORD),('terminated',wt.DWORD)]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateJobObjectW.argtypes=[ctypes.c_void_p,wt.LPCWSTR];kernel.CreateJobObjectW.restype=wt.HANDLE
    kernel.SetInformationJobObject.argtypes=[wt.HANDLE,ctypes.c_int,ctypes.c_void_p,wt.DWORD];kernel.SetInformationJobObject.restype=wt.BOOL
    kernel.AssignProcessToJobObject.argtypes=[wt.HANDLE,wt.HANDLE];kernel.AssignProcessToJobObject.restype=wt.BOOL
    kernel.TerminateJobObject.argtypes=[wt.HANDLE,wt.UINT];kernel.TerminateJobObject.restype=wt.BOOL
    kernel.QueryInformationJobObject.argtypes=[wt.HANDLE,ctypes.c_int,ctypes.c_void_p,wt.DWORD,ctypes.c_void_p];kernel.QueryInformationJobObject.restype=wt.BOOL
    kernel.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];kernel.OpenProcess.restype=wt.HANDLE
    kernel.WaitForSingleObject.argtypes=[wt.HANDLE,wt.DWORD];kernel.WaitForSingleObject.restype=wt.DWORD
    kernel.CloseHandle.argtypes=[wt.HANDLE];kernel.CloseHandle.restype=wt.BOOL
    handle=kernel.CreateJobObjectW(None,None)
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    limits=Extended();limits.basic.flags=0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(handle,9,ctypes.byref(limits),ctypes.sizeof(limits)) or not kernel.AssignProcessToJobObject(handle,wt.HANDLE(int(process._handle))):
        error=ctypes.get_last_error();kernel.CloseHandle(handle);raise ctypes.WinError(error)
    class OwnedJob:
        def __init__(self):self.handle=handle;self.pending=[]
        def terminate(self):
            if not self.handle:return
            # Hold process handles before termination: ActiveProcesses may reach
            # zero slightly before all process handles become signalled.
            capacity=64
            while True:
                buffer=ctypes.create_string_buffer(8+capacity*ctypes.sizeof(ctypes.c_size_t))
                if kernel.QueryInformationJobObject(self.handle,3,buffer,len(buffer),None):break
                if ctypes.get_last_error()!=234:raise ctypes.WinError(ctypes.get_last_error())
                capacity*=2
            count=wt.DWORD.from_buffer(buffer,4).value
            pids=(ctypes.c_size_t*count).from_buffer(buffer,8)
            for pid in pids:
                member=kernel.OpenProcess(0x100000,False,pid)
                if member:self.pending.append(member)
                elif ctypes.get_last_error()!=87:raise ctypes.WinError(ctypes.get_last_error())
            if not kernel.TerminateJobObject(self.handle,1):raise ctypes.WinError(ctypes.get_last_error())
        def wait_empty(self,timeout=10):
            import time
            deadline=time.monotonic()+timeout
            while self.pending:
                member=self.pending[-1]
                result=kernel.WaitForSingleObject(member,max(0,int((deadline-time.monotonic())*1000)))
                if result==0x102:raise TimeoutError('后台进程尚未确认退出，不能开始下一阶段')
                if result!=0:raise ctypes.WinError(ctypes.get_last_error())
                kernel.CloseHandle(member);self.pending.pop()
            while self.handle:
                state=Accounting()
                if not kernel.QueryInformationJobObject(self.handle,1,ctypes.byref(state),ctypes.sizeof(state),None):raise ctypes.WinError(ctypes.get_last_error())
                if state.active==0:return
                if time.monotonic()>=deadline:raise TimeoutError('后台进程树尚未退出，不能开始下一阶段')
                time.sleep(.05)
        def close(self):
            if self.handle:kernel.CloseHandle(self.handle);self.handle=None
            for member in self.pending:kernel.CloseHandle(member)
            self.pending=[]
    process._pmx2kk_job=OwnedJob()


def release_process_job(process):
    job=getattr(process,'_pmx2kk_job',None)
    if job:
        stop_process(process)
        job.close();process._pmx2kk_job=None


def launch_owned_process(*args,**kwargs):
    """Start a suspended Windows child, own it, then let its main thread run."""
    import subprocess
    if os.name!='nt':return subprocess.Popen(*args,**kwargs)
    import ctypes
    from ctypes import wintypes as wt
    # ResumeThread needs the primary thread handle; Popen closes its copy, so
    # reopen the only thread of this still-suspended child by its owner PID.
    class ThreadEntry(ctypes.Structure):
        _fields_=[('size',wt.DWORD),('usage',wt.DWORD),('tid',wt.DWORD),
                  ('pid',wt.DWORD),('base_priority',wt.LONG),('delta_priority',wt.LONG),('flags',wt.DWORD)]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateToolhelp32Snapshot.argtypes=[wt.DWORD,wt.DWORD];kernel.CreateToolhelp32Snapshot.restype=wt.HANDLE
    kernel.Thread32First.argtypes=[wt.HANDLE,ctypes.POINTER(ThreadEntry)];kernel.Thread32First.restype=wt.BOOL
    kernel.Thread32Next.argtypes=kernel.Thread32First.argtypes;kernel.Thread32Next.restype=wt.BOOL
    kernel.OpenThread.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];kernel.OpenThread.restype=wt.HANDLE
    kernel.ResumeThread.argtypes=[wt.HANDLE];kernel.ResumeThread.restype=wt.DWORD
    kernel.CloseHandle.argtypes=[wt.HANDLE]
    kwargs['creationflags']=kwargs.get('creationflags',0)|0x4  # CREATE_SUSPENDED
    process=subprocess.Popen(*args,**kwargs)
    try:
        attach_process_job(process)
        snapshot=kernel.CreateToolhelp32Snapshot(4,0)
        if snapshot==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry=ThreadEntry();entry.size=ctypes.sizeof(entry);threads=[]
            present=kernel.Thread32First(snapshot,ctypes.byref(entry))
            while present:
                if entry.pid==process.pid:threads.append(entry.tid)
                present=kernel.Thread32Next(snapshot,ctypes.byref(entry))
            if ctypes.get_last_error()!=18:raise ctypes.WinError(ctypes.get_last_error())
        finally:kernel.CloseHandle(snapshot)
        if len(threads)!=1:raise RuntimeError('无法唯一确认后台进程的启动线程，已取消启动')
        thread=kernel.OpenThread(2,False,threads[0])  # THREAD_SUSPEND_RESUME
        if not thread:raise ctypes.WinError(ctypes.get_last_error())
        try:
            count=kernel.ResumeThread(thread)
            if count==0xffffffff:raise ctypes.WinError(ctypes.get_last_error())
            if count!=1:raise RuntimeError('后台进程启动线程状态异常，已取消启动')
        finally:kernel.CloseHandle(thread)
        return process
    except BaseException:
        stop_process(process);release_process_job(process)
        raise

