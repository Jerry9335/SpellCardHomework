"""启动真实 App 实例，打开境界看板并截图（P0 集成验收）。"""
from __future__ import annotations

import importlib.util
import os
import sys

import tkinter as tk
from PIL import ImageGrab

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from modules import capture  # noqa: E402

OUT = os.path.join(ROOT, "tools", "shots", "app_dashboard.png")


def main() -> None:
    capture.make_dpi_aware()
    root = tk.Tk()
    try:
        root.tk.call("tk", "scaling", capture.dpi_scale() * 96 / 72)
    except Exception:
        pass

    spec = importlib.util.spec_from_file_location("sch_app", os.path.join(ROOT, "app.pyw"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    app = mod.App(root)
    root.update_idletasks()
    root.update()
    app._toggle_dashboard()
    root.update_idletasks()
    root.update()

    def shot() -> None:
        try:
            root.update_idletasks()
            x, y = root.winfo_rootx(), root.winfo_rooty()
            w, h = root.winfo_width(), root.winfo_height()
            ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(OUT)
            print("saved", OUT, w, h, "open=", app._dash_open)
        finally:
            try:
                root.destroy()
            except Exception:
                pass
            os._exit(0)

    root.after(1100, shot)
    root.mainloop()


if __name__ == "__main__":
    main()
