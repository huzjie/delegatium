"""Markdown 报告渲染（可贴到 PR / 工单 / 复盘）。"""

from __future__ import annotations

from typing import Iterable, List

from ..contract.models import Decision


def render_md(decisions: Iterable[Decision]) -> str:
    rows: List[str] = []
    rows.append("# 授权决策报告")
    rows.append("")
    rows.append("| # | 结论 | 链 | 规则 | 原因 |")
    rows.append("|---|---|---|---|---|")
    for i, d in enumerate(decisions, 1):
        reason = (d.reasons[0] if d.reasons else "")
        reason = reason.replace("|", "\\|").replace("\n", " ")
        rows.append("| %d | %s | %s | %s | %s |" % (
            i, d.verdict, (d.chain_digest or "-"),
            ", ".join(d.rule_ids) or "-", reason))
    rows.append("")
    allow = sum(1 for d in decisions if d.verdict == "allow")
    rows.append("合计 %d 条：allow %d" % (len(list(decisions)), allow))
    return "\n".join(rows)
