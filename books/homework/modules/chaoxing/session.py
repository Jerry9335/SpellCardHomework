"""超星学习通（实验室项目）的只读浏览器会话。

只复用作业簿已有的本机 CDP 传输层，不触碰 Pearson 的 Player / Dojo 逻辑。
"""
from __future__ import annotations

import time
from urllib.parse import urlsplit

from modules import web


def is_chaoxing_url(url: str) -> bool:
    try:
        host = (urlsplit(str(url or "")).hostname or "").lower()
    except Exception:
        return False
    return host == "chaoxing.com" or host.endswith(".chaoxing.com") or host == "cldisk.com" or host.endswith(".cldisk.com")


class ChaoxingSession:
    """连接用户手动打开的 Edge/Chrome 调试端口，向页面各 frame 求值。"""

    def __init__(self, port: int, log=None) -> None:
        self.port = int(port)
        self.log = log or (lambda _m: None)
        self.ws: web.CDP | None = None
        self.title = ""
        self._page_url = ""
        self._frames: dict[str, dict] = {}

    def connect(self) -> "ChaoxingSession":
        pages = [
            p for p in web.cdp_pages(self.port)
            if str(p.get("url") or "").startswith(("http://", "https://"))
        ]
        if not pages:
            raise web.CDPError("超星浏览器里没有可用的网页标签页")
        cx_pages = [p for p in pages if is_chaoxing_url(p.get("url") or "")]
        if not cx_pages:
            raise web.CDPError("超星浏览器当前没有打开学习通页面，请先进入 i.chaoxing.com 并登录")
        # 用户的超星浏览器常常同时留着「个人空间」和「学生学习页面」两个标签。
        # /json/list 的顺序不保证最后一个是正在用的页面，因此按 URL 选最像答题页的标签。
        def _priority(item: tuple[int, dict]) -> tuple[int, int]:
            idx, p = item
            url = str(p.get("url") or "").lower()
            title = str(p.get("title") or "")
            score = 0
            if "i.chaoxing.com/base" in url or url.endswith("i.chaoxing.com/"):
                score -= 100
            if "passport2.chaoxing.com/login" in url or "/login" in url:
                score -= 80
            if "studentstudy" in url:
                score += 100
            if "knowledge/cards" in url:
                score += 90
            if "dowork" in url or "dohomeworknew" in url:
                score += 95
            if "/exam" in url or "exam-ans" in url or "/work" in url:
                score += 80
            if title and any(word in title for word in ("学习", "作业", "考试", "测验", "答题")):
                score += 5
            return score, idx

        page = max(enumerate(cx_pages), key=_priority)[1]
        self.ws = web.CDP(page["webSocketDebuggerUrl"])
        self.ws.call("Page.enable")
        self.ws.call("Runtime.enable")
        self.title = str(page.get("title") or "")
        self._page_url = str(page.get("url") or "")
        self._refresh_frames()
        self.log(f"已连接超星答题浏览器（{self.title[:50] or self._page_url[:70]}）")
        return self

    def close(self) -> None:
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception:
                pass
            self.ws = None

    def _check(self) -> None:
        if self.ws is None:
            raise web.CDPError("超星浏览器尚未连接")
        if getattr(self.ws, "dead", False):
            raise web.CDPError("超星浏览器的调试连接已断开")

    def _refresh_frames(self) -> None:
        self._check()
        try:
            tree = self.ws.call("Page.getFrameTree")["frameTree"]
        except Exception:
            return
        frames: dict[str, dict] = {}

        def walk(node: dict) -> None:
            frame = (node or {}).get("frame") or {}
            if frame.get("id"):
                frames[str(frame["id"])] = dict(frame)
            for child in (node or {}).get("childFrames") or []:
                walk(child)

        walk(tree)
        self._frames = frames
        top = next(iter(frames.values()), {})
        if top.get("url"):
            self._page_url = str(top.get("url") or "")

    def top_url(self) -> str:
        self._refresh_frames()
        return self._page_url

    def frame_url(self, frame_id: str) -> str:
        frame = self._frames.get(str(frame_id or "")) or {}
        return str(frame.get("url") or "")

    def default_contexts(self) -> list[tuple[int, str]]:
        """返回 (contextId, frameId) 的默认执行上下文列表。"""
        self._check()
        # Runtime.enable 后浏览器会推送 executionContextCreated 事件；
        # CDP.call 把事件收进 contexts。偶尔事件还未到时稍等一轮再取。
        for _ in range(3):
            items: list[tuple[int, str]] = []
            for cid, ctx in list(getattr(self.ws, "contexts", {}).items()):
                aux = (ctx or {}).get("auxData") or {}
                if aux.get("isDefault"):
                    items.append((int(cid), str(aux.get("frameId") or "")))
            if items:
                return items
            try:
                # 有些 Chromium 版本把 executionContextCreated 排在
                # Runtime.enable 的响应之后；发一个无害求值把事件泵出来。
                self.ws.call(
                    "Runtime.evaluate",
                    {"expression": "1", "returnByValue": True},
                    timeout=5.0,
                )
            except Exception:
                pass
            time.sleep(0.12)
        return []

    def eval_context(self, context_id: int, expr: str, timeout: float = 15.0, await_promise: bool = False):
        self._check()
        result = self.ws.call(
            "Runtime.evaluate",
            {
                "expression": expr,
                "contextId": int(context_id),
                "returnByValue": True,
                "awaitPromise": bool(await_promise),
            },
            timeout=timeout,
        )
        if result.get("exceptionDetails"):
            details = result.get("exceptionDetails") or {}
            text = str(details.get("text") or "页面脚本异常")[:140]
            exception = details.get("exception") or {}
            desc = str(exception.get("description") or "").strip().splitlines()
            if desc:
                text += "：" + desc[0][:180]
            raise web.CDPError(text)
        return (result.get("result") or {}).get("value")

    def eval_all(self, expr: str, timeout: float = 15.0) -> list[dict]:
        """在所有默认 frame 上下文逐个求值，单个 frame 失败不影响其它 frame。"""
        self._check()
        out: list[dict] = []
        for cid, frame_id in self.default_contexts():
            try:
                value = self.eval_context(cid, expr, timeout=timeout)
            except Exception as exc:
                out.append({"context_id": cid, "frame_id": frame_id, "error": str(exc)})
                continue
            out.append({"context_id": cid, "frame_id": frame_id, "value": value})
        return out
