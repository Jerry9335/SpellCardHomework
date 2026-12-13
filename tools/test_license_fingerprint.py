"""授权回归：稳定指纹、网卡候选、DPAPI 迁移、legacy 不再被信任、限时码防回拨。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from modules import license as lic  # noqa: E402

results = []


class _Clock:
    """替换 lic.time，用来模拟"系统时间被往回调"。"""

    def __init__(self, now: int) -> None:
        self._now = int(now)

    def time(self) -> int:
        return self._now


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))


def main() -> None:
    old_machine_raw = lic._machine_raw
    old_adapter = lic._adapter_macs
    old_path = lic.license_path
    old_check = lic.ed25519.checkvalid
    tmp = tempfile.mkdtemp(prefix="sch_license_test_")
    path = os.path.join(tmp, "license.json")

    def write_record(data) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    try:
        # 固定 MachineGuid/卷序列；MAC 只应进入旧码候选，不应影响新机器码。
        lic._machine_raw = lambda: "guid|vol"
        lic._adapter_macs = lambda: ["005056C00008"]
        lic._reset_machine_cache()
        stable = lic.machine_code()
        expected_legacy = lic._raw_machine_code("guid|vol|" + str(int("005056C00008", 16)))
        cands = [dashed for _m16, dashed in lic._machine_candidates()]
        check("stable machine ignores adapter", stable == lic._raw_machine_code("guid|vol"), stable)
        check("legacy adapter is a candidate", expected_legacy in cands, expected_legacy)
        check("candidate count", len(cands) >= 2, str(cands))

        # 旧明文授权（v1）：靠"网卡候选"命中后仍要能迁移成 DPAPI 记录。
        lic.ed25519.checkvalid = lambda *a, **k: True
        lic.license_path = lambda: path
        legacy = lic._raw_machine_code("guid|vol|" + str(int("005056C00008", 16)))
        code = legacy + "-00000000-TT"
        write_record({"code": code, "machine": legacy})
        ok1, msg1 = lic.status()
        raw = json.load(open(path, encoding="utf-8"))
        rec = lic._read_license_record()
        check("old license migrates", ok1, msg1)
        check("license file encrypted",
              raw.get("v") == 2 and "payload" in raw and "code" not in raw, str(raw.keys()))
        check("legacy no longer written", "legacy" not in rec, str(rec.keys()))

        # 网卡消失后：旧实现会靠 legacy 继续放行；现在必须验不过（本次安全修复点）。
        lic._adapter_macs = lambda: []
        lic._reset_machine_cache()
        ok2, msg2 = lic.status()
        check("legacy not trusted when MAC gone", not ok2, msg2)

        # 攻击面回归：伪造一份明文 v2 记录（带 legacy）不能激活。
        write_record({"v": 2, "payload": json.dumps({"code": code, "legacy": legacy})})
        rec2 = lic._read_license_record()
        check("plaintext v2 rejected", rec2 == {}, str(rec2))
        ok3, msg3 = lic.status()
        check("forged legacy record rejected", not ok3, msg3)

        # 吊销名单：命中即拒（哪怕签名本身是有效的）。
        old_revoked = lic.REVOKED_CODES
        lic.REVOKED_CODES = frozenset({lic.code_digest(code)})
        try:
            ok6, msg6, _e6 = lic.verify_code(code, legacy)
        finally:
            lic.REVOKED_CODES = old_revoked
        check("revoked code rejected", not ok6, msg6)

        # 全角连字符 / 前后空白 / 零宽字符（聊天软件复制场景）仍能解析。
        sep = "\u2013"
        messy = "  \u200b" + code.replace("-", sep) + "\n"
        parsed = lic._parse_code(messy)[0]
        check("code tolerates fullwidth/space",
              bool(parsed) and parsed.get("m") == lic._machine16(legacy), str(bool(parsed)))

        # 限时许可：时间往回调，必须拒绝（否则 30 天的码能当永久码用）。
        lic._adapter_macs = lambda: ["005056C00008"]
        lic._reset_machine_cache()
        future = int(time.time()) + 10 * 86400
        timed = legacy + "-" + format(future, "08X") + "-TT"
        write_record({"code": timed, "machine": ""})
        ok4, msg4 = lic.status()
        old_time = lic.time
        lic.time = _Clock(int(time.time()) - 3 * 86400)
        try:
            ok5, msg5 = lic.status()
        finally:
            lic.time = old_time
        check("timed license works", ok4, msg4)
        check("clock rollback rejected", not ok5, msg5)
    finally:
        lic._machine_raw = old_machine_raw
        lic._adapter_macs = old_adapter
        lic.license_path = old_path
        lic.ed25519.checkvalid = old_check
        lic._reset_machine_cache()

    bad = [r for r in results if not r[1]]
    for name, ok, detail in results:
        print(("OK  " if ok else "BAD ") + f"{name:38s} {detail}")
    print("RESULT:", "PASS" if not bad else f"FAIL ({len(bad)})")
    raise SystemExit(0 if not bad else 1)


if __name__ == "__main__":
    main()
