#!/usr/bin/env python3
"""示例 01：能力解析（两种写法 + 约束）

跑法：python examples/01_capability_parse.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.caps.algebra import parse_capability

for raw in ["read:fs:/work/**", "fs:read:/work/**",
            "write:db:orders?env=prod", "invoke:tool:shell"]:
    c = parse_capability(raw)
    print("%-32s -> kind=%-9s target=%-18s constraints=%s"
          % (raw, c.kind, c.target, dict(c.constraints)))
