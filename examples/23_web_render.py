#!/usr/bin/env python3
"""示例 23：只读看板（HTML + health JSON）

跑法：python examples/23_web_render.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.web.app import App, render_health

app = App([{"verdict": "allow", "chain_digest": "c1",
            "rule_ids": ["R-NOTE"]}], health_fn=lambda: {"ok": True})
print("index head:", app.index_html()[:60])
print("health:", render_health({"ok": True,
                              "doctor": {"passed": 36, "total": 36}}))
