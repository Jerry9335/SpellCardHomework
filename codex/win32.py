"""少量 Windows 启动期集成：DPI 感知与任务栏 AUMID。"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes


if os.name == "nt":
    _USER32 = ctypes.windll.user32
    _ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _USER32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _USER32.GetWindowThreadProcessId.restype = wintypes.DWORD
    _USER32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    _USER32.GetWindowTextLengthW.restype = ctypes.c_int
    _USER32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _USER32.GetWindowTextW.restype = ctypes.c_int
    _USER32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _USER32.GetWindowRect.restype = wintypes.BOOL
    _USER32.IsWindowVisible.argtypes = [wintypes.HWND]
    _USER32.IsWindowVisible.restype = wintypes.BOOL
    _USER32.EnumWindows.argtypes = [_ENUM_PROC, wintypes.LPARAM]
    _USER32.EnumWindows.restype = wintypes.BOOL
    _USER32.IsIconic.argtypes = [wintypes.HWND]
    _USER32.IsIconic.restype = wintypes.BOOL
    _USER32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    _USER32.ShowWindow.restype = wintypes.BOOL
    _USER32.SetForegroundWindow.argtypes = [wintypes.HWND]
    _USER32.SetForegroundWindow.restype = wintypes.BOOL
    _USER32.SwitchToThisWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
    _USER32.SwitchToThisWindow.restype = None
    _USER32.SetActiveWindow.argtypes = [wintypes.HWND]
    _USER32.SetActiveWindow.restype = wintypes.HWND
    _USER32.BringWindowToTop.argtypes = [wintypes.HWND]
    _USER32.BringWindowToTop.restype = wintypes.BOOL
    _USER32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_uint,
    ]
    _USER32.SetWindowPos.restype = wintypes.BOOL
else:
    _USER32 = None
    _ENUM_PROC = None


def make_dpi_aware() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def set_app_user_model_id(app_id: str) -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def make_dpi_aware_safe() -> None:
    """不抛异常的别名，方便在入口前调用。"""
    try:
        make_dpi_aware()
    except Exception:
        pass


def _window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    _USER32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def _window_title(hwnd: int) -> str:
    length = int(_USER32.GetWindowTextLengthW(hwnd))
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    _USER32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def _window_area(hwnd: int) -> int:
    rect = wintypes.RECT()
    if not _USER32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return 0
    return max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)


def find_process_main_window(pid: int, title_hint: str | None = None) -> int:
    """找某进程当前可见的最大顶层窗口；优先匹配标题包含的提示。"""
    if os.name != "nt":
        return 0
    matches: list[tuple[int, int]] = []
    hinted: list[tuple[int, int]] = []

    def callback(hwnd, _lparam):
        try:
            if _window_pid(hwnd) != pid or not _USER32.IsWindowVisible(hwnd):
                return True
            area = _window_area(hwnd)
            if area <= 0:
                return True
            if title_hint and title_hint in _window_title(hwnd):
                hinted.append((area, hwnd))
            matches.append((area, hwnd))
        except Exception:
            pass
        return True

    cb = _ENUM_PROC(callback)
    try:
        _USER32.EnumWindows(cb, 0)
    except Exception:
        return 0
    pool = hinted or matches
    if not pool:
        return 0
    return max(pool, key=lambda item: item[0])[1]


def focus_window(hwnd: int) -> bool:
    if os.name != "nt" or not hwnd:
        return False
    try:
        _USER32.ShowWindow(hwnd, 9 if _USER32.IsIconic(hwnd) else 5)  # restore / show
        try:
            _USER32.SetForegroundWindow(hwnd)
        except Exception:
            pass
        try:
            _USER32.SwitchToThisWindow(hwnd, True)
        except Exception:
            pass
        try:
            _USER32.SetActiveWindow(hwnd)
            _USER32.BringWindowToTop(hwnd)
        except Exception:
            pass
        return True
    except Exception:
        return False


def is_window_iconic(hwnd: int) -> bool:
    if os.name != "nt" or not hwnd:
        return False
    try:
        return bool(_USER32.IsIconic(hwnd))
    except Exception:
        return False


def pin_window_topmost(hwnd: int) -> bool:
    """把顶层窗口放入 Windows 置顶带并抬到最上面，不抢键盘焦点。

    仅用 Tk 的 lift() 只能在普通窗口层抬高；只设置一次 -topmost 也可能
    被后来出现的其他置顶窗口压住。更新说明窗口会周期性调用本函数，直到
    用户亲自关闭说明。
    """
    if os.name != "nt" or not hwnd:
        return False
    try:
        SWP_NOSIZE = 0x0001
        SWP_NOMOVE = 0x0002
        SWP_NOACTIVATE = 0x0010
        SWP_SHOWWINDOW = 0x0040
        SWP_NOOWNERZORDER = 0x0200
        return bool(_USER32.SetWindowPos(
            int(hwnd), wintypes.HWND(-1), 0, 0, 0, 0,
            SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_SHOWWINDOW | SWP_NOOWNERZORDER,
        ))
    except Exception:
        return False


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def monitor_work_area(x: int, y: int) -> tuple[int, int, int, int] | None:
    """返回坐标最近显示器的可用工作区（不含任务栏）；Windows API 不可用时返回 None。"""
    if os.name != "nt":
        return None
    try:
        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        user32.MonitorFromPoint.restype = wintypes.HANDLE
        user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MONITORINFO)]
        user32.GetMonitorInfoW.restype = wintypes.BOOL
        handle = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # MONITOR_DEFAULTTONEAREST
        if not handle:
            return None
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(_MONITORINFO)
        if not user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            return None
        rect = info.rcWork
        return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)
    except Exception:
        return None
