"""纯文本报告渲染（终端 / 日志友好，落宽 80 列）。"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

from ..contract.models import Decision


def render_text(decisions: Iterable[Decision]) -> str:
    lines: List[str] = []
    for i, d in enumerate(decisions, 1):
        head = "#%d verdict=%s" % (i, d.verdict)
        lines.append(head)
        lines.append("   chain=%s" % (d.chain_digest or "-"))
        if d.rule_ids:
            lines.append("   rules=%s" % ", ".join(d.rule_ids))
        if d.reasons:
            for r in d.reasons[:5]:
                lines.append("   reason: %s" % r)
        if d.approval_required:
            lines.append("   approval: %s" % ", ".join(d.approval_required))
    return "\n".join(lines) if lines else "(no decisions)"
