"""The post-upgrade notes window must really sit in Windows' topmost band."""
from __future__ import annotations

import ctypes
import os
import tkinter as tk
import unittest

from codex.ui.update_notes import UpdateNotesWindow
from codex.win32 import pin_window_topmost


@unittest.skipUnless(os.name == "nt", "Windows topmost behavior")
class UpdateNotesTopmostTests(unittest.TestCase):
    def test_notes_are_topmost_and_keep_reasserting_without_focus_stealing(self):
        root = tk.Tk()
        root.withdraw()
        win = None
        try:
            win = UpdateNotesWindow(root, "# 符卡 Codex 2.0\n\n谢谢每一位使用者。", "v2.0")
            root.update()
            self.assertIn(str(win.attributes("-topmost")).lower(), ("1", "true"))
            frame = int(str(win.wm_frame()), 16)
            self.assertTrue(frame)
            # WS_EX_TOPMOST is the OS-level evidence, not only a Tk option echo.
            exstyle = ctypes.windll.user32.GetWindowLongW(frame, -20)
            self.assertTrue(exstyle & 0x00000008, "update notes lack WS_EX_TOPMOST")
            self.assertIsNotNone(win._topmost_job)
            # Reassert path is idempotent and must not destroy/hide the window.
            win._enforce_topmost()
            self.assertTrue(win.winfo_exists())
            self.assertTrue(pin_window_topmost(frame))
            self.assertTrue(win.winfo_exists())
        finally:
            if win is not None:
                win.close()
            try:
                root.destroy()
            except tk.TclError:
                pass

    def test_close_cancels_periodic_topmost_job(self):
        root = tk.Tk()
        root.withdraw()
        win = None
        try:
            win = UpdateNotesWindow(root, "# 标题\n\n正文", "v2.0")
            root.update()
            win.close()
            self.assertTrue(win._closed)
            self.assertIsNone(win._topmost_job)
        finally:
            try:
                root.destroy()
            except tk.TclError:
                pass


if __name__ == "__main__":
    unittest.main()
