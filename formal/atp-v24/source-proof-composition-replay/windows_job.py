"""Run one local process tree in an owned kill-on-close Windows Job Object.

The child starts suspended and is assigned before execution, avoiding a child
spawn race. Closing this process's job handle also kills descendants on crashes.
No unrelated process name/PID or global process enumeration is used.
"""
import ctypes
from ctypes import wintypes as W
import msvcrt
import os
from pathlib import Path
import subprocess
import time


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in
                ['ReadOperationCount', 'WriteOperationCount', 'OtherOperationCount',
                 'ReadTransferCount', 'WriteTransferCount', 'OtherTransferCount']]


class BASIC_LIMITS(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_longlong), ('PerJobUserTimeLimit', ctypes.c_longlong),
                ('LimitFlags', W.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', W.DWORD),
                ('Affinity', ctypes.c_size_t), ('PriorityClass', W.DWORD), ('SchedulingClass', W.DWORD)]


class EXTENDED_LIMITS(ctypes.Structure):
    _fields_ = [('BasicLimitInformation', BASIC_LIMITS), ('IoInfo', IO_COUNTERS),
                ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
                ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]


class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', W.DWORD), ('lpReserved', W.LPWSTR), ('lpDesktop', W.LPWSTR), ('lpTitle', W.LPWSTR),
                ('dwX', W.DWORD), ('dwY', W.DWORD), ('dwXSize', W.DWORD), ('dwYSize', W.DWORD),
                ('dwXCountChars', W.DWORD), ('dwYCountChars', W.DWORD), ('dwFillAttribute', W.DWORD),
                ('dwFlags', W.DWORD), ('wShowWindow', W.WORD), ('cbReserved2', W.WORD),
                ('lpReserved2', ctypes.POINTER(ctypes.c_byte)), ('hStdInput', W.HANDLE),
                ('hStdOutput', W.HANDLE), ('hStdError', W.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [('hProcess', W.HANDLE), ('hThread', W.HANDLE), ('dwProcessId', W.DWORD), ('dwThreadId', W.DWORD)]


def run_owned(command, *, cwd, env, stdout_path, stderr_path, timeout_seconds, on_start=None):
    if os.name != 'nt':
        raise RuntimeError('This runner requires Windows; no shell fallback is used')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    declarations = {
        'CreateJobObjectW': ([ctypes.c_void_p, W.LPCWSTR], W.HANDLE),
        'SetInformationJobObject': ([W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD], W.BOOL),
        'AssignProcessToJobObject': ([W.HANDLE, W.HANDLE], W.BOOL),
        'TerminateJobObject': ([W.HANDLE, W.UINT], W.BOOL),
        'CloseHandle': ([W.HANDLE], W.BOOL),
        'CreateProcessW': ([W.LPCWSTR, W.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, W.BOOL, W.DWORD,
                            ctypes.c_void_p, W.LPCWSTR, ctypes.POINTER(STARTUPINFO), ctypes.POINTER(PROCESS_INFORMATION)], W.BOOL),
        'ResumeThread': ([W.HANDLE], W.DWORD),
        'WaitForSingleObject': ([W.HANDLE, W.DWORD], W.DWORD),
        'GetExitCodeProcess': ([W.HANDLE, ctypes.POINTER(W.DWORD)], W.BOOL),
        'TerminateProcess': ([W.HANDLE, W.UINT], W.BOOL),
    }
    for name, (args, result) in declarations.items():
        function = getattr(kernel, name)
        function.argtypes, function.restype = args, result
    def checked(value):
        if not value:
            raise ctypes.WinError(ctypes.get_last_error())
        return value
    job = checked(kernel.CreateJobObjectW(None, None))
    info = PROCESS_INFORMATION()
    assigned = False
    started = time.monotonic()
    try:
        limits = EXTENDED_LIMITS()
        limits.BasicLimitInformation.LimitFlags = 0x00002000  # KILL_ON_JOB_CLOSE
        checked(kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        with open(os.devnull, 'rb') as stdin, Path(stdout_path).open('wb') as stdout, Path(stderr_path).open('wb') as stderr:
            handles = [msvcrt.get_osfhandle(file.fileno()) for file in [stdin, stdout, stderr]]
            for handle in handles:
                os.set_handle_inheritable(handle, True)
            startup = STARTUPINFO()
            startup.cb, startup.dwFlags = ctypes.sizeof(startup), 0x00000100  # USESTDHANDLES
            startup.hStdInput, startup.hStdOutput, startup.hStdError = handles
            environment = ctypes.create_unicode_buffer('\0'.join(f'{key}={value}' for key, value in sorted(env.items(), key=lambda x: x[0].upper())) + '\0\0')
            command_line = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(x) for x in command]))
            try:
                checked(kernel.CreateProcessW(str(command[0]), command_line, None, None, True,
                                               0x00000004 | 0x00000400 | 0x08000000,  # SUSPENDED, UNICODE_ENVIRONMENT, NO_WINDOW
                                               environment, str(cwd), ctypes.byref(startup), ctypes.byref(info)))
            finally:
                for handle in handles:
                    os.set_handle_inheritable(handle, False)
            checked(kernel.AssignProcessToJobObject(job, info.hProcess))
            assigned = True
            record = {'command': [str(x) for x in command], 'pid': info.dwProcessId,
                      'ownedJobAssignedBeforeResume': True, 'killDescendantsOnJobClose': True,
                      'timeoutSeconds': timeout_seconds}
            if on_start:
                on_start(record)
            if kernel.ResumeThread(info.hThread) == 0xffffffff:
                raise ctypes.WinError(ctypes.get_last_error())
            deadline = time.monotonic() + timeout_seconds
            timed_out = False
            while True:
                status = kernel.WaitForSingleObject(info.hProcess, 250)
                if status == 0:
                    break
                if status != 0x102:  # WAIT_TIMEOUT
                    raise ctypes.WinError(ctypes.get_last_error())
                if time.monotonic() >= deadline:
                    checked(kernel.TerminateJobObject(job, 124))
                    timed_out = True
                    if kernel.WaitForSingleObject(info.hProcess, 10000) != 0:
                        raise RuntimeError('Owned process termination was not observed after timeout')
                    break
            code = W.DWORD()
            checked(kernel.GetExitCodeProcess(info.hProcess, ctypes.byref(code)))
            record.update(exitCode=code.value, timedOut=timed_out, seconds=round(time.monotonic() - started, 3))
            return record
    finally:
        if info.hProcess and not assigned:
            kernel.TerminateProcess(info.hProcess, 125)
            kernel.WaitForSingleObject(info.hProcess, 10000)
        # Includes cancellation/unhandled exceptions: only this owned job is terminated.
        kernel.CloseHandle(job)
        if info.hThread:
            kernel.CloseHandle(info.hThread)
        if info.hProcess:
            kernel.CloseHandle(info.hProcess)
