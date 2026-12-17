"""雪见：冬之结界。

- 季节只认「博麗标准时」：UTC+8，12 月 1 日 00:00 启封，次年 3 月 1 日 00:00 封印。
- 时间来源分三级：网络授时（HTTP Date 头）→ 锚点推算 → 不可信。
  不可信时雪见暂歇，而不是拿本机时间去猜。
- 本模块不碰 tkinter / PIL，方便单测。
"""
from __future__ import annotations

import datetime as dt
import email.utils
import json
import os
import sys
import time
import urllib.error
import urllib.request

from modules import settings

TZ = dt.timezone(dt.timedelta(hours=8), "博麗标准时")
WINTER_MONTHS = (12, 1, 2)

MIN_AMOUNT = 1
MAX_AMOUNT = 100
DEFAULT_AMOUNT = 40
AMOUNT_TIERS = ((25, "细雪"), (50, "小雪"), (75, "中雪"), (100, "大雪"))

# 锚点：本机时间往回拨超过这个量就判不可信
ROLLBACK_TOLERANCE = 300
# 离线超过这么久，无法认定这段时间真实流逝 —— 必须重新对时
STALE_AFTER = 36 * 3600
# 两次对时的最小间隔
SYNC_INTERVAL = 30 * 60
FETCH_TIMEOUT = 3.0
SOURCES = ("https://api.github.com/", "https://gitee.com/")
USER_AGENT = "SpellCardHomework-Snow/1.0"


# --------------------------------------------------------------------- 雪量档位
def clamp_amount(value) -> int:
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return DEFAULT_AMOUNT
    return max(MIN_AMOUNT, min(MAX_AMOUNT, n))


def tier_of(amount) -> str:
    n = clamp_amount(amount)
    for upper, label in AMOUNT_TIERS:
        if n <= upper:
            return label
    return AMOUNT_TIERS[-1][1]


# --------------------------------------------------------------------- 季节
def _to_local(epoch) -> dt.datetime:
    return dt.datetime.fromtimestamp(float(epoch), TZ)


def season_of(epoch) -> str:
    return "winter" if _to_local(epoch).month in WINTER_MONTHS else "off"


def winter_start_dt(epoch) -> dt.datetime:
    now = _to_local(epoch)
    year = now.year if now.month == 12 else now.year - 1
    if now.month not in WINTER_MONTHS:
        year = now.year
    return dt.datetime(year, 12, 1, tzinfo=TZ)


def winter_start(epoch) -> float:
    return winter_start_dt(epoch).timestamp()


def next_boundary(epoch) -> float:
    """下一个季节开关点：冬季 → 次年 3 月 1 日；其余 → 当年 12 月 1 日。"""
    now = _to_local(epoch)
    if now.month in WINTER_MONTHS:
        year = now.year + 1 if now.month == 12 else now.year
        return dt.datetime(year, 3, 1, tzinfo=TZ).timestamp()
    return dt.datetime(now.year, 12, 1, tzinfo=TZ).timestamp()


def days_to_winter(epoch) -> int:
    if season_of(epoch) == "winter":
        return 0
    now = _to_local(epoch)
    return max(0, (winter_start_dt(epoch).date() - now.date()).days)


def days_left_of_winter(epoch) -> int:
    if season_of(epoch) != "winter":
        return 0
    now = _to_local(epoch)
    return max(0, (dt.datetime.fromtimestamp(next_boundary(epoch), TZ).date() - now.date()).days)


# --------------------------------------------------------------------- 授时
def _test_mode() -> bool:
    """源码运行 + --test-config 才承认测试开关（发行版一律忽略）。"""
    if getattr(sys, "frozen", False):
        return False
    try:
        return "--test-config" in (sys.argv or [])
    except Exception:
        return False


def forced_state() -> str | None:
    """测试/截图用：SCH_SNOW_FORCE=winter|off|unverified。"""
    if not _test_mode():
        return None
    value = str(os.environ.get("SCH_SNOW_FORCE") or "").strip().lower()
    return value if value in ("winter", "off", "unverified") else None


def forced_epoch(fallback: float) -> float:
    if _test_mode():
        raw = str(os.environ.get("SCH_SNOW_EPOCH") or "").strip()
        if raw:
            try:
                return float(int(raw))
            except ValueError:
                pass
    return float(fallback)


def _parse_date_header(value: str | None) -> int | None:
    if not value:
        return None
    try:
        stamp = email.utils.parsedate_to_datetime(value).timestamp()
    except Exception:
        return None
    # 只接受合理范围：2000–2100，防止坏头
    if 946684800 <= stamp <= 4102444800:
        return int(stamp)
    return None


def server_epoch(timeout: float = FETCH_TIMEOUT) -> int | None:
    """从公开接口的 Date 响应头取服务器时间；403/429 也带 Date。"""
    for url in SOURCES:
        req = urllib.request.Request(url, method="GET", headers={
            "User-Agent": USER_AGENT, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                stamp = _parse_date_header(resp.headers.get("Date"))
        except urllib.error.HTTPError as exc:
            stamp = _parse_date_header(exc.headers.get("Date") if exc.headers else None)
        except Exception:
            stamp = None
        if stamp:
            return stamp
    return None


# --------------------------------------------------------------------- 授时状态
class SnowClock:
    """季节判定器：优先网络授时，其次锚点推算，最后失败关闭。"""

    def __init__(self, get_cfg, save_cfg=None, net_time=None, local_now=None):
        self._get_cfg = get_cfg
        self._save_cfg = save_cfg
        self._net = net_time or server_epoch
        self._now = local_now or time.time
        self._pending = None          # (trusted, local)，由主线程落盘
        self._last_sync = 0.0
        self._cache = None
        self._cache_at = 0.0

    # ---------------------------------------------------------- 锚点（DPAPI）
    def _read_anchor(self) -> tuple[int, float] | None:
        try:
            data = self._get_cfg()
        except Exception:
            return None
        if not isinstance(data, dict):
            return None
        enc = str(data.get("snow_anchor_enc") or "")
        if not enc.startswith("dpapi:"):
            return None
        text = settings._unprotect(enc)
        if not text:
            return None
        try:
            obj = json.loads(text)
            return int(obj["trusted"]), float(obj["local"])
        except Exception:
            return None

    def _pending_anchor(self) -> tuple[int, float] | None:
        return self._pending

    def persist_anchor(self) -> bool:
        """把刚拿到的可信时间写进配置（只能在主线程调用）。"""
        if not self._pending:
            return False
        trusted, local = self._pending
        payload = json.dumps({"trusted": int(trusted), "local": int(local)},
                             ensure_ascii=False)
        enc = settings._protect(payload)
        if not enc.startswith("dpapi:"):
            return False
        try:
            cfg = self._get_cfg()
            if not isinstance(cfg, dict):
                return False
            cfg["snow_anchor_enc"] = enc
            cfg["snow_last_check"] = int(local)
            if self._save_cfg:
                self._save_cfg()
        except Exception:
            return False
        self._pending = None
        self._last_sync = time.time()
        self._cache = None
        return True

    def last_sync_age(self) -> float:
        try:
            return max(0.0, time.time() - float(self._last_sync)) if self._last_sync else 1e9
        except Exception:
            return 1e9

    # ---------------------------------------------------------- 判定
    def _compose(self, epoch: float, trusted: bool, source: str) -> dict:
        season = season_of(epoch)
        winter = season == "winter"
        when = _to_local(epoch)
        src_label = {
            "net": "已对时",
            "anchor": "已对时（离线推算）",
            "forced": "测试强制",
        }.get(source, "待对时")
        if winter:
            days = days_left_of_winter(epoch)
            label = "冬至已至 · 雪见解封"
            sub = "12 月 1 日 – 次年 2 月末，境界自动落雪"
            if days:
                label = f"冬至已至 · 还有 {days} 日雪尽"
        else:
            days = days_to_winter(epoch)
            label = "霜月未至 · 雪见封印"
            sub = f"距冬至 {days} 日 · 既定的雪量替你留着"
        return {
            "state": "open" if winter else "sealed",
            "winter": winter,
            "trusted": bool(trusted),
            "source": source,
            "source_label": src_label,
            "label": label,
            "sub": sub,
            "epoch": float(epoch),
            "time_text": when.strftime("%Y-%m-%d %H:%M"),
            "days": days,
        }

    def _unverified(self, reason: str) -> dict:
        return {
            "state": "unverified",
            "winter": False,
            "trusted": False,
            "source": reason,
            "source_label": "待对时",
            "label": "待对时 · 雪见暂歇",
            "sub": "连不上外界，雪见先停一会儿；点「重新对时」再试",
            "epoch": float(self._now()),
            "time_text": "—",
            "days": 0,
        }

    def snapshot(self, refresh: bool = False) -> dict:
        """只读判定，不发网络请求；刷新间隔内的结果直接复用。"""
        forced = forced_state()
        if forced:
            now = float(self._now())
            if forced == "unverified":
                return self._unverified("forced")
            pinned = str(os.environ.get("SCH_SNOW_EPOCH") or "").strip()
            if pinned:
                epoch = forced_epoch(now)
            else:
                base = _to_local(now)
                if forced == "winter":
                    epoch = dt.datetime(base.year, 12, 15, tzinfo=TZ).timestamp()
                else:
                    epoch = dt.datetime(base.year, 6, 21, tzinfo=TZ).timestamp()
            return self._compose(epoch, True, "forced")

        now = float(self._now())
        if (not refresh and self._cache is not None
                and abs(now - self._cache_at) < 5.0):
            return self._cache

        anchor = self._read_anchor()
        if anchor:
            trusted, anchor_local = anchor
            gap = now - anchor_local
            if gap < -ROLLBACK_TOLERANCE:
                snap = self._unverified("rollback")
            elif gap <= STALE_AFTER:
                snap = self._compose(trusted + max(0.0, gap), True, "anchor")
            else:
                snap = self._unverified("stale")
        else:
            snap = self._unverified("none")
        self._cache = snap
        self._cache_at = now
        return snap

    def resync(self) -> dict | None:
        """发一次网络授时（工作线程调用）。成功返回带 source=net 的快照。"""
        if forced_state():
            return None
        try:
            trusted = self._net()
        except Exception:
            trusted = None
        if not trusted:
            return None
        local = float(self._now())
        self._pending = (int(trusted), local)
        return self._compose(float(trusted), True, "net")
