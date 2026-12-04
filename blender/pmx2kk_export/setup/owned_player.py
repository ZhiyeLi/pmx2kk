"""Audit and recover only a recorded private calibration player."""
import ctypes
from ctypes import wintypes as wt
import json,time
from pathlib import Path
if __package__:
    from ..common import read_json,write_json
else:
    from common import read_json,write_json


def kernel_api():
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetProcessTimes.argtypes=[wt.HANDLE,*([ctypes.POINTER(wt.FILETIME)]*4)];kernel.GetProcessTimes.restype=wt.BOOL
    kernel.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];kernel.OpenProcess.restype=wt.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wt.HANDLE,wt.DWORD,wt.LPWSTR,ctypes.POINTER(wt.DWORD)];kernel.QueryFullProcessImageNameW.restype=wt.BOOL
    kernel.WaitForSingleObject.argtypes=[wt.HANDLE,wt.DWORD];kernel.WaitForSingleObject.restype=wt.DWORD
    kernel.TerminateProcess.argtypes=[wt.HANDLE,wt.UINT];kernel.TerminateProcess.restype=wt.BOOL
    kernel.CloseHandle.argtypes=[wt.HANDLE]
    return kernel


def creation_time(handle):
    times=[wt.FILETIME() for _ in range(4)]
    if not kernel_api().GetProcessTimes(handle,*[ctypes.byref(t) for t in times]):raise ctypes.WinError(ctypes.get_last_error())
    return (times[0].dwHighDateTime<<32)|times[0].dwLowDateTime


def event(workspace,name,**values):
    with (Path(workspace)/'process-events.jsonl').open('a',encoding='utf8') as stream:
        stream.write(json.dumps(dict(event=name,time=time.time(),**values),ensure_ascii=False)+'\n')


def record_player(workspace,process,executable):
    record=dict(pid=process.pid,created=creation_time(int(process._handle)),executable=str(Path(executable).resolve()))
    write_json(Path(workspace)/'owned-player.json',record)
    event(workspace,'started',**record)


def recover_player(workspace):
    """PID alone is never authority to terminate: require path + creation time."""
    workspace=Path(workspace).resolve();record_path=workspace/'owned-player.json'
    if not record_path.is_file():return
    record=read_json(record_path)
    allowed={(workspace/'calibration-game'/name).resolve() for name in ('Koikatu.exe','KoikatsuSunshine.exe','CharaStudio.exe')}
    executable=Path(record['executable']).resolve()
    if executable not in allowed or executable.parent!=(workspace/'calibration-game').resolve():raise ValueError('后台进程记录不属于本插件的校准目录')
    kernel=kernel_api();handle=kernel.OpenProcess(0x101001,False,int(record['pid']))
    if not handle:
        if ctypes.get_last_error()!=87:raise ctypes.WinError(ctypes.get_last_error())
        record_path.unlink();event(workspace,'already_exited',pid=record['pid']);return
    try:
        state=kernel.WaitForSingleObject(handle,0)
        if state==0:
            record_path.unlink();event(workspace,'already_exited',pid=record['pid']);return
        if state!=0x102:raise ctypes.WinError(ctypes.get_last_error())
        name=ctypes.create_unicode_buffer(32768);length=wt.DWORD(len(name))
        if not kernel.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(length)):
            # An early-cancelled Unity process can still have a valid handle
            # while its image has already been torn down (ERROR_GEN_FAILURE).
            error=ctypes.get_last_error()
            if kernel.WaitForSingleObject(handle,0)==0:
                record_path.unlink();event(workspace,'already_exited',pid=record['pid']);return
            raise ctypes.WinError(error)
        if creation_time(handle)!=record['created'] or Path(name.value).resolve()!=executable:
            event(workspace,'stale_record_ignored',pid=record['pid']);record_path.unlink();return
        state=kernel.WaitForSingleObject(handle,0)
        if state not in (0,0x102):raise ctypes.WinError(ctypes.get_last_error())
        if state==0x102:
            if not kernel.TerminateProcess(handle,1):raise ctypes.WinError(ctypes.get_last_error())
            if kernel.WaitForSingleObject(handle,10000)!=0:raise TimeoutError('上次校准进程未能退出，已停止后续启动')
        event(workspace,'recovered_exit_confirmed',pid=record['pid']);record_path.unlink()
    finally:kernel.CloseHandle(handle)


def single_instance_error(owned_pid):
    """Read only our player's native startup dialog; never touch other windows."""
    user=ctypes.WinDLL('user32',use_last_error=True)
    callback=ctypes.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    user.EnumWindows.argtypes=[callback,wt.LPARAM]
    user.EnumChildWindows.argtypes=[wt.HWND,callback,wt.LPARAM]
    user.GetWindowThreadProcessId.argtypes=[wt.HWND,ctypes.POINTER(wt.DWORD)]
    user.GetWindowTextW.argtypes=[wt.HWND,wt.LPWSTR,ctypes.c_int]
    messages=[]
    def child(hwnd,_):
        value=ctypes.create_unicode_buffer(2048);user.GetWindowTextW(hwnd,value,len(value))
        if 'Player is already running' in value.value:messages.append(value.value)
        return True
    def window(hwnd,_):
        pid=wt.DWORD();user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if pid.value==owned_pid:user.EnumChildWindows(hwnd,callback(child),0)
        return True
    user.EnumWindows(callback(window),0)
    return bool(messages)
