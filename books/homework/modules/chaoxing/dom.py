"""超星学习通（实验室项目）DOM 读取与填写脚本。

只处理当前页面的章节测验 / 独立作业 / 考试预览题目：
- 单选、多选、判断、填空、简答（常见输入框）；
- 不点击保存/提交/交卷按钮，不自动翻页；
- 遇到 font-cxsecret 混淆字体时只报告，不猜乱码。

选择器参考了公开的 OCSJS（MIT）超星适配经验，脚本为独立实现。
"""
from __future__ import annotations

import json
from typing import Any


EXTRACT_JS_TEMPLATE = r"""
(() => {
  const doc = document;
  const secretMap = __CX_FONT_MAP__ || {};
  const out = {
    url: String(location.href || ''),
    title: String(document.title || ''),
    page: 'unknown',
    encrypted_font: false,
    questions: []
  };
  const norm = (s) => String(s == null ? '' : s).replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
  const mapText = (s) => {
    const text = String(s == null ? '' : s);
    if (!secretMap || !Object.keys(secretMap).length) return text;
    return Array.from(text).map((ch) => Object.prototype.hasOwnProperty.call(secretMap, ch) ? secretMap[ch] : ch).join('');
  };
  const readText = (el) => {
    if (!el) return '';
    const raw = String(el.innerText || el.textContent || '');
    return (el.classList && el.classList.contains('font-cxsecret')) || (el.closest && el.closest('.font-cxsecret'))
      ? mapText(raw) : raw;
  };
  const cls = (el) => (el && typeof el.className === 'string') ? el.className : '';
  const vis = (el) => {
    if (!el || !el.getBoundingClientRect) return false;
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    if (el.closest && el.closest('[hidden]')) return false;
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  const hasEncryptedFont = () => {
    if (doc.querySelector('.font-cxsecret, font-cxsecret, style#cxSecretStyle')) return true;
    return [...doc.querySelectorAll('style')].some((s) => {
      const css = s.textContent || '';
      return /font-cxsecret|cxSecretStyle/.test(css) && /@font-face|base64|data:font/i.test(css);
    });
  };
  out.encrypted_font = hasEncryptedFont();
  for (const sel of ['[data-sch-cx-q]', '[data-sch-cx-opt]', '[data-sch-cx-field]']) {
    doc.querySelectorAll(sel).forEach((el) => {
      el.removeAttribute('data-sch-cx-q');
      el.removeAttribute('data-sch-cx-opt');
      el.removeAttribute('data-sch-cx-field');
    });
  }
  let seq = 0;
  const newId = (prefix) => { seq += 1; return prefix + seq; };
  const kindFromCode = (code) => {
    if (code === 0) return 'single';
    if (code === 1) return 'multiple';
    if (code === 3) return 'judgement';
    if (code === 4 || code === 8) return 'fill';
    if ([2, 5, 6, 7, 9].includes(code)) return 'text';
    return 'unsupported';
  };
  const cleanOptionText = (text) => norm(text).replace(/^[A-ZＡ-Ｚ]\s*[\.。、．:：)）]\s*/, '');
  const isSelected = (el) => {
    if (!el) return false;
    let cur = el;
    for (let i = 0; cur && i < 2; i += 1, cur = cur.parentElement) {
      if (!cur.getAttribute) continue;
      if (cur.getAttribute('aria-checked') === 'true' || cur.getAttribute('aria-selected') === 'true') return true;
      if (/(^|[\s_-])(check_answer|check_answer_item|checked|selected|is-checked)([\s_-]|$)/i.test(cls(cur))) return true;
      if (cur.querySelector) {
        if (cur.querySelector('input[type="radio"]:checked, input[type="checkbox"]:checked')) return true;
        if (cur.querySelector('.check_answer, .check_answer_item, [class*="check_answer"]')) return true;
      }
    }
    return false;
  };
  const fieldValue = (el) => {
    if (!el) return '';
    if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') return String(el.value == null ? '' : el.value).trim();
    return String(el.innerText || el.textContent || '').trim();
  };
  const markFields = (els) => {
    const seen = new Set();
    const fields = [];
    for (const el of els) {
      if (!el || seen.has(el) || !vis(el)) continue;
      seen.add(el);
      const fid = newId('f');
      el.setAttribute('data-sch-cx-field', fid);
      const kind = el.tagName === 'TEXTAREA' ? 'textarea' : (el.tagName === 'INPUT' ? 'input' : 'editable');
      fields.push({ id: fid, kind, value: fieldValue(el) });
    }
    return fields;
  };
  const collectChoiceOptions = (els) => {
    const seen = new Set();
    const options = [];
    for (const el of els) {
      if (!el || seen.has(el) || !vis(el)) continue;
      const text = cleanOptionText(readText(el));
      if (!text) continue;
      seen.add(el);
      const oid = newId('o');
      el.setAttribute('data-sch-cx-opt', oid);
      options.push({ id: oid, text, selected: isSelected(el) });
    }
    return options;
  };
  const inferKind = (root) => {
    if (root.querySelector('input[type="checkbox"]')) return 'multiple';
    if (root.querySelector('input[type="radio"]')) {
      const t = norm(mapText(root.innerText || ''));
      return /(正确|错误|对|错|√|×|true|false)/i.test(t) ? 'judgement' : 'single';
    }
    const fields = [...root.querySelectorAll('textarea, .InpDIV, [contenteditable]:not([contenteditable="false"]), input[type="text"]')].filter(vis);
    if (fields.length > 1) return 'fill';
    if (fields.length === 1) return 'text';
    return 'unsupported';
  };
  const chapterRoots = [...doc.querySelectorAll('.TiMu')].filter(vis);
  if (chapterRoots.length) {
    out.page = 'chapter_quiz';
    for (const root of chapterRoots) {
      const rid = newId('q');
      root.setAttribute('data-sch-cx-q', rid);
      const typeInput = root.querySelector('input[id^="answertype"]')
        || root.querySelector('input[name^="answertype"]')
        || root.querySelector('input[name^="type"]');
      let code = parseInt((typeInput && typeInput.value) || '-1', 10);
      let kind = kindFromCode(code);
      if (kind === 'unsupported' && code < 0) kind = inferKind(root);
      const titleEl = root.querySelector('.Zy_TItle .clearfix') || root.querySelector('.Zy_TItle') || root.querySelector('.mark_name');
      const title = norm(titleEl ? readText(titleEl) : '');
      let options = [];
      let fields = [];
      if (kind === 'single' || kind === 'multiple' || kind === 'judgement') {
        const targets = [];
        for (const li of [...root.querySelectorAll('ul li')]) {
          if (!vis(li)) continue;
          const target = li.querySelector('.after') || li.querySelector('.num_option')
            || li.querySelector('label:not(.before)') || li.querySelector('label');
          if (target) targets.push(target);
        }
        options = collectChoiceOptions(targets);
        if (!options.length) kind = 'unsupported';
      } else if (kind === 'fill' || kind === 'text') {
        const els = [...root.querySelectorAll('textarea, input[type="text"], input:not([type]), .InpDIV, [contenteditable]:not([contenteditable="false"])')]
          .filter((el) => {
            if (el.tagName !== 'INPUT') return true;
            const name = String(el.getAttribute('name') || '');
            const id = String(el.getAttribute('id') || '');
            return !/^(?:answertype|type)\d*$/i.test(name) && !/^answertype/i.test(id);
          });
        fields = markFields(els);
        if (!fields.length) kind = 'unsupported';
      }
      out.questions.push({
        root_id: rid,
        index: out.questions.length + 1,
        id: String(out.questions.length + 1),
        kind,
        type_code: Number.isFinite(code) ? code : -1,
        title,
        options,
        fields
      });
    }
    return out;
  }

  const workRoots = [...doc.querySelectorAll('.questionLi')].filter(vis);
  if (!workRoots.length) return out;
  out.page = /\/exam/i.test(String(location.pathname || '')) ? 'exam' : 'work';
  for (const root of workRoots) {
    const rid = newId('q');
    root.setAttribute('data-sch-cx-q', rid);
    const typeInputs = [...root.querySelectorAll('input')].filter((i) => {
      const name = String(i.getAttribute('name') || '');
      const id = String(i.getAttribute('id') || '');
      return /^(?:answertype|type)\d*$/i.test(name) || /^answertype/i.test(id);
    });
    let code = -1;
    for (const i of typeInputs) {
      const v = parseInt(i.value || '-1', 10);
      if (Number.isFinite(v)) {
        code = v;
        if (kindFromCode(v) !== 'unsupported' && v !== 10) break;
      }
    }
    let kind = kindFromCode(code);
    if (kind === 'unsupported' && code < 0) kind = inferKind(root);
    let titleParts = [];
    for (const sel of ['.splitS-left .mark_name', '.line_wid_half.fl', '.line_wid_half.fr']) {
      root.querySelectorAll(sel).forEach((el) => {
        if (vis(el)) {
          const t = norm(readText(el));
          if (t) titleParts.push(t);
        }
      });
    }
    if (!titleParts.length) {
      for (const child of [...root.children]) {
        if (!vis(child)) continue;
        if (child.matches('.stem_answer, .mark_answer, .readComprehensionQues, .clozeTextQues')) continue;
        const t = norm(readText(child));
        if (t) titleParts.push(t);
      }
    }
    const title = norm(titleParts.join(' '));
    let options = [];
    let fields = [];
    if (kind === 'single' || kind === 'multiple' || kind === 'judgement') {
      const els = [...root.querySelectorAll('.answerBg .answer_p')];
      options = collectChoiceOptions(els);
      if (!options.length) {
        const fallback = [...root.querySelectorAll('.answerBg .answer_p, .answerBg label, .answerBg li')];
        options = collectChoiceOptions(fallback);
      }
      if (!options.length) kind = 'unsupported';
    } else if (kind === 'fill' || kind === 'text') {
      const els = [];
      for (const container of [...root.querySelectorAll('.textDIV, .eidtDiv')]) {
        if (!vis(container)) continue;
        if (container.matches('textarea, input, [contenteditable]:not([contenteditable="false"]), .InpDIV')) els.push(container);
        els.push(...container.querySelectorAll('textarea, input[type="text"], [contenteditable]:not([contenteditable="false"]), .InpDIV'));
      }
      if (!els.length) {
        els.push(...root.querySelectorAll('textarea, input[type="text"], [contenteditable]:not([contenteditable="false"]), .InpDIV'));
      }
      fields = markFields(els);
      if (!fields.length) kind = 'unsupported';
    }
    out.questions.push({
      root_id: rid,
      index: out.questions.length + 1,
      id: String(out.questions.length + 1),
      kind,
      type_code: Number.isFinite(code) ? code : -1,
      title,
      options,
      fields
    });
  }
  return out;
})()
"""


FILL_JS_TEMPLATE = r"""
(() => {
  const actions = __ACTIONS__;
  const out = [];
  const setNativeValue = (el, value) => {
    const tag = el.tagName;
    const proto = tag === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    try {
      const desc = Object.getOwnPropertyDescriptor(proto, 'value');
      if (desc && desc.set) desc.set.call(el, value);
      else el.value = value;
    } catch (e) {
      el.value = value;
    }
    try { el.dispatchEvent(new Event('input', { bubbles: true, cancelable: true })); } catch (e) {}
    try { el.dispatchEvent(new Event('change', { bubbles: true })); } catch (e) {}
    try { el.dispatchEvent(new Event('blur', { bubbles: true })); } catch (e) {}
  };
  for (const act of actions) {
    if (!act || !act.id) { out.push({ ok: false, error: 'bad_action' }); continue; }
    const attr = act.type === 'click' ? 'data-sch-cx-opt' : 'data-sch-cx-field';
    const el = document.querySelector('[' + attr + '="' + String(act.id) + '"]');
    if (!el) { out.push({ ok: false, id: act.id, error: 'missing' }); continue; }
    try {
      if (act.type === 'click') {
        if (el.scrollIntoView) el.scrollIntoView({ block: 'center', inline: 'nearest' });
        el.click();
        out.push({ ok: true, id: act.id, type: 'click' });
      } else if (act.type === 'fill') {
        const value = String(act.value == null ? '' : act.value);
        if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') {
          try { el.scrollIntoView({ block: 'center', inline: 'nearest' }); } catch (e) {}
          try { el.focus(); } catch (e) {}
          setNativeValue(el, value);
        } else {
          try { el.scrollIntoView({ block: 'center', inline: 'nearest' }); } catch (e) {}
          try { el.focus(); } catch (e) {}
          let inserted = false;
          try {
            const sel = window.getSelection();
            const range = document.createRange();
            range.selectNodeContents(el);
            sel.removeAllRanges();
            sel.addRange(range);
            inserted = document.execCommand('insertText', false, value);
          } catch (e) { inserted = false; }
          if (!inserted || String(el.innerText || el.textContent || '').trim() !== value.trim()) {
            el.textContent = value;
          }
          try { el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: value })); }
          catch (e) { try { el.dispatchEvent(new Event('input', { bubbles: true })); } catch (e2) {} }
          try { el.dispatchEvent(new Event('change', { bubbles: true })); } catch (e) {}
          try { el.dispatchEvent(new Event('blur', { bubbles: true })); } catch (e) {}
        }
        out.push({ ok: true, id: act.id, type: 'fill' });
      } else {
        out.push({ ok: false, id: act.id, error: 'unknown_type' });
      }
    } catch (e) {
      out.push({ ok: false, id: act.id, error: String(e && e.message || e) });
    }
  }
  return out;
})()
"""


def extract_script(font_map: dict[str, str] | None = None) -> str:
    return EXTRACT_JS_TEMPLATE.replace(
        "__CX_FONT_MAP__", json.dumps(font_map or {}, ensure_ascii=False)
    )


EXTRACT_JS = extract_script({})


def fill_script(actions: list[dict[str, Any]]) -> str:
    return FILL_JS_TEMPLATE.replace("__ACTIONS__", json.dumps(actions, ensure_ascii=False))


def extract_all(session, font_maps: dict[int, dict[str, str]] | None = None) -> list[dict[str, Any]]:
    """在每个默认 frame 上下文尝试提取；返回带 context_id 的结果列表。"""
    maps = font_maps or {}
    out = []
    for context_id, frame_id in session.default_contexts():
        try:
            value = session.eval_context(
                int(context_id), extract_script(maps.get(int(context_id))), timeout=15.0
            )
        except Exception as exc:
            out.append({"context_id": context_id, "frame_id": frame_id, "error": str(exc)})
            continue
        if isinstance(value, dict):
            out.append({"context_id": context_id, "frame_id": frame_id, "value": value})
    return out


def extract_context(session, context_id: int, font_map: dict[str, str] | None = None) -> dict[str, Any] | None:
    try:
        value = session.eval_context(int(context_id), extract_script(font_map), timeout=15.0)
    except Exception:
        return None
    return value if isinstance(value, dict) else None


def best_result(results: list[dict[str, Any]]) -> dict[str, Any] | None:
    candidates = [r for r in results if isinstance(r.get("value"), dict) and r["value"].get("questions")]
    if not candidates:
        return None
    return max(candidates, key=lambda r: len(r["value"].get("questions") or []))


def apply_actions(session, context_id: int, actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not actions:
        return []
    try:
        value = session.eval_context(int(context_id), fill_script(actions), timeout=20.0)
    except Exception as exc:
        return [{"ok": False, "error": str(exc)}]
    return value if isinstance(value, list) else []


def is_answered(q: dict[str, Any]) -> bool:
    """页面上已有选中项或已有非空文本，视为用户原作答；不覆盖。"""
    kind = str(q.get("kind") or "")
    if kind in ("single", "multiple", "judgement"):
        return any(bool(opt.get("selected")) for opt in q.get("options") or [])
    if kind in ("fill", "text"):
        return any(str(field.get("value") or "").strip() for field in q.get("fields") or [])
    return False


def option_letters(q: dict[str, Any]) -> list[str]:
    return [chr(65 + i) for i in range(len(q.get("options") or []))]


def selected_letters(q: dict[str, Any]) -> list[str]:
    letters = option_letters(q)
    return [
        letters[i]
        for i, opt in enumerate(q.get("options") or [])
        if i < len(letters) and opt.get("selected")
    ]


def build_actions(q: dict[str, Any], answer: dict[str, Any]) -> list[dict[str, Any]]:
    """把求解结果转换成有序的 DOM 动作（点击/输入）。"""
    kind = str(q.get("kind") or "")
    actions: list[dict[str, Any]] = []
    if kind in ("single", "multiple", "judgement"):
        desired = set(answer.get("choice_letters") or [])
        letters = option_letters(q)
        if kind in ("single", "judgement"):
            for i, opt in enumerate(q.get("options") or []):
                if i < len(letters) and letters[i] in desired:
                    if not bool(opt.get("selected")):
                        actions.append({"type": "click", "id": opt.get("id")})
                    break
        else:
            for i, opt in enumerate(q.get("options") or []):
                if i >= len(letters):
                    break
                letter = letters[i]
                want = letter in desired
                have = bool(opt.get("selected"))
                if want != have:
                    actions.append({"type": "click", "id": opt.get("id")})
    elif kind in ("fill", "text"):
        values = list(answer.get("field_values") or [])
        for field, value in zip(q.get("fields") or [], values):
            actions.append({"type": "fill", "id": field.get("id"), "value": str(value)})
    return actions


def verify_question(q: dict[str, Any], answer: dict[str, Any]) -> tuple[bool, str]:
    """回读抽取后的 DOM 状态，与目标答案逐项比对。"""
    kind = str(q.get("kind") or "")
    if kind in ("single", "multiple", "judgement"):
        got = set(selected_letters(q))
        want = set(answer.get("choice_letters") or [])
        if got == want:
            return True, ""
        return False, f"选项回读为 {','.join(sorted(got)) or '未选'}，期望 {','.join(sorted(want)) or '未选'}"
    if kind in ("fill", "text"):
        fields = q.get("fields") or []
        values = [str(v) for v in (answer.get("field_values") or [])]
        if len(fields) != len(values):
            return False, f"输入框数量 {len(fields)} 与答案项 {len(values)} 不一致"
        bad = []
        for i, (field, want) in enumerate(zip(fields, values)):
            got = " ".join(str(field.get("value") or "").split())
            exp = " ".join(str(want or "").split())
            if got != exp:
                bad.append(str(i + 1))
        if bad:
            return False, "第 " + "、".join(bad) + " 个输入框回读不一致"
        return True, ""
    return False, "不支持的题型"
