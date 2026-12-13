"""试用标记：删掉 trial 记录后，重装/清理不能重新领试用；明文 seed 也不能。"""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from sch_testenv import enable  # noqa: E402

CFG = enable(prefix="sch_trial_marker_")
from modules import license as lic, settings  # noqa: E402


def main() -> None:
    assert lic.trial_status() [0] == "fresh"
    lic.start_trial()
    assert os.path.isfile(os.path.join(CFG, "trial_used")), "trial_used marker missing"

    # 模拟卸载器清掉 trial.json / trial_seed：标记必须留下。
    for name in ("trial.json", "trial_seed"):
        try:
            os.remove(os.path.join(CFG, name))
        except FileNotFoundError:
            pass
    assert lic._trial_used_present() is True
    state, _days, msg = lic.trial_status()
    assert state == "expired", (state, msg)

    # 只有把标记也删掉，才会回到 fresh；这是离线方案无法阻止的极限。
    for name in ("trial_used",):
        try:
            os.remove(os.path.join(CFG, name))
        except FileNotFoundError:
            pass
    assert lic._trial_used_present() is False
    assert lic.trial_status()[0] == "fresh"

    # 明文 seed 不能拿来重开试用：DPAPI 可用时，raw: 一律不认。
    if lic._dpapi_available():
        seed_hex = "11" * 32
        now = int(time.time())
        with open(os.path.join(CFG, "trial_seed"), "w", encoding="ascii") as f:
            f.write("raw:" + seed_hex)
        forged = {"first": now, "last": now, "runs": 1,
                  "sig": lic._trial_sig_with(bytes.fromhex(seed_hex), now, now, 1)}
        with open(os.path.join(CFG, "trial.json"), "w", encoding="utf-8") as f:
            json.dump(forged, f)
        state3, _d3, msg3 = lic.trial_status()
        assert state3 != "trial", (state3, msg3)
        print("raw seed rejected ->", state3)

    print("RESULT: PASS")


if __name__ == "__main__":
    main()
