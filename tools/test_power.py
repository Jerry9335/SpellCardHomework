"""Windows 省电状态读取回归。"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from modules import power  # noqa: E402

checks = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, ok, detail))


def main() -> None:
    original = power.read_power_status
    try:
        power.read_power_status = lambda: (1, 1)
        check("AC + 省电 → 开", power.windows_saver_on() is True)
        power.read_power_status = lambda: (0, 1)
        check("电池 + 省电 → 开", power.windows_saver_on() is True)
        power.read_power_status = lambda: (1, 0)
        check("未开省电 → 关", power.windows_saver_on() is False)
        power.read_power_status = lambda: None
        check("读不到 → 按关", power.windows_saver_on() is False)
        power.read_power_status = lambda: (_ for _ in ()).throw(OSError("boom"))
        check("异常 → 按关", power.windows_saver_on() is False)
    finally:
        power.read_power_status = original

    # 真机调用不能抛异常（返回值只要求是 bool）
    try:
        value = power.windows_saver_on()
        check("真机读取不崩", isinstance(value, bool), repr(value))
    except Exception as exc:  # pragma: no cover
        check("真机读取不崩", False, repr(exc))

    bad = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("OK  " if ok else "BAD ") + f"{name:18s} {detail}")
    print("RESULT:", "PASS" if not bad else f"FAIL ({len(bad)})")
    raise SystemExit(0 if not bad else 1)


if __name__ == "__main__":
    main()
