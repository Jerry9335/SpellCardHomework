# -*- coding: utf-8 -*-
"""东方弹幕风的符卡试炼战斗场。

混合规则：
- 道中可移动躲避弹幕、使用灵符；
- 问答出现时暂停弹幕（避免同时躲弹和记忆）；
- 学习/复习/拼写共享 HUD、连击、护盾、古钱与结算。
"""
from __future__ import annotations

import math
import random
import time
import tkinter as tk
from collections import deque
from pathlib import Path
from tkinter import messagebox

from PIL import Image, ImageEnhance

from ..backgrounds import background_path
from ..config import PROJECT_ROOT
from ..game import CARD_FRAME_COLORS, BattleStats, rank_bonus, rank_for
from ..scheduler import DAY, retention_for_state, tier_for_state, tier_label
from ..study import LearnSession, SpellingSession
from .scaled_canvas import ScaledCanvas, ScaledImage

C = {
    "bg": "#060B14",
    "panel": "#0A1526",
    "panel2": "#112138",
    "panel3": "#182C47",
    "border": "#31415A",
    "ink": "#F1E9D6",
    "muted": "#A9B7C9",
    "gold": "#D6B46A",
    "gold_bright": "#FFE39A",
    "gold_dim": "#9F824B",
    "teal": "#5FB7AE",
    "green": "#62B990",
    "red": "#C96060",
    "purple": "#B58CFF",
    "ink_red": "#D64F72",
}

ASSET_DIR = PROJECT_ROOT / "assets"
ANSWER_LETTERS = "ABCD"
MAIN_CX = 585
CARD_BOX = (200, 174, 970, 464)
OPTION_BOX = (200, 480, 970, 638)
SIDEBAR_BOX = (1006, 80, 1256, 664)


def _short_definition(text: str, limit: int = 72) -> str:
    text = " ".join((text or "").replace("；", "; ").split())
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _star_points(cx: float, cy: float, outer: float, inner: float,
                 points: int = 4) -> list[float]:
    coords = []
    for i in range(points * 2):
        angle = -math.pi / 2 + i * math.pi / points
        radius = outer if i % 2 == 0 else inner
        coords.extend((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return coords


class BattleArena:
    DODGE_SECONDS = 6.0
    TICK_MS = 33
    SPELL_INPUT_LIMIT = 256

    def __init__(self, app, mode: str, book_id: int, cards: list,
                 pool: list | None = None):
        self.app = app
        self.repo = app.repo
        self.mode = mode
        self.book_id = book_id
        self.book = app.books_by_id.get(book_id, {})
        self.cards = list(cards)
        self.pool = pool or []

        self._closed = False
        self._paused = False
        self._phase = "init"
        self._tag_seq = 0
        self._after_id = None
        self._key_press_bind = None
        self._key_release_bind = None
        self._keys: set[str] = set()
        self._fx: list[dict] = []
        self._bullets: list[dict] = []
        self._shots: list[dict] = []
        self._pickups: list[dict] = []
        self._player_id = None
        self._player_x = 640.0
        self._player_y = 610.0
        self._dodge_elapsed = 0.0
        self._dodge_bullet_timer = 0.0
        self._dodge_pickup_timer = 0.0
        self._dodge_shot_timer = 0.0
        self._dodge_invincible = 0.0
        self._dodge_time_item = None
        self._dodge_hint_item = None

        self.learn_session: LearnSession | None = None
        self.learn_feedback: dict | None = None
        self.review_queue: deque = deque()
        self.review_total_unique = 0
        self.review_revealed = False
        self._review_requeued: set[int] = set()
        self._review_processed: set[int] = set()
        self._review_sealed: set[int] = set()
        self._review_sealed_cards: list = []
        self.spell_session: SpellingSession | None = None
        self.spell_text = ""
        self.spell_submitted = False
        self._spell_input_id = None
        self._spell_context = ""
        self._result_coins = 0
        self._coins_awarded = False
        self._last_note = ""
        self._finished = False
        self._card_frame = "gold"

        self._family = app.fonts["body"][0]
        self.f = {
            "huge": app.fonts["huge"],
            "title": app.fonts["h1"],
            "mode": (app.fonts["title"][0], 16, "bold"),
            "large": (self._family, 16, "bold"),
            "word": (self._family, 34, "bold"),
            "body": app.fonts["body"],
            "body_bold": app.fonts["body_bold"],
            "small": app.fonts["small"],
            "small_bold": app.fonts["small_bold"],
            "guide": (self._family, 10, "bold"),
        }
        try:
            self._card_frame = str(app.repo.profile().get("equipped_frame") or "gold")
        except Exception:
            self._card_frame = "gold"
        self._frame_color = CARD_FRAME_COLORS.get(self._card_frame, C["gold"])

        self.plan = self.repo.book_plan(
            book_id,
            group_size=int(app.cfg.get("group_size", 15)),
            daily_new=int(app.cfg.get("daily_new", app.cfg.get("group_size", 15))),
        )
        self._wallet = int(self.repo.profile().get("coins", 0) or 0)
        self.stats = BattleStats(shield=3, bombs=2)
        self._goal_total = len(self.cards)

        if mode == "learn":
            self.learn_session = LearnSession(self.cards, self.pool)
        else:
            self.review_queue = deque(self.cards)
            self.review_total_unique = len(self.cards)

        self.canvas = ScaledCanvas(
            app, base_size=(1280, 720), width=1280, height=720,
            highlightthickness=0, bd=0, bg=C["bg"])
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self._load_background()
        self._bind_input()
        self._draw_hud()
        self._draw_boss()
        self._draw_bottom_exit()

        self.canvas.focus_set()
        if bool(app.cfg.get("danmaku_dodging", True)):
            self._start_dodge()
        else:
            self._begin_quiz()
        self._schedule_tick()

    # ------------------------------------------------------------------ setup
    def _load_background(self):
        self._bg_scaled = None
        try:
            path = background_path(self.app._phase)
            with Image.open(path) as image:
                image = image.convert("RGB").resize((1280, 720), Image.LANCZOS)
                image = ImageEnhance.Brightness(image).enhance(0.36)
                image = ImageEnhance.Contrast(image).enhance(1.08)
                self._bg_scaled = ScaledImage(image)
        except Exception:
            pass
        if self._bg_scaled is not None:
            self.canvas.create_image(0, 0, anchor="nw", image=self._bg_scaled)
        else:
            self.canvas.create_rectangle(0, 0, 1280, 720, fill=C["bg"], outline="")
        # 书库深处的一丝魔法阵。
        self.canvas.create_oval(
            250, 70, 920, 740, outline="#1A2D48", width=2)
        self.canvas.create_oval(
            330, 150, 840, 660, outline="#15263D", width=1)

    def _bind_input(self):
        self._key_press_bind = self.app.bind("<KeyPress>", self._on_key_press, add="+")
        self._key_release_bind = self.app.bind("<KeyRelease>", self._on_key_release, add="+")
        self.canvas.bind("<Button-1>", self._focus_canvas, add="+")

    def _focus_canvas(self, _event=None):
        try:
            self.canvas.focus_set()
        except tk.TclError:
            pass

    def _next_tag(self, prefix: str = "ui") -> str:
        self._tag_seq += 1
        return f"{prefix}_{self._tag_seq}"

    def _bind_tag(self, tag: str, callback):
        def handler(_event=None):
            self._focus_canvas()
            callback()
        self.canvas.tag_bind(tag, "<Button-1>", handler)

    # -------------------------------------------------------------------- HUD
    def _draw_hud(self):
        self.canvas.create_rectangle(0, 0, 1280, 64, fill="#050A12",
                                     outline=C["gold_dim"], width=1)
        self.canvas.create_line(0, 64, 1280, 64, fill=C["gold_dim"])
        self._hud_book = self.canvas.create_text(
            20, 10, text=self.book.get("spell_name", "符卡单词簿"),
            font=self.f["small_bold"], fill=C["gold"], anchor="nw")
        self.canvas.create_text(
            20, 34, text="星霜书库 · 符卡试炼", font=self.f["small"],
            fill=C["muted"], anchor="nw")
        self._hud_mode = self.canvas.create_text(
            640, 4, text="符卡试炼", font=self.f["mode"],
            fill=C["gold_bright"], anchor="n")
        self._hud_stage = self.canvas.create_text(
            640, 34, text="", font=self.f["small"], fill=C["muted"], anchor="n")
        self.canvas.create_rectangle(
            560, 53, 720, 59, fill="#101C2E", outline=C["gold_dim"], width=1)
        self._hud_bar = self.canvas.create_rectangle(
            561, 54, 561, 58, fill=C["gold"], outline="")
        self._hud_stats1 = self.canvas.create_text(
            1260, 10, text="", font=self.f["small_bold"], fill=C["ink"], anchor="ne")
        self._hud_stats2 = self.canvas.create_text(
            1260, 34, text="", font=self.f["small"], fill=C["muted"], anchor="ne")

    def _draw_boss(self):
        self.canvas.create_oval(
            MAIN_CX - 44, 80, MAIN_CX + 44, 168, outline="#31415A", width=1)
        self.canvas.create_oval(
            MAIN_CX - 30, 94, MAIN_CX + 30, 154,
            fill="#160D25", outline="#A67BEA", width=2)
        self.canvas.create_oval(
            MAIN_CX - 19, 105, MAIN_CX + 19, 143,
            fill="#211334", outline="#5CB7AE", width=1)
        self.canvas.create_text(
            MAIN_CX, 124, text="墨", font=self.f["large"],
            fill=C["gold_bright"])
        self.canvas.create_text(
            MAIN_CX, 161, text="忘川墨灵", font=self.f["small"],
            fill=C["purple"])

    def _draw_bottom_exit(self):
        tag = self._next_tag("exit")
        self.canvas.create_text(
            1124, 693, text="F11 全屏", font=self.f["small"],
            fill=C["muted"], anchor="e")
        self.canvas.create_rectangle(
            1140, 679, 1256, 708, fill="#090F1C",
            outline=C["gold_dim"], width=1, tags=tag)
        self.canvas.create_text(
            1198, 693, text="Esc 退出", font=self.f["small"],
            fill=C["muted"], tags=tag)
        self._bind_tag(tag, self._request_exit)

    def _update_hud(self):
        if self._closed:
            return
        mode_text = {
            "dodge": "道中 · 弹幕",
            "quiz": "启封" if self.mode == "learn" else "记忆回廊",
            "feedback": "启封" if self.mode == "learn" else "记忆回廊",
            "spell": "铭刻",
            "result": "符卡回收",
        }.get(self._phase, "符卡试炼")
        if self._phase == "dodge":
            remaining = max(0.0, self.DODGE_SECONDS - self._dodge_elapsed)
            stage = f"移动躲避 · 剩余 {remaining:.1f}s"
            ratio = min(1.0, self._dodge_elapsed / self.DODGE_SECONDS)
        elif self._phase in ("spell", "result"):
            if self._phase == "spell" and self.spell_session and self.spell_session.cards:
                stage = f"{self._spell_context} · {self.spell_session.index + 1}/{len(self.spell_session.cards)}"
                ratio = self.spell_session.index / max(1, len(self.spell_session.cards))
            else:
                stage = "符卡回收"
                ratio = 1.0
        elif self.mode == "learn" and self.learn_session:
            stage = f"{self.plan.stage_text} · 封印 {len(self.learn_session.graduated)}/{self.learn_session.total}"
            ratio = len(self.learn_session.graduated) / max(1, self.learn_session.total)
        else:
            sealed = len(self._review_processed)
            stage = f"到期 {self.review_total_unique} 张 · 已回收 {sealed}"
            ratio = sealed / max(1, self.review_total_unique)

        self.canvas.itemconfig(self._hud_mode, text=mode_text)
        self.canvas.itemconfig(self._hud_stage, text=stage)
        ratio = max(0.0, min(1.0, ratio))
        self.canvas.coords(self._hud_bar, 561, 54, 561 + int(158 * ratio), 58)
        total_coins = self._wallet + self.stats.coins
        self.canvas.itemconfig(
            self._hud_stats1,
            text=f"连击 {self.stats.combo}　灵力 {self.stats.power}　古钱 {total_coins}")
        self.canvas.itemconfig(
            self._hud_stats2,
            text=f"护盾 {self.stats.shield}　灵符 {self.stats.bombs}")

    # ------------------------------------------------------------------ dodge
    def _start_dodge(self):
        self._phase = "dodge"
        self._keys.clear()
        self._player_x = 640.0
        self._player_y = 610.0
        self._dodge_elapsed = 0.0
        self._dodge_bullet_timer = 0.10
        self._dodge_pickup_timer = 0.55
        self._dodge_shot_timer = 0.0
        self._dodge_invincible = 0.0
        self._bullets = []
        self._shots = []
        self._pickups = []
        self._player_id = self.canvas.create_polygon(
            *_star_points(self._player_x, self._player_y, 15, 6, 4),
            fill=C["gold_bright"], outline=C["gold"], width=2, tags="dodge")
        self.canvas.create_text(
            640, 694, text="←↑→↓ / WASD 移动　　X 灵符　　空格 跳过",
            font=self.f["small_bold"], fill=C["muted"], tags="dodge")
        self._update_hud()

    def _spawn_dodge_bullet(self):
        if len(self._bullets) >= 90:
            return
        x = random.uniform(100, 1180)
        y = 76.0
        vx = random.uniform(-30, 30)
        vy = random.uniform(150, 215)
        item = self.canvas.create_oval(
            x - 5, y - 5, x + 5, y + 5,
            fill=random.choice((C["ink_red"], C["teal"], C["gold"])),
            outline="", tags="dodge")
        self._bullets.append({"id": item, "x": x, "y": y, "vx": vx, "vy": vy, "r": 7})

    def _spawn_dodge_pickup(self):
        x = random.uniform(120, 1160)
        y = 80.0
        kind = "coins" if random.random() < 0.22 else "power"
        fill = C["gold"] if kind == "coins" else C["teal"]
        # 小菱形
        tag = self._next_tag("pickup")
        item = self.canvas.create_polygon(
            x, y - 8, x + 8, y, x, y + 8, x - 8, y,
            fill=fill, outline=C["ink"], width=1, tags=("dodge", tag))
        self.canvas.create_text(
            x, y, text="钱" if kind == "coins" else "P",
            font=self.f["small_bold"], fill="#06101C", tags=("dodge", tag))
        self._pickups.append({"id": item, "tag": tag, "x": x, "y": y, "kind": kind})

    def _spawn_shot(self):
        if len(self._shots) >= 24:
            return
        x = self._player_x
        y = self._player_y - 18
        item = self.canvas.create_oval(
            x - 2, y - 7, x + 2, y + 3, fill=C["gold_bright"], outline="", tags="dodge")
        self._shots.append({"id": item, "x": x, "y": y, "vy": -560.0})

    def _use_bomb(self):
        if self._phase != "dodge" or self.stats.bombs <= 0:
            return
        self.stats.bombs -= 1
        for bullet in self._bullets:
            try:
                self.canvas.delete(bullet["id"])
            except tk.TclError:
                pass
        self._bullets = []
        self._spawn_fx(self._player_x, self._player_y, C["gold_bright"], 16)
        self._last_note = "灵符展开，弹幕散尽。"
        self._update_hud()

    def _update_dodge(self, dt: float):
        if self._phase != "dodge":
            return
        self._dodge_elapsed += dt
        self._dodge_invincible = max(0.0, self._dodge_invincible - dt)
        self._dodge_bullet_timer -= dt
        self._dodge_pickup_timer -= dt
        self._dodge_shot_timer -= dt

        if self._dodge_bullet_timer <= 0:
            self._dodge_bullet_timer = random.uniform(0.17, 0.27)
            self._spawn_dodge_bullet()
        if self._dodge_pickup_timer <= 0:
            self._dodge_pickup_timer = random.uniform(0.75, 1.15)
            self._spawn_dodge_pickup()
        if self._dodge_shot_timer <= 0:
            self._dodge_shot_timer = 0.16
            self._spawn_shot()

        # 自机移动。
        vx = 0.0
        vy = 0.0
        if "a" in self._keys or "left" in self._keys:
            vx -= 330
        if "d" in self._keys or "right" in self._keys:
            vx += 330
        if "w" in self._keys or "up" in self._keys:
            vy -= 300
        if "s" in self._keys or "down" in self._keys:
            vy += 300
        if vx or vy:
            self._player_x = max(45, min(1235, self._player_x + vx * dt))
            self._player_y = max(150, min(656, self._player_y + vy * dt))
            if self._player_id is not None:
                self.canvas.coords(
                    self._player_id,
                    *_star_points(self._player_x, self._player_y, 15, 6, 4))

        # 移动子弹，并判定擦到。
        alive_bullets = []
        for bullet in self._bullets:
            bullet["x"] += bullet["vx"] * dt
            bullet["y"] += bullet["vy"] * dt
            if bullet["y"] > 740 or bullet["x"] < -40 or bullet["x"] > 1320:
                try:
                    self.canvas.delete(bullet["id"])
                except tk.TclError:
                    pass
                continue
            dx = bullet["x"] - self._player_x
            dy = bullet["y"] - self._player_y
            if self._dodge_invincible <= 0 and dx * dx + dy * dy < 18 * 18:
                self.stats.shield = max(0, self.stats.shield - 1)
                self.stats.combo = 0
                self._dodge_invincible = 1.1
                self._spawn_fx(self._player_x, self._player_y, C["red"], 10)
                try:
                    self.canvas.delete(bullet["id"])
                except tk.TclError:
                    pass
                if self.stats.shield <= 0:
                    self._last_note = "结界破损——但词卷没有丢失。"
                    self._end_dodge(False)
                    return
                continue
            self.canvas.coords(
                bullet["id"], bullet["x"] - 5, bullet["y"] - 5,
                bullet["x"] + 5, bullet["y"] + 5)
            alive_bullets.append(bullet)
        self._bullets = alive_bullets

        # 自机弹幕（表现用）。
        alive_shots = []
        for shot in self._shots:
            shot["y"] += shot["vy"] * dt
            if shot["y"] < 70:
                try:
                    self.canvas.delete(shot["id"])
                except tk.TclError:
                    pass
                continue
            self.canvas.coords(shot["id"], shot["x"] - 2, shot["y"] - 7,
                               shot["x"] + 2, shot["y"] + 3)
            alive_shots.append(shot)
        self._shots = alive_shots

        # P 点 / 古钱拾取。
        alive_pickups = []
        for pickup in self._pickups:
            pickup["y"] += 88.0 * dt
            if pickup["y"] > 700:
                try:
                    self.canvas.delete(pickup["tag"])
                except tk.TclError:
                    pass
                try:
                    self.canvas.delete(pickup["id"])
                except tk.TclError:
                    pass
                continue
            # 同一 tag 的菱形和文字一起移动。
            self.canvas.move(pickup["tag"], 0, 88.0 * dt)
            dx = pickup["x"] - self._player_x
            dy = pickup["y"] - self._player_y
            if dx * dx + dy * dy < 25 * 25:
                if pickup["kind"] == "coins":
                    self.stats.coins += 1
                else:
                    self.stats.power += 1
                self.canvas.delete(pickup["tag"])
                continue
            alive_pickups.append(pickup)
        self._pickups = alive_pickups

        if self._dodge_elapsed >= self.DODGE_SECONDS:
            self._end_dodge(True)
            return
        self._update_hud()

    def _end_dodge(self, completed: bool):
        if self._phase != "dodge":
            return
        self._keys.clear()
        try:
            self.canvas.delete("dodge")
        except tk.TclError:
            pass
        self._bullets = []
        self._shots = []
        self._pickups = []
        self._player_id = None
        if not completed:
            self._spawn_fx(640, 400, C["gold"], 18)
        self._begin_quiz()

    # ------------------------------------------------------------------- quiz
    def _begin_quiz(self):
        self._phase = "quiz"
        self._keys.clear()
        self.canvas.delete("quiz")
        self._render_question()
        self._update_hud()

    def _clear_quiz(self):
        try:
            self.canvas.delete("quiz")
        except tk.TclError:
            pass

    def _draw_quiz_backdrop(self, header_text: str):
        x1, y1, x2, y2 = CARD_BOX
        self.canvas.create_rectangle(
            x1, y1, x2, y2, fill=C["panel"], outline=self._frame_color, width=2,
            tags="quiz")
        self.canvas.create_rectangle(
            x1 + 7, y1 + 7, x2 - 7, y2 - 7, outline="#253A54", width=1, tags="quiz")
        self.canvas.create_text(
            MAIN_CX, y1 + 16, text=header_text, font=self.f["large"],
            fill=self._frame_color, tags="quiz")

    def _draw_guide(self, text: str):
        x1, y1, x2, y2 = SIDEBAR_BOX
        self.canvas.create_rectangle(
            x1, y1, x2, y2, fill="#091321", outline=C["border"], width=1,
            tags="quiz")
        guide_key = "keine" if self.mode == "learn" else "patchouli"
        guide_names = {"keine": "慧音", "patchouli": "帕秋莉"}
        if self._phase in ("spell", "result"):
            guide_key = "patchouli"
        avatar_base = self.app.avatar_pil.get(guide_key)
        if avatar_base is not None:
            self.canvas.create_image(
                x1 + 16, y1 + 16, anchor="nw",
                image=ScaledImage(avatar_base), tags="quiz")
        self.canvas.create_text(
            x1 + 98, y1 + 24, text=guide_names.get(guide_key, "向导"),
            font=self.f["guide"], fill=C["gold"], anchor="nw", tags="quiz")
        self.canvas.create_text(
            x1 + 98, y1 + 48, text="书库向导", font=self.f["small"],
            fill=C["muted"], anchor="nw", tags="quiz")
        self.canvas.create_text(
            x1 + 14, y1 + 116, text=text, font=self.f["body"], fill=C["ink"],
            anchor="nw", width=(x2 - x1 - 28), tags="quiz")
        if self._last_note:
            self.canvas.create_text(
                x1 + 14, y2 - 118, text=self._last_note, font=self.f["small"],
                fill=C["gold_bright"], anchor="nw", width=(x2 - x1 - 28),
                tags="quiz")
        if self._phase == "spell":
            hint = "键入拼写 · Enter 提交\nBackspace 删除"
        elif self._phase == "feedback":
            hint = "Enter / 空格 继续"
        elif self._phase == "quiz" and self.mode == "review":
            hint = "F 收藏 / 取消\n空格显示答案 · 1–3 评定"
        else:
            hint = "F 收藏 / 取消\n点击选项或按 1–4"
        self.canvas.create_text(
            x1 + 14, y2 - 38, text=hint,
            font=self.f["small"], fill=C["muted"], anchor="nw", tags="quiz")

    def _draw_options(self, options: list[str], on_click, selected: int | None = None,
                      correct_index: int | None = None, chosen_index: int | None = None):
        x1, y1, x2, y2 = OPTION_BOX
        gap = 12
        width = (x2 - x1 - gap) // 2
        height = 72
        for i, option in enumerate(options):
            row, col = divmod(i, 2)
            ox1 = x1 + col * (width + gap)
            oy1 = y1 + row * (height + 9)
            ox2 = ox1 + width
            oy2 = oy1 + height
            bg = C["panel2"]
            fg = C["ink"]
            if correct_index is not None and i == correct_index:
                bg, fg = "#1D5143", C["ink"]
            elif chosen_index is not None and i == chosen_index and i != correct_index:
                bg, fg = "#5B2A35", C["ink"]
            tag = self._next_tag("option")
            self.canvas.create_rectangle(
                ox1, oy1, ox2, oy2, fill=bg, outline=C["gold_dim"], width=1,
                tags=("quiz", tag))
            self.canvas.create_text(
                ox1 + 10, oy2 - 8, text=ANSWER_LETTERS[i], anchor="sw",
                font=self.f["small_bold"], fill=C["gold"], tags=("quiz", tag))
            self.canvas.create_text(
                ox1 + width / 2 + 4, oy1 + height / 2,
                text=_short_definition(option), width=width - 34,
                font=self.f["body"], fill=fg, tags=("quiz", tag))
            if on_click is not None and selected is None:
                self._bind_tag(tag, lambda i=i: on_click(i))

    def _render_question(self):
        self._clear_quiz()
        if self.mode == "learn":
            self._render_learn_question()
        else:
            self._render_review_question()

    def _review_state(self, card):
        try:
            return self.repo.progress.state(card.word_id)
        except Exception:
            return None

    def _render_learn_question(self):
        s = self.learn_session
        if s is None or s.current is None:
            self._finish_learn()
            return
        self._clear_quiz()
        card = s.current
        self._phase = "quiz"
        self._draw_quiz_backdrop("启封符「词义辨识」")
        self.canvas.create_text(
            MAIN_CX, 248, text=card.display, font=self.f["word"],
            fill=C["ink"], tags="quiz")
        if self.app._detail_mode():
            ipa = self.app._ipa_text(card)
            if ipa:
                self.canvas.create_text(
                    MAIN_CX, 298, text=ipa, font=self.f["body"],
                    fill=C["teal"], tags="quiz")
        streak = s.streak.get(card.word_id, 0)
        for i in range(LearnSession.NEEDED):
            cx = MAIN_CX - 24 + i * 24
            fill = C["gold_bright"] if i < streak else C["panel2"]
            self.canvas.create_oval(
                cx - 6, 327, cx + 6, 339, fill=fill,
                outline=C["gold_dim"], width=1, tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 358, text="选择正确释义，连续 3 次封入符卡",
            font=self.f["small"], fill=C["muted"], tags="quiz")
        self._draw_options(list(s.options), self._answer_learn)
        self._draw_guide("看清词形，再辨词义。\n连续答对三回，符卡才算封好。")

    def _render_review_question(self):
        if not self.review_queue:
            self._finish_review()
            return
        self._clear_quiz()
        card = self.review_queue[0]
        state = self._review_state(card)
        self._phase = "quiz"
        self.review_revealed = False
        self._draw_quiz_backdrop("回廊符「记忆共鸣」")
        self.canvas.create_text(
            MAIN_CX, 246, text=card.display, font=self.f["word"],
            fill=C["ink"], tags="quiz")
        if self.app._detail_mode():
            ipa = self.app._ipa_text(card)
            if ipa:
                self.canvas.create_text(
                    MAIN_CX, 294, text=ipa, font=self.f["body"],
                    fill=C["teal"], tags="quiz")
        tier = tier_label(state)
        retention = retention_for_state(state, time.time()) if state else None
        sub = f"记忆阶段：{tier}"
        if retention is not None:
            sub += f"　预计保持率：{retention * 100:.0f}%"
        self.canvas.create_text(
            MAIN_CX, 330, text=sub, font=self.f["small_bold"],
            fill=C["gold_bright"], tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 365, text="先回忆，再翻开答案。", font=self.f["body"],
            fill=C["muted"], tags="quiz")
        tag = self._next_tag("reveal")
        self.canvas.create_rectangle(
            410, 490, 760, 555, fill=C["gold"], outline=C["gold_bright"],
            width=1, tags=("quiz", tag))
        self.canvas.create_text(
            585, 522, text="显示答案  [空格]", font=self.f["large"],
            fill="#08101D", tags=("quiz", tag))
        self._bind_tag(tag, self._reveal_review)
        self._draw_guide("先回忆，再核对。\n忘记不怕，它会回来。")

    def _reveal_review(self):
        if self._phase != "quiz" or not self.review_queue:
            return
        self.review_revealed = True
        card = self.review_queue[0]
        self._clear_quiz()
        self._draw_quiz_backdrop("回廊符「记忆共鸣」")
        self.canvas.create_text(
            MAIN_CX, 246, text=card.display, font=self.f["word"],
            fill=C["ink"], tags="quiz")
        state = self._review_state(card)
        self.canvas.create_text(
            MAIN_CX, 300, text=card.definition or "（暂无释义）",
            font=self.f["body"], fill=C["ink"], width=700,
            justify="center", tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 390, text=f"记忆阶段：{tier_label(state)}",
            font=self.f["small_bold"], fill=C["gold_bright"], tags="quiz")
        self._draw_rating_buttons()
        self._draw_guide("想起来了，就给它一个评定。\n诚实比漂亮更重要。")

    def _draw_rating_buttons(self):
        x1, y1, x2, y2 = OPTION_BOX
        gap = 14
        width = (x2 - x1 - gap * 2) // 3
        specs = (
            ("1 忘记", "again", "#5B2A35", C["red"]),
            ("2 模糊", "hard", C["panel3"], C["gold"]),
            ("3 认识", "good", "#1D5143", C["green"]),
        )
        for i, (label, rating, bg, fg) in enumerate(specs):
            bx1 = x1 + i * (width + gap)
            tag = self._next_tag("rate")
            self.canvas.create_rectangle(
                bx1, y1 + 24, bx1 + width, y1 + 92, fill=bg,
                outline=C["gold_dim"], width=1, tags=("quiz", tag))
            self.canvas.create_text(
                bx1 + width / 2, y1 + 58, text=label,
                font=self.f["large"], fill=fg, tags=("quiz", tag))
            self._bind_tag(tag, lambda rating=rating: self._rate_review(rating))

    # ------------------------------------------------------------------ input
    def _on_key_release(self, event):
        key = event.keysym.lower()
        self._keys.discard(key)

    def _on_key_press(self, event):
        if self._closed:
            return
        key = event.keysym.lower()
        if key == "escape":
            self._request_exit()
            return
        if self._phase == "dodge":
            if key in ("left", "right", "up", "down", "a", "d", "w", "s"):
                self._keys.add(key)
            elif key == "x":
                self._use_bomb()
            elif key == "space":
                self._end_dodge(True)
            return
        if self._phase == "feedback":
            if key in ("return", "space", "kp_enter"):
                self._continue_learn()
            return
        if self._phase == "spell":
            if self.spell_submitted:
                if key in ("return", "space", "kp_enter"):
                    self._continue_spelling()
                return
            if key == "backspace":
                self.spell_text = self.spell_text[:-1]
                self._refresh_spell_input()
                return
            if key in ("return", "kp_enter"):
                self._submit_spelling()
                return
            # 短语答案需要空格；带重音/全角的词也需要原样录入。只有 Enter 才提交。
            if (event.char and event.char.isprintable()
                    and len(self.spell_text) < self.SPELL_INPUT_LIMIT):
                self.spell_text += event.char
                self._refresh_spell_input()
            return
        if self._phase == "quiz":
            if self.mode == "learn":
                if key in ("1", "2", "3", "4"):
                    self._answer_learn(int(key) - 1)
                elif key == "f":
                    self._toggle_favorite_current()
            else:
                if not self.review_revealed:
                    if key in ("space", "return", "kp_enter"):
                        self._reveal_review()
                else:
                    if key == "1":
                        self._rate_review("again")
                    elif key == "2":
                        self._rate_review("hard")
                    elif key == "3":
                        self._rate_review("good")
                    elif key == "f":
                        self._toggle_favorite_current()
            return
        if self._phase == "result":
            if key in ("return", "space", "kp_enter"):
                self._return_home()

    def _toggle_favorite_current(self):
        card = None
        if self.mode == "learn" and self.learn_session and self.learn_session.current:
            card = self.learn_session.current
        elif self.mode == "review" and self.review_queue:
            card = self.review_queue[0]
        if card is None:
            return
        is_fav = self.repo.toggle_favorite(card.word_id)
        self._last_note = "已收入词符图鉴" if is_fav else "已取消收藏"
        self._refresh_guide_only()

    def _refresh_guide_only(self):
        # 重绘题目足以刷新侧边提示；回调中重绘会清掉正在显示的按钮文本之外的状态。
        if self._phase == "quiz":
            if self.mode == "learn":
                self._render_learn_question()
            elif self.review_revealed:
                self._reveal_review()
            else:
                self._render_review_question()
        elif self._phase == "feedback":
            self._render_learn_feedback()

    # --------------------------------------------------------------- learning
    def _answer_learn(self, index: int):
        s = self.learn_session
        if self._phase != "quiz" or s is None or s.current is None:
            return
        if index < 0 or index >= len(s.options):
            return
        card = s.current
        chosen = s.options[index]
        correct = s.answer(chosen)
        if correct and s.last_graduated:
            self.repo.learn_word(card.word_id, self.book_id)
            self.stats.sealed = len(s.graduated)
            self.stats.hits += 1
            self._hit()
            self.stats.coins += 6
            self._last_note = "符卡已封入回廊：1 天后初见。"
            self._spawn_fx(MAIN_CX, 240, C["gold_bright"], 18)
        elif correct:
            self.stats.hits += 1
            self._hit()
            self.stats.coins += 1
            self._spawn_fx(MAIN_CX, 240, C["gold_bright"], 8)
        else:
            self.repo.add_favorite(card.word_id)
            self.stats.misses += 1
            self.stats.combo = 0
            self.stats.shield = max(0, self.stats.shield - 1)
            self._spawn_fx(MAIN_CX, 240, C["red"], 12)
            self._last_note = "被墨雾擦到；这张符卡会再回来。"
        self.learn_feedback = {
            "chosen": index, "correct": correct, "card": card,
            "graduated": s.last_graduated,
        }
        self._phase = "feedback"
        self._render_learn_feedback()
        self._update_hud()

    def _hit(self):
        self.stats.combo += 1
        self.stats.max_combo = max(self.stats.max_combo, self.stats.combo)
        self.stats.power += 1

    def _render_learn_feedback(self):
        s = self.learn_session
        if s is None or s.current is None or self.learn_feedback is None:
            return
        feedback = self.learn_feedback
        card = feedback["card"]
        self._clear_quiz()
        self._draw_quiz_backdrop("答对了" if feedback["correct"] else "再记一次")
        self.canvas.create_text(
            MAIN_CX, 235, text=card.display, font=self.f["word"],
            fill=C["gold_bright"] if feedback["correct"] else C["red"], tags="quiz")
        if self.app._detail_mode():
            ipa = self.app._ipa_text(card)
            if ipa:
                self.canvas.create_text(
                    MAIN_CX, 284, text=ipa, font=self.f["body"],
                    fill=C["teal"], tags="quiz")
        if feedback["correct"] and not feedback["graduated"]:
            left = max(0, LearnSession.NEEDED - s.streak.get(card.word_id, 0))
            note = f"还需连续答对 {left} 次才能封卡。"
        elif feedback["correct"]:
            note = "符卡封印完成，已进入记忆回廊。"
        else:
            note = "这张符卡会退回队尾；再来一次。"
        self.canvas.create_text(
            MAIN_CX, 322, text=note, font=self.f["small_bold"],
            fill=C["muted"], tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 366, text=card.definition or "（暂无释义）",
            font=self.f["body"], fill=C["ink"], width=700,
            justify="center", tags="quiz")
        # 颜色提示仍然保留，但不允许再点选项。
        correct_index = s.options.index(card.definition) if card.definition in s.options else -1
        self._draw_options(
            list(s.options), None, selected=feedback["chosen"],
            correct_index=correct_index, chosen_index=feedback["chosen"])
        tag = self._next_tag("continue")
        self.canvas.create_rectangle(
            500, 655, 670, 700, fill=C["gold"], outline=C["gold_bright"],
            width=1, tags=("quiz", tag))
        self.canvas.create_text(
            585, 677, text="继续  [Enter]", font=self.f["small_bold"],
            fill="#08101D", tags=("quiz", tag))
        self._bind_tag(tag, self._continue_learn)
        self._draw_guide("记住这一次的感觉。\n下一张还会回来，直到它真正属于你。")

    def _continue_learn(self):
        if self._phase != "feedback" or self.learn_session is None:
            return
        self.learn_feedback = None
        self.learn_session.next()
        self._phase = "quiz"
        if self.learn_session.done:
            self._finish_learn()
        else:
            self._render_learn_question()
        self._update_hud()

    def _finish_learn(self):
        s = self.learn_session
        if s is None:
            self._finish_battle()
            return
        cards = list(s.graduated)
        self.stats.sealed = len(cards)
        if bool(self.app.cfg.get("spell_after_learn", True)) and cards:
            self._enter_spelling(cards, "启封后铭刻")
        else:
            self._finish_battle()

    # ----------------------------------------------------------------- review
    def _rate_review(self, rating: str):
        if self._phase != "quiz" or not self.review_queue or not self.review_revealed:
            return
        card = self.review_queue.popleft()
        new_state = self.repo.review_word(card.word_id, self.book_id, rating)
        state = new_state
        if rating == "again":
            self.repo.add_favorite(card.word_id)
            self.stats.misses += 1
            self.stats.combo = 0
            self.stats.shield = max(0, self.stats.shield - 1)
            self._spawn_fx(MAIN_CX, 240, C["red"], 12)
            if card.word_id not in self._review_requeued:
                self._review_requeued.add(card.word_id)
                self.review_queue.append(card)
            else:
                self._review_processed.add(card.word_id)
            self._last_note = self._next_review_note(state, "忘记")
        else:
            self.stats.hits += 1
            self._hit()
            self.stats.coins += 3 if rating == "good" else 1
            if card.word_id not in self._review_sealed:
                self._review_sealed.add(card.word_id)
                self._review_sealed_cards.append(card)
            self._review_processed.add(card.word_id)
            self._spawn_fx(MAIN_CX, 240, C["gold_bright"], 12)
            self._last_note = self._next_review_note(
                state, "认识" if rating == "good" else "模糊")
        self.review_revealed = False
        self._phase = "quiz"
        if not self.review_queue:
            self._finish_review()
        else:
            self._render_review_question()
        self._update_hud()

    def _next_review_note(self, state: dict | None, label: str) -> str:
        if not state:
            return f"上次评定：{label}"
        due_at = state.get("due_at")
        if due_at is None:
            return f"上次评定：{label}"
        seconds = max(0.0, float(due_at) - time.time())
        if seconds < 3600:
            when = f"{max(1, int(round(seconds / 60)))} 分钟后"
        elif seconds < DAY:
            when = f"{seconds / 3600:.1f} 小时后"
        else:
            when = f"{seconds / DAY:.1f} 天后"
        return f"上次评定：{label} · 下次回廊：{when}"

    def _finish_review(self):
        self.stats.sealed = len(self._review_sealed)
        cards = list(self._review_sealed_cards)
        if bool(self.app.cfg.get("spell_after_review", False)) and cards:
            self._enter_spelling(cards, "回廊后铭刻")
        else:
            self._finish_battle()

    # ---------------------------------------------------------------- spelling
    def _enter_spelling(self, cards: list, context: str):
        self.spell_session = SpellingSession(cards)
        self._spell_context = context
        self.spell_text = ""
        self.spell_submitted = False
        self._phase = "spell"
        self._clear_quiz()
        self._render_spell_question()
        self._update_hud()

    def _render_spell_question(self):
        s = self.spell_session
        self._clear_quiz()
        if s is None or s.done:
            self._finish_battle()
            return
        card = s.current
        self._draw_quiz_backdrop("铭刻符「词形再现」")
        self.canvas.create_text(
            MAIN_CX, 240, text=card.definition or "（暂无释义）",
            font=self.f["body"], fill=C["ink"], width=690,
            justify="center", tags="quiz")
        ipa = self.app._ipa_text(card)
        if ipa:
            self.canvas.create_text(
                MAIN_CX, 294, text=ipa, font=self.f["body"],
                fill=C["teal"], tags="quiz")
        if not self.spell_submitted:
            self.canvas.create_text(
                MAIN_CX, 338, text="键入英文拼写，Enter 提交", font=self.f["small"],
                fill=C["muted"], tags="quiz")
            self.canvas.create_rectangle(
                310, 365, 860, 435, fill=C["panel2"], outline=C["gold_dim"], width=1,
                tags="quiz")
            self._spell_input_id = self.canvas.create_text(
                585, 400, text=self.spell_text or "…", font=self.f["large"],
                fill=C["gold_bright"], width=760, justify="center", tags="quiz")
            self._draw_guide("一笔一画，把词形刻进符卡。\n记不清也没关系，它会再回来。")
        else:
            ok = s.last_result
            color = C["green"] if ok else C["red"]
            self.canvas.create_text(
                MAIN_CX, 330, text="铭刻成功" if ok else "铭刻未成",
                font=self.f["large"], fill=color, tags="quiz")
            self.canvas.create_text(
                MAIN_CX, 390, text=f"正确拼写：{card.display}",
                font=self.f["large"], fill=C["gold_bright"], width=740,
                justify="center", tags="quiz")
            self._draw_guide("拼写是一次更深的回访。\n错一次，就把它再刻一遍。")
            tag = self._next_tag("spell_next")
            self.canvas.create_rectangle(
                500, 520, 670, 570, fill=C["gold"], outline=C["gold_bright"],
                width=1, tags=("quiz", tag))
            self.canvas.create_text(
                585, 545, text="继续  [Enter]", font=self.f["small_bold"],
                fill="#08101D", tags=("quiz", tag))
            self._bind_tag(tag, self._continue_spelling)

    def _refresh_spell_input(self):
        if self._spell_input_id is not None:
            try:
                self.canvas.itemconfig(self._spell_input_id, text=self.spell_text or "…")
            except tk.TclError:
                pass

    def _submit_spelling(self):
        if self.spell_submitted or self.spell_session is None:
            return
        s = self.spell_session
        card = s.current
        if card is None:
            return
        ok = s.submit(self.spell_text)
        self.repo.spelling_result(card.word_id, self.book_id, ok)
        if ok:
            self.stats.hits += 1
            self._hit()
            self.stats.coins += 2
            self._spawn_fx(MAIN_CX, 300, C["gold_bright"], 8)
        else:
            self.repo.add_favorite(card.word_id)
            self.stats.misses += 1
            self.stats.combo = 0
            self.stats.shield = max(0, self.stats.shield - 1)
            self._spawn_fx(MAIN_CX, 300, C["red"], 10)
        self.spell_submitted = True
        self._render_spell_question()

    def _continue_spelling(self):
        s = self.spell_session
        if s is None:
            self._finish_battle()
            return
        s.next()
        self.spell_text = ""
        self.spell_submitted = False
        if s.done:
            self._finish_battle()
        else:
            self._render_spell_question()

    # ----------------------------------------------------------------- result
    def _finish_battle(self):
        if self._finished:
            return
        self._finished = True
        self._phase = "result"
        self._clear_quiz()
        rank = rank_for(self.stats.accuracy, self.stats.max_combo)
        bonus = rank_bonus(rank)
        pending = self.stats.coins + bonus
        if not self._coins_awarded:
            self._coins_awarded = True
            self.repo.add_coins(pending)
            self.repo.record_stage(self.stats.max_combo, cleared=True)
            self._wallet = int(self.repo.profile().get("coins", 0) or 0)
            self._result_coins = pending
            self.stats.coins = 0
        else:
            self._result_coins = pending
        self._draw_result(rank)
        self._update_hud()

    def _draw_result(self, rank: str):
        self.canvas.create_rectangle(
            200, 130, 970, 630, fill=C["panel"], outline=self._frame_color, width=2,
            tags="quiz")
        self.canvas.create_rectangle(
            210, 140, 960, 620, outline="#253A54", width=1, tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 176, text="符卡回收", font=self.f["mode"],
            fill=C["gold"], tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 235, text=rank, font=self.f["huge"],
            fill=C["gold_bright"], tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 286, text=f"评价 · {rank} 级", font=self.f["small"],
            fill=C["muted"], tags="quiz")
        if self.mode == "learn":
            line1 = f"封印 {self.stats.sealed} / {self._goal_total} 张"
        else:
            line1 = f"回廊完成 · 回收 {self.stats.sealed} / {self.review_total_unique} 张"
        self.canvas.create_text(
            MAIN_CX, 340, text=line1, font=self.f["large"],
            fill=C["ink"], tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 383,
            text=f"准度 {self.stats.accuracy_percent}%　最高连击 {self.stats.max_combo}",
            font=self.f["body"], fill=C["muted"], tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 430, text=f"古钱 +{self._result_coins}　（持有 {self._wallet}）",
            font=self.f["body"], fill=C["gold_bright"], tags="quiz")
        self.canvas.create_text(
            MAIN_CX, 475, text="记忆回廊已更新。忘记的词会提前回来，\n真名仍在远处等你。",
            font=self.f["small"], fill=C["muted"], justify="center", tags="quiz")
        tag = self._next_tag("result_home")
        self.canvas.create_rectangle(
            440, 535, 730, 590, fill=C["gold"], outline=C["gold_bright"],
            width=1, tags=("quiz", tag))
        self.canvas.create_text(
            585, 562, text="返回今日  [Enter]", font=self.f["large"],
            fill="#08101D", tags=("quiz", tag))
        self._bind_tag(tag, self._return_home)

    def _return_home(self):
        if self._closed:
            return
        self.app.show_home()

    # ------------------------------------------------------------------- exit
    def _request_exit(self):
        if self._closed:
            return
        self._paused = True
        try:
            result = messagebox.askyesno(
                "符卡试炼",
                "退出试炼后，本组未完成的封印进度不会保留，"
                "本次未结算的古钱也不会获得。\n确定退出吗？",
                parent=self.app,
            )
        except Exception:
            result = True
        if result:
            self.app.show_home()
        else:
            self._paused = False

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._after_id is not None:
            try:
                self.app.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        for sequence, funcid in (
            ("<KeyPress>", self._key_press_bind),
            ("<KeyRelease>", self._key_release_bind),
        ):
            if funcid:
                try:
                    self.app.unbind(sequence, funcid)
                except Exception:
                    pass
        try:
            self.canvas.destroy()
        except Exception:
            pass

    # -------------------------------------------------------------------- FX
    def _spawn_fx(self, x: float, y: float, color: str, count: int = 10):
        for _ in range(count):
            size = random.uniform(2.5, 5.5)
            vx = random.uniform(-190, 190)
            vy = random.uniform(-210, 80)
            item = self.canvas.create_oval(
                x - size, y - size, x + size, y + size,
                fill=color, outline="", tags="fx")
            self._fx.append({
                "id": item, "x": x, "y": y, "vx": vx, "vy": vy, "ttl": 0.28,
            })

    def _update_fx(self, dt: float):
        alive = []
        for particle in self._fx:
            particle["ttl"] -= dt
            if particle["ttl"] <= 0:
                try:
                    self.canvas.delete(particle["id"])
                except tk.TclError:
                    pass
                continue
            self.canvas.move(particle["id"], particle["vx"] * dt, particle["vy"] * dt)
            alive.append(particle)
        self._fx = alive

    def _tick(self):
        self._after_id = None
        if self._closed:
            return
        try:
            if not self._paused:
                if self._phase == "dodge":
                    self._update_dodge(self.TICK_MS / 1000.0)
                self._update_fx(self.TICK_MS / 1000.0)
            self._schedule_tick()
        except tk.TclError:
            pass

    def _schedule_tick(self):
        if self._closed:
            return
        self._after_id = self.canvas.after(self.TICK_MS, self._tick)
