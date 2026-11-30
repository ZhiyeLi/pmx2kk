"""Serialize PMX2KK's own setup tasks. Never monitor the user's game processes."""
import ctypes
from ctypes import wintypes
import time

class SetupGate:
    """Windows releases an abandoned worker's mutex, including on cancellation."""
    def __init__(self, name='Local\\PMX2KK.EnvironmentSetup'):
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        self.kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        self.kernel.CreateMutexW.restype = wintypes.HANDLE
        self.kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.kernel.WaitForSingleObject.restype = wintypes.DWORD
        self.kernel.ReleaseMutex.argtypes = [wintypes.HANDLE]
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = self.kernel.CreateMutexW(None, False, name)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        self.acquired = False

    def try_acquire(self):
        if self.acquired:
            return True
        result = self.kernel.WaitForSingleObject(self.handle, 0)
        if result in (0, 0x80):  # acquired, or previous owner was cancelled
            self.acquired = True
            return True
        if result != 0x102:
            raise ctypes.WinError(ctypes.get_last_error())
        return False

    def acquire(self, status):
        while not self.try_acquire():
            status('另一个 PMX2KK 配置任务正在运行；当前任务等待，不会并行启动游戏。')
            time.sleep(1)

    def close(self):
        if self.handle:
            if self.acquired:
                self.kernel.ReleaseMutex(self.handle)
            self.kernel.CloseHandle(self.handle)
            self.handle = None
