"""HTML 报告渲染：全字段 html.escape（防注入），无 JS、无外链。"""

from __future__ import annotations

import html
from typing import Iterable, List

from ..contract.models import Decision
from .summary import summarize

_CSS = """
body{font-family:-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,
sans-serif;margin:24px;color:#1f2328;background:#fff}
h1{font-size:20px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border:1px solid #d0d7de;padding:6px 10px;text-align:left}
th{background:#f6f8fa}
.allow{color:#1a7f37;font-weight:600}
.deny{color:#cf222e;font-weight:600}
.ask{color:#9a6700;font-weight:600}
.error{color:#8250df;font-weight:600}
code{background:#f6f8fa;padding:1px 5px;border-radius:4px}
"""


def _esc(v) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def render_html(decisions: Iterable[Decision]) -> str:
    ds = list(decisions)
    rep = summarize(ds)
    out: List[str] = []
    out.append("<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>")
    out.append("<meta name='viewport' content='width=device-width,initial-scale=1'>")
    out.append("<title>delegatium 授权报告</title>")
    out.append("<style>%s</style>" % _CSS)
    out.append("</head><body>")
    out.append("<h1>delegatium 授权决策报告</h1>")
    out.append("<p>共 %d 条：allow %d · ask %d · deny %d · error %d</p>"
               % (rep.total, rep.allowed, rep.asked, rep.denied,
                  rep.errored))
    out.append("<table><thead><tr><th>#</th><th>结论</th><th>链</th>"
               "<th>规则</th><th>原因</th><th>需要批准</th></tr></thead><tbody>")
    for i, d in enumerate(ds, 1):
        reason = "<br>".join(_esc(r) for r in d.reasons[:5])
        cls = d.verdict if d.verdict in ("allow", "deny", "ask", "error") \
            else ""
        out.append(
            "<tr><td>%d</td><td class='%s'>%s</td><td><code>%s</code></td>"
            "<td>%s</td><td>%s</td><td>%s</td></tr>"
            % (i, _esc(cls), _esc(d.verdict),
               _esc(d.chain_digest or "-"),
               _esc(", ".join(d.rule_ids) or "-"), reason,
               _esc(", ".join(d.approval_required) or "-")))
    out.append("</tbody></table>")
    out.append("<p><small>生成于 delegatium · 只读报告 · 全字段已转义</small></p>")
    out.append("</body></html>")
    return "".join(out)
