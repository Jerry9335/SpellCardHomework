"""雪见渲染层：Canvas 贴图、三层、翻滚、暂停与降级。

- 粒子是预渲染的六出冰晶贴图，移动只改坐标（比画文字轻得多）。
- 远/中/近三层按 60/30/10 分布，远层不转、近层转得最快。
- 任何异常都退回圆点雪，不白屏。
"""
from __future__ import annotations

import ctypes
import math
import os
import random
import time

from PIL import ImageTk

from modules import snow_sprites

# Windows 默认计时器粒度是 15.6ms：after(33) 实际会落到 ~46.8ms（三个 tick）。
# 动画期间把进程计时精度提到 1ms，才能真的按 16ms 出帧。
_PERIOD_ON = False


def _timer_resolution(on: bool) -> None:
    global _PERIOD_ON
    if os.name != "nt" or on == _PERIOD_ON:
        return
    try:
        if on:
            ctypes.windll.winmm.timeBeginPeriod(1)
        else:
            ctypes.windll.winmm.timeEndPeriod(1)
        _PERIOD_ON = bool(on)
    except Exception:
        pass


FRAME_MS = 16          # 窗口在前台：60fps，看着它时最顺
SAVER_FRAME_MS = 33    # 省电：封顶 30fps，不再按焦点提速
IDLE_FRAME_MS = 40     # 在后台但可见：25fps，够看又不烧 CPU
# 暂停时别每 16ms 醒一次（省电、也省得和别的计时器抢）。
IDLE_MS = 250
MAX_FLAKES = 200
TAG = "snow"
LAYER_SHARE = (("far", 0.60), ("mid", 0.30), ("near", 0.10))
SPEED = {"far": (12.0, 22.0), "mid": (30.0, 45.0), "near": (55.0, 80.0)}
# (最短, 最长, 参与比例)
SPIN = {"far": None, "mid": (0.30, 0.55, 0.22), "near": (0.12, 0.22, 0.35)}
FALLBACK_R = {"far": 1.2, "mid": 1.8, "near": 2.6}


def flake_count(amount) -> int:
    """雪量 → 粒子数（1 档约 1.7 片，上限 200）。"""
    try:
        n = max(0, min(100, int(amount)))
    except (TypeError, ValueError):
        return 0
    if n <= 0:
        return 0
    return max(3, min(MAX_FLAKES, int(round(n * 1.7))))


class SnowField:
    def __init__(self, root, canvas, *, amount: int = 40,
                 phase: str = "night", scale: float = 1.0, is_paused=None,
                 saver: bool = False):
        self.root = root
        self.canvas = canvas
        self._is_paused = is_paused
        self._saver = bool(saver)
        self._amount = max(0, int(amount))
        self._phase = phase
        self._scale = max(0.5, float(scale))
        self._enabled = True
        self._suspended: set[str] = set()
        self._flakes: list[dict] = []
        self._sprites: dict = {}
        self._fallback = False
        self._job = None
        self._stopped = False
        self._needs_layout = True
        self._last = time.perf_counter()
        self._t = 0.0
        self._gust = 0.0
        self._gust_until = 0.0
        self._rnd = random.Random(0x5EED)
        self._build_sprites()
        self._layout()
        self.start()

    # ---------------------------------------------------------- 精灵
    def _build_sprites(self) -> None:
        try:
            bank = snow_sprites.build_bank(self._scale, self._phase)
            self._sprites = {key: ImageTk.PhotoImage(im) for key, im in bank.items()}
            self._fallback = not bool(self._sprites)
        except Exception:
            self._sprites = {}
            self._fallback = True

    # ---------------------------------------------------------- 画布
    def _canvas_size(self) -> tuple[int, int]:
        try:
            return max(1, int(self.canvas.winfo_width())), max(1, int(self.canvas.winfo_height()))
        except Exception:
            return 1, 1

    def _viewable(self) -> bool:
        try:
            if not self.canvas.winfo_ismapped():
                return False
            if not self.root.winfo_viewable():
                return False
        except Exception:
            return False
        return True

    def raise_all(self) -> None:
        try:
            self.canvas.tag_raise(TAG)
        except Exception:
            pass

    # ---------------------------------------------------------- 粒子
    def _clear(self) -> None:
        try:
            self.canvas.delete(TAG)
        except Exception:
            pass
        self._flakes = []

    def _layout(self) -> None:
        self._clear()
        self._needs_layout = False
        if not self._enabled or self._amount <= 0:
            return
        w, h = self._canvas_size()
        if w < 60 or h < 40:
            self._needs_layout = True
            return
        count = flake_count(self._amount)
        layers: list[str] = []
        for layer, share in LAYER_SHARE:
            layers.extend([layer] * max(1, int(round(count * share))))
        while len(layers) < count:
            layers.append("mid")
        layers = layers[:count]
        self._rnd.shuffle(layers)
        for layer in layers:
            self._flakes.append(self._new_flake(layer, w, h, scatter=True))
        self.raise_all()

    def _new_flake(self, layer: str, w: int, h: int, scatter: bool) -> dict:
        lo, hi = SPEED[layer]
        flake = {
            "layer": layer,
            "x": self._rnd.uniform(-10.0, w + 10.0),
            "y": self._rnd.uniform(0.0, h) if scatter else self._rnd.uniform(-h * 0.3, -10.0),
            "vy": self._rnd.uniform(lo, hi) * self._scale,
            "wind": self._rnd.uniform(0.55, 1.0),
            "rot": self._rnd.randrange(snow_sprites.ROTATIONS),
            "spin": None,
            "spin_iv": 0.0,
            "item": None,
            "r": 0.0,
        }
        cfg = SPIN[layer]
        if cfg and self._rnd.random() < cfg[2]:
            interval = self._rnd.uniform(cfg[0], cfg[1])
            flake["spin"] = interval
            flake["spin_iv"] = interval
        self._create_item(flake)
        return flake

    def _create_item(self, flake: dict) -> None:
        layer = flake["layer"]
        if self._fallback or not self._sprites:
            r = FALLBACK_R.get(layer, 1.6) * self._scale
            flake["r"] = r
            flake["item"] = self.canvas.create_oval(
                flake["x"] - r, flake["y"] - r, flake["x"] + r, flake["y"] + r,
                fill="#eaf2ff", outline="", tags=TAG)
            return
        sprite = self._sprites.get((layer, flake["rot"]))
        if sprite is None:
            sprite = next(iter(self._sprites.values()))
        flake["item"] = self.canvas.create_image(
            flake["x"], flake["y"], image=sprite, tags=TAG)

    def _apply_image(self, flake: dict) -> None:
        if self._fallback:
            return
        sprite = self._sprites.get((flake["layer"], flake["rot"]))
        if sprite is not None and flake["item"] is not None:
            try:
                self.canvas.itemconfigure(flake["item"], image=sprite)
            except Exception:
                pass

    def _move(self, flake: dict) -> None:
        item = flake["item"]
        if item is None:
            return
        try:
            if self._fallback:
                r = flake["r"]
                self.canvas.coords(item, flake["x"] - r, flake["y"] - r,
                                   flake["x"] + r, flake["y"] + r)
            else:
                self.canvas.coords(item, flake["x"], flake["y"])
        except Exception:
            pass

    # ---------------------------------------------------------- 外部控制
    def set_saver(self, enabled: bool) -> None:
        """省电模式：不管前台后台都封顶 30fps。"""
        self._saver = bool(enabled)

    def frame_target(self) -> int:
        if self._saver:
            return SAVER_FRAME_MS
        return FRAME_MS if self._focused() else IDLE_FRAME_MS

    def set_amount(self, amount) -> None:
        try:
            n = max(0, min(140, int(amount)))
        except (TypeError, ValueError):
            return
        if n == self._amount:
            return
        self._amount = n
        self._layout()

    def set_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._enabled:
            return
        self._enabled = enabled
        self._layout()

    def set_phase(self, phase: str) -> None:
        if not phase or phase == self._phase:
            return
        self._phase = phase
        self._build_sprites()
        for flake in self._flakes:
            self._apply_image(flake)

    def suspend(self, reason: str) -> None:
        self._suspended.add(reason)

    def resume(self, reason: str) -> None:
        self._suspended.discard(reason)
        self._last = time.perf_counter()

    @property
    def fallback(self) -> bool:
        return self._fallback

    # ---------------------------------------------------------- 帧循环
    def start(self) -> None:
        self._stopped = False
        if self._job is not None:
            return
        _timer_resolution(True)
        self._last = time.perf_counter()
        try:
            self._job = self.root.after(self.frame_target(), self._loop)
        except Exception:
            self._job = None

    def stop(self) -> None:
        self._stopped = True
        if self._job is not None:
            try:
                self.root.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        _timer_resolution(False)

    def destroy(self) -> None:
        self.stop()
        self._clear()

    def _loop(self) -> None:
        self._job = None
        if self._stopped:
            return
        started = time.perf_counter()
        try:
            self.tick()
        except Exception:
            pass
        finally:
            if not self._stopped:
                if self._paused():
                    # 不可见/被遮挡/正在截图时低频空转，别白烧 60fps 的唤醒。
                    delay = IDLE_MS
                else:
                    # 按「截止时间」续期：本帧耗时占掉多少，就从周期里扣掉多少。
                    spent = (time.perf_counter() - started) * 1000.0
                    target = self.frame_target()
                    delay = max(1, int(round(target - spent)))
                try:
                    self._job = self.root.after(delay, self._loop)
                except Exception:
                    self._job = None

    def _paused(self) -> bool:
        if not self._enabled or self._suspended or not self._viewable():
            return True
        try:
            if self._is_paused is not None and self._is_paused():
                return True
        except Exception:
            pass
        return False

    def _focused(self) -> bool:
        try:
            return self.root.focus_displayof() is not None
        except Exception:
            return True

    def tick(self) -> None:
        now = time.perf_counter()
        if self._paused():
            # 暂停期间也推进时间基准，恢复时才不会整段"补帧"成一次大跳。
            self._last = now
            return
        dt = now - self._last
        self._last = now
        if dt <= 0:
            return
        # 上限放宽到 0.25s：真卡顿时宁可少走一点，也不要变成慢动作再窜一下。
        dt = min(0.25, dt)
        self._t += dt

        if self._needs_layout:
            self._layout()
            if not self._flakes:
                return

        w, h = self._canvas_size()
        if w < 60 or h < 40:
            return

        self._update_gust(now)
        wind = math.sin(self._t * 0.3) * 8.0 + self._gust

        for flake in self._flakes:
            flake["x"] += wind * flake["wind"] * dt
            flake["y"] += flake["vy"] * dt
            if (flake["y"] > h + 12 or flake["x"] < -40 or flake["x"] > w + 40):
                flake["x"] = self._rnd.uniform(-10.0, w + 10.0)
                flake["y"] = self._rnd.uniform(-h * 0.25, -10.0)
                if flake["spin"] is not None:
                    flake["rot"] = self._rnd.randrange(snow_sprites.ROTATIONS)
                    self._apply_image(flake)
                self._move(flake)
                continue
            if flake["spin"] is not None:
                flake["spin"] -= dt
                if flake["spin"] <= 0:
                    flake["rot"] = (flake["rot"] + 1) % snow_sprites.ROTATIONS
                    flake["spin"] = flake["spin_iv"]
                    self._apply_image(flake)
            self._move(flake)

    def _update_gust(self, now: float) -> None:
        if now >= self._gust_until:
            if self._rnd.random() < 0.02:
                self._gust = self._rnd.uniform(-16.0, 16.0)
                self._gust_until = now + self._rnd.uniform(2.0, 5.0)
            else:
                self._gust *= 0.95
