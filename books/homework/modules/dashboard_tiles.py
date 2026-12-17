"""境界看板的数据聚合：只读本机账本、待人工账本和自动答题诊断。

这里不 import app，也不碰自动答题逻辑；由 app 传入自己（只取只读属性）。
"""
from __future__ import annotations

import hashlib
import json
import os

from modules import license as _license
from modules import settings, skip_ledger, usage


def _fmt_tokens(n: int) -> str:
    n = int(n or 0)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


def last_run() -> dict | None:
    """读 automation.jsonl 尾部最近的 run_end。"""
    path = os.path.join(settings.config_dir(), "diagnostics", "automation.jsonl")
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 256 * 1024))
            chunk = fh.read().decode("utf-8", "replace")
    except OSError:
        return None
    for line in reversed(chunk.splitlines()):
        line = line.strip()
        if not line or "run_end" not in line:
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        if isinstance(row, dict) and row.get("event") == "run_end":
            return row
    return None


def _month_cost(summary: dict) -> float:
    try:
        return sum(float(row[1]) for row in (summary.get("by_day") or []))
    except Exception:
        return 0.0


def collect(app) -> list[dict]:
    """返回 6 块磁贴的数据；任何一块取不到都用安全的默认值。"""
    try:
        summary = usage.summary()
    except Exception:
        summary = {}
    today = summary.get("today") or {}
    calls = int(today.get("calls") or 0)
    tokens = int(today.get("tokens") or 0)
    cost = float(today.get("cost") or 0.0)
    month = _month_cost(summary)

    try:
        all_pending = skip_ledger.load()
    except Exception:
        all_pending = []
    all_pending = [x for x in all_pending if isinstance(x, dict)]
    pending = all_pending[-3:][::-1]

    run = last_run()
    try:
        port = int(getattr(app, "web_port_var").get() or 9222)
    except Exception:
        port = 9222
    barrier = bool(getattr(app, "_barrier_last", False))
    phase = str(getattr(app, "_banner_phase", "afternoon") or "afternoon")
    gallery_char = {"day": "reimu", "afternoon": "marisa", "night": "yukari"}.get(phase, "marisa")

    if run:
        ok = int(run.get("ok") or 0)
        fail = int(run.get("fail") or 0)
        blocked = len(run.get("blocked") or [])
        denom = ok + fail + blocked
        rate = f"{ok / denom:.0%}" if denom else "—"
        seconds = int(run.get("duration_ms") or 0) // 1000
        battle_value = rate
        battle_sub = "最近一轮退治"
        battle_back = [
            f"对 {ok} · 错 {fail} · 待人工 {blocked}",
            f"用时 {seconds}s · " + ("正常收工" if run.get("all_done") else
                                   ("手动停止" if run.get("user_stop") else "未完成")),
        ]
    else:
        battle_value = "—"
        battle_sub = "还没有退治记录"
        battle_back = ["完成一轮全自动后，这里会显示战绩。"]

    pending_items = []
    for item in pending:
        qno = int(item.get("qno") or 0)
        reason = str(item.get("reason") or "自动流程未能完成")
        pending_items.append(f"Q{qno} · {reason}")
    pending_back = pending_items or ["暂无残党，境界安稳。"]

    # 近十四日香火钱
    series: list[dict] = []
    for row in (summary.get("by_day") or [])[-14:]:
        try:
            day = str(row[0])
            value = round(float(row[1] or 0), 4)
            tokens = int(row[2] or 0)
        except Exception:
            continue
        label = day[5:].replace("-", "/") if len(day) >= 10 else day
        series.append({"label": label, "value": value, "tokens": tokens})
    total = sum(p["value"] for p in series)
    peak = max(series, key=lambda p: p["value"]) if series else {"label": "", "value": 0.0}
    avg = (total / len(series)) if series else 0.0

    # 灵符（授权）状态；只读，不显示激活码
    try:
        access, _msg, days = _license.check_access(update=False)
    except Exception:
        access, days = "tampered", 0
    try:
        tail = str(_license.machine_code())[-4:]
    except Exception:
        tail = "????"
    if access == "licensed":
        license_value, license_sub = "已激活", "结界稳固"
    elif access == "trial":
        license_value, license_sub = f"试用 {max(0, int(days))} 天", "结界将闭"
    else:
        license_value, license_sub = "未激活", "去神社登记"

    # 赛钱箱存银（最近一次静默查询；没查过就显示未清点，不编假数）
    bal = dict(getattr(app, "_balance_last", {}) or {})
    bal_amount = bal.get("amount")
    bal_cur = str(bal.get("currency") or "").upper()
    if bal_amount is not None:
        sym = "¥" if bal_cur in ("CNY", "RMB") else ("$" if bal_cur == "USD" else "")
        try:
            balance_value = f"{sym}{float(bal_amount):.2f}"
        except Exception:
            balance_value = str(bal_amount)
        balance_sub = str(bal.get("kind") or "当前接口")
        balance_lines = [
            str(bal.get("text") or "赛钱箱已清点。"),
            f"接口：{bal.get('endpoint') or bal.get('base') or '当前接口'}",
            "实际余额以平台账单为准。",
        ]
    else:
        balance_value = "未清点"
        balance_sub = "去香火钱账本清点"
        balance_lines = [
            "灵梦：赛钱箱还没清点。",
            "到香火钱账本点「清点赛钱箱」。",
            "只查询当前接口，不上传密钥。",
        ]

    tiles = [
        {
            "id": "draws", "kind": "stat", "tone": "reimu", "char": "reimu",
            "title": "今日抽符", "value": str(calls), "unit": "张",
            "sub": f"灵力 {_fmt_tokens(tokens)}", "span": [1, 1],
            "back_title": "夢想封印",
            "back_lines": [f"今日已收 {calls} 张符", f"灵力 {_fmt_tokens(tokens)} · 香火钱 ¥{cost:.2f}"],
        },
        {
            "id": "cost", "kind": "stat", "tone": "marisa", "char": "marisa",
            "title": "香火钱", "value": f"¥{cost:.2f}", "unit": "",
            "sub": "今日香火钱", "span": [1, 1],
            "back_title": "恋符",
            "back_lines": [f"本月合计 ¥{month:.2f}", "账本只记在本机，不上传。"],
        },
        {
            "id": "balance", "kind": "stat", "tone": "sakuya", "char": "sakuya",
            "title": "赛钱箱存银", "value": balance_value, "unit": "",
            "sub": balance_sub, "span": [2, 1],
            "back_title": "赛钱箱",
            "back_lines": balance_lines,
        },
        {
            "id": "barrier", "kind": "stat", "tone": "sakuya", "char": "sakuya",
            "title": "结界", "value": "张开" if barrier else "未张开", "unit": "",
            "sub": f"端口 {port}", "span": [1, 1],
            "back_title": "時符",
            "back_lines": [
                f"调试端口 {port} · " + ("在线" if barrier else "离线"),
                "点「张开结界」启动专用答题浏览器。",
            ],
        },
        {
            "id": "battle", "kind": "stat", "tone": "patchouli", "char": "patchouli",
            "title": "退治战绩", "value": battle_value, "unit": "",
            "sub": battle_sub, "span": [1, 1],
            "back_title": "退治",
            "back_lines": battle_back,
        },
        {
            "id": "gallery", "kind": "gallery", "tone": "reimu", "char": gallery_char,
            "title": "绘卷", "value": "", "unit": "", "sub": "", "span": [2, 2],
            "chars": [("灵梦", "reimu"), ("魔理沙", "marisa")],
            "back_title": "境界绘卷",
            "back_lines": [
                "灵梦：今日的香火钱，我记下了。",
                "魔理沙：残党太多的话，就再来一发。",
            ],
        },
        {
            "id": "pending", "kind": "list", "tone": "remilia", "char": "remilia",
            "title": "残党", "value": str(len(all_pending)), "unit": "题",
            "sub": "待退治的残党", "span": [2, 1],
            "items": pending_items,
            "back_title": "残党退治",
            "back_lines": pending_back,
        },
        {
            "id": "chart", "kind": "chart", "tone": "marisa", "char": "marisa",
            "title": "香火钱 · 十四日", "value": f"¥{total:.2f}", "unit": "",
            "sub": "近十四日合计", "span": [2, 1],
            "series": series,
            "back_title": "香火钱",
            "back_lines": [
                f"合计 ¥{total:.2f}",
                f"峰值 ¥{peak['value']:.2f} · {peak['label']}",
                f"日均 ¥{avg:.2f}",
            ],
        },
        {
            "id": "license", "kind": "stat", "tone": "yukari", "char": "yukari",
            "title": "灵符", "value": license_value, "unit": "",
            "sub": license_sub, "span": [2, 1], "access": access,
            "back_title": "灵符",
            "back_lines": [
                f"本机灵符 …{tail}",
                f"版本 {settings.APP_VERSION}",
                "一机一码 · 换机需重新登记。",
            ],
        },
    ]
    return tiles


def signature(tiles: list[dict]) -> str:
    try:
        raw = json.dumps(tiles, ensure_ascii=False, sort_keys=True)
    except Exception:
        raw = repr(tiles)
    return hashlib.md5(raw.encode("utf-8", "replace")).hexdigest()
