"""Launch an ORCA driver suspended and contain its entire process tree in a Windows Job."""

from contextlib import ExitStack
import ctypes as C
from ctypes import wintypes as W
import math
import msvcrt
import os
import subprocess
from time import monotonic, sleep
import _winapi


_kernel = C.WinDLL("kernel32", use_last_error=True)
_CREATE_SUSPENDED = 0x4
_DETACHED_PROCESS = 0x8


def _function(name, result, *arguments):
    function = getattr(_kernel, name)
    function.restype, function.argtypes = result, arguments
    return function


_create_job = _function("CreateJobObjectW", W.HANDLE, W.LPVOID, W.LPCWSTR)
_set_limits = _function("SetInformationJobObject", W.BOOL, W.HANDLE, C.c_int, W.LPVOID, W.DWORD)
_assign = _function("AssignProcessToJobObject", W.BOOL, W.HANDLE, W.HANDLE)
_query = _function("QueryInformationJobObject", W.BOOL, W.HANDLE, C.c_int, W.LPVOID, W.DWORD, W.LPVOID)
_in_job = _function("IsProcessInJob", W.BOOL, W.HANDLE, W.HANDLE, C.POINTER(W.BOOL))
_terminate = _function("TerminateJobObject", W.BOOL, W.HANDLE, W.UINT)
_resume = _function("ResumeThread", W.DWORD, W.HANDLE)


class _BasicLimits(C.Structure):
    _fields_ = [("process_time", C.c_int64), ("job_time", C.c_int64), ("flags", W.DWORD),
                ("min_ws", C.c_size_t), ("max_ws", C.c_size_t), ("active_limit", W.DWORD),
                ("affinity", C.c_size_t), ("priority", W.DWORD), ("scheduling", W.DWORD)]


class _ExtendedLimits(C.Structure):
    _fields_ = [("basic", _BasicLimits), ("io_counters", C.c_uint64 * 6),
                ("memory_limits_and_peaks", C.c_size_t * 4)]


def _checked(value):
    if not value:
        raise C.WinError(C.get_last_error())
    return value


class WindowsJob:
    def __init__(self, args, cwd, output, env):
        self.args, self.returncode = args, None
        self.job = self.driver = None
        with ExitStack() as cleanup:
            self.job = _checked(_create_job(None, None))
            cleanup.callback(_winapi.CloseHandle, self.job)
            limits = _ExtendedLimits()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            _checked(_set_limits(self.job, 9, C.byref(limits), C.sizeof(limits)))
            with ExitStack() as handles:
                stdin = handles.enter_context(open(os.devnull, "rb"))
                current = _winapi.GetCurrentProcess()
                inherited = []
                for stream in (stdin, output):
                    handle = _winapi.DuplicateHandle(current, msvcrt.get_osfhandle(stream.fileno()),
                                                     current, 0, True, _winapi.DUPLICATE_SAME_ACCESS)
                    handles.callback(_winapi.CloseHandle, handle)
                    inherited.append(handle)
                startup = subprocess.STARTUPINFO()
                startup.dwFlags = subprocess.STARTF_USESTDHANDLES
                startup.hStdInput, startup.hStdOutput = inherited
                startup.hStdError = startup.hStdOutput
                startup.lpAttributeList = {"handle_list": inherited}
                # Explicit standard handles suffice. Starting detached avoids a
                # transient Windows console host in the ORCA process tree.
                self.driver, thread, self.pid, _ = _winapi.CreateProcess(
                    str(args[0]), subprocess.list2cmdline(args), None, None, True,
                    _CREATE_SUSPENDED | _DETACHED_PROCESS, env, str(cwd), startup)
                cleanup.callback(_winapi.CloseHandle, self.driver)
                handles.callback(_winapi.CloseHandle, thread)
                try:
                    _checked(_assign(self.job, self.driver))
                    if _resume(thread) == 0xffffffff:
                        raise C.WinError(C.get_last_error())
                except BaseException:
                    _winapi.TerminateProcess(self.driver, 1)
                    _winapi.WaitForSingleObject(self.driver, _winapi.INFINITE)
                    raise
            cleanup.pop_all()

    def wait(self, timeout=None):
        ms = _winapi.INFINITE if timeout is None else min(0xfffffffe, max(0, math.ceil(timeout * 1000)))
        if _winapi.WaitForSingleObject(self.driver, ms) == _winapi.WAIT_TIMEOUT:
            raise subprocess.TimeoutExpired(self.args, timeout)
        self.returncode = _winapi.GetExitCodeProcess(self.driver)
        return self.returncode

    def poll(self):
        if self.returncode is None and _winapi.WaitForSingleObject(self.driver, 0) == _winapi.WAIT_OBJECT_0:
            self.returncode = _winapi.GetExitCodeProcess(self.driver)
        return self.returncode

    def _members(self):
        capacity = 16
        for _ in range(5):
            class ProcessList(C.Structure):
                _fields_ = [("assigned", W.DWORD), ("listed", W.DWORD), ("pids", C.c_size_t * capacity)]

            members = ProcessList()
            ok = _query(self.job, 3, C.byref(members), C.sizeof(members), None)  # JobObjectBasicProcessIdList
            if ok and members.listed == members.assigned:
                return set(members.pids[:members.listed])
            if not ok and C.get_last_error() != 234:  # ERROR_MORE_DATA
                raise C.WinError(C.get_last_error())
            capacity = max(capacity * 2, members.assigned)
        return None

    def _running_member(self, pid):
        try:
            # SYNCHRONIZE and PROCESS_QUERY_LIMITED_INFORMATION; this handle cannot terminate a process.
            handle = _winapi.OpenProcess(0x100000 | 0x1000, False, pid)
        except PermissionError:
            return True
        except OSError as exc:
            if exc.winerror == 87:  # The process exited and its PID disappeared.
                return False
            raise
        try:
            member = W.BOOL()
            _checked(_in_job(handle, self.job, C.byref(member)))
            return bool(member.value) and _winapi.WaitForSingleObject(handle, 0) == _winapi.WAIT_TIMEOUT
        finally:
            _winapi.CloseHandle(handle)

    def active(self):
        if self.poll() is None:
            return True
        # Accounting can still count the signaled driver. Its retained handle pins
        # the PID, so exclude that specific driver and inspect each child's handle.
        examined = {self.pid}
        for _ in range(4):
            members = self._members()
            if members is None:
                return True
            unseen = members - examined
            if not unseen:
                return False
            if any(self._running_member(pid) for pid in unseen):
                return True
            # A terminating child could have launched another before we checked it.
            examined.update(unseen)
        return True

    def children_remain(self):
        # A nested worker can own a console host that finishes just after its
        # driver. Give the tree a bounded time to drain before reporting an orphan.
        deadline = monotonic() + .30
        while self.active():
            remaining = deadline - monotonic()
            if remaining <= 0.:
                return True
            sleep(min(.025, remaining))
        return False

    def stop(self, grace):
        _checked(_terminate(self.job, 1))
        deadline = monotonic() + max(1., grace)
        while self.active() and monotonic() < deadline:
            sleep(.05)
        return self.poll() is not None and not self.active()

    def close(self):
        for handle in (self.job, self.driver):
            _winapi.CloseHandle(handle)
