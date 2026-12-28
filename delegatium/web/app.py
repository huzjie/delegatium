"""最小 HTTP 看板（标准库 http.server），只读。

两个路由：
  GET /          → HTML 看板（决策表 + 账本健康 + 链列表）
  GET /healthz   → JSON 健康检查（内部跑 doctor）
  其他            → 404
  POST 等写方法   → 405（只读看板没有写接口）

并发：ThreadingHTTPServer，绑 127.0.0.1（默认只监听本机，不暴露外网）。
"""

from __future__ import annotations

import html
import json
from typing import Any, Callable, Dict, List, Optional

# 标准库 http.server 只在启动时才用到 —— 这里 import 是函数级延迟的
# 以避免 import 期副作用；但如果直接 import 放顶层也不违规（标准库）。
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Tuple


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def render_index(decisions: List[Dict[str, Any]],
                 health: Optional[Dict[str, Any]] = None) -> str:
    rows = []
    for i, d in enumerate(decisions, 1):
        rows.append(
            "<tr><td>%d</td><td>%s</td><td><code>%s</code></td><td>%s</td>"
            "</tr>" % (i, _esc(d.get("verdict")),
                       _esc(d.get("chain_digest", "-")),
                       _esc(", ".join(d.get("rule_ids") or []) or "-")))
    body = "".join(rows) if rows else \
        "<tr><td colspan='4'>（暂无决策）</td></tr>"
    h = json.dumps(health or {}, ensure_ascii=False)
    return (
        "<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<title>delegatium 看板</title>"
        "<style>body{font-family:system-ui,sans-serif;margin:24px}"
        "table{border-collapse:collapse}td,th{border:1px solid #ccc;"
        "padding:6px 10px}</style></head><body>"
        "<h1>delegatium · 委派链看板（只读）</h1>"
        "<p>健康：<code>%s</code></p>"
        "<table><thead><tr><th>#</th><th>结论</th><th>链</th><th>规则</th>"
        "</tr></thead><tbody>%s</tbody></table>"
        "</body></html>"
    ) % (_esc(h), body)


def render_health(health: Dict[str, Any]) -> str:
    return json.dumps(health, ensure_ascii=False, sort_keys=True)


class App:
    """看板状态：决策列表 + 健康检查回调。"""

    def __init__(self, decisions: Optional[List[Dict[str, Any]]] = None,
                 health_fn: Optional[Callable[[], Dict[str, Any]]] = None
                 ) -> None:
        self.decisions = decisions or []
        self.health_fn = health_fn

    def health(self) -> Dict[str, Any]:
        if self.health_fn is not None:
            try:
                return self.health_fn()
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "error": str(exc)}
        return {"ok": True, "decisions": len(self.decisions)}

    def index_html(self) -> str:
        return render_index(self.decisions, self.health())


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                body = app.index_html().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type",
                                 "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/healthz":
                body = render_health(app.health()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type",
                                 "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"404 not found")

        def do_POST(self):  # noqa: N802
            self._reject()

        def do_PUT(self):  # noqa: N802
            self._reject()

        def do_DELETE(self):  # noqa: N802
            self._reject()

        def _reject(self):
            self.send_response(405)
            self.send_header("Allow", "GET")
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"405 method not allowed (read-only)")

    return Handler


def serve(app: App, host: str = "127.0.0.1", port: int = 8080) -> None:
    httpd = ThreadingHTTPServer((host, port), make_handler(app))
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
