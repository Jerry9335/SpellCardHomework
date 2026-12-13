"""雪见 · 季节与授时回归（不依赖 GUI）。"""
from __future__ import annotations

import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from sch_testenv import enable  # noqa: E402

enable(prefix="sch_snow_test_")
from modules import snow  # noqa: E402

TZ = snow.TZ
checks = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, ok, detail))


def at(y, m, d, h=0, mi=0) -> float:
    return dt.datetime(y, m, d, h, mi, tzinfo=TZ).timestamp()


def main() -> None:
    # 季节边界：12/1 启封，3/1 封印
    check("11-30 23:59 不是冬", not snow.season_of(at(2026, 11, 30, 23, 59)) == "winter")
    check("12-01 00:00 是冬", snow.season_of(at(2026, 12, 1, 0, 0)) == "winter")
    check("01-15 是冬", snow.season_of(at(2027, 1, 15)) == "winter")
    check("02-28 23:59 是冬", snow.season_of(at(2027, 2, 28, 23, 59)) == "winter")
    check("03-01 00:00 不是冬", snow.season_of(at(2027, 3, 1, 0, 0)) != "winter")
    check("闰年 02-29 是冬", snow.season_of(at(2028, 2, 29)) == "winter")
    check("06-21 不是冬", snow.season_of(at(2026, 6, 21)) != "winter")

    # 判定只认 UTC+8：同一时刻换时区不影响结果
    epoch = at(2026, 12, 5)
    check("TZ 固定为 +08:00", snow._to_local(epoch).utcoffset() == dt.timedelta(hours=8))

    # 下一个开关点
    check("冬季 → 次年 3/1",
          abs(snow.next_boundary(at(2026, 12, 20)) - at(2027, 3, 1)) < 1)
    check("非冬季 → 当年 12/1",
          abs(snow.next_boundary(at(2026, 6, 1)) - at(2026, 12, 1)) < 1)
    check("距冬至天数", snow.days_to_winter(at(2026, 11, 21)) == 10,
          str(snow.days_to_winter(at(2026, 11, 21))))

    # 雪量档位
    check("档位 细雪", snow.tier_of(10) == "细雪")
    check("档位 小雪", snow.tier_of(40) == "小雪")
    check("档位 中雪", snow.tier_of(60) == "中雪")
    check("档位 大雪", snow.tier_of(90) == "大雪")
    check("雪量夹取", snow.clamp_amount(0) == 1 and snow.clamp_amount(999) == 100)

    # ------------------------------------------------------------ 授时分级
    cfg: dict = {}
    saved = {"n": 0}

    def save_cfg():
        saved["n"] += 1

    clock = snow.SnowClock(lambda: cfg, save_cfg=save_cfg,
                           net_time=lambda: None, local_now=lambda: at(2026, 6, 1))
    check("无锚点无网络 → 不可信", clock.snapshot()["state"] == "unverified")

    # 网络授时成功 → 落盘锚点 → 冬季
    clock = snow.SnowClock(lambda: cfg, save_cfg=save_cfg,
                           net_time=lambda: at(2026, 12, 13),
                           local_now=lambda: at(2026, 6, 1))
    snap = clock.resync()
    check("网络授时给出冬季", bool(snap) and snap["state"] == "open", str(snap and snap["state"]))
    check("落盘前不认锚点", clock.snapshot()["state"] == "unverified")
    clock.persist_anchor()
    check("锚点已加密写入", str(cfg.get("snow_anchor_enc", "")).startswith("dpapi:"))
    check("落盘后按锚点判定", clock.snapshot()["state"] == "open")

    # 锚点推算：本机时间前进 2 小时，季节仍按锚点走
    clock = snow.SnowClock(lambda: cfg, net_time=lambda: None,
                           local_now=lambda: at(2026, 6, 1, 2))
    check("锚点+增量仍可信", clock.snapshot()["state"] == "open")

    # 回拨：本机时间比锚点早 10 分钟 → 不可信
    clock = snow.SnowClock(lambda: cfg, net_time=lambda: None,
                           local_now=lambda: at(2026, 6, 1) - 600)
    check("回拨 → 不可信", clock.snapshot()["state"] == "unverified")

    # 离线太久：超过 STALE_AFTER → 不可信
    clock = snow.SnowClock(lambda: cfg, net_time=lambda: None,
                           local_now=lambda: at(2026, 6, 1) + snow.STALE_AFTER + 60)
    check("过期锚点 → 不可信", clock.snapshot()["state"] == "unverified")

    # 手改锚点（非 dpapi 前缀）→ 当作没有
    cfg2 = {"snow_anchor_enc": '{"trusted": 1, "local": 2}'}
    clock = snow.SnowClock(lambda: cfg2, net_time=lambda: None,
                           local_now=lambda: at(2026, 12, 13))
    check("明文锚点被拒", clock.snapshot()["state"] == "unverified")

    # 省电开关的默认值与校正
    from modules import settings as _settings
    check("省电开关默认关", _settings.DEFAULTS.get("snow_saver") is False)
    check("省电开关可校正", _settings._sanitize_value("snow_saver", "true") is True)

    # 测试强制：SCH_SNOW_FORCE
    os.environ["SCH_SNOW_FORCE"] = "winter"
    clock = snow.SnowClock(lambda: {}, net_time=lambda: None,
                           local_now=lambda: at(2026, 6, 1))
    check("强制冬季（测试门）", clock.snapshot()["state"] == "open")
    os.environ["SCH_SNOW_FORCE"] = "off"
    check("强制封印（测试门）", clock.snapshot()["state"] == "sealed")
    os.environ.pop("SCH_SNOW_FORCE", None)

    bad = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("OK  " if ok else "BAD ") + f"{name:28s} {detail}")
    print("RESULT:", "PASS" if not bad else f"FAIL ({len(bad)})")
    raise SystemExit(0 if not bad else 1)


if __name__ == "__main__":
    main()
