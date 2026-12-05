"""独立渲染境界看板并截图，用于 P0 视觉验收（不启动主程序）。"""
from __future__ import annotations

import os
import sys

import tkinter as tk
from PIL import ImageGrab

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from modules.dashboard_view import DashboardView  # noqa: E402
from modules import capture  # noqa: E402

COLORS = {
    "bg": "#141221", "panel": "#1c1830", "panel2": "#231d3a",
    "text": "#f2eef8", "muted": "#a89fc7", "gold": "#e8c46a",
    "accent": "#d7444f", "accent_dark": "#a8303a", "border": "#3a3157",
    "ok": "#7ed6a5", "warn": "#f2a65a", "err": "#ff6b6b",
}

SPECS = [
    {"id": "draws", "kind": "stat", "tone": "reimu", "char": "reimu",
     "title": "今日抽符", "value": "42", "unit": "张", "sub": "灵力 1.05M",
     "back_title": "夢想封印", "back_lines": ["今日已收 42 张符", "灵力 1.05M · 香火钱 ¥3.21"]},
    {"id": "cost", "kind": "stat", "tone": "marisa", "char": "marisa",
     "title": "香火钱", "value": "¥3.21", "unit": "", "sub": "今日香火钱",
     "back_title": "恋符", "back_lines": ["本月合计 ¥86.40", "账本只记在本机，不上传。"]},
    {"id": "barrier", "kind": "stat", "tone": "sakuya", "char": "sakuya",
     "title": "结界", "value": "张开", "unit": "", "sub": "端口 9222",
     "back_title": "時符", "back_lines": ["调试端口 9222 · 在线", "点「张开结界」启动专用答题浏览器。"]},
    {"id": "battle", "kind": "stat", "tone": "patchouli", "char": "patchouli",
     "title": "退治战绩", "value": "100%", "unit": "", "sub": "最近一轮退治",
     "back_title": "退治", "back_lines": ["对 20 · 错 0 · 待人工 0", "用时 312s · 正常收工"]},
    {"id": "gallery", "kind": "gallery", "tone": "reimu", "char": "reimu",
     "title": "绘卷", "value": "", "unit": "", "sub": "",
     "chars": [("灵梦", "reimu"), ("魔理沙", "marisa")],
     "back_title": "境界绘卷",
     "back_lines": ["灵梦：今日的香火钱，我记下了。", "魔理沙：残党太多的话，就再来一发。"]},
    {"id": "pending", "kind": "list", "tone": "remilia", "char": "remilia",
     "title": "残党", "value": "3", "unit": "题", "sub": "待退治的残党",
     "items": ["Q12 · 自动流程未能完成", "Q13 · 复核没拿到结论", "Q19 · 结构自动输入失败"],
     "back_title": "残党退治", "back_lines": ["Q12 · 自动流程未能完成", "Q13 · 复核没拿到结论", "Q19 · 结构自动输入失败"]},
    {"id": "chart", "kind": "chart", "tone": "marisa", "char": "marisa",
     "title": "香火钱 · 十四日", "value": "¥105.00", "unit": "", "sub": "近十四日合计",
     "series": [{"label": f"12/{i + 1:02d}", "value": float(i + 1), "tokens": 100 * (i + 1)}
                for i in range(14)],
     "back_title": "香火钱", "back_lines": ["合计 ¥105.00", "峰值 ¥14.00 · 12/14", "日均 ¥7.50"]},
    {"id": "license", "kind": "stat", "tone": "yukari", "char": "yukari",
     "title": "灵符", "value": "已激活", "unit": "", "sub": "结界稳固",
     "back_title": "灵符", "back_lines": ["本机灵符 …1234", "版本 v1.2.0",
                                         "一机一码 · 换机需重新登记。"]},
]

OUT = os.path.join(ROOT, "tools", "shots", "dashboard_p0.png")
OUT_BACK = os.path.join(ROOT, "tools", "shots", "dashboard_p0_back.png")


def main() -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    capture.make_dpi_aware()
    root = tk.Tk()
    try:
        root.tk.call("tk", "scaling", capture.dpi_scale() * 96 / 72)
    except Exception:
        pass
    root.title("境界看板 · P0")
    root.geometry("1500x760+80+80")
    root.configure(bg=COLORS["bg"])
    view = DashboardView(root, assets_dir=os.path.join(ROOT, "assets"),
                         colors=COLORS, font_ui="Microsoft YaHei UI",
                         font_title="楷体")
    view.pack(fill="both", expand=True)
    root.after(250, lambda: view.set_data(SPECS))

    def grab(path: str) -> None:
        root.update_idletasks()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(path)
        print("saved", path, w, h)

    def front() -> None:
        grab(OUT)
        view._faces = {"draws": "back", "cost": "back", "battle": "back",
                       "gallery": "back", "pending": "back", "chart": "back",
                       "license": "back"}
        view._reflow(force=True)

    def back() -> None:
        try:
            grab(OUT_BACK)
        finally:
            root.destroy()

    root.after(1400, front)
    root.after(2300, back)
    root.mainloop()


if __name__ == "__main__":
    main()
