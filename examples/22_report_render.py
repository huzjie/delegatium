#!/usr/bin/env python3
"""示例 22：四种格式渲染（text/md/json/html）

跑法：python examples/22_report_render.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.contract.models import Decision, Finding
from delegatium.report.render_html import render_html
from delegatium.report.render_json import render_json
from delegatium.report.render_md import render_md
from delegatium.report.render_text import render_text

ds = [Decision(verdict="deny", reasons=("越权",),
               findings=(Finding("R-SCOPE", "scope", "越权", "deny"),),
               chain_digest="abc123")]
print("--- text ---\n" + render_text(ds))
print("--- md ---\n" + render_md(ds))
print("--- json head ---\n" + render_json(ds)[:80])
print("--- html head ---\n" + render_html(ds)[:80])
