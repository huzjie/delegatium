#!/usr/bin/env python3
"""示例 03：能力求交（更窄一方胜出）

跑法：python examples/03_capability_intersect.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.caps.algebra import intersect, parse_capability

a = parse_capability("read:fs:/work/**")
b = parse_capability("read:fs:/work/reports/*")
c = intersect(a, b)
print("intersect:", c.to_str() if c else None)

d = intersect(parse_capability("read:db:orders?env=a"),
              parse_capability("read:db:orders?env=b"))
print("conflicting constraints ->", d)
