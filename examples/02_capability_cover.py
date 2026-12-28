#!/usr/bin/env python3
"""示例 02：覆盖判定（* 不跨段，** 跨段）

跑法：python examples/02_capability_cover.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.caps.algebra import covers, parse_capability

pairs = [
    ("read:fs:/work/**", "read:fs:/work/a/b/c.csv", True),
    ("read:fs:/work/*", "read:fs:/work/a.csv", True),
    ("read:fs:/work/*", "read:fs:/work/sub/a.csv", False),
    ("write:db:orders", "read:db:orders", False),
    ("admin:db:orders", "read:db:orders", True),
    ("write:db:orders", "write:db:orders?row_limit=100", True),
]
for p, c, expect in pairs:
    got = covers(parse_capability(p), parse_capability(c))
    print("%-22s covers %-34s = %-5s (expect %s) %s"
          % (p, c, got, expect, "OK" if got == expect else "FAIL"))
