"""自检组：报告与看板渲染（HTML 全字段转义 / 只看 GET）。"""

from __future__ import annotations

from ..contract.models import Decision, Finding
from ..report.render_html import render_html
from ..report.render_json import render_json
from ..report.render_md import render_md
from ..report.render_text import render_text
from .registry import CheckResult, group

_SAMPLE = [
    Decision(verdict="deny",
             reasons=("<script>alert(1)</script>",),
             findings=(Finding("R1", "scope", "越权", "deny"),),
             chain_digest="abc123"),
    Decision(verdict="allow", reasons=("通过",)),
]


@group("report", "报告渲染检查")
def group_report():
    res = []
    html = render_html(_SAMPLE)
    res.append(CheckResult("report/html-escapes",
                           "<script>" not in html and "&lt;script&gt;" in html,
                           "HTML 全字段转义"))
    res.append(CheckResult("report/html-contains-verdict",
                           "deny" in html and "allow" in html,
                           "结论出现在报告中"))
    md = render_md(_SAMPLE)
    res.append(CheckResult("report/md-table", "| 1 | deny |" in md,
                           "Markdown 表格"))
    js = render_json(_SAMPLE)
    res.append(CheckResult("report/json-parses",
                           js.startswith("{") and '"decisions"' in js,
                           "JSON 结构正确"))
    txt = render_text(_SAMPLE)
    res.append(CheckResult("report/text-nonempty", bool(txt.strip()),
                           "文本非空"))
    return res
