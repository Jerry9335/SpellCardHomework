"""授权机器指纹回归：稳定指纹、多网卡兼容、DPAPI 迁移。"""
from __future__ import annotations

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from modules import license as lic  # noqa: E402

results = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))


def main() -> None:
    old_machine_raw = lic._machine_raw
    old_adapter = lic._adapter_macs
    old_path = lic.license_path
    old_check = lic.ed25519.checkvalid
    tmp = tempfile.mkdtemp(prefix="sch_license_test_")
    path = os.path.join(tmp, "license.json")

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

        # 用假签名走一遍“旧明文授权 -> DPAPI 迁移 -> 旧网卡消失仍有效”。
        lic.ed25519.checkvalid = lambda *a, **k: True
        lic.license_path = lambda: path
        legacy = lic._raw_machine_code("guid|vol|" + str(int("005056C00008", 16)))
        code = legacy + "-00000000-TT"
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"code": code, "machine": legacy}, f)
        ok1, msg1 = lic.status()
        raw = json.load(open(path, encoding="utf-8"))
        rec = lic._read_license_record()
        check("old license migrates", ok1, msg1)
        check("license file encrypted", raw.get("v") == 2 and "payload" in raw and "code" not in raw, str(raw.keys()))
        check("legacy stored", rec.get("legacy") == legacy, str(rec.get("legacy")))

        lic._adapter_macs = lambda: []
        lic._reset_machine_cache()
        ok2, msg2 = lic.status()
        check("encrypted legacy survives no MAC", ok2, msg2)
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
