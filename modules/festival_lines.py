"""节日话术总表：把分文件的数据合并成 {festival: {phase: {slot: [...]}}}。"""
from __future__ import annotations

from modules import (festival_lines_late, festival_lines_mid,
                     festival_lines_single, festival_lines_spring)

LINES: dict = {}
for _mod in (festival_lines_spring, festival_lines_mid,
             festival_lines_late, festival_lines_single):
    for _key, _phases in _mod.LINES.items():
        LINES.setdefault(_key, {}).update(_phases)
