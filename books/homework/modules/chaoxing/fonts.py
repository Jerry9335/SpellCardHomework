"""超星 font-cxsecret 字形置换的本地解密（实验室项目）。

算法思路参考 OCSJS（MIT，Copyright (c) 2022 enncy）的 font-decrypt：
把加密字体在 Canvas 上渲染成位图，与随包附带的 FRB2 特征表做两级最近邻匹配。
参考特征表 `assets/font_ref_cx.bin` 来自 https://cdn.ocsjs.com/resources/font/font_ref_cx.bin 。
这里只读取映射，不改写页面 DOM。
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path


_REF_CACHE: str | None = None


def _asset_file(name: str) -> Path | None:
    candidates: list[Path] = []
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        candidates.append(Path(getattr(sys, "_MEIPASS")) / "assets" / name)
    candidates.append(Path(__file__).resolve().parents[2] / "assets" / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _ref_b64() -> str:
    global _REF_CACHE
    if _REF_CACHE is None:
        path = _asset_file("font_ref_cx.bin")
        if path is None:
            raise RuntimeError("缺少超星字体参考表 assets/font_ref_cx.bin")
        _REF_CACHE = base64.b64encode(path.read_bytes()).decode("ascii")
    return _REF_CACHE


_DECRYPT_JS = r"""
(async () => {
  try {
    const doc = document;
    const styleEl = [...doc.querySelectorAll('style')].find((s) => {
      const css = s.textContent || '';
      return /font-cxsecret/i.test(css) && /base64,/i.test(css);
    });
    if (!styleEl) return { ok: false, error: 'no-font-style' };
    const b64Match = (styleEl.textContent || '').match(/base64,([\w\W]+?)['")]/);
    if (!b64Match) return { ok: false, error: 'no-font-data' };
    const fontRaw = atob(b64Match[1]);
    const fontBytes = new Uint8Array(fontRaw.length);
    for (let i = 0; i < fontRaw.length; i += 1) fontBytes[i] = fontRaw.charCodeAt(i);

    const els = [...doc.querySelectorAll('.font-cxsecret, font-cxsecret')];
    if (!els.length) return { ok: false, error: 'no-encrypted-elements' };
    const unique = [...new Set([...els.map((el) => el.textContent || '').join('')].filter((ch) => ch.trim() !== ''))];

    const refBin = atob(__REF_B64__);
    const refBytes = new Uint8Array(refBin.length);
    for (let i = 0; i < refBin.length; i += 1) refBytes[i] = refBin.charCodeAt(i);
    const dv = new DataView(refBytes.buffer);
    const magic = String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3));
    if (magic !== 'FRB2') return { ok: false, error: 'bad-ref-table' };
    const count = dv.getUint32(4, true);
    const threshold = dv.getUint32(8, true);
    const gc = dv.getUint32(12, true);
    const gf = dv.getUint32(16, true);
    const cps = new Uint32Array(count);
    let off = 20;
    for (let i = 0; i < count; i += 1, off += 4) cps[i] = dv.getUint32(off, true);
    const unpackBits = (packed, offset, n, dims) => {
      const bytesPerGlyph = dims / 8;
      const out = new Uint8Array(n * dims);
      for (let i = 0; i < n; i += 1) {
        const pBase = offset + i * bytesPerGlyph;
        const oBase = i * dims;
        for (let b = 0; b < bytesPerGlyph; b += 1) {
          const byte = packed[pBase + b];
          for (let k = 0; k < 8; k += 1) out[oBase + b * 8 + k] = (byte >> (7 - k)) & 1;
        }
      }
      return out;
    };
    const coarse = unpackBits(refBytes, off, count, gc * gc);
    off += (count * gc * gc) / 8;
    const fine = unpackBits(refBytes, off, count, gf * gf);
    const table = { count, cps, coarse, fine, gc, gf, threshold };

    const RENDER = 360, SQ = 480, BASELINE = 384, SHORTLIST = 40, INK_THRESHOLD = 40;
    const cv = doc.createElement('canvas');
    cv.width = SQ;
    cv.height = SQ;
    const ctx = cv.getContext('2d', { willReadFrequently: true });
    if (!ctx) return { ok: false, error: 'no-canvas-context' };
    const family = 'sch-cx-decrypt-' + Math.random().toString(36).slice(2);
    const face = new FontFace(family, fontBytes.buffer, {});
    await Promise.race([
      face.load(),
      new Promise((resolve, reject) => setTimeout(() => reject(new Error('font-load-timeout')), 15000))
    ]);
    doc.fonts.add(face);

    const coverageCv = doc.createElement('canvas');
    coverageCv.width = 200;
    coverageCv.height = 200;
    const coverageCtx = coverageCv.getContext('2d', { willReadFrequently: true });
    const covered = (ch) => {
      const render = (fallback) => {
        coverageCtx.clearRect(0, 0, 200, 200);
        coverageCtx.fillStyle = '#fff';
        coverageCtx.font = '120px "' + family + '", ' + fallback;
        coverageCtx.textBaseline = 'middle';
        coverageCtx.fillText(ch, 10, 100);
        return coverageCtx.getImageData(0, 0, 200, 200).data;
      };
      const a = render('serif');
      const b = render('sans-serif');
      let diff = 0;
      for (let i = 3; i < a.length; i += 4) diff += Math.abs(a[i] - b[i]);
      return diff < 1000;
    };
    const renderGlyph = (ch) => {
      ctx.clearRect(0, 0, SQ, SQ);
      ctx.fillStyle = '#fff';
      ctx.font = RENDER + 'px "' + family + '"';
      ctx.textBaseline = 'alphabetic';
      const advance = ctx.measureText(ch).width;
      ctx.fillText(ch, (SQ - advance) / 2, BASELINE);
      const px = ctx.getImageData(0, 0, SQ, SQ).data;
      let hasInk = false;
      for (let i = 3; i < px.length; i += 4) {
        if (px[i] > INK_THRESHOLD) { hasInk = true; break; }
      }
      if (!hasInk) return null;
      const W = SQ + 1;
      const ii = new Uint32Array(W * W);
      for (let y = 0; y < SQ; y += 1) {
        let rowSum = 0;
        const srcRow = y * SQ * 4;
        const dstRow = (y + 1) * W;
        const upRow = y * W;
        for (let x = 0; x < SQ; x += 1) {
          rowSum += px[srcRow + x * 4 + 3];
          ii[dstRow + x + 1] = ii[upRow + x + 1] + rowSum;
        }
      }
      const box = (n) => {
        const b = SQ / n;
        const area = b * b;
        const out = new Uint8Array(n * n);
        for (let gy = 0; gy < n; gy += 1) {
          for (let gx = 0; gx < n; gx += 1) {
            const y0 = gy * b;
            const x0 = gx * b;
            const sum = ii[(y0 + b) * W + x0 + b] - ii[y0 * W + x0 + b] - ii[(y0 + b) * W + x0] + ii[y0 * W + x0];
            out[gy * n + gx] = sum / area > table.threshold ? 1 : 0;
          }
        }
        return out;
      };
      return { coarse: box(table.gc), fine: box(table.gf) };
    };
    const bitDistance = (arr, idx, dims, q) => {
      let s = 0;
      const base = idx * dims;
      for (let i = 0; i < dims; i += 1) if (arr[base + i] !== q[i]) s += 1;
      return s;
    };
    const crackChar = (feat) => {
      const dists = new Float64Array(count);
      for (let i = 0; i < count; i += 1) dists[i] = bitDistance(coarse, i, gc * gc, feat.coarse);
      const sorted = Float64Array.from(dists);
      sorted.sort();
      const cut = sorted[Math.min(SHORTLIST, count) - 1];
      let bestI = -1, best = Infinity, second = Infinity;
      for (let i = 0; i < count; i += 1) {
        if (dists[i] > cut) continue;
        const d = bitDistance(fine, i, gf * gf, feat.fine);
        if (d < best) { second = best; best = d; bestI = i; }
        else if (d < second) second = d;
      }
      if (bestI < 0) return null;
      return {
        ch: String.fromCodePoint(cps[bestI]),
        margin: second > 0 ? 1 - best / second : 1
      };
    };
    const map = {};
    const low = [];
    let decoded = 0;
    for (let i = 0; i < unique.length; i += 1) {
      const ch = unique[i];
      if (!covered(ch)) { map[ch] = ch; continue; }
      const feat = renderGlyph(ch);
      if (!feat) { map[ch] = ch; continue; }
      const r = crackChar(feat);
      if (!r) { map[ch] = ch; continue; }
      map[ch] = r.ch;
      decoded += 1;
      if (r.margin < 0.3) low.push({ from: ch, to: r.ch, margin: Math.round(r.margin * 1000) / 1000 });
      if (i % 8 === 7) await new Promise((resolve) => setTimeout(resolve, 0));
    }
    return { ok: true, map, total: unique.length, decoded, low: low.slice(0, 20) };
  } catch (e) {
    return { ok: false, error: String((e && e.message) || e) };
  }
})()
"""


def decrypt_script(ref_b64: str | None = None) -> str:
    ref = _ref_b64() if ref_b64 is None else ref_b64
    return _DECRYPT_JS.replace("__REF_B64__", json.dumps(ref))


def decrypt_context(session, context_id: int) -> tuple[dict[str, str], str]:
    """在指定 frame 上下文中读取加密字体并破解，返回 (字符映射, 错误信息)。"""
    try:
        value = session.eval_context(
            int(context_id), decrypt_script(), timeout=120.0, await_promise=True
        )
    except Exception as exc:
        return {}, str(exc)[:240]
    if not isinstance(value, dict):
        return {}, "字体解密没有返回结果"
    if not value.get("ok"):
        return {}, str(value.get("error") or "字体解密失败")
    raw_map = value.get("map")
    mapping = {str(k): str(v) for k, v in raw_map.items()} if isinstance(raw_map, dict) else {}
    if not mapping:
        return {}, "字体解密没有生成字符映射"
    return mapping, ""
