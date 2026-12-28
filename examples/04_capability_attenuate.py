#!/usr/bin/env python3
"""示例 04：衰减（只能收紧，不能放大）

跑法：python examples/04_capability_attenuate.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.caps.algebra import attenuate, parse_capability

parent = parse_capability("read:fs:/work/**")
narrow = attenuate(parent, parse_capability("read:fs:/work/reports/*"))
print("attenuate ->", narrow.to_str())

try:
    attenuate(narrow, parse_capability("read:fs:/work/**"))
    print("BUG: widen accepted")
except ValueError as exc:
    print("widen rejected:", exc)
