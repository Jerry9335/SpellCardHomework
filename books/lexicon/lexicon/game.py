"""符卡试炼的数值与评价规则（不依赖 Tk）。"""
from __future__ import annotations

from dataclasses import dataclass

RANK_BONUS = {"S": 30, "A": 20, "B": 10, "C": 0}

# 香霖堂只出售外观。卡框会改变试炼中的符卡边框与标题色。
CARD_FRAMES = [
    {"id": "gold", "name": "古金符框", "price": 0,
     "desc": "星霜书库的旧金边。", "color": "#D6B46A"},
    {"id": "red", "name": "红魔符框", "price": 120,
     "desc": "绯红夜雾，弹幕中的宣告。", "color": "#D64F72"},
    {"id": "moon", "name": "月都符框", "price": 240,
     "desc": "月面的青银辉光。", "color": "#5FB7AE"},
    {"id": "star", "name": "星莲符框", "price": 360,
     "desc": "深紫星海的遥远真名。", "color": "#B58CFF"},
]

CARD_FRAME_BY_ID = {item["id"]: item for item in CARD_FRAMES}
CARD_FRAME_COLORS = {item["id"]: item["color"] for item in CARD_FRAMES}


@dataclass
class BattleStats:
    hits: int = 0
    misses: int = 0
    combo: int = 0
    max_combo: int = 0
    sealed: int = 0
    coins: int = 0
    shield: int = 3
    bombs: int = 2
    power: int = 0

    @property
    def accuracy(self) -> float:
        total = self.hits + self.misses
        return (self.hits / total) if total else 1.0

    @property
    def accuracy_percent(self) -> int:
        return int(round(self.accuracy * 100))


def rank_for(accuracy: float, max_combo: int) -> str:
    if accuracy >= 0.95 and max_combo >= 15:
        return "S"
    if accuracy >= 0.85 and max_combo >= 8:
        return "A"
    if accuracy >= 0.65:
        return "B"
    return "C"


def rank_bonus(rank: str) -> int:
    return RANK_BONUS.get(rank, 0)
