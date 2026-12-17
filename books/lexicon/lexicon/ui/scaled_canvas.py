"""Keep Canvas scenes authored in a 1280×720 space, then scale to the window.

Only coordinates and Canvas text/image sizes are transformed. The scene logic
(HUD numbers, hit testing, enemy movement, etc.) keeps using the authored
1280×720 units.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

from PIL import Image, ImageTk


class ScaledImage:
    """A PIL image that can provide a PhotoImage for the current scale."""

    def __init__(self, image: Image.Image):
        self.base = image
        self._scale = None
        self._photo = None

    def photo(self, scale: float):
        if self._photo is None or self._scale != scale:
            width = max(1, int(round(self.base.width * scale)))
            height = max(1, int(round(self.base.height * scale)))
            self._photo = ImageTk.PhotoImage(
                self.base.resize((width, height), Image.LANCZOS))
            self._scale = scale
        return self._photo


class ScaledCanvas(tk.Canvas):
    def __init__(self, master, base_size=(1280, 720), **kwargs):
        super().__init__(master, **kwargs)
        self.base_width = float(base_size[0])
        self.base_height = float(base_size[1])
        self.scale = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self._font_bases: dict[int, object] = {}
        self._text_widths: dict[int, float] = {}
        self._image_bases: dict[int, ScaledImage] = {}
        self.bind("<Configure>", self._on_configure, add="+")

    # --------------------------------------------------------------- transforms
    def _on_configure(self, event):
        if event.widget is not self:
            return
        if event.width < 10 or event.height < 10:
            return
        self.set_viewport(event.width, event.height)

    def set_viewport(self, width: int, height: int):
        scale = min(width / self.base_width, height / self.base_height)
        if scale <= 0:
            return
        offset_x = (width - self.base_width * scale) / 2.0
        offset_y = (height - self.base_height * scale) / 2.0
        if (abs(scale - self.scale) < 1e-9
                and abs(offset_x - self.offset_x) < 1e-9
                and abs(offset_y - self.offset_y) < 1e-9):
            return
        old_scale, old_x, old_y = self.scale, self.offset_x, self.offset_y
        for item in self.find_all():
            coords = tk.Canvas.coords(self, item)
            if coords:
                logical = []
                for i in range(0, len(coords), 2):
                    logical.append((coords[i] - old_x) / old_scale)
                    logical.append((coords[i + 1] - old_y) / old_scale)
                new_coords = []
                for i in range(0, len(logical), 2):
                    new_coords.append(logical[i] * scale + offset_x)
                    new_coords.append(logical[i + 1] * scale + offset_y)
                tk.Canvas.coords(self, item, *new_coords)
            base_font = self._font_bases.get(item)
            if base_font is not None:
                try:
                    tk.Canvas.itemconfigure(
                        self, item, font=self._scaled_font(base_font, scale))
                except tk.TclError:
                    pass
            base_width = self._text_widths.get(item)
            if base_width is not None:
                try:
                    tk.Canvas.itemconfigure(
                        self, item, width=max(1, int(round(base_width * scale))))
                except tk.TclError:
                    pass
            base_image = self._image_bases.get(item)
            if base_image is not None:
                try:
                    tk.Canvas.itemconfigure(
                        self, item, image=base_image.photo(scale))
                except tk.TclError:
                    pass
        self.scale, self.offset_x, self.offset_y = scale, offset_x, offset_y

    def to_logical(self, x: float, y: float) -> tuple[float, float]:
        return ((x - self.offset_x) / self.scale,
                (y - self.offset_y) / self.scale)

    def _pt(self, x, y):
        return x * self.scale + self.offset_x, y * self.scale + self.offset_y

    def _scale_pairs(self, args):
        out = []
        for i in range(0, len(args), 2):
            px, py = self._pt(args[i], args[i + 1])
            out.extend((px, py))
        return out

    # ------------------------------------------------------------------- fonts
    def _scaled_font(self, font, scale):
        if isinstance(font, tuple) and len(font) >= 2 and isinstance(font[1], (int, float)):
            parts = list(font)
            parts[1] = max(1, int(round(font[1] * scale)))
            return tuple(parts)
        if isinstance(font, tkfont.Font):
            actual = font.actual()
            size = actual.get("size", 10)
            return (actual.get("family", "TkDefaultFont"),
                    max(1, int(round(abs(size) * scale))),
                    actual.get("weight", "normal"),
                    actual.get("slant", "roman"))
        return font

    # ---------------------------------------------------------------- primitives
    def _scale_width(self, options):
        width = options.get("width")
        if isinstance(width, (int, float)):
            options = dict(options)
            options["width"] = max(1, int(round(width * self.scale)))
        return options

    def create_rectangle(self, x1, y1, x2, y2, **kwargs):
        kwargs = self._scale_width(kwargs)
        px1, py1 = self._pt(x1, y1)
        px2, py2 = self._pt(x2, y2)
        return tk.Canvas.create_rectangle(self, px1, py1, px2, py2, **kwargs)

    def create_oval(self, x1, y1, x2, y2, **kwargs):
        kwargs = self._scale_width(kwargs)
        px1, py1 = self._pt(x1, y1)
        px2, py2 = self._pt(x2, y2)
        return tk.Canvas.create_oval(self, px1, py1, px2, py2, **kwargs)

    def create_polygon(self, *args, **kwargs):
        kwargs = self._scale_width(kwargs)
        return tk.Canvas.create_polygon(self, *self._scale_pairs(args), **kwargs)

    def create_line(self, *args, **kwargs):
        kwargs = self._scale_width(kwargs)
        return tk.Canvas.create_line(self, *self._scale_pairs(args), **kwargs)

    def create_text(self, x, y, **kwargs):
        base_font = kwargs.get("font")
        base_width = kwargs.get("width")
        px, py = self._pt(x, y)
        if base_font is not None:
            kwargs["font"] = self._scaled_font(base_font, self.scale)
        if isinstance(base_width, (int, float)):
            kwargs["width"] = max(1, int(round(base_width * self.scale)))
        item = tk.Canvas.create_text(self, px, py, **kwargs)
        if base_font is not None:
            self._font_bases[item] = base_font
        if isinstance(base_width, (int, float)):
            self._text_widths[item] = float(base_width)
        return item

    def create_image(self, x, y, **kwargs):
        base_image = kwargs.get("image")
        px, py = self._pt(x, y)
        if isinstance(base_image, ScaledImage):
            kwargs["image"] = base_image.photo(self.scale)
        item = tk.Canvas.create_image(self, px, py, **kwargs)
        if isinstance(base_image, ScaledImage):
            self._image_bases[item] = base_image
        return item

    def coords(self, tagOrId, *args):
        if not args:
            return tk.Canvas.coords(self, tagOrId)
        return tk.Canvas.coords(self, tagOrId, *self._scale_pairs(args))

    def move(self, tagOrId, dx, dy):
        return tk.Canvas.move(self, tagOrId, dx * self.scale, dy * self.scale)

    def itemconfig(self, tagOrId, cnf=None, **kwargs):
        if isinstance(cnf, dict):
            merged = dict(cnf)
            merged.update(kwargs)
            kwargs = merged
            cnf = None
        base_image = kwargs.get("image")
        if isinstance(base_image, ScaledImage):
            try:
                items = self.find_withtag(tagOrId)
            except tk.TclError:
                items = ()
            for item in items:
                self._image_bases[item] = base_image
            kwargs["image"] = base_image.photo(self.scale)
        base_font = kwargs.get("font")
        if base_font is not None:
            try:
                items = self.find_withtag(tagOrId)
            except tk.TclError:
                items = ()
            for item in items:
                self._font_bases[item] = base_font
            kwargs["font"] = self._scaled_font(base_font, self.scale)
        if cnf is None:
            return tk.Canvas.itemconfig(self, tagOrId, **kwargs)
        return tk.Canvas.itemconfig(self, tagOrId, cnf, **kwargs)

    def delete(self, *args):
        for arg in args:
            try:
                items = self.find_withtag(arg)
            except tk.TclError:
                items = ()
            for item in items:
                self._font_bases.pop(item, None)
                self._text_widths.pop(item, None)
                self._image_bases.pop(item, None)
        return tk.Canvas.delete(self, *args)
