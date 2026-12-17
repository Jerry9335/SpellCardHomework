"""Windows 任务栏进度（ITaskbarList3）。非 Windows 或 COM 失败时静默降级。"""
from __future__ import annotations

import ctypes
import os
import uuid
from ctypes import wintypes

TBPF_NOPROGRESS = 0x0
TBPF_INDETERMINATE = 0x1
TBPF_NORMAL = 0x2
TBPF_ERROR = 0x4
TBPF_PAUSED = 0x8
_FLAGS = {"none": 0, "indeterminate": 1, "normal": 2, "error": 4, "paused": 8}
_GA_ROOT = 2


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(text: str) -> _GUID:
    value = uuid.UUID(text)
    out = _GUID()
    out.Data1 = value.time_low
    out.Data2 = value.time_mid
    out.Data3 = value.time_hi_version
    for i, byte in enumerate(value.bytes[8:]):
        out.Data4[i] = byte
    return out


_CLSID = _guid("{56FDF344-FD6D-11d0-958A-006097C9A090}")
_IID4 = _guid("{C43DC798-95D1-4BEA-9030-BB99E2983A1A}")   # ITaskbarList4（Win8.1+）
_IID3 = _guid("{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEA84}")   # ITaskbarList3（回退）


class TaskbarProgress:
    def __init__(self, widget):
        self._ok = False
        self._ptr = ctypes.c_void_p()
        self._hwnd = 0
        self._ole = None
        self._set_value = None
        self._set_state = None
        if os.name != "nt":
            return
        try:
            self._ole = ctypes.WinDLL("ole32")
            user32 = ctypes.WinDLL("user32")
            self._ole.CoInitialize.argtypes = [ctypes.c_void_p]
            self._ole.CoInitialize.restype = ctypes.c_long
            self._ole.CoCreateInstance.argtypes = [
                ctypes.POINTER(_GUID), ctypes.c_void_p, wintypes.DWORD,
                ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)]
            self._ole.CoCreateInstance.restype = ctypes.c_long
            user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
            user32.GetAncestor.restype = wintypes.HWND
            self._ole.CoInitialize(None)
            ptr = ctypes.c_void_p()
            hr = self._ole.CoCreateInstance(
                ctypes.byref(_CLSID), None, 1, ctypes.byref(_IID4), ctypes.byref(ptr))
            if hr != 0 or not ptr.value:
                ptr = ctypes.c_void_p()
                hr = self._ole.CoCreateInstance(
                    ctypes.byref(_CLSID), None, 1, ctypes.byref(_IID3), ctypes.byref(ptr))
            if hr != 0 or not ptr.value:
                return
            table = ctypes.cast(
                ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            HRESULT = ctypes.c_long
            init = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p)(int(table[3]))
            self._set_value = ctypes.WINFUNCTYPE(
                HRESULT, ctypes.c_void_p, wintypes.HWND,
                ctypes.c_ulonglong, ctypes.c_ulonglong)(int(table[9]))
            self._set_state = ctypes.WINFUNCTYPE(
                HRESULT, ctypes.c_void_p, wintypes.HWND, ctypes.c_int)(int(table[10]))
            init(ptr)
            hwnd = int(widget.winfo_id())
            root = user32.GetAncestor(wintypes.HWND(hwnd), _GA_ROOT)
            self._hwnd = int(root or hwnd)
            self._ptr = ptr
            self._ok = True
        except Exception:
            self._ok = False

    @property
    def ok(self) -> bool:
        return bool(self._ok)

    def set(self, done: int, total: int, state: str = "normal") -> None:
        if not self._ok:
            return
        try:
            flag = _FLAGS.get(state, TBPF_NORMAL)
            if total <= 0:
                flag = TBPF_INDETERMINATE
            self._set_state(self._ptr, wintypes.HWND(self._hwnd), int(flag))
            if total > 0 and flag != TBPF_INDETERMINATE:
                self._set_value(self._ptr, wintypes.HWND(self._hwnd),
                                int(max(0, done)), int(total))
        except Exception:
            pass

    def clear(self) -> None:
        if not self._ok:
            return
        try:
            self._set_state(self._ptr, wintypes.HWND(self._hwnd), TBPF_NOPROGRESS)
        except Exception:
            pass

    def close(self) -> None:
        if self._ok and self._ptr:
            try:
                table = ctypes.cast(
                    self._ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
                release = ctypes.WINFUNCTYPE(
                    ctypes.c_ulong, ctypes.c_void_p)(int(table[2]))
                release(self._ptr)
            except Exception:
                pass
            self._ptr = ctypes.c_void_p()
            self._ok = False
        try:
            if self._ole is not None:
                self._ole.CoUninitialize()
        except Exception:
            pass
