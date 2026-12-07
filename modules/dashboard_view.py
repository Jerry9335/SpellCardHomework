"""境界看板：主窗口里的一面 Canvas 符卡墙。

支持：
- 8 块磁贴，4 列网格；每块可 1×1 / 2×1 / 2×2 / 4×2
- 手动翻面动画（点击，17 帧余弦缓动）
- 全自动翻面（12s 轮换，背面停留 5.5s，可开关）
- 右键改尺寸、拖动换位，排列写进 config
- 数据变化高亮、双击详情
"""
from __future__ import annotations

import json
import math
import time
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from modules import dashboard_art, dashboard_tiles

_FLIP_STEPS = 17
_FLIP_INTERVAL_MS = 16
_MIN_COLS = 4
_MAX_COLS = 8
_MAX_ROWS = 4
_SIZE_OPTIONS = (
    (1, 1, "小 · 1×1"),
    (2, 1, "宽 · 2×1"),
    (2, 2, "大 · 2×2"),
    (4, 2, "全景 · 4×2"),
)


class DashboardView(tk.Frame):
    def __init__(self, master, *, assets_dir: str, colors: dict,
                 font_ui: str, font_title: str, on_detail=None,
                 layout=None, on_layout_change=None, on_status=None) -> None:
        super().__init__(master, bg=colors.get("bg", "#141221"),
                         bd=0, highlightthickness=0)
        self.assets_dir = assets_dir
        self.colors = colors
        self._font_ui = font_ui
        self._font_title = font_title
        self._on_detail = on_detail
        self._on_layout_change = on_layout_change
        self._on_status = on_status
        self._layout_raw = layout if isinstance(layout, dict) else {}
        self._order: list[str] = []
        self._spans: dict[str, tuple[int, int]] = {}

        self.canvas = tk.Canvas(self, bg=colors.get("bg", "#141221"),
                                bd=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Button-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Double-Button-1>", self._on_double)
        self.canvas.bind("<Button-3>", self._on_right)
        self.canvas.bind("<Motion>", self._on_hover)

        self._specs: list[dict] = []
        self._sig = ""
        self._faces: dict[str, str] = {}
        self._rects: dict[str, tuple[float, float, float, float]] = {}
        self._items: dict[str, int] = {}
        self._photos: dict[tuple, ImageTk.PhotoImage] = {}
        self._pil: dict[tuple, Image.Image] = {}
        self._layout_job = None
        self._click_job = None
        self._click_sid: str | None = None
        self._press: dict | None = None
        self._drag: dict | None = None
        self._pending_specs: list[dict] | None = None
        self._suppress_click_until = 0.0
        self._anim: dict[str, dict] = {}
        self._auto_on = True
        self._auto_job = None
        self._auto_back_job = None
        self._auto_flipped: set[str] = set()
        self._auto_cursor = 0
        self._manual_until: dict[str, float] = {}
        self._flash_jobs: list[str] = []
        self._flash_photos: list[ImageTk.PhotoImage] = []
        self._drop_item = None
        self._empty_item = None
        self._last_size = (0, 0)
        self._draw_empty("灵梦：正在算今日的香火钱……")

    # ------------------------------------------------------------------ 数据
    def set_data(self, specs: list[dict]) -> None:
        if self._drag is not None:
            self._pending_specs = list(specs)
            return
        new_sig = dashboard_tiles.signature(specs)
        if new_sig == self._sig and len(specs) == len(self._specs):
            return
        old = {str(s.get("id")): json.dumps(s, ensure_ascii=False, sort_keys=True)
               for s in self._specs}
        self._cancel_animations()
        self._specs = list(specs)
        self._sig = new_sig
        ids = {str(s.get("id")) for s in self._specs}
        self._faces = {k: v for k, v in self._faces.items() if k in ids}
        self._reconcile_layout()
        self._photos.clear()
        self._pil.clear()
        self._draw_empty("灵梦：正在算今日的香火钱……")
        self._reflow(force=True)
        if self._auto_on and self._auto_job is None and self._specs:
            self._schedule_auto(3000)
        changed = []
        for spec in self._specs:
            sid = str(spec.get("id"))
            new = json.dumps(spec, ensure_ascii=False, sort_keys=True)
            if old.get(sid) is not None and old.get(sid) != new:
                changed.append(sid)
        if changed:
            try:
                self.after(70, lambda: [self._flash(sid) for sid in changed])
            except Exception:
                pass

    def _default_span(self, spec: dict) -> tuple[int, int]:
        raw = spec.get("span")
        norm = self._norm_span(raw)
        if norm is not None:
            return norm
        if spec.get("kind") in ("gallery", "list", "chart"):
            return (2, 1)
        return (1, 1)

    def _norm_span(self, raw) -> tuple[int, int] | None:
        if not isinstance(raw, (list, tuple)) or len(raw) != 2:
            return None
        try:
            cw, ch = int(raw[0]), int(raw[1])
        except (TypeError, ValueError):
            return None
        if 1 <= cw <= _MAX_COLS and 1 <= ch <= 2:
            return (cw, ch)
        return None

    def _reconcile_layout(self) -> None:
        ids = [str(s.get("id")) for s in self._specs]
        if not ids:
            return
        defaults = {str(s.get("id")): self._default_span(s) for s in self._specs}
        migrated = False
        if not self._order:
            saved = self._layout_raw if isinstance(self._layout_raw, dict) else {}
            raw_order = saved.get("order") or []
            order = [str(x) for x in raw_order if str(x) in ids]
            order += [sid for sid in ids if sid not in order]
            raw_spans = saved.get("spans") or {}
            spans = {}
            for sid in ids:
                spans[sid] = self._norm_span(raw_spans.get(sid)) or defaults[sid]
            # 旧布局把绘卷存成 2×1；1.2.2 改成 2×2 后正好补满 4×4。
            # 迁移只做一次；用户之后手动改回 2×1 会保留。
            try:
                saved_v = int(saved.get("v") or 1)
            except Exception:
                saved_v = 1
            if saved_v < 2 and "gallery" in spans:
                spans["gallery"] = (2, 2)
                migrated = True
            self._layout_raw = {}
        else:
            order = [sid for sid in self._order if sid in ids]
            order += [sid for sid in ids if sid not in order]
            spans = {sid: (self._spans.get(sid) or defaults[sid]) for sid in ids}
        if not self._fits(order, spans):
            order = list(ids)
            spans = dict(defaults)
        self._order = order
        self._spans = spans
        if migrated:
            self._notify_layout()

    # ------------------------------------------------------------------ 布局
    def _on_configure(self, _ev=None) -> None:
        if self._layout_job is not None:
            try:
                self.after_cancel(self._layout_job)
            except Exception:
                pass
        self._layout_job = self.after(120, self._reflow)

    def _canvas_xy(self, ev) -> tuple[float, float]:
        return self.canvas.canvasx(ev.x), self.canvas.canvasy(ev.y)

    @staticmethod
    def _pack(order: list[str], spans: dict[str, tuple[int, int]], cols: int):
        occupied: set[tuple[int, int]] = set()
        rects: dict[str, tuple[int, int, int, int]] = {}
        rows = 0
        for sid in order:
            cw, ch = spans.get(sid, (1, 1))
            cw = max(1, min(cols, int(cw)))
            ch = max(1, min(2, int(ch)))
            placed = False
            for r in range(0, 64):
                for c in range(0, cols - cw + 1):
                    cells = [(r + dy, c + dx) for dy in range(ch) for dx in range(cw)]
                    if any(cell in occupied for cell in cells):
                        continue
                    occupied.update(cells)
                    rects[sid] = (c, r, cw, ch)
                    rows = max(rows, r + ch)
                    placed = True
                    break
                if placed:
                    break
            if not placed:
                rects[sid] = (0, rows, cw, ch)
                rows += ch
        return rects, max(1, rows)

    def _fits(self, order: list[str], spans: dict[str, tuple[int, int]]) -> bool:
        for cols in range(_MIN_COLS, _MAX_COLS + 1):
            _, rows = self._pack(order, spans, cols)
            if rows <= _MAX_ROWS:
                return True
        return False

    def _choose_grid(self, order: list[str], spans: dict[str, tuple[int, int]],
                     w: int, h: int):
        """在 4..8 列里挑一个：优先铺满、无空位，再取最大的方格。"""
        margin, gap = 10, 10
        area = sum(max(1, int(spans.get(sid, (1, 1))[0]))
                   * max(1, int(spans.get(sid, (1, 1))[1])) for sid in order)
        candidates = []
        for cols in range(_MIN_COLS, _MAX_COLS + 1):
            grid, rows = self._pack(order, spans, cols)
            if rows > _MAX_ROWS:
                continue
            cell = min((w - 2 * margin - (cols - 1) * gap) / cols,
                       (h - 2 * margin - (rows - 1) * gap) / rows)
            if cell < 60:
                continue
            empty = max(0, cols * rows - area)
            candidates.append((cols, rows, grid, cell, empty))
        if not candidates:
            return None
        # 默认是横向两行符卡墙：优先挑行数 2、无空位的排法；
        # 16 格正好是 8 列 × 2 行。没有两行方案时再退回其他排法。
        two_rows = [c for c in candidates if c[1] == 2 and c[4] == 0]
        if two_rows:
            best = max(two_rows, key=lambda c: c[3])
            return best[0], best[1], best[2], best[3]
        full = [c for c in candidates if c[4] == 0]
        if full:
            best = min(full, key=lambda c: (abs(c[0] - c[1]), -c[3]))
            return best[0], best[1], best[2], best[3]
        best = max(candidates, key=lambda c: c[3])
        return best[0], best[1], best[2], best[3]

    def _reflow(self, force: bool = False) -> None:
        self._layout_job = None
        if self._drag is not None:
            return
        w = int(self.canvas.winfo_width())
        h = int(self.canvas.winfo_height())
        if w < 240 or h < 140:
            return
        if not self._specs:
            self._draw_empty("灵梦：正在算今日的香火钱……")
            return
        if not force and (w, h) == self._last_size:
            return
        self._last_size = (w, h)
        chosen = self._choose_grid(self._order, self._spans, w, h)
        if chosen is None:
            return
        cols, rows, grid, side = chosen
        gap = 10
        wall_w = cols * side + (cols - 1) * gap
        wall_h = rows * side + (rows - 1) * gap
        ox = (w - wall_w) / 2
        oy = (h - wall_h) / 2
        self._hide_empty()
        self._cancel_animations()
        self._clear_flash()
        self._clear_drop()
        self.canvas.delete("tile")
        self._rects.clear()
        self._items.clear()
        self._photos.clear()
        self._pil.clear()
        by_id = {str(s.get("id")): s for s in self._specs}
        for sid in self._order:
            spec = by_id.get(sid)
            gcell = grid.get(sid)
            if spec is None or gcell is None:
                continue
            c, r, cw, ch = gcell
            x = ox + c * (side + gap)
            y = oy + r * (side + gap)
            tw = cw * side + (cw - 1) * gap
            th = ch * side + (ch - 1) * gap
            self._rects[sid] = (x, y, tw, th)
            face = self._faces.get(sid, "front")
            photo = self._photo_for(spec, tw, th, face)
            item = self.canvas.create_image(x, y, anchor="nw", image=photo,
                                            tags=("tile", f"tile:{sid}"))
            self._items[sid] = item

    def _photo_for(self, spec: dict, w: float, h: float, face: str):
        key = (str(spec.get("id")), int(w), int(h), face, self._sig)
        cached = self._photos.get(key)
        if cached is not None:
            return cached
        pil = self._pil_for(spec, w, h, face)
        photo = ImageTk.PhotoImage(pil)
        self._photos[key] = photo
        if len(self._photos) > 48:
            for old in list(self._photos)[:24]:
                self._photos.pop(old, None)
        return photo

    def _pil_for(self, spec: dict, w: float, h: float, face: str) -> Image.Image:
        key = (str(spec.get("id")), int(w), int(h), face, self._sig)
        cached = self._pil.get(key)
        if cached is None:
            cached = dashboard_art.render_tile(spec, int(w), int(h), face, self.assets_dir)
            self._pil[key] = cached
        return cached

    # ------------------------------------------------------------------ 点击 / 拖拽
    def _on_press(self, ev) -> None:
        if self._drag is not None:
            return
        x, y = self._canvas_xy(ev)
        sid = self._hit(x, y)
        if sid is None:
            return
        if sid in self._anim:
            return
        if self._click_job is not None:
            try:
                self.after_cancel(self._click_job)
            except Exception:
                pass
            self._click_job = None
            self._click_sid = None
        item = self._items.get(sid)
        if item is None:
            return
        self._press = {"sid": sid, "x": x, "y": y, "item": item,
                       "orig": tuple(self.canvas.coords(item))}

    def _on_drag_motion(self, ev) -> None:
        if self._drag is None:
            p = self._press
            if p is None:
                return
            x, y = self._canvas_xy(ev)
            if abs(x - p["x"]) + abs(y - p["y"]) < 7:
                return
            self._begin_drag(ev)
        self._move_drag(ev)

    def _begin_drag(self, ev) -> None:
        p = self._press
        if p is None:
            return
        self._press = None
        if self._click_job is not None:
            try:
                self.after_cancel(self._click_job)
            except Exception:
                pass
            self._click_job = None
            self._click_sid = None
        item = p["item"]
        x, y = self._canvas_xy(ev)
        ox = x - p["orig"][0]
        oy = y - p["orig"][1]
        self._drag = {"sid": p["sid"], "item": item, "ox": ox, "oy": oy,
                      "target": None, "after": False}
        try:
            self.canvas.tag_raise(item)
            self.canvas.configure(cursor="fleur")
            self.canvas.grab_set()
        except Exception:
            pass
        for job in (self._auto_job, self._auto_back_job):
            if job is not None:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
        self._auto_job = None
        self._auto_back_job = None
        self._move_drag(ev)

    def _move_drag(self, ev) -> None:
        d = self._drag
        if d is None:
            return
        x, y = self._canvas_xy(ev)
        try:
            self.canvas.coords(d["item"], x - d["ox"], y - d["oy"])
        except Exception:
            return
        target = self._hit(x, y)
        if target == d["sid"]:
            target = None
        after = False
        if target is not None:
            rect = self._rects.get(target)
            if rect is not None:
                after = (x > rect[0] + rect[2] / 2 or
                         y > rect[1] + rect[3] / 2)
        d["target"] = target
        d["after"] = after
        self._show_drop(target)

    def _show_drop(self, target: str | None) -> None:
        self._clear_drop()
        rect = self._rects.get(target) if target else None
        if rect is None:
            return
        x, y, w, h = rect
        try:
            self._drop_item = self.canvas.create_rectangle(
                x + 2, y + 2, x + w - 2, y + h - 2, outline=(232, 196, 106),
                width=3, dash=(5, 4), tags=("drop",))
        except Exception:
            self._drop_item = None

    def _clear_drop(self) -> None:
        if self._drop_item is not None:
            try:
                self.canvas.delete(self._drop_item)
            except Exception:
                pass
            self._drop_item = None
        try:
            self.canvas.delete("drop")
        except Exception:
            pass

    def _on_release(self, ev) -> None:
        if self._drag is not None:
            self._finish_drag(ev)
            return
        p = self._press
        self._press = None
        if p is None:
            return
        if time.time() < self._suppress_click_until:
            return
        sid = p["sid"]
        if sid not in self._rects or sid in self._anim:
            return
        self._click_sid = sid
        try:
            self._click_job = self.after(210, self._flip_pending)
        except Exception:
            self._click_job = None

    def _finish_drag(self, ev) -> None:
        d = self._drag
        self._drag = None
        self._clear_drop()
        try:
            self.canvas.grab_release()
        except Exception:
            pass
        try:
            self.canvas.configure(cursor="")
        except Exception:
            pass
        moved = False
        if d is not None and d.get("target") and d.get("target") != d["sid"]:
            moved = self._reorder(d["sid"], d["target"], bool(d.get("after")))
            self._manual_until[d["sid"]] = time.time() + 20
        if not moved:
            self._reflow(force=True)
        # 拖拽时取消了自动翻面的回来任务；把还在背面的自动磁贴翻回来，别卡住。
        for sid in list(self._auto_flipped):
            self._auto_flipped.discard(sid)
            if (sid in self._rects and self._faces.get(sid) == "back"
                    and sid not in self._anim):
                self._animate_flip(sid, "front")
        if self._auto_on:
            self._schedule_auto(3000)
        if self._pending_specs is not None:
            specs = self._pending_specs
            self._pending_specs = None
            self.set_data(specs)

    def _flip_pending(self) -> None:
        self._click_job = None
        sid = self._click_sid
        self._click_sid = None
        if not sid or sid not in self._rects:
            return
        if sid in self._anim:
            return
        self._manual_until[sid] = time.time() + 20
        target = "back" if self._faces.get(sid, "front") == "front" else "front"
        self._animate_flip(sid, target)

    def _on_double(self, ev) -> None:
        self._suppress_click_until = time.time() + 0.5
        if self._click_job is not None:
            try:
                self.after_cancel(self._click_job)
            except Exception:
                pass
            self._click_job = None
        self._click_sid = None
        self._press = None
        x, y = self._canvas_xy(ev)
        sid = self._hit(x, y)
        if sid is None:
            return
        spec = next((s for s in self._specs if str(s.get("id")) == sid), None)
        if spec is not None and self._on_detail is not None:
            self._on_detail(spec)

    def _on_hover(self, ev) -> None:
        if self._drag is not None:
            return
        try:
            x, y = self._canvas_xy(ev)
            self.canvas.configure(cursor="hand2" if self._hit(x, y) else "")
        except Exception:
            pass

    # ------------------------------------------------------------------ 排序 / 尺寸
    def _reorder(self, sid: str, target: str, after: bool = False) -> bool:
        if sid == target or sid not in self._order or target not in self._order:
            return False
        order = list(self._order)
        order.remove(sid)
        idx = order.index(target)
        if after:
            idx += 1
        order.insert(idx, sid)
        if not self._fits(order, self._spans):
            self._say("魔理沙：这么摆排不下，先缩小别的磁贴。", "warn")
            return False
        self._order = order
        self._reflow(force=True)
        self._notify_layout()
        self._say("灵梦：位置换好了。", "info")
        return True

    def _can_span(self, sid: str, span: tuple[int, int]) -> bool:
        spans = dict(self._spans)
        spans[sid] = span
        return self._fits(self._order, spans)

    def set_span(self, sid: str, cols: int, rows: int) -> bool:
        span = self._norm_span((cols, rows))
        if span is None or sid not in self._spans:
            return False
        if self._spans.get(sid) == span:
            return True
        if not self._can_span(sid, span):
            self._say("魔理沙：这个尺寸排不下，先缩小别的磁贴。", "warn")
            return False
        self._spans[sid] = span
        self._manual_until[sid] = time.time() + 20
        self._reflow(force=True)
        self._notify_layout()
        self._say("灵梦：尺寸改好了。", "info")
        return True

    def move_before(self, sid: str, target: str, after: bool = False) -> bool:
        return self._reorder(sid, target, after)

    def reset_layout(self) -> None:
        ids = [str(s.get("id")) for s in self._specs]
        self._order = list(ids)
        self._spans = {str(s.get("id")): self._default_span(s) for s in self._specs}
        self._reflow(force=True)
        self._notify_layout()
        self._say("灵梦：排列恢复成神社的旧例了。", "info")

    def layout(self) -> tuple[list[str], dict[str, tuple[int, int]]]:
        return list(self._order), {k: tuple(v) for k, v in self._spans.items()}

    def _notify_layout(self) -> None:
        if self._on_layout_change is None:
            return
        try:
            self._on_layout_change(list(self._order),
                                   {k: tuple(v) for k, v in self._spans.items()})
        except Exception:
            pass

    def _say(self, text: str, kind: str = "info") -> None:
        if self._on_status is None:
            return
        try:
            self._on_status(text, kind)
        except TypeError:
            try:
                self._on_status(text)
            except Exception:
                pass
        except Exception:
            pass

    def _build_size_menu(self, sid: str):
        """构造右键菜单（不弹出），便于测试和复用。"""
        spec = next((s for s in self._specs if str(s.get("id")) == sid), None)
        if spec is None:
            return None
        colors = self.colors
        menu = tk.Menu(self, tearoff=0, bg=colors.get("panel2", "#231d3a"),
                       fg=colors.get("text", "#f2eef8"),
                       activebackground=colors.get("accent_dark", "#a8303a"),
                       activeforeground="#ffffff", font=(self._font_ui, 10))
        menu.add_command(label=f"{spec.get('title', '')} · 右键菜单", state="disabled")
        current = self._spans.get(sid, (1, 1))
        for cw, ch, label in _SIZE_OPTIONS:
            mark = " ✓" if current == (cw, ch) else ""
            allowed = self._can_span(sid, (cw, ch)) or current == (cw, ch)
            menu.add_command(
                label=label + mark,
                state="normal" if allowed else "disabled",
                command=lambda c=cw, r=ch, s=sid: self.set_span(s, c, r))
        menu.add_separator()
        menu.add_command(label="恢复默认排列", command=self.reset_layout)
        return menu

    def _on_right(self, ev) -> None:
        if self._drag is not None:
            return
        x, y = self._canvas_xy(ev)
        sid = self._hit(x, y)
        if sid is None:
            return
        old = getattr(self, "_menu", None)
        if old is not None:
            try:
                old.destroy()
            except Exception:
                pass
        menu = self._build_size_menu(sid)
        if menu is None:
            return
        self._menu = menu
        try:
            menu.tk_popup(ev.x_root, ev.y_root)
        finally:
            try:
                menu.grab_release()
            except Exception:
                pass

    # ------------------------------------------------------------------ 翻面动画
    def _animate_flip(self, sid: str, target: str) -> None:
        if sid in self._anim:
            return
        spec = next((s for s in self._specs if str(s.get("id")) == sid), None)
        rect = self._rects.get(sid)
        item = self._items.get(sid)
        if spec is None or rect is None or item is None:
            return
        x, y, w, h = rect
        w, h = int(w), int(h)
        front = self._faces.get(sid, "front")
        if target == front:
            return
        self._faces[sid] = target
        src = self._pil_for(spec, w, h, front)
        dst = self._pil_for(spec, w, h, target)
        state = {"i": 0, "target": target, "item": item, "src": src, "dst": dst,
                 "photo": None, "x": x, "y": y, "w": w, "h": h, "job": None}
        self._anim[sid] = state

        def step() -> None:
            cur = self._anim.get(sid)
            if cur is None:
                return
            i = cur["i"]
            if i >= _FLIP_STEPS:
                self._finish_flip(sid)
                return
            t = i / max(1, _FLIP_STEPS - 1)
            scale = max(0.02, abs(math.cos(math.pi * t)))
            fw = max(2, int(cur["w"] * scale))
            pil = (cur["src"] if t < 0.5 else cur["dst"]).resize(
                (fw, cur["h"]), Image.LANCZOS)
            photo = ImageTk.PhotoImage(pil)
            cur["photo"] = photo
            dy = -int(round(4 * math.sin(math.pi * t)))
            try:
                self.canvas.itemconfigure(cur["item"], image=photo)
                self.canvas.coords(cur["item"], cur["x"] + (cur["w"] - fw) / 2,
                                   cur["y"] + dy)
            except Exception:
                pass
            cur["i"] = i + 1
            try:
                cur["job"] = self.after(_FLIP_INTERVAL_MS, step)
            except Exception:
                pass

        step()

    def _finish_flip(self, sid: str) -> None:
        state = self._anim.pop(sid, None)
        if state is None:
            return
        self._faces[sid] = state["target"]
        rect = self._rects.get(sid)
        item = self._items.get(sid)
        spec = next((s for s in self._specs if str(s.get("id")) == sid), None)
        if rect is not None and item is not None and spec is not None:
            try:
                photo = self._photo_for(spec, rect[2], rect[3], state["target"])
                self.canvas.itemconfigure(item, image=photo)
                self.canvas.coords(item, rect[0], rect[1])
            except Exception:
                pass

    def _cancel_animations(self) -> None:
        for _sid, state in list(self._anim.items()):
            job = state.get("job")
            if job is not None:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
        self._anim.clear()

    # ------------------------------------------------------------------ 自动翻面
    def set_auto(self, on: bool) -> None:
        self._auto_on = bool(on)
        if not self._auto_on:
            for job in (self._auto_job, self._auto_back_job):
                if job is not None:
                    try:
                        self.after_cancel(job)
                    except Exception:
                        pass
            self._auto_job = None
            self._auto_back_job = None
            for sid in list(self._auto_flipped):
                self._auto_flipped.discard(sid)
                self._animate_flip(sid, "front")
        else:
            self._schedule_auto(3000)

    def _schedule_auto(self, ms: int = 12000) -> None:
        if not self._auto_on:
            return
        if self._auto_job is not None:
            try:
                self.after_cancel(self._auto_job)
            except Exception:
                pass
        try:
            self._auto_job = self.after(ms, self._auto_cycle)
        except Exception:
            self._auto_job = None

    def _auto_cycle(self) -> None:
        self._auto_job = None
        if not self._auto_on or not self._specs:
            return
        if self._drag is not None:
            self._schedule_auto(2000)
            return
        now = time.time()
        candidates = []
        for spec in self._specs:
            sid = str(spec.get("id"))
            if sid not in self._rects or sid in self._anim:
                continue
            if now < self._manual_until.get(sid, 0):
                continue
            if self._faces.get(sid, "front") != "front":
                continue
            candidates.append(sid)
        if candidates:
            sid = candidates[self._auto_cursor % len(candidates)]
            self._auto_cursor += 1
            self._animate_flip(sid, "back")
            self._auto_flipped.add(sid)
            if self._auto_back_job is not None:
                try:
                    self.after_cancel(self._auto_back_job)
                except Exception:
                    pass
            self._auto_back_job = self.after(
                5500, lambda s=sid: self._auto_return(s))
        self._schedule_auto(12000)

    def _auto_return(self, sid: str) -> None:
        self._auto_back_job = None
        self._auto_flipped.discard(sid)
        if not self._auto_on or self._drag is not None:
            return
        if time.time() < self._manual_until.get(sid, 0):
            return
        if self._faces.get(sid) == "back" and sid not in self._anim:
            self._animate_flip(sid, "front")

    # ------------------------------------------------------------------ 数据高亮
    def _flash(self, sid: str) -> None:
        rect = self._rects.get(sid)
        if rect is None:
            return
        x, y, w, h = rect
        w, h = int(w), int(h)
        try:
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(im).rounded_rectangle(
                (2, 2, w - 3, h - 3), radius=17,
                outline=(232, 196, 106, 235), width=4)
            photo = ImageTk.PhotoImage(im)
            item = self.canvas.create_image(x, y, anchor="nw", image=photo, tags=("flash",))
            self._flash_photos.append(photo)
            self._flash_jobs.append(item)

            def clear() -> None:
                try:
                    self.canvas.delete(item)
                except Exception:
                    pass
                try:
                    self._flash_jobs.remove(item)
                except ValueError:
                    pass
                try:
                    self._flash_photos.remove(photo)
                except ValueError:
                    pass

            self.after(320, clear)
        except Exception:
            pass

    def _clear_flash(self) -> None:
        for item in list(self._flash_jobs):
            try:
                self.canvas.delete(item)
            except Exception:
                pass
        self._flash_jobs.clear()
        self._flash_photos.clear()

    # ------------------------------------------------------------------ 辅助
    def _hit(self, x: float, y: float):
        for sid, (rx, ry, rw, rh) in self._rects.items():
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                return sid
        return None

    def _draw_empty(self, text: str) -> None:
        self._hide_empty()
        try:
            self._empty_item = self.canvas.create_text(
                max(20, self.canvas.winfo_width() // 2),
                max(20, self.canvas.winfo_height() // 2),
                text=text, fill=self.colors.get("muted", "#a89fc7"),
                font=(self._font_ui, 12), tags=("empty",))
        except Exception:
            self._empty_item = None

    def _hide_empty(self) -> None:
        if self._empty_item is not None:
            try:
                self.canvas.delete(self._empty_item)
            except Exception:
                pass
            self._empty_item = None

    def destroy(self) -> None:
        for job in (self._layout_job, self._click_job, self._auto_job,
                    self._auto_back_job):
            if job is not None:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
        self._cancel_animations()
        self._clear_flash()
        self._clear_drop()
        try:
            self.canvas.grab_release()
        except Exception:
            pass
        self._photos.clear()
        self._pil.clear()
        super().destroy()
