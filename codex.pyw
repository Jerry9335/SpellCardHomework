"""符卡 Codex 入口。"""
from __future__ import annotations

import sys

from codex.app import CodexApp
from codex.single_instance import begin, request_restore
from codex.version import APP_AUMID
from codex.win32 import make_dpi_aware_safe, set_app_user_model_id


def main() -> int:
    make_dpi_aware_safe()
    set_app_user_model_id(APP_AUMID)
    if not begin():
        request_restore()
        return 0
    app = CodexApp()
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
