r"""根据安装包生成符卡 Codex 更新清单。

示例：
    python tools/make_update_manifest.py installer\Output\SpellCardCodex-Setup-2.0.1.exe ^
        --url https://example.com/SpellCardCodex-Setup-2.0.1.exe ^
        --notes-file release-notes.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from codex import updater
from codex.version import APP_VERSION


def main() -> int:
    parser = argparse.ArgumentParser(description="生成符卡 Codex 更新清单")
    parser.add_argument("installer", help="安装包路径")
    parser.add_argument("--url", default="", help="安装包的公开下载地址")
    parser.add_argument("--version", default=APP_VERSION, help="版本号")
    parser.add_argument("--notes", default="", help="更新说明")
    parser.add_argument("--notes-file", default="", help="从文件读取更新说明")
    parser.add_argument("--date", default="", help="发布日期 YYYY-MM-DD")
    parser.add_argument("--min-codex", default="2.0")
    parser.add_argument("--min-bridge", type=int, default=1)
    parser.add_argument("--out", default="", help="输出 JSON 路径")
    args = parser.parse_args()

    notes = args.notes
    if args.notes_file:
        notes = Path(args.notes_file).read_text(encoding="utf-8")
    manifest = updater.build_manifest(
        args.installer,
        version=args.version,
        installer_url=args.url,
        notes=notes,
        date=args.date,
        min_codex=args.min_codex,
        min_bridge=args.min_bridge,
    )
    out = Path(args.out) if args.out else Path(args.installer).with_name("codex-update.json")
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
