"""Windows 省电（电池节能）状态。

`GetSystemPowerStatus` 的 `SystemStatusFlag` 第 0 位就是「省电模式」：
Win10/11 里用户手动打开、或系统自动开启，都会把它置位。台式机没有电池时
通常是 0。读不到就按「没开」处理，绝不因此影响雪见本身。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt


class _POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", wt.BYTE),
        ("BatteryFlag", wt.BYTE),
        ("BatteryLifePercent", wt.BYTE),
        ("SystemStatusFlag", wt.BYTE),
        ("BatteryLifeTime", wt.DWORD),
        ("BatteryFullLifeTime", wt.DWORD),
    ]


def read_power_status() -> tuple[int, int] | None:
    """返回 (ACLineStatus, SystemStatusFlag)；读不到返回 None。"""
    try:
        status = _POWER_STATUS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
            return None
        return int(status.ACLineStatus), int(status.SystemStatusFlag)
    except Exception:
        return None


def windows_saver_on() -> bool:
    """Windows 的省电模式是否开启；任何读取失败都按「没开」处理。"""
    try:
        data = read_power_status()
    except Exception:
        return False
    if not data:
        return False
    return bool(data[1] & 1)
