"""升级不能动授权：安装器任务/静默更新参数的静态回归。"""
from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from modules import update_install  # noqa: E402

results = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))


iss = open(os.path.join(ROOT, "installer", "SpellCardHomework.iss"),
           encoding="utf-8-sig").read()
check("installer UsePreviousTasks=no", "UsePreviousTasks=no" in iss, "")
check("installer runasoriginaluser", "runasoriginaluser" in iss, "")
check("resetlicense stays unchecked",
      bool(re.search(r'Name:\s*"resetlicense"[^\n]*Flags:\s*unchecked', iss)), "")
check("silent update clears tasks", '/TASKS=""' in update_install._PS, "")
check("silent update not passing resetlicense", "resetlicense" not in update_install._PS, "")
check("silent update still elevates installer", "-Verb RunAs" in update_install._PS, "")
check("helper file exists", os.path.exists(update_install.__file__), "")

bad = [r for r in results if not r[1]]
for name, ok, detail in results:
    print(("OK  " if ok else "BAD ") + f"{name:38s} {detail}")
print("RESULT:", "PASS" if not bad else f"FAIL ({len(bad)})")
sys.exit(0 if not bad else 1)
