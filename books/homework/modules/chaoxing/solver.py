"""超星学习通（实验室项目）的题型提示、JSON 解析与答案格式校验（纯逻辑）。"""
from __future__ import annotations

import json
import re
import unicodedata
from typing import Any


class AnswerFormatError(ValueError):
    pass


_KIND_LABELS = {
    "single": "单选题",
    "multiple": "多选题",
    "judgement": "判断题",
    "fill": "填空题",
    "text": "简答/论述题",
}


def _norm(text: Any) -> str:
    value = unicodedata.normalize("NFKC", str(text or ""))
    return " ".join(value.lower().split()).strip()


def option_letters(q: dict[str, Any]) -> list[str]:
    return [chr(65 + i) for i in range(len(q.get("options") or []))]


def _format_hint(q: dict[str, Any]) -> str:
    kind = str(q.get("kind") or "")
    if kind in ("single", "judgement"):
        return "content 只能是正确选项的一个大写字母（例如 \"B\"）。"
    if kind == "multiple":
        return "content 是正确选项的大写字母连写，例如 \"ACD\"；必须包含全部正确选项，不要写解释。"
    if kind in ("fill", "text"):
        n = max(1, len(q.get("fields") or []))
        if n > 1:
            return f"共有 {n} 个空/输入框；content 是按顺序排列的各空答案字符串数组，每项必须非空。"
        return "content 是可直接填写的完整答案文本；只写最终答案，不要写分析过程。"
    return "请作答。"


def build_messages(q: dict[str, Any]) -> list[dict[str, str]]:
    kind = str(q.get("kind") or "")
    view = {
        "id": str(q.get("id") or ""),
        "kind": kind,
        "kind_label": _KIND_LABELS.get(kind, kind),
        "title": str(q.get("title") or ""),
        "format": _format_hint(q),
    }
    if kind in ("single", "multiple", "judgement"):
        letters = option_letters(q)
        view["options"] = [
            {"letter": letters[i] if i < len(letters) else str(i + 1), "text": str(opt.get("text") or "")}
            for i, opt in enumerate(q.get("options") or [])
        ]
    else:
        view["blank_count"] = max(1, len(q.get("fields") or []))
    system = (
        "你是学习通课程答题助手。请独立阅读题目并给出最佳答案。"
        "只返回一个 JSON 对象，不要输出 Markdown 代码围栏或额外说明。"
        "格式必须是：{\"answers\":[{\"id\":\"题目id\",\"content\":\"答案\"}]}。"
        "单选题/判断题 content 用一个选项字母；多选题用字母连写；"
        "多空题 content 是按顺序排列的答案字符串数组；单空或简答题 content 是字符串。"
        "不要编造引用，不要请求或输出个人隐私。"
    )
    user = "请作答以下题目：\n" + json.dumps(view, ensure_ascii=False, indent=2)
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def parse_response(raw: str, q: dict[str, Any]) -> Any:
    text = str(raw or "").strip()
    if not text:
        raise AnswerFormatError("模型返回为空")
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    obj = None
    try:
        obj = json.loads(text)
    except Exception:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                obj = json.loads(text[start:end + 1])
            except Exception:
                obj = None
    if not isinstance(obj, dict):
        raise AnswerFormatError("模型没有返回合法 JSON 对象")
    item = None
    answers = obj.get("answers")
    if isinstance(answers, list):
        dicts = [a for a in answers if isinstance(a, dict)]
        wanted = str(q.get("id") or "")
        matching = [a for a in dicts if str(a.get("id", "")).strip() == wanted]
        if matching:
            item = matching[0]
        elif len(dicts) == 1 and not str(dicts[0].get("id", "")).strip():
            item = dicts[0]
    elif "content" in obj:
        item = obj
    if item is None or "content" not in item:
        raise AnswerFormatError("JSON 中缺少对应题号的 answers/content")
    return item.get("content")


def _single_choice(q: dict[str, Any], content: Any) -> list[str]:
    letters = option_letters(q)
    options = q.get("options") or []
    if not letters:
        raise AnswerFormatError("题目没有可选项")
    if isinstance(content, list):
        content = "".join(str(x) for x in content)
    raw = unicodedata.normalize("NFKC", str(content or "")).strip()
    upper = re.sub(r"\s+", "", raw).upper()
    if len(upper) == 1 and upper in letters:
        return [upper]
    m = re.match(r"^([A-Z])(?:[\.、．:：)）]|\s|$)", upper)
    if m and m.group(1) in letters:
        return [m.group(1)]
    norm_raw = _norm(raw)
    if not norm_raw:
        raise AnswerFormatError("答案为空")
    option_norms = [_norm(opt.get("text")) for opt in options]
    for i, text in enumerate(option_norms):
        if text and (text == norm_raw or (len(norm_raw) >= 2 and norm_raw in text)):
            return [letters[i]]
    # 常见中文/英文正误表达按选项文字映射。
    yes = ("正确", "对", "true", "t", "yes", "y", "√", "是")
    no = ("错误", "错", "false", "f", "no", "n", "×", "x", "否")
    group = None
    if norm_raw in yes:
        group = yes
    elif norm_raw in no:
        group = no
    if group is not None:
        for i, text in enumerate(option_norms):
            if text in group:
                return [letters[i]]
    raise AnswerFormatError(f"无法把答案 {raw[:80]!r} 对应到选项")


def _multiple_choice(q: dict[str, Any], content: Any) -> list[str]:
    letters = option_letters(q)
    if not letters:
        raise AnswerFormatError("题目没有可选项")
    if isinstance(content, list):
        raw = ",".join(str(x) for x in content)
    else:
        raw = str(content or "")
    norm = unicodedata.normalize("NFKC", raw).strip()
    if not norm:
        raise AnswerFormatError("答案为空")
    upper = norm.upper()
    compact = re.sub(r"[\s,，、;；/|]+", "", upper)
    if compact and all(ch in letters for ch in compact):
        return sorted(set(compact))
    found = re.findall(r"(?<![A-Z])([A-Z])(?=[\s,，、;；/|\.、．:：)）]|$)", upper)
    if found and all(ch in letters for ch in found):
        return sorted(set(found))
    norm_raw = _norm(norm)
    hits = []
    for i, opt in enumerate(q.get("options") or []):
        text = _norm(opt.get("text"))
        if text and text in norm_raw:
            hits.append(letters[i])
    if hits:
        return sorted(set(hits))
    raise AnswerFormatError(f"无法从多选题答案 {raw[:80]!r} 解析选项")


def validate_answer(q: dict[str, Any], content: Any) -> dict[str, Any]:
    kind = str(q.get("kind") or "")
    if kind in ("single", "judgement"):
        letters = _single_choice(q, content)
        return {"id": str(q.get("id")), "kind": kind, "choice_letters": letters}
    if kind == "multiple":
        letters = _multiple_choice(q, content)
        return {"id": str(q.get("id")), "kind": kind, "choice_letters": letters}
    if kind in ("fill", "text"):
        fields = q.get("fields") or []
        n = len(fields)
        if n < 1:
            raise AnswerFormatError("题目没有可填写的输入框")
        if isinstance(content, list):
            parts = [str(x).strip() for x in content]
        else:
            raw = str(content or "").strip()
            if n == 1:
                parts = [raw]
            else:
                parts = [p.strip() for p in raw.split("|||")]
        if len(parts) != n:
            raise AnswerFormatError(f"答案项数 {len(parts)} 与输入框数量 {n} 不一致")
        if any(not part for part in parts):
            raise AnswerFormatError("存在空的填空/简答答案")
        return {"id": str(q.get("id")), "kind": kind, "field_values": parts}
    raise AnswerFormatError(f"不支持的题型：{kind or '未知'}")


def solve_with_model(app, ctx: dict[str, Any], q: dict[str, Any], max_retries: int = 2, on_status=None) -> tuple[dict[str, Any] | None, str]:
    """调用现有可取消模型通道；只重试格式/校验失败，最多 max_retries 次。"""
    retries = max(0, min(5, int(max_retries or 0)))
    messages = build_messages(q)
    errors: list[str] = []
    for attempt in range(retries + 1):
        if on_status:
            try:
                on_status(attempt)
            except Exception:
                pass
        raw = app._ask_cancellable(
            str(ctx.get("base") or ""),
            str(ctx.get("key") or ""),
            str(ctx.get("model") or ""),
            messages,
            ctx,
            timeout=120.0,
            temperature=0.2 if attempt == 0 else 0.0,
            retry_truncated=True,
        )
        try:
            content = parse_response(raw, q)
            answer = validate_answer(q, content)
            return answer, ""
        except Exception as exc:
            errors.append(str(exc)[:160])
            messages = build_messages(q) + [
                {"role": "assistant", "content": str(raw or "")[:3500]},
                {"role": "user", "content": f"上一次输出不符合要求：{errors[-1]}。请只返回规定格式的 JSON，不要解释。"},
            ]
    return None, (errors[-1] if errors else "模型没有给出可用答案")
