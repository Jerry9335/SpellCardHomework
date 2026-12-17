"""符卡单词簿 / SpellCard Lexicon 入口。

不包含启动画面、不包含过渡动画。
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

if "--reminder-worker" in sys.argv[1:]:
    from lexicon.reminder_worker import run_worker  # noqa: E402

    raise SystemExit(run_worker(sys.argv[1:]))

from lexicon.ui.app import main  # noqa: E402


if __name__ == "__main__":
    main()
