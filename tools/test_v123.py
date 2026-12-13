"""1.2.3 回归：默认值、赛钱箱解析、既行不返、Markdown、√ 勾选。"""
from __future__ import annotations

import os
import sys
import tempfile
import tkinter as tk
from types import SimpleNamespace

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["SHINICHI_CONFIG_DIR"] = tempfile.mkdtemp(prefix="sch_v123_")
sys.path.insert(0, ROOT)

from modules import balance, settings, toggle  # noqa: E402
from modules import markdown_view  # noqa: E402

fails: list[str] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    if not ok:
        fails.append(label)
    print(f"  {'OK ' if ok else 'BAD'} {label}{('  ' + detail) if detail else ''}")


def main() -> int:
    print("=== 默认值 ===")
    check(settings.APP_VERSION == "1.2.3", "版本 1.2.3", settings.APP_VERSION)
    check(settings.DEFAULTS["clipboard_on"] is False, "剪贴板默认关闭")
    check(settings.DEFAULTS["clipboard_default_v122_applied"] is False, "迁移标记存在")
    check(settings.DEFAULTS["update_interval_hours"] == 1, "更新默认 1 小时")
    check(settings.DEFAULTS["web_return_policy"] == "respect_manual_nav",
          "既行不返默认")
    check(settings.DEFAULTS["panel_transparency"] == 20, "通透度默认 20")

    print("=== 赛钱箱解析 ===")
    sf = balance._parse("siliconflow", {
        "code": 20000, "data": {"balance": "8.50", "chargeBalance": "6.00"}})
    check(bool(sf) and sf["kind"] == "siliconflow" and sf["amount"] == 8.5,
          "SiliconFlow 余额", repr(sf))
    ds = balance._parse("deepseek", {
        "is_available": True, "balance_infos": [{"currency": "CNY", "total_balance": "8.88"}]})
    check(bool(ds) and ds["amount"] == 8.88, "DeepSeek 余额", repr(ds))
    orr = balance._parse("openrouter", {"data": {"total_credits": 10, "total_usage": 3}})
    check(bool(orr) and orr["amount"] == 7.0, "OpenRouter 余额", repr(orr))

    print("=== 既行不返 ===")
    import app as appmod  # noqa: E402
    fake = SimpleNamespace(web_return_policy="respect_manual_nav")
    sentinel = object()
    check(appmod.App._web_jump_first_unfinished(fake, sentinel, {}) is False,
          "默认不追回")

    print("=== 1.2.3 更新说明 ===")
    from modules import update as update_mod, whats_new  # noqa: E402
    check(len(whats_new.STEPS) == 4, "当前版本拆成 4 页", str(len(whats_new.STEPS)))
    check(all("1.2.3" in str(s.get("title", "")) for s in whats_new.STEPS),
          "四页都属于当前版本")
    check(any("感谢同行" in str(s.get("title", "")) for s in whats_new.STEPS),
          "更新说明包含感谢同行")
    check(any("金线" in str(s.get("title", "")) for s in whats_new.STEPS),
          "更新说明包含动态启动画面")
    check(update_mod.check.__defaults__[1] == 10.0, "更新默认超时 10 秒",
          str(update_mod.check.__defaults__))
    av = os.path.join(ROOT, "assets", "char", "fan", "avatar_aya.png")
    im = Image.open(av).convert("RGBA")
    check(im.getpixel((0, 0))[3] == 0 and im.getpixel((im.width - 1, im.height - 1))[3] == 0,
          "文文头像四角透明")
    check(im.getpixel((im.width // 2, im.height // 2))[3] == 255,
          "文文头像中心不透明")

    print("=== Markdown / √ ===")
    root = tk.Tk()
    root.withdraw()
    text = tk.Text(root)
    markdown_view.render_markdown(
        text, "# 号外测试\n\n- **粗体**\n- [官网](https://example.com/)\n\n```\nF8\n```",
        colors={"input": "#211a2b", "panel2": "#211a2b", "text": "#fffaf6",
                "gold": "#e8c46a", "muted": "#a89fc7", "border": "#3a2d47"},
        fonts={"body": ("Microsoft YaHei UI", 10),
               "small": ("Microsoft YaHei UI", 9),
               "bold": ("Microsoft YaHei UI", 10, "bold"),
               "italic": ("Microsoft YaHei UI", 10, "italic"),
               "mono": ("Consolas", 10),
               "h1": ("KaiTi", 18), "h2": ("KaiTi", 15), "h3": ("KaiTi", 13)})
    content = text.get("1.0", "end")
    check("号外测试" in content and "粗体" in content, "Markdown 文本渲染")
    check(bool(text.tag_ranges("h1")), "标题标签")
    check(bool(text.tag_ranges("codeblock")), "代码块标签")
    var = tk.BooleanVar(value=False)
    cb = toggle.CheckToggle(root, "测试", var, bg="#15111d", fg="#fffaf6",
                            muted="#a89fc7", gold="#e8c46a", accent="#d7444f",
                            font_ui="Microsoft YaHei UI")
    cb.invoke()
    check(var.get() is True and cb._checked is True, "勾选切换为 √")
    root.destroy()

    print()
    if fails:
        print(f"RESULT: FAIL（{len(fails)} 项）")
        for item in fails:
            print("  -", item)
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
