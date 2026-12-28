"""报告层：把决策/链/账本渲染成文本 / Markdown / JSON / HTML。"""

from .summary import summarize, SummaryReport
from .render_text import render_text
from .render_json import render_json
from .render_md import render_md
from .render_html import render_html

__all__ = [
    "summarize", "SummaryReport",
    "render_text", "render_json", "render_md", "render_html",
]
