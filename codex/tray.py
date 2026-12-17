"""符卡 Codex 的 Windows 通知区域图标（Shell_NotifyIconW），纯 ctypes，无第三方依赖。

托盘动作只通过回调送出（例如 app 的线程安全队列），不直接碰 Tk。
"""
from __future__ import annotations

import ctypes
import os
import threading
import time
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
shell32 = ctypes.windll.shell32

WM_APP = 0x8000
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B
WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_NULL = 0x0000
NIN_SELECT = 0x0400
NIN_BALLOONUSERCLICK = 0x0405

NIM_ADD = 0
NIM_MODIFY = 1
NIM_DELETE = 2
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010
NIIF_INFO = 0x00000001
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010
LR_DEFAULTSIZE = 0x0040
IDI_APPLICATION = 32512
MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                             wintypes.WPARAM, wintypes.LPARAM)


class _WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HANDLE),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", wintypes.HICON),
    ]


class _NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
    ]


user32.CreateWindowExW.restype = wintypes.HWND
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p,
]
user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT,
                                  wintypes.WPARAM, wintypes.LPARAM]
user32.RegisterClassExW.argtypes = [ctypes.POINTER(_WNDCLASSEXW)]
user32.RegisterClassExW.restype = ctypes.c_ushort
user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
user32.RegisterWindowMessageW.restype = wintypes.UINT
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                               wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                wintypes.WPARAM, wintypes.LPARAM]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT,
                               ctypes.c_size_t, wintypes.LPCWSTR]
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                  ctypes.c_void_p]
user32.TrackPopupMenu.restype = ctypes.c_int
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.LoadImageW.restype = wintypes.HANDLE
user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                              ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.LoadIconW.restype = wintypes.HANDLE
user32.LoadIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
user32.DestroyIcon.argtypes = [wintypes.HANDLE]
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD,
                                      ctypes.POINTER(_NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL
kernel32.GetModuleHandleW.restype = wintypes.HANDLE


class TrayIcon:
    """通知区域图标；start() 后在线程里跑消息循环。"""

    def __init__(self, icon_path: str, tooltip: str = "符卡 Codex",
                 on_action=None, state_provider=None) -> None:
        self._icon_path = icon_path
        self._tooltip = (tooltip or "符卡 Codex")[:127]
        self._on_action = on_action
        self._state_provider = state_provider
        self._thread: threading.Thread | None = None
        self._hwnd = 0
        self._hicon = 0
        self._own_icon = False
        self._nid = None
        self._ready = False
        self._error = ""
        self._stop = False
        self._wndproc = None
        self._taskbar_msg = 0
        self._class_name = f"SpellCardCodexTray_{os.getpid()}_{id(self)}"
        self._cb_msg = WM_APP + 20

    # ------------------------------------------------------------------ API
    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def error(self) -> str:
        return self._error

    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="tray-icon")
        self._thread.start()

    def wait_ready(self, timeout: float = 3.0) -> bool:
        end = time.time() + max(0.0, timeout)
        while time.time() < end:
            if self._ready or self._error:
                return self._ready
            time.sleep(0.05)
        return self._ready

    def notify(self, title: str, message: str) -> bool:
        """Show a tray balloon; clicking it emits ``open_update``."""
        nid = self._nid
        if not self._ready or nid is None or self._stop:
            return False
        try:
            nid.uFlags = NIF_INFO
            nid.szInfoTitle = str(title or "符卡 Codex")[:63]
            nid.szInfo = str(message or "")[:255]
            nid.dwInfoFlags = NIIF_INFO
            return bool(shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))
        except Exception:
            return False

    def stop(self) -> None:
        self._stop = True
        try:
            if self._hwnd:
                user32.PostMessageW(self._hwnd, WM_CLOSE, 0, 0)
        except Exception:
            pass
        if self._thread is not None:
            self._thread.join(timeout=1.5)
        self._thread = None

    # ------------------------------------------------------------------ 内部
    def _emit(self, action: str) -> None:
        if self._on_action is None:
            return
        try:
            self._on_action(action)
        except Exception:
            pass

    def _load_icon(self) -> None:
        try:
            h = user32.LoadImageW(None, self._icon_path, IMAGE_ICON, 0, 0,
                                  LR_LOADFROMFILE | LR_DEFAULTSIZE)
            if h:
                self._hicon = h
                self._own_icon = True
                return
        except Exception:
            pass
        try:
            self._hicon = user32.LoadIconW(
                None, ctypes.cast(ctypes.c_void_p(IDI_APPLICATION), wintypes.LPCWSTR))
        except Exception:
            self._hicon = 0

    def _add_icon(self) -> None:
        if self._stop or not self._hwnd:
            return
        try:
            nid = _NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
            nid.hWnd = self._hwnd
            nid.uID = 1
            nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = self._cb_msg
            nid.hIcon = self._hicon
            nid.szTip = self._tooltip
            self._nid = nid
            ok = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))
            self._ready = ok
            if not ok:
                self._error = "Shell_NotifyIcon 失败"
        except Exception as exc:
            self._error = str(exc)[:200]

    def _remove_icon(self) -> None:
        try:
            if self._nid is not None:
                nid = self._nid
                nid.uFlags = 0
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        except Exception:
            pass
        self._nid = None
        self._ready = False

    def _show_menu(self) -> None:
        try:
            state = {}
            if self._state_provider is not None:
                try:
                    state = self._state_provider() or {}
                except Exception:
                    state = {}
            current_book = str(state.get("current_book") or "")
            hmenu = user32.CreatePopupMenu()
            if not hmenu:
                return
            user32.AppendMenuW(hmenu, MF_STRING, 1, "符卡 Codex 大厅")
            user32.AppendMenuW(hmenu, MF_STRING, 2, "符卡作业簿")
            user32.AppendMenuW(hmenu, MF_STRING, 3, "符卡单词簿")
            user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(hmenu, MF_STRING, 4, "设置")
            user32.AppendMenuW(hmenu, MF_STRING, 5, "关于符卡 Codex")
            user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            if current_book:
                user32.AppendMenuW(hmenu, MF_STRING, 7, "退出当前书")
                user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            user32.AppendMenuW(hmenu, MF_STRING, 6, "退出符卡 Codex")
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetForegroundWindow(self._hwnd)
            cmd = user32.TrackPopupMenu(
                hmenu, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
                pt.x, pt.y, 0, self._hwnd, None)
            user32.DestroyMenu(hmenu)
            user32.PostMessageW(self._hwnd, WM_NULL, 0, 0)
            if cmd == 1:
                self._emit("restore")
            elif cmd == 2:
                self._emit("homework")
            elif cmd == 3:
                self._emit("lexicon")
            elif cmd == 4:
                self._emit("settings")
            elif cmd == 5:
                self._emit("about")
            elif cmd == 6:
                self._emit("exit")
            elif cmd == 7:
                self._emit("exit_book")
        except Exception:
            pass

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == self._cb_msg:
                m = int(lparam) & 0xFFFF
                if m in (WM_LBUTTONUP, WM_LBUTTONDBLCLK, NIN_SELECT):
                    self._emit("restore")
                elif m in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._show_menu()
                elif m == NIN_BALLOONUSERCLICK:
                    self._emit("open_update")
                return 0
            if msg == self._taskbar_msg:
                self._ready = False
                self._add_icon()
                return 0
            if msg == WM_CLOSE:
                self._remove_icon()
                user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            pass
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _run(self) -> None:
        try:
            hinst = kernel32.GetModuleHandleW(None)
            self._wndproc = WNDPROC(self._wnd_proc)
            wc = _WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
            wc.lpfnWndProc = self._wndproc
            wc.hInstance = hinst
            wc.lpszClassName = self._class_name
            if not user32.RegisterClassExW(ctypes.byref(wc)):
                self._error = "RegisterClassEx 失败"
                return
            self._taskbar_msg = user32.RegisterWindowMessageW("TaskbarCreated")
            self._hwnd = user32.CreateWindowExW(
                0, self._class_name, "SpellCardCodexTray", 0,
                0, 0, 0, 0, None, None, hinst, None)
            if not self._hwnd:
                self._error = "CreateWindowEx 失败"
                return
            self._load_icon()
            # 登录自启时 Explorer 可能晚一点起来；失败就重试几秒。
            for _attempt in range(10):
                self._add_icon()
                if self._ready or self._stop:
                    break
                time.sleep(0.5)
            msg = wintypes.MSG()
            while not self._stop:
                ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if ret == 0 or ret == -1:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:
            self._error = str(exc)[:200]
        finally:
            self._remove_icon()
            try:
                if self._own_icon and self._hicon:
                    user32.DestroyIcon(self._hicon)
            except Exception:
                pass
            self._hicon = 0
            self._hwnd = 0
